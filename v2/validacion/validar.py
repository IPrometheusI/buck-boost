#!/usr/bin/env python3
"""Valida el cargador v2: circuito en ngspice, control real del firmware y conexiones de KiCad.

Uso:  python3 validar.py             todos los ensayos (termina con error si algo no cumple)
      python3 validar.py potencia    solo los ensayos indicados
"""
import csv, ctypes as C, fcntl, json, math, os, random, re, subprocess, sys, tempfile, time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__)); RES = os.path.join(AQUI, 'resultados')
SCH = os.path.join(AQUI, '..', 'PCB', 'cargador.kicad_sch')
CLI = os.environ.get('KICAD_CLI', '/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli')
HILOS = int(os.environ.get('HILOS', max(2, min(8, (os.cpu_count() or 4) - 2))))
T = 32e-6                                   # periodo del PWM: 31,25 kHz
R, FALLOS, N = {}, [], [0]


def cumple(cond, texto):
    N[0] += 1
    if not cond: FALLOS.append(texto); print('   NO CUMPLE:', texto)
    return bool(cond)

def guarda(nombre, cab, filas):
    with open(f'{RES}/{nombre}.csv', 'w', newline='') as f:
        w = csv.writer(f, lineterminator='\n'); w.writerow(cab)
        w.writerows([[f'{v:.5g}' if isinstance(v, (float, np.floating)) else v for v in x] for x in filas])

def par(f, casos):
    with ThreadPoolExecutor(HILOS) as ex: return list(ex.map(f, casos))

def corre(texto, onda=False, t=120):
    """Ejecuta ngspice y devuelve {medida: valor}; con onda=True, también la matriz de s.txt."""
    with tempfile.TemporaryDirectory() as d:
        open(f'{d}/c.cir', 'w').write(texto)
        p = subprocess.run(['ngspice', '-b', 'c.cir'], cwd=d, capture_output=True, text=True, timeout=t)
        m = {k: float(v) for k, v in re.findall(r'^(?:\w+\.)?(\w+)\s+=\s+([-\d.e+]+)', p.stdout, re.M)}
        if onda:
            if not os.path.exists(f'{d}/s.txt'): raise RuntimeError((p.stdout + p.stderr)[-2500:])
            return m, np.array([[float(v) for v in l.split()] for l in open(f'{d}/s.txt') if l.strip()])
        if not m: raise RuntimeError((p.stdout + p.stderr)[-2500:])
        return m

def circuito(params=None, ajustes=None):
    lib = open(f'{AQUI}/modelos.lib').read(); s = open(f'{AQUI}/cargador.inc').read()
    for k, v in (params or {}).items(): s, n = re.subn(rf'(?m)^(\.param .*\b{k}=)\S+', rf'\g<1>{v}', s); assert n == 1, k
    for ref, val in (ajustes or {}).items(): s, n = re.subn(rf'(?m)^({ref} \S+ \S+) \S+', rf'\g<1> {val}', s); assert n == 1, ref
    return lib + s

def pwm(ref, nodo, d, v=3.3):
    return (f'V{ref} {nodo}x 0 PULSE(0 {v} 0 8n 8n {d*T:.5g} {T})\n' if 0 < d < 1 else f'V{ref} {nodo}x 0 {v if d >= 1 else 0}\n') + f'R{ref}s {nodo}x {nodo} 25\n'

def etapa(vin, vbat, d1, d2=0, puente=1, i0=1.0, tsim=1.6e-3, ciclos=8, params=None, ajustes=None, medidas='', onda=None, v1=False):
    """Convertidor conmutando en régimen permanente. Devuelve promedios de los últimos ciclos."""
    a = tsim - ciclos * T; vo = vbat + .14 * i0; lap = f'from={a:g} to={tsim:g}'
    P = dict(params or {}); P['il0'] = f'{i0/(1-d2):.4g}'
    return corre(f'''* etapa de potencia
{circuito(P, ajustes)}
Vpv pvx 0 {vin + 1.5*(vbat+.1)*i0/.87/vin:.4f}
Rpv pvx pv 1.5
Vbat batp bx {vbat}
Rbat bx batn 0.04
{pwm('A', 'pwm_buck', d1)}{pwm('B', 'pwm_boost', d2)}Vp puente 0 {3.3 if puente else 0}
.ic v(pv)={vin} v(vin)={vin} v(vout)={vo} v(vldo)={vin-.2} v(v3v3)=3.3 v(vref)=2.5 v(vdw)={vo} v(batp)={vo} v(batn)={.09*i0} v(pm)={.05*i0} v(isen)={i0} v(adc_i)={i0} v(gb)={0 if puente else vo}
.options reltol=2e-3 method=gear
.save all @mq1[id] @mq2[id] @mq6[id] @mq7[id] @d1[id] @d2[id] @mqu4a[id] @mqu4b[id]
.control
tran 100n {tsim:g} {a:g} 100n uic
let pin=-v(pv)*i(Vpv)
let pb=v(batp,batn)*i(Vbat)
let pq1=abs(v(pv,vin)*@mq1[id])
let pq2=abs(v(vin,sw1)*@mq2[id])
let pq6=abs(v(sw2)*@mq6[id])
let pq7=abs(v(sw2,vout)*@mq7[id])
let pd1=abs(v(sw1)*@d1[id])
let pd2=abs(v(sw2,vout)*@d2[id])
let pl=i(L1)*i(L1)*0.092
let pf=v(vout,batp)*i(Vbat)
let pu4=abs(v(batn,pm)*i(Vbat))
let psh=v(pm)*i(Vbat)
let ic1=v(c1x)/0.16
let ic3=v(c3x)/0.30
let vgs=v(gh,vin)
meas tran ib avg i(Vbat) {lap}
meas tran vinm avg v(vin) {lap}
meas tran pi avg pin {lap}
meas tran po avg pb {lap}
meas tran ilmax max i(L1) {lap}
meas tran ilmin min i(L1) {lap}
meas tran vo avg v(vout) {lap}
meas tran rizo pp v(vout) {lap}
meas tran rizi pp v(vin) {lap}
meas tran adc_i avg v(adc_i) {lap}
meas tran ic1r rms ic1 {lap}
meas tran ic3r rms ic3 {lap}
{chr(10).join(f'meas tran {k} avg {k} {lap}' for k in PIEZAS)}
{medidas.replace('LAP', lap)}
{('set wr_singlescale' + chr(10) + 'wrdata s.txt ' + onda) if onda else ''}
quit
.endc
.end
''', onda=bool(onda))
PIEZAS = ('pq1', 'pq2', 'pq6', 'pq7', 'pd1', 'pd2', 'pl', 'pf', 'pu4', 'psh')

