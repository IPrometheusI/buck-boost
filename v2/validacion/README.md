# Validación · cargador v2 (revisión 2.0)

Ensayos en ngspice del circuito completo del [esquemático](../PCB/cargador.kicad_sch) y del **mismo código de
control que se graba en el microcontrolador**, conectado a un modelo del panel, el convertidor y la celda.

**Resultado.** Cumplen **1665 de 1665** comprobaciones. De ellas, 102 confirman que el circuito simulado y
el esquemático de KiCad tienen las mismas piezas, valores y conexiones. Todo es simulación; falta
comprobarlo con la placa armada.

## Resultados

![Seguimiento del panel al pasar una nube y durante un día](graficas/seguimiento.png)

| Ensayo | Resultado |
| --- | --- |
| Corriente de carga | 0,995 A |
| Rendimiento, 45 puntos de operación | 80,5 a 93,1 %; **87,6 %** a 1 A con 5,2 V → 3,7 V |
| Sin Q7 en paralelo con D2 | 81,5 % |
| Conmutando Q2 y Q6 a la vez, como la versión 1 | 64,1 % |
| Potencia extraída del panel | más del 99,7 % con 20 a 50 % de sol; 94 % con 5 % |
| Paso de una nube, de 100 a 25 % de sol | el panel no baja de 5,13 V y la carga no se interrumpe |
| Paso de reductor a elevador | la corriente va de 0,79 a 0,73 A en 2 ms, sin interrumpirse |
| Tensión final con tolerancias, 400 placas al azar | 4,117 a 4,183 V |
| Corriente con tolerancias | 0,977 a 1,023 A |
| Fin de carga | se detiene con la celda a 4,15 V |
| Celda por debajo de 3,0 V | precarga a 0,106 A |
| Temperatura de la unión más alta, con 45 °C de ambiente | 70 °C, en D2 |
| Un día completo | 6,7 Ah: 24,5 de los 28,3 Wh que podía dar el panel (87 %) |

El día usa las 779 mediciones del panel a máxima potencia de la versión 1, del 9 de mayo, y supone una
celda que admita toda esa carga.

### Protecciones

| Situación | Resultado |
| --- | --- |
| Panel al revés | no llega tensión a la placa |
| Celda desconectada a plena carga | VOUT sube a 5,34 V como máximo; se corta en 2,8 ms |
| Encendido sin celda | avisa antes de 5 s; al ponerla, carga |
| Celda ya llena | la reconoce y no la carga |
| Firmware trabado con Q2 encendido | U3 desconecta la celda a 4,314 V |
| Cortocircuito en la salida | U3 lo corta |
| Microcontrolador sin programar | Q2 y Q6 quedan apagados |
| Arduino a 5 V en el conector ISP | consume 12 mA y no alimenta la etapa de potencia |
| **Celda al revés** | **13,4 A de pico y −1,06 V en la salida hasta que actúe F1: respete la polaridad** |

### Versión 1

La compuerta del MOSFET de lado alto recibe 3,3 V respecto a tierra, y su fuente sube con la salida: nunca
enciende del todo. Con el ciclo de 0,535 del informe entrega **0,003 A** a la celda; con una excitación
ideal, como la del modelo de Simulink, serían 1,19 A. Con el ciclo máximo que permite su firmware, 0,80, llega a
0,13 A y Q1 disipa 2 W.

## Alcance de los modelos

- Los modelos de [`modelos.lib`](modelos.lib) se ajustaron con las hojas de datos y no pasan de sus valores
  máximos de resistencia y caída. No incluyen el calentamiento ni el efecto de las pistas.
- El lazo cerrado usa un modelo conmutado en C++ ([`planta.cpp`](planta.cpp)), porque ngspice tardaría horas. En
  cinco puntos de operación difiere de ngspice en 0,043 A como máximo.
- El panel se modela con un diodo ajustado a sus mediciones: 4,93 W a pleno sol, frente a 4,99 W medidos.
- La temperatura de las uniones es una estimación con la resistencia térmica típica de cada encapsulado.

## Reproducir

```sh
python3 validar.py             # todos los ensayos; termina con error si algo no cumple
python3 validar.py potencia    # solo los indicados
python3 graficas.py            # vuelve a dibujar la figura
```

Requiere ngspice, KiCad 10, un compilador de C++ y Python con numpy, openpyxl y matplotlib. Ensayos: `modelos`,
`excitacion`, `potencia`, `medicion`, `protecciones`, `control`, `dia`, `cruce` y `kicad`. Pueden correrse varios
en paralelo.

| Archivo | Contenido |
| --- | --- |
| [`cargador.inc`](cargador.inc) | Circuito completo de la placa |
| [`planta.cpp`](planta.cpp) | Panel, convertidor y celda, con el [control del firmware](../firmware/cargador/control.h) |
| [`resultados/`](resultados) | Datos en CSV y [`resumen.json`](resultados/resumen.json) |
