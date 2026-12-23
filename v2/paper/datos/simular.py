#!/usr/bin/env python3
"""Simulaciones propias del artículo: formas de onda, carga completa, dinámica del lazo y ajuste del panel.

Uso: python3 simular.py          todo (cerca de un minuto; casi todo es la carga completa)
     python3 simular.py lazo     solo algunas partes: ondas, carga, lazo, panel
Usa los modelos y funciones de ../../validacion/validar.py.
"""
import csv, json, os, sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np, openpyxl
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(AQUI, '..', '..', 'validacion')); sys.dont_write_bytecode = True
import validar as V
R = {}
def guarda(n, cab, filas):
    with open(f'{AQUI}/{n}.dat', 'w') as f: f.write(' '.join(cab) + '\n'); f.writelines(' '.join(f'{v:.6g}' for v in x) + '\n' for x in filas)
pot = [{k: float(v) for k, v in x.items()} for x in csv.DictReader(open(f'{V.RES}/potencia.csv'))]

def ondas(c):
    """Dos periodos en régimen permanente a 1 A."""
    nombre, vin, vb = c; n = next(x for x in pot if (x['panel_V'], x['celda_V'], x['carga_A']) == (vin, vb, 1)); u, p = n['u'], int(n['puente'])
    m, s = V.etapa(vin, vb, min(u, 1), max(0, u - 1), p, i0=1, onda='v(gh,vin) v(sw1) v(sw2) i(L1) v(gl)')
    t = (s[:, 0] - s[0, 0]) * 1e6; g = np.arange(0, 64.01, .16); ini = 64.0
    guarda('ondas_' + nombre, ['t', 'vgs', 'sw1', 'sw2', 'il', 'gl'], zip(g, *[np.interp(g + ini, t, s[:, k]) for k in range(1, 6)]))
    return nombre, dict(u=u, puente=p, vin=vin, celda=vb, il_max=m['ilmax'], il_min=m['ilmin'], ib=m['ib'], ef=n['rendimiento_%'])

def carga():
    """De precarga a fin de carga. Celda de 83 mAh (300 As) para no simular horas; el panel es mayor para que mande la corriente."""
    y = V.lazo(cada=100, t_total=420, voc=7.2, isc=1.3, soc0=-.01, cap_As=300); e = y['estado']; t = y['t']
    guarda('carga', ['t', 'v', 'i'], [(t[i], y['vcel'][i], max(0, y['i'][i])) for i in range(0, len(t), 6)])
    cv = t[(y['limite'] == 1) & (e == 2)]
    return dict(t_carga=float(t[e == 2][0]), t_cv=float(cv[0]), t_fin=float(t[e == 3][0]) if (e == 3).any() else None, v_max=float(y['vcel'].max()), v_fin=float(y['vcel'][-1]), soc_fin=float(y['soc'][-1]), soc_cv=float(np.interp(cv[0], t, y['soc'])))

def lazo():
    """Ganancia del convertidor dI/du y respuesta al pasar de precarga a 1 A, frente al polo calculado."""
    f = lambda u: V.fin(V.lazo(t_total=.4, voc=5.23, isc=25, ns_n=8, soc0=.5, u_fijo=u, puente_fijo=1, cada=5), 'i')
    a, b = f(.775), f(.800); K = (b - a) / .025; q = K * .75 * 1000 / 65536
    y = V.lazo(cada=1, t_total=1.6, voc=7.2, isc=1.3, soc0=.5); t, i = y['t'], y['i']; k = np.argmax(y['estado'] == 2); s = (t > t[k] - .02) & (t < t[k] + .2)
    z = np.arange(k, len(t)); z = z[(i[z] > .75) & (i[z] < .97) & (t[z] < t[k] + .2)]; pend = np.polyfit(t[z], np.log(.9955 - i[z]), 1)[0]     # tramo final, sin la rampa
    guarda('escalon', ['t', 'i'], zip((t[s] - t[k]) * 1e3, i[s]))
    return dict(I=[a, b], K_A=K, lazo_por_paso=q, tau_ms=-1.024 / np.log(1 - q), corte_Hz=q / (2 * np.pi * 1.024e-3), tau_simulada_ms=float(-1e3 / pend), n_ajuste=len(z), i_max=float(i[s].max()), t_95_ms=float((t[k:][np.argmax(i[k:] > .95)] - t[k]) * 1e3))

def panel():
    """Curvas del modelo de un diodo y las mediciones a máxima potencia."""
    h = list(openpyxl.load_workbook(f'{V.AQUI}/../../v1/SimulacionesSimulink/datos_panel.xlsx', data_only=True).active.iter_rows(min_row=2, values_only=True)); m = np.array([(f[1], f[2]) for f in h], float)
    voc, isc, a, rs = 6.62, .944, 11.6 * .02585, .15; i0 = isc / (np.exp(voc / a) - 1)
    def curva(g):
        v = np.arange(0, 7, .02); i = np.full_like(v, isc * g)
        for _ in range(60): e = i0 * np.exp((v + i * rs) / a); i -= (isc * g - e + i0 - v / 400 - i) / (-e * rs / a - 1)
        return v, i
    mpp = []
    for g in np.arange(.02, 1.061, .02): v, i = curva(g); k = np.argmax(v * i); mpp.append((v[k], i[k]))
    mpp = np.array(mpp); guarda('panel_mpp', ['V', 'I'], mpp)
    for g in (.25, .5, .75, 1): v, i = curva(g); guarda(f'panel_{int(g*100)}', ['V', 'I'], [(x, y) for x, y in zip(v, i) if y >= -.005][::4])
    s = m[m[:, 1] > .015]; guarda('panel_medido', ['V', 'I'], s[::3]); p = s[:, 0] * s[:, 1]; vm = np.interp(s[:, 1], mpp[:, 1], mpp[:, 0]); d = vm - s[:, 0]; w = p > .5
    return dict(n=len(m), n_dibujados=len(s[::3]), v_medido=[float(s[w, 0].min()), float(s[w, 0].max())], error_V_medio=float(d[w].mean()), error_V_rms=float(np.sqrt((d[w] ** 2).mean())), error_V_max=float(np.abs(d[w]).max()), n_w=int(w.sum()))

V.firmware(); pide = sys.argv[1:] or ['ondas', 'carga', 'lazo', 'panel']; J = f'{AQUI}/simulado.json'
if os.path.exists(J): R = json.load(open(J))
with ThreadPoolExecutor(5) as ex:
    f = [ex.submit(ondas, c) for c in (('reductor', 5.2, 3.7), ('elevador', 4.0, 4.1))] if 'ondas' in pide else []
    g = {k: ex.submit(v) for k, v in (('carga', carga), ('lazo', lazo), ('panel', panel)) if k in pide}
    if f: R['ondas'] = dict(x.result() for x in f)
    R.update({k: v.result() for k, v in g.items()})
json.dump(R, open(J, 'w'), indent=1, ensure_ascii=False); print(json.dumps({k: R[k] for k in pide}, indent=1, ensure_ascii=False))