def ajusta(vin, vbat, meta, **k):
    """Busca el ciclo que entrega 'meta' amperios, en el modo que elegiría el firmware (secante desde una estimación)."""
    vo = vbat + .18 * meta; p = int(vo + .22 * meta < vin - .05)
    if p: u, pend = min(.98, (vo + .16 * meta + .38) / (vin + .38 - .06 * meta)), .42 / vin
    else:
        u, pend = 1.05, .45 / vin
        for _ in range(20): il = meta / (2 - u); u = min(1.6, max(1.0, 2 - (vin - .2 * il) / (vo + .39)))
    f = lambda u: etapa(vin, vbat, min(u, 1), max(0, u - 1), p, i0=meta, **k)
    lo, hi = (0, 1) if p else (1, 1.6); m = f(u); e = m['ib'] - meta
    for _ in range(9):
        if abs(e) < .012 * max(meta, .4): break
        lo, hi = (lo, u) if e > 0 else (u, hi); un = u - e * pend
        if not lo < un < hi: un = (lo + hi) / 2
        mn = f(un); en = mn['ib'] - meta
        if abs(en - e) > 1e-4: pend = min(1.0, max(.01, (un - u) / (en - e)))
        u, m, e = un, mn, en
    return dict(m, u=u, puente=p, vin=vin, vbat=vbat, ef=100 * m['po'] / m['pi']) if abs(e) < .03 else None


# ---------------------------------------------------------------- lazo cerrado con el firmware
D = C.c_double; pD = C.POINTER(D)
class Caso(C.Structure):
    _fields_ = [(k, D) for k in 't_total voc isc ns_n soc0 cap_As r0 t_quita t_pone g_v g_i off_i r_dcr u_fijo'.split()] + [('puente_fijo', C.c_int32), ('n_sol', C.c_int32), ('t_sol', pD), ('g_sol', pD), ('ntc', D)]
CAMPOS = 't vp vout vcel i il_max u estado limite puente p_panel p_mpp vp_ref falla soc vo_max ausente'.split()
ESPERA, PRECARGA, CARGA, COMPLETA, FALLA = range(5)
_lib = []
def firmware():
    if not _lib:
        d = tempfile.mkdtemp(); subprocess.run(['c++', '-O3', '-std=c++17', '-shared', '-fPIC', '-o', d + '/planta.so', AQUI + '/planta.cpp'], check=True, capture_output=True); _lib.append(C.CDLL(d + '/planta.so'))
    return _lib[0]
def lazo(cada=10, sol=((0, 1.0),), **k):
    """Panel, convertidor y celda con el control de v2/firmware. El panel de fábrica se ajustó a las mediciones de la v1: 4,9 W."""
    p = dict(t_total=6, voc=6.62, isc=.944, ns_n=11.6, soc0=.5, cap_As=10800, r0=.04, t_quita=-1, t_pone=-1, g_v=0, g_i=0, off_i=0, r_dcr=.092, u_fijo=-1, puente_fijo=0, ntc=512); p.update(k)
    c = Caso(**p); ts = (D * len(sol))(*[a for a, _ in sol]); gs = (D * len(sol))(*[b for _, b in sol]); c.n_sol = len(sol); c.t_sol = ts; c.g_sol = gs
    m = int(p['t_total'] / 1.024e-3 / cada) + 10; buf = np.zeros((m, len(CAMPOS)), np.float32)
    n = firmware().simula(C.byref(c), buf.ctypes.data_as(C.c_void_p), cada, m); return {k: buf[:n, i].astype(float) for i, k in enumerate(CAMPOS)}
def fin(r, k, f=.7): s = r['t'] > f * r['t'][-1]; return float(r[k][s].mean())


# ---------------------------------------------------------------- ensayos
def modelos():
    """Transistores y diodos frente a sus hojas de datos."""
    lib = open(f'{AQUI}/modelos.lib').read(); filas = []
    def ron(c):
        q, vgs, i, lim, tip = c; s = -1 if q == 'AO3401A' else 1
        m = corre(f'* r\n{lib}Vg g 0 {vgs*s}\nI1 0 d {i*s}\nM1 d g 0 {q}\n.control\nop\nlet r=abs(v(d))/{i}\nprint r\nquit\n.endc\n.end\n'); return (*c, m['r'] * 1e3)
    for q, vgs, i, lim, tip, r in par(ron, [('AO3401A', 4.5, 3.5, 60, 47), ('AO3401A', 2.5, 2.5, 85, 60), ('AO3400A', 4.5, 5, 32, 20), ('AO3400A', 2.5, 3, 48, 27), ('BSS138', 2.75, .2, 10000, 5600), ('FS8205A', 4.5, 4, 28, 19.5), ('FS8205A', 2.5, 3, 38, 25)]):
        filas.append([q, f'RDS(on) a {vgs} V', r, lim, 'mohm']); cumple(.6 * tip < r <= lim, f'{q}: {r:.0f} mohm con {vgs} V (tipico {tip}, maximo {lim})')
    def vf(c):
        q, i, lim = c; return (*c, corre(f'* d\n{lib}I1 0 a {i}\nD1 a 0 {q}\n.control\nop\nlet r=v(a)\nprint r\nquit\n.endc\n.end\n')['r'])
    for q, i, lim, v in par(vf, [('SS54', 5, .55), ('SS54', 1, .45), ('B5819W', 1, .60)]):
        filas.append([q, f'VF a {i} A', v, lim, 'V']); cumple(lim * .7 < v <= lim * 1.02, f'{q}: VF = {v:.3f} V con {i} A')
    guarda('modelos', ['pieza', 'parametro', 'modelo', 'maximo', 'unidad'], filas)

