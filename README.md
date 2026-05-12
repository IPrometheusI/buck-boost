# Cargador Solar Buck-Boost para Vehículos Eléctricos

Cargador de baterías Li-ion utilizando un convertidor DC/DC Buck-Boost alimentado por un panel solar, con control CC-CV (Corriente Constante – Voltaje Constante) implementado en ESP32.

## Especificaciones

| Parámetro | Valor |
|-----------|-------|
| Batería | Li-ion 3.7V / 6000mAh |
| Voltaje de carga máximo | 4.2V |
| Corriente de carga (CC) | 0.25A |
| Panel solar | ~1W, 0.85–5.66V |
| Frecuencia PWM | 30kHz |
| Microcontrolador | ESP32 |
| ADC externo | ADS1115 (16-bit, I2C) |
| Rshunt | 10mΩ |

## Topologías

- **Inversora** (`BuckBoost.slx`): topología clásica con salida de polaridad invertida y duty cycle fijo.
- **No inversora** (`NonInv_BuckBoost.slx`): Q1, Q2, D1, D2 con salida positiva y control CC-CV en lazo cerrado usando datos reales de irradiancia.

## Estructura del proyecto

```
Buck_Boost/
├── ConfiguracionESP32.md          # Pinout ESP32, conexiones y componentes
├── Datasheets/                    # Hojas de datos de componentes
├── Reporte/
│   ├── main.tex                   # Reporte LaTeX (IEEE format)
│   └── Images/                    # Figuras del reporte
├── SimulacionesSimulink/
│   ├── BuckBoost.slx              # Modelo inversor (duty fijo)
│   ├── NonInv_BuckBoost.slx       # Modelo no inversor (CC-CV)
│   ├── datos_panel.xlsx           # Datos reales del panel (779 muestras)
│   └── panel_data.mat             # Timeseries para Simulink
└── README.md
```

## Control CC-CV

El algoritmo de carga opera en tres modos:

1. **Corriente Constante (CC)**: ajusta el duty cycle para mantener I_carga = 0.25A.
2. **Voltaje Constante (CV)**: cuando V_bat ≥ 4.2V, reduce el duty cycle para no exceder el voltaje máximo.
3. **Protección**: si V_panel < 2.0V, mantiene D_min = 0.05 para evitar transitorios.

La corriente se mide con una resistencia shunt de 10mΩ y el ADS1115 en modo diferencial.

## Requisitos de simulación

- MATLAB R2026a
- Simulink
- Simscape + Simscape Electrical

## Autores

- Maickol Andrés Fernandez Obando
- Jordi Perez Barquero
- Pablo José Navarro Robles
- Vladimir Gonzales Morera

*Instituto Tecnológico de Costa Rica — I Semestre 2026*
