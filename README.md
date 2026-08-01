# Cargador Solar Buck-Boost para Vehículos Eléctricos

<p align="center">
  <img src="https://img.shields.io/badge/control-CC--CV-2EA44F" alt="Control CC-CV">
  <img src="https://img.shields.io/badge/firmware-ESP32-E7352C?logo=espressif&amp;logoColor=white" alt="ESP32">
  <img src="https://img.shields.io/badge/simulaci%C3%B3n-MATLAB%20%2F%20Simulink-EA4B14" alt="MATLAB y Simulink">
  <img src="https://img.shields.io/badge/PCB-KiCad-314CB0?logo=kicad&amp;logoColor=white" alt="KiCad">
  <img src="https://img.shields.io/badge/licencia-MIT-6E40C9" alt="Licencia MIT">
</p>

Cargador de baterías Li-ion utilizando un convertidor DC/DC Buck-Boost no inversor alimentado por un panel solar de 6W, con control CC-CV (Corriente Constante -- Voltaje Constante) implementado en un ESP32.

![Simulación CC-CV](Reporte/Images/SimulacionCCCV.png)

## Especificaciones

| Parámetro | Valor |
|-----------|-------|
| Batería | Li-ion 3.7V / 6000mAh |
| Voltaje de carga máximo | 4.2V |
| Corriente de carga (CC) | ~1.0A promedio |
| Panel solar | 6V / 6W, Vmpp real ~5.5V |
| Inductor | Bourns 1140-102K-RC, 1mH |
| Capacitor | Panasonic ECA-1HHG471B, 470uF/50V |
| Frecuencia PWM | 30kHz |
| Microcontrolador | ESP32-DevKit V1 |
| ADC externo | ADS1115 (16-bit, I2C) |
| Rshunt | 10mOhm (ROHM GMR100HJBFA10L0) |

## Topología

El convertidor utiliza una topología **buck-boost no inversora** con dos MOSFETs (Q1, Q2) y dos diodos Schottky (D1, D2), manteniendo la polaridad positiva en la salida para conectar la batería directamente.

<p align="center">
  <img src="Reporte/Images/TopologiaNoInversoraBuckBoost.png" width="600" alt="Topología no inversora">
</p>

La relación de conversión ideal es:

$$V_{out} = V_{in} \cdot \frac{D}{1 - D}$$

## Control CC-CV

El algoritmo de carga opera en tres modos con prioridad descendente:

1. **Proteccion**: si V_panel < 2.0V, mantiene D_min = 0.05.
2. **Voltaje Constante (CV)**: cuando V_bat >= 4.2V, reduce D agresivamente (2x step).
3. **Corriente Constante (CC)**: ajusta D para mantener I_carga ~1.0A promedio.

La corriente se mide con una resistencia shunt de 10mOhm y el ADS1115 en modo diferencial (resolucion ~0.78 mA/bit).

## Simulacion (Simscape Electrical)

El modelo en Simulink utiliza datos reales de irradiancia solar (779 muestras, 9 mayo 2024) y emula el controlador CC-CV del ESP32.

<p align="center">
  <img src="Reporte/Images/Medicion_MCU.png" width="700" alt="Modelo Simulink completo">
</p>

### Resultados

- Corriente de carga regulada a ~1.0A promedio (condiciones ideales)
- Duty cycle estable en ~0.535 para Vin ~5.14V
- Voltaje de salida ~3.81V, sin exceder 4.2V
- Convergencia desde D_min en ~4.85s

## Diseno PCB (KiCad)

### Esquematico

<p align="center">
  <img src="Reporte/Images/esquematico_kicad.png" width="700" alt="Esquemático KiCad">
</p>

### PCB Layout

<p align="center">
  <img src="Reporte/Images/pcb_kicad.png" width="600" alt="PCB layout">
</p>

### Vista 3D

<p align="center">
  <img src="Reporte/Images/pcb_3d_kicad.png" width="600" alt="PCB vista 3D">
</p>

## Estructura del proyecto

```
Buck_Boost/
├── Datasheets/                    # Hojas de datos de componentes
├── Docs/
│   ├── DisenoHardware.md          # Pinout ESP32, ADS1115, BOM
│   └── PresupuestoPotencia.md     # Análisis de consumo y pérdidas
├── Firmware/
│   └── cccv_controller.ino        # Controlador CC-CV (Arduino/ESP32)
├── KiCad/
│   └── BuckBoost/                 # Proyecto KiCad (esquemático + PCB)
├── Reporte/
│   ├── main.tex                   # Reporte LaTeX (formato IEEE)
│   ├── main.pdf                   # Reporte compilado
│   └── Images/                    # Figuras
├── SimulacionesSimulink/
│   ├── NonInv_BuckBoost.slx       # Modelo no inversor con CC-CV
│   ├── datos_panel.xlsx           # Datos reales del panel (779 muestras)
│   ├── plot_SimulacionCCCV.m      # Script de simulación + gráfica
│   └── Legacy/                    # Modelos anteriores
└── README.md
```

## Requisitos de simulacion

- MATLAB R2024a+
- Simulink
- Simscape + Simscape Electrical

## Autores

- Maickol Andres Fernandez Obando
- Jordi Perez Barquero
- Pablo Jose Navarro Robles
- Vladimir Gonzales Morera

*Instituto Tecnologico de Costa Rica -- I Semestre 2024*

## Licencia

Este proyecto esta bajo la [Licencia MIT](LICENSE).