def excitacion():
    """Compuerta de Q2: que encienda y apague del todo con cualquier tensión de panel. Compara con la v1."""
    med = 'meas tran son min vgs LAP\nmeas tran soff max vgs LAP\nmeas tran fpwm trig v(pwm_buck) val=1.6 rise=2 targ v(sw1) val={m} rise=2\nmeas tran apag trig v(pwm_buck) val=1.6 fall=2 targ v(sw1) val={m} fall=2'
    casos = [3.9, 4.5, 5.2, 6.0, 7.2, 8.5]; filas = []
    for v, m in zip(casos, par(lambda v: etapa(v, 3.0, min(.85, 3.55 / v), medidas=med.replace('{m}', str(v / 2)), i0=1), casos)):
        filas.append([v, m['son'], m['soff'], m['fpwm'] * 1e9, m['apag'] * 1e9, m['pq2'] * 1e3])
        cumple(m['son'] < -(v - .35), f"Q2 con {v} V: VGS de encendido = {m['son']:.2f} V"); cumple(m['soff'] > -.25, f"Q2 con {v} V: VGS de apagado = {m['soff']:.2f} V")
        cumple(0 < m['fpwm'] < 400e-9 and 0 < m['apag'] < 600e-9, f"Q2 con {v} V: retardos de {m['fpwm']*1e9:.0f} y {m['apag']*1e9:.0f} ns"); cumple(m['pq2'] < .25, f"Q2 disipa {m['pq2']*1e3:.0f} mW")
    guarda('excitacion', ['panel_V', 'VGS_encendido_V', 'VGS_apagado_V', 'retardo_encendido_ns', 'retardo_apagado_ns', 'Q2_mW'], filas)
    R['excitacion'] = dict(vgs_on_5V2=filas[2][1], retardo_on_ns=filas[2][3], retardo_off_ns=filas[2][4])
    # v1: N-MOSFET en el lado alto con la compuerta directa al GPIO de 3,3 V
    def v1(c):
        d, ideal = c; dr = 'Eg gx s1 g 0 1.5' if ideal else 'Rg1 g gx 10'
        m = corre(f'''* v1
.model IRLZ44 VDMOS(Rg=2 Vto=1.9 Rd=8m Rs=5m Rb=6m Kp=70 lambda=0.01 Cgdmax=1.6n Cgdmin=0.2n Cgs=1.6n Cjo=1.2n Is=1p)
.model SS34 D(Is=2u Rs=30m N=1.05 Cjo=300p M=0.45 Vj=0.4 BV=40)
Vin vin 0 5.2
Vg g 0 PULSE(0 3.3 0 50n 50n {d*33.333}u 33.333u)
{dr}
M1 vin gx s1 IRLZ44
D1 0 s1 SS34
L1 s1 a0 1m
RL a0 a 0.216
Rg2 g g2 10
M2 a g2 0 IRLZ44
D2 a c1 SS34
C1 c1 0 470u IC=3.7
Rq3 c1 bat 60m
Vbat bat bm 3.7
Rs bm 0 0.01
.control
tran 200n 60m 55m 200n uic
let p=v(vin,s1)*(-i(Vin))
meas tran ib avg i(Vbat) from=55m to=60m
meas tran pq avg p from=55m to=60m
quit
.endc
.end
'''); return d, ideal, m['ib'], m['pq']
    x = par(v1, [(d, i) for i in (0, 1) for d in (.3, .4, .5, .535, .6, .7, .8)]); guarda('version1', ['ciclo', 'excitacion_ideal', 'I_carga_A', 'Q1_W'], x)
    R['version1'] = dict(i_max=max(a[2] for a in x if not a[1]), i_0535=[a[2] for a in x if a[0] == .535], pq1_max=max(a[3] for a in x if not a[1]))
    cumple(R['version1']['i_max'] < .3, 'la v1 si entrega corriente: revisar la comparacion')

