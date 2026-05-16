# Configuración de Pines y Componentes — Cargador Solar ESP32

## Correcciones sobre pines propuestos

Los GPIO34, GPIO36 y GPIO39 del ESP32 son **solo entrada** (no tienen driver de salida).
No pueden usarse para PWM, control de transistor ni LEDs. Se reasignaron a pines con salida.

Un LED bicolor necesita 2 GPIOs (pin R y pin G) para lograr 3 colores:
- Rojo = R on, G off
- Amarillo = R on, G on
- Verde = R off, G on

---

## Pinout ESP32

| GPIO | Función | Dirección | Notas |
|------|---------|-----------|-------|
| GPIO25 | PWM (gate Q1 + Q2) | Salida | LEDC 30kHz, 11 bits |
| GPIO26 | Transistor desacople batería | Salida | Controla P-MOSFET (LOW=conectada, HIGH=desconectada) |
| GPIO32 | LED rojo | Salida | Resistencia 330Ω en serie |
| GPIO33 | LED verde | Salida | Resistencia 330Ω en serie |
| GPIO21 | SDA (I2C) | Bidireccional | Pull-ups incluidos en el breakout ADS1115 |
| GPIO22 | SCL (I2C) | Bidireccional | Pull-ups incluidos en el breakout ADS1115 |

### Pines del ADS1115

| Pin ADS | Función | Conexión |
|---------|---------|----------|
| A0 | Shunt (+) | Bat(−) (lado alto del shunt) |
| A1 | Shunt (−) | GND (lado bajo del shunt) |
| A0−A1 | Diferencial | I_carga = V_diff / 0.01Ω |
| A2 | V_out | Punto medio divisor batería (×2 en código) |
| A3 | V_in | Punto medio divisor panel (×2 en código) |
| VDD | Alimentación | 3.3V (desde ESP32) |
| GND | Tierra | GND común |
| SCL | I2C clock | GPIO22 |
| SDA | I2C data | GPIO21 |
| ADDR | Dirección | GND (0x48) |

---

## Divisores de voltaje

Dos resistencias de 10kΩ cada uno. Divisor 1:2 (mitad del voltaje).
Capacitor de 100nF en la salida de cada divisor para estabilizar la lectura del ADC.

### Divisor V_in (panel)
```
Panel(+) ── 10kΩ ──┬── A3
                    ├── 100nF
               10kΩ │
                    │
               GND ─┘
```
- V_in máx: 5.66V → 2.83V en A3 (dentro del rango 3.3V)
- Corriente por divisor: ~0.28mA

### Divisor V_out (batería)
```
V_out+ ── 10kΩ ──┬── A2
                  ├── 100nF
             10kΩ │
                  │
             GND ─┘
```
- V_out máx: 4.2V → 2.1V en A2
- Corriente por divisor: ~0.21mA

---

## Medición de corriente (shunt)

```
Bat(−) ─── A0
    │
 Rshunt (10mΩ / 0.01Ω)
    │
  GND ──── A1
```
- Modo diferencial A0−A1, PGA ±0.256V
- Resolución: ~7.8µV/bit → ~0.78mA/bit
- A 1.0A: V_shunt = 10mV (~1280 cuentas)
- A 1.2A: V_shunt = 12mV (~1536 cuentas)

---

## Transistor de desacople

P-MOSFET entre el buck-boost y la batería. Se controla con GPIO26.

```
D2(cátodo) ── Source ┤ P-MOSFET ├ Drain ── C1(+) / Bat(+)
                           │
                         Gate
                           │
                  GPIO26 ──┤
                           │
                     R_pd 100kΩ  (pull-down a GND)
                           │
                          GND
```

- **GPIO26 = LOW** (o ESP32 apagado): Gate baja → P-MOSFET **ON** → batería conectada
- **GPIO26 = HIGH**: Gate alta → P-MOSFET **OFF** → batería desconectada
- R_pd (100kΩ pull-down) asegura que la batería quede conectada por defecto si el ESP32 está apagado

---

## LED indicador de carga

LED bicolor rojo/verde (Kingbright WP59EGW, cátodo común, 3 pines):

```
GPIO32 ── 330Ω ── Pin 1 (Ánodo Rojo)  ──┐
                                          ├── Pin 2 (Cátodo común) → GND
GPIO33 ── 330Ω ── Pin 3 (Ánodo Verde) ──┘
```

- Vf rojo = 2.0V typ → I = (3.3−2.0)/330 = 3.9mA ✓
- Vf verde = 2.2V typ → I = (3.3−2.2)/330 = 3.3mA ✓

| Estado batería | Voltaje | GPIO32 (R) | GPIO33 (G) | Color |
|---------------|---------|------------|------------|-------|
| Descargada | < 3.2V | HIGH | LOW | Rojo |
| Media | 3.2V – 4.0V | HIGH | HIGH | Amarillo |
| Cargada | ≥ 4.2V | LOW | HIGH | Verde |
| Sin sol | ESP32 off | OFF | OFF | Apagado |

