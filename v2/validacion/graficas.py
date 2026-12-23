#!/usr/bin/env python3
"""Dibuja graficas/seguimiento.png con los CSV de resultados/ (numpy y matplotlib)."""
import csv, os
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt

os.chdir(os.path.dirname(os.path.abspath(__file__)))
AZUL, NARANJA, TINTA, GRIS, REJA = '#257de0', '#f47230', '#191919', '#666666', '#e6e6e6'
plt.rcParams.update({'font.family': ['Arial', 'DejaVu Sans'], 'font.size': 11, 'text.color': TINTA, 'axes.labelcolor': GRIS,
                     'xtick.color': GRIS, 'ytick.color': GRIS, 'axes.edgecolor': REJA, 'lines.linewidth': 2, 'lines.solid_capstyle': 'round'})
lee = lambda f: {k: [float(r[k]) for r in F] for F in [list(csv.DictReader(open(f'resultados/{f}.csv')))] for k in F[0]}
coma = matplotlib.ticker.FuncFormatter(lambda v, _: f'{v:g}'.replace('.', ','))


def eje(a, titulo, x, y):
    a.set_title(titulo, loc='left', fontsize=12.5, fontweight='bold', pad=12); a.set_xlabel(x); a.set_ylabel(y)
    a.grid(axis='y', color=REJA, lw=1); a.set_axisbelow(True); a.tick_params(length=0)
    a.xaxis.set_major_formatter(coma); a.yaxis.set_major_formatter(coma)
    for s in ('top', 'right', 'left'): a.spines[s].set_visible(False)


fig, (a, b) = plt.subplots(1, 2, figsize=(12, 4.6), dpi=150)
n, d = lee('control_nube'), lee('dia_perfil')
eje(a, 'Paso de una nube', 'Tiempo (s)', 'Potencia del panel (W)')
a.plot(n['t_s'], n['P_disponible_W'], color=NARANJA, label='Disponible'); a.plot(n['t_s'], n['P_panel_W'], color=AZUL, label='Extraída')
a.set_ylim(0, 6); a.set_xlim(0, max(n['t_s'])); a.legend(frameon=False, loc='lower right', bbox_to_anchor=(1, .02))
a.text(3.1, 3.72, 'Limita la carga de 1 A', ha='center', color=GRIS, fontsize=10); a.text(7.3, 1.45, 'Limita el panel:\nextrae el máximo', ha='center', color=GRIS, fontsize=10)
eje(b, 'Un día completo, 9 de mayo', 'Hora', 'Potencia (W)')
b.plot(d['hora'], d['P_disponible_W'], color=NARANJA, lw=1.2, label='Disponible en el panel'); b.plot(d['hora'], d['P_celda_W'], color=AZUL, lw=1.2, label='Entregada a la celda')
b.set_ylim(0, 6); b.set_xlim(5, 18); b.legend(frameon=False, loc='upper left')
fig.tight_layout(w_pad=3); fig.savefig('graficas/seguimiento.png', facecolor='white'); print('graficas/seguimiento.png')