def potencia():
    """Rendimiento y calor con 0,2 a 1 A de carga, celda de 3,2 a 4,1 V y panel de 4 a 7,2 V."""
    casos = [(v, b, i) for v in (4.0, 4.5, 5.2, 6.0, 7.2) for b in (3.2, 3.7, 4.1) for i in (.25, .5, 1.0)]
    y = [m for m in par(lambda c: ajusta(*c), casos)]; filas = []
    for c, m in zip(casos, y):
        if not cumple(m is not None, f'{c}: no alcanza la corriente'): continue
        filas.append([*c, m['u'], m['puente'], m['ef'], m['pi'], m['ilmax'], m['rizo'] * 1e3, m['rizi'] * 1e3, m['ic1r'], m['ic3r']] + [m[k] * 1e3 for k in PIEZAS])
        cumple(m['ef'] > 78, f"{c}: rendimiento de {m['ef']:.1f} %"); cumple(m['ilmax'] < 2.4, f"{c}: pico de {m['ilmax']:.2f} A en L1")
        cumple(m['ic1r'] < .6 and m['ic3r'] < .45, f"{c}: rizado de {m['ic1r']:.2f} A en C1 y {m['ic3r']:.2f} A en C3"); cumple(abs(m['adc_i'] - m['ib']) < .02, f"{c}: el ADC lee {m['adc_i']:.3f} A y hay {m['ib']:.3f} A")
    guarda('potencia', ['panel_V', 'celda_V', 'carga_A', 'u', 'puente', 'rendimiento_%', 'P_panel_W', 'IL_pico_A', 'rizado_VOUT_mV', 'rizado_VIN_mV', 'I_C1_rms_A', 'I_C3_rms_A'] + [k[1:].upper() + '_mW' for k in PIEZAS], filas)
    ef = {c: m['ef'] for c, m in zip(casos, y) if m}; peor = {k: max(m[k] for m in y if m) for k in PIEZAS}
    junta = etapa(5.2, 3.7, .5, .5, 0, i0=1); sin = [m for u in (.80, .84, .88, .92) for m in [etapa(5.2, 3.7, u, 0, 0)]]
    # estrategia de la v1 (Q2 y Q6 a la vez) con las piezas de la v2, llevada a 1 A
    lo, hi = .4, .56
    for _ in range(9):
        d = (lo + hi) / 2; junta = etapa(5.2, 3.7, d, d, 0, i0=1); lo, hi = (d, hi) if junta['ib'] < 1 else (lo, d)
    i1 = min(sin, key=lambda m: abs(m['ib'] - 1))
    R['potencia'] = dict(ef_1A_5V2_3V7=ef[(5.2, 3.7, 1.0)], ef_min=min(ef.values()), ef_max=max(ef.values()), ef_v1=100 * junta['po'] / junta['pi'], ilmax_v1=junta['ilmax'], ef_sin_puente=100 * i1['po'] / i1['pi'], calor_mW={k: v * 1e3 for k, v in peor.items()})
    cumple(R['potencia']['ef_1A_5V2_3V7'] > 85, 'rendimiento nominal menor al 85 %'); cumple(R['potencia']['ef_1A_5V2_3V7'] > R['potencia']['ef_v1'] + 10, 'la mejora frente a la v1 es menor de 10 puntos')
    # temperatura de union a 45 C, con la resistencia termica de cada hoja de datos (placa minima)
    rth = dict(pq1=125, pq2=125, pq6=125, pq7=125, pd1=60, pd2=60, pu4=83); tj = {k: 45 + peor[k] * v for k, v in rth.items()}; R['potencia']['Tj_45C'] = tj
    for k, v in tj.items(): cumple(v < 110, f'{k[1:].upper()}: union a {v:.0f} C')

def medicion():
    """400 placas al azar: error de la tensión final y de la corriente. La celda nunca debe pasar de 4,20 V."""
    g = random.Random(7); filas = []
    def placa(k):
        r = random.Random(k); u = r.uniform
        p = dict(vref0=2.5 * (1 + u(-.005, .005)) * (1 + 100e-6 * u(-25, 25)), ina_vos=u(-150e-6, 150e-6), ina_eg=u(-.01, .01)); sh = .05 * u(.99, 1.01); r13, r14 = 47e3 * u(.999, 1.001), 47e3 * u(.999, 1.001)
        def lee(vout, i):   # la cadena de medición, en continua
            m = corre(f'* m\n{circuito(p, dict(R13=r13, R14=r14, R11=sh))}\nVo vout 0 {vout}\nIb 0 pm {i}\nRb batp batn 1meg\nVin pv 0 6\nVa pwm_buck 0 0\nVb2 pwm_boost 0 0\nVp puente 0 0\n.control\nop\nlet r1=v(adc_vo)/v(vref)*1024\nlet r2=v(adc_i)/v(vref)*1024\nprint r1 r2\nquit\n.endc\n.end\n'); return m['r1'] + r.uniform(-1.5, 1.5), m['r2'] + r.uniform(-1.5, 1.5)
        a, b = lee(4.15, .1); c, d = lee(4.0, 1.0)      # cuentas con 4,150 V y 0,1 A; con 1 A
        i = b * 2.5 / 1024; i1 = d * 2.5 / 1024; v = a * 5 / 1024
        return k, 4.15 + (4.15 - v), i1, i - .1
    y = par(placa, range(400))
    for k, v, i, o in y:
        filas.append([k, v, 1 / i, o * 1e3]); cumple(v < 4.20, f'placa {k}: termina en {v:.3f} V'); cumple(v > 4.09, f'placa {k}: termina en {v:.3f} V'); cumple(.95 < i < 1.05, f'placa {k}: lee {i:.3f} A con 1 A')
    guarda('medicion', ['placa', 'V_final_V', 'I_real_con_consigna_1A', 'error_a_100mA_mA'], filas); v = [f[1] for f in filas]; i = [f[2] for f in filas]
    R['medicion'] = dict(v_final=[min(v), max(v)], i_carga=[min(i), max(i)])

