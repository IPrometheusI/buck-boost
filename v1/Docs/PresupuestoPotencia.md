# Presupuesto de Potencia — Buck-Boost Solar Charger

Análisis del consumo de corriente y pérdidas de potencia del PCB, basado en el netlist
`KiCad/BuckBoost.net` y los datos reales del panel solar (`datos_panel.xlsx`, 779 muestras, 9 mayo 2026).

---

## 1. Rail 3.3V — Electrónica de control

Alimentado por el LDO AP2112K-3.3 directamente desde el panel solar.

| Ref | Componente | Función | I típica | I máx | P típica |
|---|---|---|---|---|---|
| I1 | ESP32-DevKit V1 | Microcontrolador (sin WiFi/BT) | 40 mA | 68 mA | 132 mW |
| U1 | ADS1115 | ADC 16-bit I²C (4 canales) | 150 µA | 200 µA | 0.5 mW |
| LED2 | WP59SURKSGW | LED bicolor Rojo/Verde | ~10 mA | ~20 mA | 20–40 mW |
| R1/R2 | Divisor V_in (2×10kΩ) | Mide V_panel → ADS1115 A3 | 0.26 mA | — | 1.4 mW |
| R3/R4 | Divisor V_out (2×10kΩ) | Mide V_bat → ADS1115 A2 | 0.21 mA | — | 0.9 mW |
| IC1 | AP2112K-3.3 (quiescent) | LDO regulador | 55 µA | — | 0.18 mW |
| **Total** | | | **~50.7 mA** | **~88.5 mA** | **~175 mW** |

### Pérdida por dropout del LDO

El LDO disipa la diferencia de voltaje entre entrada y salida como calor:

```
P_dropout = (V_panel - 3.3V) × I_total
P_dropout = (5.2V - 3.3V) × 50.7 mA = 96 mW (típico)
```

**Consumo total del panel para electrónica de control: ~271 mW (~50.7 mA @ V_panel)**

---

## 2. Etapa de potencia — Pérdidas a I_carga = 0.6A

| Ref | Componente | Parámetro | Pérdida | Notas |
|---|---|---|---|---|
| Q1 | IRLZ44N (N-MOSFET) | Rds(on) = 22 mΩ | 7.9 mW | Switch high-side |
| Q2 | IRLZ44N (N-MOSFET) | Rds(on) = 22 mΩ | 7.9 mW | Switch low-side |
| Q3 | AO3401A (P-MOSFET) | Rds(on) = 65 mΩ | 23 mW | Desacople batería |
| D1 | SS34 (Schottky) | Vf = 0.5V | 300 mW | Diodo de recirculación |
| D2 | SS34 (Schottky) | Vf = 0.5V | 300 mW | Diodo de recirculación |
| L1 | 1140-102K-RC (1mH) | DCR = 216 mΩ | 78 mW | Inductor Bourns |
| Rshunt1 | GMR100HJBFA10L0 | R = 10 mΩ | 3.6 mW | Sensor corriente ROHM |
| **Total** | | | **~721 mW** | |

### Distribución de pérdidas

```
Diodos SS34 (D1+D2):  600 mW  ██████████████████████████  83.2%
Inductor L1 (DCR):     78 mW  ███                         10.8%
MOSFET Q3 (AO3401A):   23 mW  █                            3.2%
MOSFETs Q1+Q2:         16 mW  █                            2.2%
Rshunt:                3.6 mW                               0.5%
```

Los diodos Schottky dominan las pérdidas. En un rediseño futuro, reemplazarlos por MOSFETs (rectificación síncrona) reduciría las pérdidas de potencia en ~80%.

---

## 3. Presupuesto total del sistema

| Bloque | Potencia | % del panel |
|---|---|---|
| Carga de batería (útil) | ~2.18 W (prom) | 81.3% |
| Diodos Schottky D1+D2 | 600 mW | 22.4% |
| Electrónica de control (incl. LDO) | 271 mW | 10.1% |
| Inductor DCR | 78 mW | 2.9% |
| MOSFETs Q1+Q2+Q3 | 39 mW | 1.5% |
| Rshunt | 3.6 mW | 0.1% |
| **Panel promedio** | **~2.68 W** | |

> Nota: El panel entrega hasta ~5W en pico (mediodía) y ~2.18W promedio diario.
> Los porcentajes se calculan sobre la potencia promedio disponible.

---

## 4. Análisis del panel solar como fuente

Datos reales del panel (9 mayo 2026, 779 muestras, 1 min/muestra):

| Parámetro | Mín | Promedio | Mediana | Máx |
|---|---|---|---|---|
| Voltaje (V) | 0.85 | 5.19 | 5.33 | 5.66 |
| Corriente (A) | ~0 | 0.402 | 0.406 | 0.882 |
| Potencia (W) | ~0 | 2.18 | 2.17 | 4.99 |
| Irradiancia (W/m²) | 0 | 475 | — | 1122 |

### Viabilidad de alimentación directa del LDO desde el panel

Requisitos del LDO AP2112K-3.3: V_in ≥ 3.55V, I_out ≤ 600 mA.

| Franja horaria | V prom | I prom panel | Viable (V+I ≥ 50mA) | I restante para carga |
|---|---|---|---|---|
| 05:00–08:00 | 4.84 V | 202 mA | 69% | 237 mA |
| 08:00–11:00 | 5.41 V | 625 mA | 100% | 575 mA |
| 11:00–14:00 | 5.47 V | 634 mA | 100% | 584 mA |
| 14:00–17:00 | 5.25 V | 275 mA | 94% | 238 mA |
| 17:00–18:00 | 4.55 V | 14 mA | 10% | ~4 mA |

**Global: 85% del día es viable para alimentar ESP32 + cargar batería simultáneamente.**

### Impacto en tiempo de carga (batería 6000 mAh)

| Escenario | I_carga promedio | Tiempo estimado |
|---|---|---|
| Sin ESP32 del panel | 402 mA | ~14.6 h |
| Con ESP32 del panel (50 mA) | 352 mA | ~16.8 h |
| **Diferencia** | **-50 mA (12.4%)** | **+2.1 h (14.7%)** |

> La carga no se completa en un solo día de sol (~13h) en ninguno de los dos escenarios.
> Los 50 mA del ESP32 no son el cuello de botella; la limitante es el panel de 6W.

---

## 5. Consideraciones de firmware

- **Shutdown al atardecer**: Cuando V_panel < 3.55V el LDO pierde regulación. El firmware debe
  monitorear V_panel (vía divisor R1/R2 → ADS1115 A3) y entrar en modo de bajo consumo antes
  de perder alimentación.
- **Sin WiFi/BT**: El ESP32 opera sin radio, reduciendo el consumo de ~250 mA a ~40 mA.
- **Muestreo ADC**: El ADS1115 lee corriente (Rshunt, canal A0/A1 diferencial), V_out (divisor
  R3/R4, canal A2) y V_in (divisor R1/R2, canal A3) vía I²C (pines D21/SDA, D22/SCL).
