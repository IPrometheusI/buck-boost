#!/usr/bin/env python3
"""Prepara los datos del artículo a partir de ../../validacion/resultados y calcula las cifras que cita el texto.

Uso: python3 generar.py   (requiere numpy; no vuelve a simular)
"""
import csv, json, os
import numpy as np
AQUI = os.path.dirname(os.path.abspath(__file__)); RES = os.path.join(AQUI, '..', '..', 'validacion', 'resultados')
lee = lambda n: [{k: float(v) for k, v in x.items()} for x in csv.DictReader(open(f'{RES}/{n}.csv'))]
def guarda(n, cab, filas):
    with open(f'{AQUI}/{n}.dat', 'w') as f: f.write(' '.join(cab) + '\n'); f.writelines(' '.join(f'{v:.6g}' for v in x) + '\n' for x in filas)
R = {}; p = lee('potencia')
for v in (4.5, 5.2, 7.2): guarda(f'rendimiento_{v:g}'.replace('.', '_'), ['I', 'ef'], [(x['carga_A'], x['rendimiento_%']) for x in p if x['panel_V'] == v and x['celda_V'] == 3.7])
n = next(x for x in p if (x['panel_V'], x['celda_V'], x['carga_A']) == (5.2, 3.7, 1))
R['perdidas_mW'] = {k[:-3]: n[k] for k in n if k.endswith('_mW')}; total = n['P_panel_W'] * (1 - n['rendimiento_%'] / 100) * 1e3
R['perdidas_mW'].update(total=total, resto=total - sum(R['perdidas_mW'].values()))
orden = ('Q2', 'L', 'D1', 'F', 'SH', 'Q7', 'U4', 'resto', 'Q1')     # de mayor a menor, como en la figura
guarda('perdidas', ['mW', 'n'], [(R['perdidas_mW'][k], len(orden) - i) for i, k in enumerate(orden)])
# relación de tensiones: VOUT = celda + caída en F1, U4, R11 y la celda (0,182 ohm)
for i, n_ in ((.25, '025'), (1, '1')): guarda('relacion_' + n_, ['u', 'M'], sorted((x['u'], (x['celda_V'] + .182 * i) / x['panel_V']) for x in p if x['carga_A'] == i))
guarda('nube', ['t', 'disp', 'ext'], [(x['t_s'], x['P_disponible_W'], x['P_panel_W']) for x in lee('control_nube')])
guarda('cruce', ['t', 'u', 'i'], [(x['t_ms'], x['u'], x['carga_A']) for x in lee('control_cruce') if -61 < x['t_ms'] < 61])
guarda('dia', ['h', 'disp', 'celda'], [(x['hora'], x['P_disponible_W'], x['P_celda_W']) for x in lee('dia_perfil')])
q = np.array([float(x['V_final_V']) for x in csv.DictReader(open(f'{RES}/medicion.csv'))]); h, b = np.histogram(q, bins=np.arange(4.11, 4.1951, .01)); guarda('final', ['V', 'placas'], zip(b, [*h, 0]))
R['tension_final'] = dict(n=len(q), media=float(q.mean()), desv=float(q.std()), min=float(q.min()), max=float(q.max()))
# ecuaciones del artículo en 5,2 V -> 3,7 V a 1 A
L, T, VF, RL, RQ, VO, VI, I, td = 68e-6, 32e-6, .37, .092, .055, 3.84, 5.2, 1.0, .244e-6
D = (VO + I * (RL + RQ) + VF) / (VI - I * RQ + VF); dI = (VO + I * (RL + RQ) + VF) * (1 - D) * T / L
R['teoria'] = dict(ideal=VO / VI, D=D, u=D - td / T, u_ngspice=n['u'], dI=dI, pico=I + dI / 2, pico_ngspice=n['IL_pico_A'], lsb_I_mA=2.5 / 1024 / .001 / 1000 * 1000, lsb_V_mV=5 / 1024 * 1e3)
json.dump(R, open(f'{AQUI}/resumen.json', 'w'), indent=1, ensure_ascii=False); print(json.dumps(R, ensure_ascii=False, indent=1))