def protecciones():
    """Errores de conexión y fallas: panel y celda invertidos, corto, y DW01A cuando el micro falla."""
    apag = 'Va pwm_buck 0 0\nVb pwm_boost 0 0\nVp puente 0 0\n'; X = {}
    m = corre(f'* panel invertido\n{circuito()}\nVpv pvx 0 -7.2\nRpv pvx pv 1\nVbat batp batn 3.7\n{apag}.control\nop\nlet xa=v(vin)\nlet xb=abs(i(Vpv))\nlet xc=v(v3v3)\nprint xa xb xc\nquit\n.endc\n.end\n')
    X['panel_invertido'] = dict(vin=m['xa'], i_mA=m['xb'] * 1e3); cumple(m['xa'] > -.3 and m['xb'] < 2e-3, f"panel invertido: VIN = {m['xa']:.2f} V, {m['xb']*1e3:.2f} mA")
    m = corre(f'* celda invertida\n{circuito()}\nIpv 0 pv 0\nVbat batn bx 4.0\nRbat bx batp 0.06\n{apag}.ic v(vout)=0\n.options method=gear\n.control\ntran 10u 20m uic\nmeas tran ip max i(Vbat)\nlet q=-i(Vbat)\nmeas tran im max q\nmeas tran vo min v(vout)\nmeas tran ifin find q at=20m\nquit\n.endc\n.end\n')
    X['celda_invertida'] = dict(i_A=max(abs(m['ip']), abs(m['im'])), vout=m['vo']); cumple(m['vo'] > -1.6, f"celda invertida: VOUT = {m['vo']:.2f} V")
    # el micro queda pegado con ciclo alto: el DW01A de umbral más alto (4,35 V) debe abrir sin que la celda lo pase.
    # El retardo real es de 110 ms; aquí dura 2 ms y la celda es de 0,2 F, así que en ese tiempo sube unos 10 mV
    m = corre(f'''* firmware trabado
{circuito(dict(t_oc='2m', il0='1', vocp='4.35'))}
Vpv pvx 0 6
Rpv pvx pv .3
Cbat cp batn 0.2 IC=4.30
Rbat batp cp 0.04
{pwm('A', 'pwm_buck', .85)}Vb pwm_boost 0 0
Vp puente 0 3.3
.ic v(pv)=5.9 v(vin)=5.8 v(gh)=5.8 v(hb)=5.8 v(vldo)=5.6 v(vout)=4.3 v(v3v3)=3.3 v(vref)=2.5 v(cp)=4.3 v(batp)=4.3 v(vdw)=4.3 v(gb)=0
.options reltol=5e-3 method=gear
.control
tran 200n 16m 0 200n uic
let vc=v(cp,batn)
let ic=v(batp,cp)/0.04
meas tran vmax max vc
meas tran ifin avg ic from=15m to=16m
meas tran ini avg ic from=0.3m to=0.8m
quit
.endc
.end
'''); X['firmware_trabado'] = dict(v_max=m['vmax'], i_antes=m['ini'], i_despues=m['ifin']); cumple(m['vmax'] < 4.35 and m['ini'] > .5 and abs(m['ifin']) < .02, f"DW01A: celda a {m['vmax']:.3f} V y {m['ifin']*1e3:.0f} mA tras el corte")
    m = corre(f"* corto en los bornes de la celda\n{circuito()}\nVpv pv 0 6\nRs batp batn 0.05\n{apag}.ic v(pv)=6 v(vin)=6 v(gh)=6 v(hb)=6 v(vldo)=5.7 v(v3v3)=3.3 v(vref)=2.5 v(vout)=4.2 v(gb)=4.2\n.options method=gear\n.control\ntran 1u 5m uic\nlet xi=v(batp,batn)/0.05\nmeas tran ip max xi\nmeas tran if find xi at=5m\nquit\n.endc\n.end\n")
    X['corto_salida'] = dict(i_final_mA=m['if'] * 1e3); cumple(abs(m['if']) < .05, f"corto con el micro apagado: {m['if']*1e3:.0f} mA sostenidos")
    # programacion: Arduino a 5 V por el conector ISP, sin panel ni celda
    m = corre(f'* ISP\n{circuito()}\nVu u 0 5\nRu u v3v3 0.5\nRpanel pv 0 1meg\nRb batp batn 1meg\n{apag}.ic v(vin)=0 v(vldo)=0 v(v3v3)=0\n.options method=gear\n.control\ntran 1u 200m uic\nlet xi=-i(Vu)\nmeas tran ip max xi\nmeas tran ir find xi at=199m\nmeas tran vi find v(vin) at=199m\nmeas tran vr find v(vref) at=199m\nmeas tran v3 find v(v3v3) at=199m\nquit\n.endc\n.end\n')
    X['isp_5V'] = dict(i_mA=m['ir'] * 1e3, vin=m['vi'], vref=m['vr'], v3v3=m['v3']); cumple(m['ir'] < .04, f"ISP: {m['ir']*1e3:.0f} mA del Arduino"); cumple(m['vi'] < .5, f"ISP: llega {m['vi']:.2f} V a VIN"); cumple(m['v3'] < 5.5, 'ISP: mas de 5,5 V'); cumple(abs(m['vr'] - 2.5) < .02, f"ISP: AREF = {m['vr']:.3f} V")
    # reinicio o micro sin programar: todo apagado con las compuertas del micro al aire
    m = corre(f'* micro al aire\n{circuito()}\nVpv pv 0 7\nVbat batp batn 3.7\n.control\nop\nlet xa=v(gh,vin)\nlet xb=v(gl)\nlet xc=abs(i(Vbat))\nlet xd=v(pwm_buck)\nprint xa xb xc xd\nquit\n.endc\n.end\n')
    X['micro_al_aire'] = dict(vgs_q2=m['xa'], i_celda_uA=m['xc'] * 1e6); cumple(abs(m['xa']) < .1 and abs(m['xb']) < .1 and m['xc'] < 1e-3, f"micro al aire: VGS(Q2) = {m['xa']:.2f} V, celda {m['xc']*1e6:.0f} uA")
    m = corre(f'* noche\n{circuito()}\nRpanel pv 0 100k\nVbat batp batn 4.0\n{apag}.control\nop\nlet xc=abs(i(Vbat))\nprint xc\nquit\n.endc\n.end\n'); X['noche_uA'] = m['xc'] * 1e6; cumple(m['xc'] < 120e-6, f"consumo nocturno de {m['xc']*1e6:.0f} uA")
    R['protecciones'] = X

