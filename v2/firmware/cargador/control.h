/*
 * Control de carga CC-CV con seguimiento de potencia del panel.
 *
 * Este archivo no usa Arduino: la validación (v2/validacion) compila el mismo código en la
 * computadora y lo conecta a un modelo del convertidor. control_paso() se llama cada 1,024 ms.
 *
 * Una sola variable, u, maneja los dos interruptores (65536 = 1,0):
 *   u de 0 a 1      reductor: Q2 conmuta con ciclo u y Q6 está apagado
 *   u de 1 a 1,5    elevador: Q2 siempre encendido y Q6 conmuta con ciclo u - 1
 */
#pragma once
#include <stdint.h>

// ---------------------------------------------------------------- ajustes
constexpr int16_t I_CARGA    = 1000;   // mA, corriente constante
constexpr int16_t I_PRECARGA = 100;    // mA, con la celda por debajo de V_PRECARGA
constexpr int16_t I_FIN      = 100;    // mA, fin de carga en tensión constante
constexpr int16_t I_NULA     = 20;     // mA, la celda ya está llena o no hay celda
constexpr int16_t I_MAX      = 1600;   // mA, corte inmediato
constexpr int16_t V_CARGA    = 4150;   // mV en la celda (margen por tolerancias bajo 4,20 V)
constexpr int16_t V_RECARGA  = 4000;   // mV, vuelve a cargar por debajo de este valor
constexpr int16_t V_PRECARGA = 3000;   // mV
constexpr int16_t V_CORTE    = 4400;   // mV, corte inmediato (celda desconectada)
constexpr int16_t R_SERIE    = 100;    // mohm mínimos entre VOUT y la celda (F1, U4 y R11)
constexpr int16_t VP_INICIO  = 4500;   // mV del panel para arrancar
constexpr int16_t VP_MIN     = 3900;   // mV, límite inferior del punto de trabajo del panel
constexpr int16_t VP_MAX     = 8500;   // mV
constexpr int16_t VP_PASO    = 60;     // mV, perturbación del seguimiento
constexpr int16_t VP_CAIDA   = 3750;   // mV, el panel se está hundiendo
// NTC de 10 k (B = 3380) con 10 k a la referencia: cuentas del ADC
constexpr int16_t NTC_0C = 749, NTC_3C = 722, NTC_42C = 361, NTC_45C = 338, NTC_ABIERTO = 1000;

constexpr int32_t U_UNO = 65536, U_MAX = U_UNO + U_UNO / 2;
constexpr int32_t U_DIODO = 4600;      // compensa la caída de D2 al conmutar el puente Q7
constexpr uint16_t MS_100 = 98, MS_500 = 488;   // en pasos de 1,024 ms
constexpr uint32_t S_1 = 977;

enum Estado : uint8_t { ESPERA, PRECARGA, CARGA, COMPLETA, FALLA };
enum Limite : uint8_t { POR_CORRIENTE, POR_TENSION, POR_PANEL };
enum Falla  : uint8_t { SIN_FALLA, SIN_CELDA, TEMPERATURA, SOBRECORRIENTE, PRECARGA_LARGA };

struct Medidas { int16_t i_mA, vout_mV, vp_mV, ntc; };

struct Control {
  // salidas
  int32_t u = 0;
  bool puente = false;                 // Q7 en paralelo con D2
  Estado estado = ESPERA;
  Limite limite = POR_CORRIENTE;
  Falla falla = SIN_FALLA;
  bool ausente = false;                // no hay celda; se borra al ver corriente o una celda llena
  // internas
  int16_t vp_ref = 5000, dir = -VP_PASO;
  int32_t p_suma = 0, p_antes = 0;
  uint32_t t_estado = 0, t_fin = 0, t_nula = 0;
  uint16_t n_mppt = 0, n_panel = 0, n_puente = 0, n_debil = 0;
};

inline int32_t limita(int32_t x, int32_t lo, int32_t hi) { return x < lo ? lo : x > hi ? hi : x; }

// Ciclos de Q2 y Q6 para el PWM (256 cuentas x 256). El de Q2 se detiene en 0xFF00, que ya es encendido
// permanente: más arriba, la suma con el resto del sigma-delta pasaría de 16 bits y apagaría Q2.
inline uint16_t ciclo_q2(int32_t u) { return u > 0xFF00L ? 0xFF00 : u; }
inline uint16_t ciclo_q6(int32_t u) { return u > U_UNO ? u - U_UNO : 0; }

inline void apaga(Control &c, Estado e, Falla f = SIN_FALLA) {
  c.u = 0; c.puente = false; c.estado = e; c.falla = f;
  c.t_estado = c.t_fin = c.t_nula = 0; c.n_puente = c.n_debil = 0;
  if (f == SIN_CELDA) c.ausente = true;
}

inline void arranca(Control &c, const Medidas &m) {
  c.estado = PRECARGA; c.falla = SIN_FALLA; c.t_estado = c.t_fin = 0;
  c.vp_ref = limita((int32_t)m.vp_mV * 4 / 5, VP_MIN, VP_MAX);   // 80 % de la tensión en vacío
  c.dir = -VP_PASO; c.p_suma = c.p_antes = 0; c.n_mppt = c.n_panel = 0;
}

