// Modelo conmutado del convertidor (paso de 0,25 us) unido al control real del firmware.
// validar.py lo compila y lo compara con ngspice en régimen permanente y en transitorios.
#include <cmath>
#include <cstdint>
#include "../firmware/cargador/control.h"

struct Caso {                    // parámetros que entrega validar.py
  double t_total;                // s
  double voc, isc, ns_n;         // panel a pleno sol y número efectivo de celdas (Ns·n)
  double soc0, cap_As, r0;       // celda: carga inicial, capacidad y resistencia
  double t_quita, t_pone;        // s, instantes en que se quita y se pone la celda (<0: nunca)
  double g_v, g_i, off_i;        // errores de medición: ganancia de V e I y desvío de I (A)
  double r_dcr;                  // resistencia del inductor
  double u_fijo; int32_t puente_fijo; int32_t n_sol; const double *t_sol, *g_sol;   // u_fijo >= 0: lazo abierto
  double ntc;                    // cuentas del ADC
};
struct Punto { float t, vp, vout, vcel, i, il_max, u, estado, limite, puente, p_panel, p_mpp, vp_ref, falla, soc, vo_max, ausente; };

static double ocv(double s) {    // curva de una celda NMC a 25 °C
  static const double y[] = {3.00,3.35,3.50,3.58,3.62,3.68,3.76,3.86,3.97,4.07,4.20};
  if (s <= 0) return 3.0 + 6 * s; if (s >= 1) return 4.20 + 1.2 * (s - 1);
  int k = int(s * 10); double f = s * 10 - k; return y[k] + f * (y[k + 1] - y[k]);
}
static double vd(double i) { return i <= 0 ? 0 : 0.0271 * std::log(i / 1e-6 + 1) + 0.025 * i; }

struct Panel {
  double i0, a, rs = 0.15, isc, i = 0;
  Panel(const Caso &c) : a(c.ns_n * 0.02585), isc(c.isc) { i0 = c.isc / (std::exp(c.voc / a) - 1); }
  double corriente(double v, double g) {
    for (int k = 0; k < 2; k++) {
      double e = i0 * std::exp((v + i * rs) / a), f = isc * g - e + i0 - v / 400 - i;
      i -= f / (-e * rs / a - 1);
    }
    return i;
  }
  double pmax(double g) {
    double best = 0; for (double v = 0.5; v < 12; v += 0.02) { for (int k = 0; k < 8; k++) corriente(v, g); if (i * v > best) best = i * v; }
    i = isc * g; return best;
  }
};