def control():
    """El firmware completo contra el modelo conmutado: sol, nubes, celda vacía, llena o desconectada."""
    K = {'nominal': dict(), 'panel_grande': dict(voc=7.2, isc=1.3), 'panel_bajo': dict(t_total=8, voc=5.5, isc=.77, ns_n=12), 'celda_alta': dict(t_total=8, voc=5.5, isc=.77, ns_n=12, soc0=.85),
         'sol_50': dict(t_total=8, sol=((0, .5),)), 'sol_20': dict(t_total=8, sol=((0, .2),)), 'sol_5': dict(t_total=8, sol=((0, .05),)), 'nube': dict(t_total=13, sol=((0, 1), (5, .25), (9, 1))),
         'celda_fuera': dict(cada=1, t_total=5.5, voc=7.2, isc=1.3, t_quita=4), 'celda_vacia': dict(t_total=5, voc=7.2, isc=1.3, soc0=-.05), 'caliente': dict(t_total=3, ntc=330), 'fria': dict(t_total=3, ntc=760), 'sin_ntc': dict(t_total=3, ntc=1023),
         'llena': dict(t_total=48, voc=7.2, isc=1.3, soc0=.955, cap_As=300), 'invertida_t': dict(t_total=5, r0=.12), 'peor_v': dict(t_total=8, voc=7.2, isc=1.3, soc0=.93, cap_As=600, g_v=-.007),
         'sin_celda': dict(t_total=20, voc=7.2, isc=1.3, t_quita=0), 'sin_celda_bajo': dict(t_total=20, voc=5.5, isc=.77, ns_n=12, t_quita=0), 'celda_tarde': dict(t_total=18, t_quita=0, t_pone=9),
         'sube_modo': dict(cada=1, t_total=24, voc=5.3, isc=.85, ns_n=11, soc0=.55, cap_As=80), 'nube_modo': dict(cada=1, t_total=20, voc=5.45, isc=.9, ns_n=11, soc0=.8, cap_As=1e6, sol=((0, 1), (6, .25), (13, 1))),
         'ya_llena': dict(t_total=17, soc0=.962), 'sobrellena': dict(t_total=17, soc0=.975)}
    y = dict(zip(K, par(lambda k: lazo(**K[k]), K))); r = {}
    for k in ('nominal', 'panel_grande', 'invertida_t'): r[k] = fin(y[k], 'i'); cumple(abs(r[k] - 1) < .03, f'{k}: carga con {r[k]:.3f} A')
    for k in ('panel_bajo', 'celda_alta', 'sol_50', 'sol_20', 'sol_5'):     # con 5 % de sol circulan 29 mA, unas 12 cuentas del ADC: se acepta menos precision
        r[k] = dict(i=fin(y[k], 'i'), mppt=100 * fin(y[k], 'p_panel') / fin(y[k], 'p_mpp'), vp=fin(y[k], 'vp'), u=fin(y[k], 'u')); cumple(r[k]['mppt'] > (90 if k == 'sol_5' else 98), f"{k}: aprovecha {r[k]['mppt']:.0f} % del panel")
    n = y['nube']; s = n['t'] > 5; baja = n['t'][s][np.argmax(np.abs(n['vp'][s] - 5) < 1.2)] - 5; r['nube'] = dict(vp_min=float(n['vp'][n['t'] > 1].min()), i_final=fin(n, 'i', .85))
    cumple(r['nube']['vp_min'] > 3.6, f"nube: el panel cae a {r['nube']['vp_min']:.2f} V"); cumple(r['nube']['i_final'] > .97, 'nube: no recupera la corriente'); cumple((n['estado'][n['t'] > 2] == CARGA).all(), 'nube: se interrumpe la carga')
    f = y['celda_fuera']; t4 = f['t'] > 4.0; r['celda_fuera'] = dict(v_max=float(f['vo_max'].max()), t_ms=float((f['t'][t4][np.argmax(f['estado'][t4] == FALLA)] - 4) * 1e3)); cumple(r['celda_fuera']['v_max'] < 8, f"celda fuera: VOUT llega a {r['celda_fuera']['v_max']:.2f} V"); cumple(f['falla'][-1] == 1, 'celda fuera: no la detecta')
    r['precarga'] = fin(y['celda_vacia'], 'i'); cumple(y['celda_vacia']['estado'][-1] == PRECARGA and .07 < r['precarga'] < .13, f"precarga con {r['precarga']:.3f} A")
    for k in ('caliente', 'fria', 'sin_ntc'): cumple(y[k]['i'][20:].max() < .01 and y[k]['falla'][-1] == 2, f'{k}: carga fuera de temperatura')
    l = y['llena']; r['llena'] = dict(v_max=float(l['vcel'].max()), estado=int(l['estado'][-1])); cumple(l['estado'][-1] == COMPLETA, 'no termina la carga'); cumple(l['vcel'].max() < 4.20, f"celda a {l['vcel'].max():.3f} V")
    r['peor_v'] = float(y['peor_v']['vcel'].max()); cumple(r['peor_v'] < 4.20, f"con el peor error de medicion la celda llega a {r['peor_v']:.3f} V")
    for k in ('sin_celda', 'sin_celda_bajo'):
        q = y[k]; a = q['ausente'] > 0; r[k] = dict(t_aviso_s=float(q['t'][np.argmax(a)]), v_max=float(q['vo_max'].max())); cumple(a[q['t'] > 6].all(), f'{k}: no avisa que falta la celda'); cumple(r[k]['v_max'] < 4.5, f"{k}: VOUT llega a {r[k]['v_max']:.2f} V")
    q = y['celda_tarde']; r['celda_tarde'] = float(q['i'][-50:].mean()); cumple(q['estado'][-1] == CARGA and q['ausente'][-1] == 0 and r['celda_tarde'] > .97, 'celda puesta despues: no la carga')
    for k in ('ya_llena', 'sobrellena'): cumple(y[k]['estado'][-1] == COMPLETA and (y[k]['ausente'] == 0).all() and y[k]['vcel'].max() < 4.20, f'{k}: no la reconoce como llena')
    # paso de reductor a elevador: la corriente no debe caer ni un instante, y Q7 no debe alternar
    q = y['sube_modo']; s = q['t'] > 2; j = int(np.argmax(s & (q['puente'] == 0))); a, z = float(q['i'][j - 200:j - 50].mean()), float(q['i'][j + 400:j + 800].mean()); w = slice(j - 50, j + 400)
    r['sube_modo'] = dict(antes=a, despues=z, i_min=float(q['i'][w].min()), i_max=float(q['i'][w].max()), pico=float(q['il_max'][w].max()), cambios=int((np.diff(q['puente'][s]) != 0).sum()))
    cumple(r['sube_modo']['cambios'] == 1, f"cruce de modo: Q7 cambia {r['sube_modo']['cambios']} veces"); cumple(r['sube_modo']['i_min'] > .95 * min(a, z), f"cruce de modo: la corriente cae a {r['sube_modo']['i_min']:.2f} A"); cumple(r['sube_modo']['pico'] < 1.3 * max(a, z), f"cruce de modo: pico de {r['sube_modo']['pico']:.2f} A")
    guarda('control_cruce', ['t_ms', 'panel_V', 'carga_A', 'u', 'puente', 'IL_pico_A'], [[(q['t'][i] - q['t'][j]) * 1e3] + [q[k][i] for k in ('vp', 'i', 'u', 'puente', 'il_max')] for i in range(j - 300, j + 300)])
    q = y['nube_modo']; e = lambda a, b: float(q['u'][(q['t'] > a) & (q['t'] < b)].mean()); r['nube_modo'] = dict(u=[e(5, 6), e(11, 13), e(18, 20)], mppt=100 * fin(q, 'p_panel', .9) / fin(q, 'p_mpp', .9)); cumple((q['estado'][q['t'] > 2] == CARGA).all(), 'nube con cruce de modo: se interrumpe la carga'); cumple(r['nube_modo']['mppt'] > 98, f"nube con cruce de modo: aprovecha {r['nube_modo']['mppt']:.0f} %")
    us = np.arange(.985, 1.0011, .001); ii = par(lambda u: fin(lazo(t_total=.3, voc=4.33, isc=25, ns_n=8, soc0=.8, u_fijo=float(u), puente_fijo=1, cada=5), 'i'), us); r['cerca_de_uno'] = [float(min(ii)), float(max(ii))]
    for u, a, b in zip(us[1:], ii, ii[1:]): cumple(b > a - .03, f'ciclo de {u:.3f}: la corriente baja de {a:.2f} a {b:.2f} A')
    for k, v in y.items(): cumple(v['il_max'].max() < 3.2, f"{k}: pico de {v['il_max'].max():.2f} A en L1")
    r['il_pico'] = float(max(v['il_max'].max() for v in y.values())); R['control'] = r
    guarda('control_nube', ['t_s', 'panel_V', 'carga_A', 'P_panel_W', 'P_disponible_W', 'u'], [[n[k][i] for k in ('t', 'vp', 'i', 'p_panel', 'p_mpp', 'u')] for i in range(0, len(n['t']), 5)])
    guarda('control_llena', ['t_s', 'celda_V', 'carga_A', 'estado'], [[l[k][i] for k in ('t', 'vcel', 'i', 'estado')] for i in range(0, len(l['t']), 20)])
    guarda('control_celda_fuera', ['t_ms', 'VOUT_V', 'VOUT_max_V', 'carga_A', 'estado'], [[(f['t'][i] - 4) * 1e3] + [f[k][i] for k in ('vout', 'vo_max', 'i', 'estado')] for i in range(len(f['t'])) if 3.99 < f['t'][i] < 4.02])

