# Versión 2 · cargador en una sola placa

Carga una celda Li-ion de 3,7 V a **1 A y hasta 4,15 V** desde un panel solar de 6 W. Sigue el punto de
máxima potencia del panel, vigila la temperatura de la celda y tiene una protección que no depende del
firmware.

| Carpeta | Contenido |
| --- | --- |
| [`validacion/`](validacion/README.md) | Simulación en ngspice y del firmware, 1665 comprobaciones |
| [`PCB/`](PCB/README.md) | Esquemático, placa de 92 × 60 mm, BOM de LCSC y gerbers |
| [`firmware/`](firmware/README.md) | Código del ATmega328P y cómo programarlo con un Arduino |
| [`3D/`](3D/README.md) | Carcasa para imprimir, de 98 × 66 × 31 mm |
| [`paper/`](paper/Cargador_Solar_v2.pdf) | Artículo en formato IEEE |

## Cómo funciona

1. **Entrada.** Q1 protege contra el panel conectado al revés. C1 y C2 dan la corriente pulsante de Q2.
2. **Conversión.** Una sola variable, `u`, maneja la etapa. Por debajo de 1 solo conmuta Q2 (reductor);
   por encima, Q2 queda encendido y conmuta Q6 (elevador). Así pasa de un modo al otro sin saltos.
3. **Rendimiento.** En modo reductor, Q7 conduce en paralelo con D2 y evita la caída del diodo.
4. **Control.** Tres lazos piden corriente, tensión y potencia del panel; manda el que pida menos.
5. **Protección.** U3 y U4 (DW01A y FS8205A) desconectan la celda por sobrecarga, descarga excesiva o
   cortocircuito, aunque el microcontrolador se trabe.

## Especificaciones (simuladas)

| | |
| --- | --- |
| Panel | 5,5 a 9 V en vacío, 6 W |
| Celda | Una Li-ion de 3,7 V que admita 1 A de carga: 18650 en la placa **o** externa en J2 |
| Carga | 1,0 A; 0,1 A por debajo de 3,0 V; termina a 4,15 V con menos de 0,1 A |
| Tensión final con tolerancias | 4,117 a 4,183 V en 400 placas al azar |
| Rendimiento a 1 A, 5,2 V → 3,7 V | 87,6 % |
| Potencia extraída del panel | más del 99 % de la disponible; 94 % con un 5 % de sol |
| Carga en un día, con el panel medido para la versión 1 | 6,7 Ah |
| Temperatura de carga | 0 a 45 °C |
| Consumo de la celda de noche | 47 µA |

Todo es simulación. Falta fabricar la placa, medirla e imprimir la carcasa.