extern "C" int simula(const Caso *pc, Punto *sal, int cada, int max) {
  const Caso &c = *pc; Panel pv(c); Control ctl;
  const double dt = 0.25e-6, L = 68e-6, rq2 = .062, rq6 = .030, rq7 = .060;
  const double rs_out = .05 + .040 + .05;            // F1, U4 y R11
  double g = c.n_sol ? c.g_sol[0] : 1, mpp = pv.pmax(g), t = 0;
  double soc = c.soc0, vpol = 0, vin = 0, c1 = 0, vo = ocv(soc), c3 = vo, il = 0, ib = 0, ip = 0;
  double fi = 0, fo = vo / 2, fp = 0, ilmax = 0, pp = 0, qi = 0, qo = 0, vomax = 0; uint32_t rnd = 12345; int n = 0, ks = 0;
  uint16_t ca = 0, cb = 0; uint8_t ra = 0, rb = 0; bool celda = true, puente = false; long paso = 0;
  auto adc = [&](double v) { rnd = rnd * 1664525u + 1013904223u; double r = (double)(rnd >> 16) / 65536 * 1.6 - .8;
                             return (int32_t)limita((int32_t)std::floor(v * 1024 / 2.5 + r), 0, 1023); };
  pv.i = 0;
  while (t < c.t_total && n < max) {
    int32_t s_i = 0, s_o = 0, s_p = 0;
    for (int per = 0; per < 32; per++) {             // 32 periodos = un paso de control
      uint16_t a = ca + ra; ra = a; uint16_t b = cb + rb; rb = b;
      // Q2 tarda 0,45 us en apagarse (ensayo "excitacion"): dos pasos más de conducción
      int na = (a >> 8) >= 255 ? 128 : ca < 0x0200 ? 0 : ((a >> 8) + 1) / 2 + 2, nb = cb < 0x0200 ? 0 : ((b >> 8) + 1) / 2;
      for (int k = 0; k < 128; k++) {
        bool q2 = k < na, q6 = k < nb;
        double sw1 = q2 ? vin - il * rq2 : il > 0 ? -vd(il) : (il < 0 ? vin + .7 : 0), sw2;
        if (q6) sw2 = il * rq6; else if (puente) sw2 = vo + il * rq7; else sw2 = vo + vd(il);
        double di = (sw1 - sw2 - il * c.r_dcr) / L * dt, il0 = il;
        if (!puente && !q6 && !q2 && il <= 0) di = 0;
        il += di;
        if (!puente && il < 0) il = 0;
        if (puente && !q2 && il0 * il < 0) il = 0;
        double iin = q2 ? il : (il < 0 ? il : 0), iout = q6 ? 0 : il;
        if (!(k & 7)) { ip = pv.corriente(vin + ip * .06, g); if (ip < 0) ip = 0; }   // el panel cambia despacio: cada 2 us
        double i1 = (vin - c1) / .16; c1 += i1 / 220e-6 * dt; vin += (ip - iin - i1 - (vin > 3.5 ? .008 : 0)) / 15e-6 * dt;
        if (vin < 0) vin = 0;
        double vc = ocv(soc) + vpol; ib = celda ? (vo - vc) / (rs_out + c.r0) : 0; if (ib < -5e-5) ib = -5e-5;
        double i3 = (vo - c3) / .30; c3 += i3 / 470e-6 * dt; vo += (iout - ib - i3 - vo / 94e3) / 17e-6 * dt;
        soc += ib / c.cap_As * dt; vpol += (ib * .02 - vpol) / 2.0 * dt;
        fi += (ib - fi) / 100e-6 * dt; fo += (vo / 2 - fo) / 235e-6 * dt; fp += (vin / 4 - fp) / 750e-6 * dt;
        if (il > ilmax) ilmax = il; if (vo > vomax) vomax = vo; qi += ib; qo += vo; pp += (vin + ip * .06) * ip;
      }
      t += 32e-6;
      double im = fi * (1 + c.g_i) + c.off_i;
      if (per == 3) s_i += adc(im); if (per == 7) s_o = adc(fo * (1 + c.g_v)); if (per == 10) s_p = adc(fp); if (per == 16) s_i += adc(im);
    }
    if (c.t_quita >= 0 && t > c.t_quita) celda = c.t_pone >= 0 && t > c.t_pone;
    while (ks + 1 < c.n_sol && t >= c.t_sol[ks + 1]) { ks++; g = c.g_sol[ks]; mpp = pv.pmax(g); }
    Medidas m; m.i_mA = (uint32_t)s_i * 1250 / 1024; m.vout_mV = (uint32_t)s_o * 5000 / 1024; m.vp_mV = (uint32_t)s_p * 10000 / 1024; m.ntc = (int16_t)c.ntc;
    if (c.u_fijo < 0) { control_paso(ctl, m); puente = ctl.puente; }
    else { ctl.u = (int32_t)(c.u_fijo * U_UNO); puente = c.puente_fijo; }
    ca = ciclo_q2(ctl.u); cb = ciclo_q6(ctl.u);
    if (++paso % cada == 0) {
      sal[n++] = { (float)t, (float)vin, (float)(qo / (4096.0 * cada)), (float)(ocv(soc) + vpol + ib * c.r0), (float)(qi / (4096.0 * cada)), (float)ilmax, (float)ctl.u / U_UNO, (float)ctl.estado, (float)ctl.limite,
                   (float)puente, (float)(pp / (4096.0 * cada)), (float)mpp, (float)ctl.vp_ref, (float)ctl.falla, (float)soc, (float)vomax, (float)ctl.ausente };
      ilmax = pp = qi = qo = vomax = 0;
    }
  }
  return n;
}