def dia():
    """Día completo con las 779 muestras del panel medidas para la v1 (tensión y corriente a máxima potencia)."""
    import openpyxl
    h = list(openpyxl.load_workbook(f'{AQUI}/../../v1/SimulacionesSimulink/datos_panel.xlsx', data_only=True).active.iter_rows(min_row=2, values_only=True))
    P = np.array([max(0, float(f[1]) * float(f[2])) for f in h]); hora = [f[0].hour + f[0].minute / 60 for f in h]
    G = (.03, .06, .1, .2, .3, .4, .5, .6, .7, .8, .9, 1.0, 1.05); y = par(lambda g: lazo(t_total=5, sol=((0, g),), soc0=.4), G)
    pd, i, v, pp = ([fin(x, k) for x in y] for k in ('p_mpp', 'i', 'vcel', 'p_panel'))
    I = np.interp(P, [0, .05] + pd, [0, 0] + list(np.maximum(i, 0))); W = I * np.interp(P, pd, v)     # cada minuto, según la potencia disponible
    guarda('dia', ['P_disponible_W', 'P_extraida_W', 'I_carga_A', 'V_celda_V'], list(zip(pd, pp, i, v)))
    guarda('dia_perfil', ['hora', 'P_disponible_W', 'P_celda_W', 'I_carga_A'], list(zip(hora, P, W, I)))
    R['dia'] = dict(Ah=float(I.sum() / 60), Wh_celda=float(W.sum() / 60), Wh_panel=float(P.sum() / 60), rendimiento=float(100 * W.sum() / P.sum()), P_max_medida=float(P.max()), P_max_modelo=pd[G.index(1.0)], horas_1A=float((I > .97).sum() / 60))
    cumple(R['dia']['Ah'] > 5, f"{R['dia']['Ah']:.1f} Ah en el dia"); cumple(R['dia']['rendimiento'] > 78, f"aprovecha {R['dia']['rendimiento']:.0f} % de la energia del dia"); cumple(abs(R['dia']['P_max_modelo'] / P.max() - 1) < .03, 'el panel del modelo no coincide con el medido')

def cruce():
    """El modelo rápido del lazo frente a ngspice, con el mismo ciclo de trabajo."""
    casos = [(6.0, .5, .68, 1), (5.2, .5, .78, 1), (5.2, .5, .87, 0), (4.4, .5, 1.05, 0), (4.0, .7, 1.12, 0)]; filas = []
    def uno(c):
        v, soc, u, p = c; f = lazo(t_total=.25, voc=v + .03, isc=25, ns_n=8, soc0=soc, u_fijo=u, puente_fijo=p, cada=5); vb = fin(f, 'vcel') - .04 * fin(f, 'i')
        m = etapa(fin(f, 'vp'), vb, min(u, 1), max(0, u - 1), p, i0=max(.2, fin(f, 'i'))); return (*c, fin(f, 'i'), m['ib'], fin(f, 'il_max'), m['ilmax'])
    for x in par(uno, casos): filas.append(list(x)); cumple(abs(x[4] - x[5]) < .12, f'{x[:4]}: {x[4]:.3f} A en el modelo y {x[5]:.3f} A en ngspice'); cumple(abs(x[6] - x[7]) < .2, f'{x[:4]}: pico de {x[6]:.2f} y {x[7]:.2f} A')
    guarda('cruce', ['panel_V', 'soc', 'u', 'puente', 'I_modelo_A', 'I_ngspice_A', 'pico_modelo_A', 'pico_ngspice_A'], filas); R['cruce'] = dict(error_max_A=max(abs(f[4] - f[5]) for f in filas))