// Perturba y observa: cada 100 ms compara la potencia entregada y mueve la consigna del panel.
inline void sigue_panel(Control &c, const Medidas &m) {
  if (c.limite == POR_PANEL) c.n_panel++;
  if (c.n_mppt >= MS_100 / 2) c.p_suma += ((int32_t)m.i_mA * (m.vout_mV >> 4)) >> 4;
  if (++c.n_mppt < MS_100) return;
  if (c.n_panel > MS_100 / 2) {
    if (c.p_suma < c.p_antes) c.dir = -c.dir;
    c.vp_ref = limita((int32_t)c.vp_ref + c.dir, VP_MIN, VP_MAX);
    c.p_antes = c.p_suma;
  } else {
    c.p_antes = 0;
    // Sobra panel: la consigna sigue a la tensión real para reaccionar pronto si llega una nube
    if (c.vp_ref < m.vp_mV - 4 * VP_PASO) c.vp_ref += VP_PASO;
  }
  c.p_suma = 0; c.n_mppt = c.n_panel = 0;
}

// Q7 evita la caída de D2 en modo reductor. Solo conduce con corriente clara hacia la celda.
inline void maneja_puente(Control &c, const Medidas &m) {
  if (c.puente) {
    if (m.i_mA < 60 || m.vp_mV < m.vout_mV) { c.puente = false; c.n_puente = 0; c.u = limita(c.u + U_DIODO, 0, U_UNO); return; }
    c.n_puente = c.u >= U_UNO ? c.n_puente + 1 : 0;
    if (c.n_puente >= 8) { c.puente = false; c.n_puente = 0; c.u = U_UNO + U_DIODO; }      // pasa a elevador
  } else {
    c.n_puente = (c.u <= U_UNO && m.i_mA > 150 && m.vp_mV > m.vout_mV + 200) ? c.n_puente + 1 : 0;
    if (c.n_puente >= 64) { c.puente = true; c.n_puente = 0; c.u -= U_DIODO; }
  }
}

inline void control_paso(Control &c, const Medidas &m) {
  c.t_estado++;

  // ---- cortes inmediatos
  if (c.estado == PRECARGA || c.estado == CARGA) {
    if (m.vout_mV > V_CORTE) return apaga(c, FALLA, SIN_CELDA);
    if (m.i_mA > I_MAX)      return apaga(c, FALLA, SOBRECORRIENTE);
  }
  const bool caliente = m.ntc < NTC_45C, frio = m.ntc > NTC_0C;
  if ((caliente || frio) && c.falla != TEMPERATURA) return apaga(c, FALLA, TEMPERATURA);

  int16_t i_ref = I_CARGA;
  switch (c.estado) {
    case ESPERA:
      if (m.vp_mV < VP_INICIO) c.t_estado = 0;
      if (c.t_estado > MS_500) arranca(c, m);
      return;
    case COMPLETA:
      // Sin celda, los capacitores bajan de V_RECARGA en unos 2 s; una celda llena tarda horas.
      if (c.t_estado > 10 * S_1) c.ausente = false;
      if (m.vout_mV < V_RECARGA && c.t_estado > S_1) {
        if (c.t_estado > 10 * S_1) apaga(c, ESPERA); else apaga(c, FALLA, SIN_CELDA);
      }
      return;
    case FALLA:
      if (c.falla == TEMPERATURA) { if (m.ntc > NTC_42C && m.ntc < NTC_3C) apaga(c, ESPERA); }
      else if (c.falla != PRECARGA_LARGA && c.t_estado > 5 * S_1) apaga(c, ESPERA);
      return;
    case PRECARGA:
      i_ref = I_PRECARGA;
      if (c.t_estado > MS_500 && m.vout_mV > V_PRECARGA) { c.estado = CARGA; c.t_estado = 0; }
      if (c.t_estado > 3600 * S_1) return apaga(c, FALLA, PRECARGA_LARGA);
      break;
    case CARGA:
      break;
  }

  if (m.i_mA > I_NULA * 5 / 2) c.ausente = false;

  // ---- tres lazos integrales: manda el que pida menos
  const int16_t v_ref = V_CARGA + (int32_t)m.i_mA * R_SERIE / 1000;
  const int32_t e_i = ((int32_t)(i_ref - m.i_mA) * 3) >> 2;
  const int32_t e_v = (int32_t)(v_ref - m.vout_mV) * 4;
  const int32_t e_p = (int32_t)(m.vp_mV - c.vp_ref);
  int32_t du = e_i; c.limite = POR_CORRIENTE;
  if (e_v < du) { du = e_v; c.limite = POR_TENSION; }
  if (e_p < du) { du = e_p; c.limite = POR_PANEL; }
  if (m.vp_mV < VP_CAIDA) du = -1500;
  c.u = limita(c.u + limita(du, -1500, 250), 0, c.puente ? U_UNO : U_MAX);

  maneja_puente(c, m);
  if (c.estado != CARGA) return;
  sigue_panel(c, m);

  // ---- fin de carga y falta de sol
  c.t_fin = (c.limite == POR_TENSION && m.i_mA < I_FIN) ? c.t_fin + 1 : 0;
  c.t_nula = (c.limite == POR_TENSION && m.i_mA < I_NULA) ? c.t_nula + 1 : 0;
  if (c.t_fin > 30 * S_1 || c.t_nula > 2 * S_1) return apaga(c, COMPLETA);
  c.n_debil = (c.limite == POR_PANEL && m.i_mA < 10) ? c.n_debil + 1 : 0;
  if (c.n_debil > 5 * S_1) apaga(c, ESPERA);
}