---

## Alimentación

```
Panel(+) ── C_in(10µF) ── LDO 3.3V ── C_out(10µF) ── ESP32 (3V3) ── ADS1115 (VDD)
                              │
                             GND
```

- El LDO necesita V_in > ~3.5V para entregar 3.3V estables
- Cuando el panel baja de 3.5V, el ESP32 se apaga (sin sol = no hay carga)
- El pull-down en el P-MOSFET mantiene la batería conectada cuando el ESP32 está apagado

---

## Componentes recomendados

| Componente | Modelo | Especificaciones | Mouser |
|-----------|--------|-----------------|--------|
| Microcontrolador | **ESP32-DevKitC V4** (WROOM-32) | Wi-Fi, BLE, 3.3V lógica, 34 GPIO | — |
| ADC externo | **ADS1115** (módulo breakout) | 16-bit, I2C, PGA, 4 canales. Incluye caps de desacoplo y pull-ups I2C | — |
| LDO 3.3V | **AP2112K-3.3TRG1** (Diodes Inc.) | Vin máx 6V, Vout 3.3V, 600mA, dropout 250mV, SOT-23-5 | [Mouser](https://www.mouser.com/ProductDetail/Diodes-Incorporated/AP2112K-33TRG1/?qs=x6A8l6qLYDDPYHosCdzh/A%3D%3D) |
| MOSFET Q1, Q2 | **IRLZ44N** (×2) | Logic-level, Vgs_th 1–2V, Rds_on 0.022Ω, Id 47A | — |
| Diodo D1, D2 | **SS34** (×2) | Schottky, Vf 0.5V, 3A | — |
| P-MOSFET desacople | **AO3401A** | P-ch, Vgs_th −0.8V, Rds_on 0.04Ω, SOT-23 | — |
| Inductor | **Hammond 1539M23** | 1mH, 3.5A, DCR 0.195Ω máx., THT radial | [Mouser](https://www.mouser.com/ProductDetail/Hammond-Manufacturing/1539M23) |
| Capacitor salida | **470µF / 10V electrolítico** | ESR bajo | — |
| Rshunt | **10mΩ (0.01Ω) 1% 1W** | Metalfilm o wirewound, baja inductancia | — |
| Resistencias divisor | **10kΩ 1% (×4)** | Metalfilm | — |
| Capacitores divisor | **100nF cerámico (×2)** | C0G/X7R, en salida de cada divisor | — |
| Capacitores LDO | **10µF cerámico (×2)** | Entrada y salida del AP2112K | — |
| Resistencias LED | **330Ω (×2)** | Para rojo y verde | — |
| LED bicolor | **Kingbright WP59EGW** | 5mm, rojo/verde, cátodo común, THT, 3 pines, Vf 2.0/2.2V | [Mouser](https://www.mouser.com/ProductDetail/Kingbright/WP59EGW?qs=7T7YwZBtMHSEJxkhdk2k2w%3D%3D) |
| Pull-down gate | **100kΩ (×1)** | Para gate del AO3401A | — |
| BMS (opcional) | **Módulo BMS 1S 3A** | Protección sobre-descarga 2.5V, sobre-carga 4.25V | — |

---

## Capacitores de desacoplo (no olvidar)

| Ubicación | Valor | Propósito |
|-----------|-------|-----------|
| Entrada LDO (AP2112K) | 10µF cerámico | Filtrar voltaje del panel |
| Salida LDO (AP2112K) | 10µF cerámico | Estabilizar 3.3V |
| VDD del ESP32 | 100nF cerámico | Desacoplo de alta frecuencia (cerca del pin) |
| Salida divisor V_in | 100nF cerámico | Estabilizar lectura ADC |
| Salida divisor V_out | 100nF cerámico | Estabilizar lectura ADC |

> **Nota:** El módulo breakout del ADS1115 ya incluye capacitor de desacoplo en VDD y resistencias pull-up en SDA/SCL. No es necesario agregar componentes externos para el ADS1115.

---

## Resumen de pines utilizados

```
ESP32-DevKitC V4
┌─────────────────────┐
│                     │
│  GPIO25 ── PWM (Q1+Q2 gates)
│  GPIO26 ── Desacople batería (AO3401A gate)
│  GPIO32 ── LED Rojo (330Ω)
│  GPIO33 ── LED Verde (330Ω)
│  GPIO21 ── SDA (ADS1115)
│  GPIO22 ── SCL (ADS1115)
│  3V3    ── VDD ADS1115
│  GND    ── GND común
│                     │
│  Alimentación: LDO AP2112K-3.3 desde panel
│                     │
└─────────────────────┘
Pines usados: 6 de 34 disponibles
```