PINES = dict(M={0: '3', 1: '1', 2: '2'}, Q={0: '3', 1: '1', 2: '2'}, D={0: '2', 1: '1'})
UPIN = dict(XU2=('U2', '3 4 5 1'), XU3=('U3', '1 2 3 5 6'), XU5=('U5', '1 2'), XU6=('U6', '2 3'), MQU4A=('U4', '2 6 1'), MQU4B=('U4', '2 4 3'))
MICRO = {'pwm_buck': '13', 'pwm_boost': '14', 'puente': '12', 'adc_i': '23', 'adc_vo': '24', 'adc_vi': '25', 'adc_t': '26', 'vref': '20'}
def kicad():
    """Las conexiones y los valores del esquemático deben ser los del circuito simulado."""
    with tempfile.TemporaryDirectory() as d:
        subprocess.run([CLI, 'sch', 'export', 'netlist', '--format', 'kicadxml', '-o', d + '/n.xml', SCH], check=True, capture_output=True); x = ET.parse(d + '/n.xml').getroot()
    red = {(p.get('ref'), p.get('pin')): n.get('name') for n in x.iter('net') for p in n.findall('node')}; val = {c.get('ref'): c.findtext('value') for c in x.iter('comp')}
    interno = {'c1x': '0', 'c2x': '0', 'c3x': '0', 'c4x': '0', 'l1x': 'sw2'}; nodos = {}; valores = {}
    for l in open(f'{AQUI}/cargador.inc').read().split('* --- integrados')[0].splitlines():
        if not l.strip() or l[0] in '*.': continue
        p = l.split(); e = p[0]
        if e in ('RL1', 'RMCU', 'RAREF') or e.startswith('RESR'): continue
        t = [interno.get(k, k) for k in p[1:]]
        if e in UPIN: ref, pin = UPIN[e][0], UPIN[e][1].split(); cone = list(zip(pin, t))
        elif e[0] == 'M': ref = e[1:]; cone = [(PINES['M'][i], t[i]) for i in range(3)]; valores[ref] = t[3]
        elif e[0] == 'Q': ref = e; cone = [(PINES['Q'][i], t[i]) for i in range(3)]; valores[ref] = t[3]
        elif e[0] == 'D': ref = e; cone = [(PINES['D'][i], t[i]) for i in range(2)]; valores[ref] = t[2]
        else: ref = 'F1' if e == 'RF1' else e; cone = [('1', t[0]), ('2', t[1])]; valores[ref] = t[2]
        for pin, n in cone: nodos.setdefault(n, []).append((ref, pin))
    for n, pin in MICRO.items(): nodos[n].append(('U1', pin))
    simetrica = lambda r: r[0] in 'RLF' or (r[0] == 'C' and r not in ('C1', 'C3')); visto = {}
    for ref in {r for v in nodos.values() for r, _ in v if simetrica(r)}:      # las piezas sin polaridad pueden estar giradas
        a = [n for n, v in nodos.items() if (ref, '1') in v][0]; ancla = [red.get(q) for q in nodos[a] if not simetrica(q[0])]
        if ancla and red.get((ref, '1')) not in ancla and red.get((ref, '2')) in ancla: red[(ref, '1')], red[(ref, '2')] = red[(ref, '2')], red[(ref, '1')]
    for n, v in nodos.items():
        s = {red.get(q) for q in v}; cumple(len(s) == 1 and None not in s, f'nodo {n}: en KiCad esta repartido en {s} {v}'); visto.setdefault(tuple(sorted(map(str, s))), []).append(n)
    for s, n in visto.items(): cumple(len(n) == 1, f'los nodos {n} estan unidos en KiCad ({s})')
    num = lambda s: float(re.match(r'[\d.]+', s.replace(',', '.'))[0]) * {'k': 1e3, 'u': 1e-6, 'µ': 1e-6, 'n': 1e-9, 'm': 1e-3}.get((re.match(r'[\d.,]+\s*([kunmµ]?)', s)[1] or ' '), 1)
    ceramica = {'C2': 22e-6, 'C4': 22e-6}     # en ngspice llevan la capacidad que les queda con tension continua
    for ref, v in valores.items():
        if ref[0] in 'RCL' and ref != 'RT1': a, b = num(val.get(ref, '0')), ceramica.get(ref, num(v)); cumple(abs(a - b) <= 1e-3 * b, f'{ref}: {val.get(ref)} en KiCad y {v} en ngspice')
        elif ref[0] in 'QD': cumple(val.get(ref) == v, f'{ref}: {val.get(ref)} en KiCad y {v} en ngspice')
    R['kicad'] = dict(nodos=len(nodos), piezas=len(val))

ENSAYOS = [modelos, excitacion, potencia, medicion, protecciones, control, dia, cruce, kicad]
if __name__ == '__main__':
    os.makedirs(RES, exist_ok=True); pedidos = sys.argv[1:]; ruta = f'{RES}/resumen.json'; cuenta = {}; t0 = time.time()
    for e in ENSAYOS:
        if pedidos and e.__name__ not in pedidos: continue
        t = time.time(); n0, f0 = N[0], len(FALLOS); print(f'== {e.__name__}', flush=True); e(); cuenta[e.__name__] = [N[0] - n0 - (len(FALLOS) - f0), N[0] - n0]
        print(f'   {cuenta[e.__name__][0]} de {cuenta[e.__name__][1]} ({time.time()-t:.0f} s)', flush=True)
    with open(ruta, 'a+') as f:                # varios procesos pueden compartir el resumen
        fcntl.flock(f, fcntl.LOCK_EX); f.seek(0); previo = json.loads(f.read() or '{}'); previo.update(R)
        previo['comprobaciones'] = {**previo.get('comprobaciones', {}), **cuenta}; f.truncate(0); json.dump(previo, f, indent=1, ensure_ascii=False, default=float)
    print(f'{N[0]-len(FALLOS)} de {N[0]} comprobaciones cumplen ({time.time()-t0:.0f} s)'); sys.exit(bool(FALLOS))
