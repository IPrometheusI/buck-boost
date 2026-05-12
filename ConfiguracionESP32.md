# Configuración de Pines y Componentes — Cargador Solar ESP32

## Correcciones sobre pines propuestos

Los GPIO34, GPIO36 y GPIO39 del ESP32 son **solo entrada** (no tienen driver de salida).
No pueden usarse para PWM, control de transistor ni LEDs. Se reasignaron a pines con salida.

Un LED RGB necesita mínimo 2 GPIOs (pin R y pin G) para lograr 3 colores:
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
| GPIO21 | SDA (I2C) | Bidireccional | Pull-up 4.7kΩ a 3.3V (si el módulo ADS no los tiene) |
| GPIO22 | SCL (I2C) | Bidireccional | Pull-up 4.7kΩ a 3.3V (si el módulo ADS no los tiene) |

### Pines del ADS1115

| Pin ADS | Función | Conexión |
|---------|---------|----------|
| A0 | Shunt (+) | Bat(−) (lado alto del shunt) |
| A1 | Shunt (−) | GND (lado bajo del shunt) |
| A0−A1 | Diferencial | I_carga = V_diff / 0.1Ω |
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
- A 0.25A: V_shunt = 2.5mV (~320 cuentas)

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

LED RGB (cátodo común) con 2 pines controlados:

```
GPIO32 ── 330Ω ── LED Rojo  ──┐
                                ├── Cátodo común → GND
GPIO33 ── 330Ω ── LED Verde ──┘
```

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

| Componente | Modelo | Especificaciones | Precio aprox. |
|-----------|--------|-----------------|---------------|
| Microcontrolador | **ESP32-DevKitC V4** (WROOM-32) | Wi-Fi, BLE, 3.3V lógica, 34 GPIO | $4–6 |
| ADC externo | **ADS1115** (módulo breakout) | 16-bit, I2C, PGA, 4 canales | $2–3 |
| LDO 3.3V | **HT7333-A** | Vin 3.5–12V, Vout 3.3V, dropout 100mV, Iq 4µA | $0.30 |
| MOSFET Q1, Q2 | **IRLZ44N** (×2) | Logic-level, Vgs_th 1–2V, Rds_on 0.022Ω, Id 47A | $0.80 c/u |
| Diodo D1, D2 | **SS34** (×2) | Schottky, Vf 0.5V, 3A | $0.30 c/u |
| P-MOSFET desacople | **AO3401A** | P-ch, Vgs_th −0.8V, Rds_on 0.04Ω, SOT-23 | $0.30 |
| Inductor | **10mH radial** | I_sat > 0.5A, DCR < 1Ω | $1.50 |
| Capacitor salida | **470µF / 10V electrolítico** | ESR bajo | $0.30 |
| Rshunt | **10mΩ (0.01Ω) 1% 1W** | Metalfilm o wirewound, baja inductancia | $0.30 |
| Resistencias divisor | **10kΩ 1% (×4)** | Metalfilm | $0.05 c/u |
| Capacitores divisor | **100nF cerámico (×2)** | C0G/X7R | $0.05 c/u |
| Capacitores LDO | **10µF cerámico (×2)** | Entrada y salida del LDO | $0.10 c/u |
| Resistencias LED | **330Ω (×2)** | Para rojo y verde | $0.05 c/u |
| LED RGB | **LED RGB 5mm cátodo común** | 20mA por canal | $0.20 |
| Pull-down gate | **100kΩ (×1)** | Para gate del AO3401A | $0.05 |
| BMS (opcional) | **Módulo BMS 1S 3A** | Protección sobre-descarga 2.5V, sobre-carga 4.25V | $0.50 |

---

## Capacitores de desacoplo (no olvidar)

| Ubicación | Valor | Propósito |
|-----------|-------|-----------|
| Entrada LDO | 10µF cerámico | Filtrar voltaje del panel |
| Salida LDO | 10µF cerámico | Estabilizar 3.3V |
| VDD del ESP32 | 100nF cerámico | Desacoplo de alta frecuencia (cerca del pin) |
| VDD del ADS1115 | 100nF cerámico | Desacoplo de alta frecuencia (cerca del pin) |
| Salida divisor V_in | 100nF cerámico | Estabilizar lectura ADC |
| Salida divisor V_out | 100nF cerámico | Estabilizar lectura ADC |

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
│  Alimentación: LDO HT7333 desde panel
│                     │
└─────────────────────┘
Pines usados: 6 de 34 disponibles
```
