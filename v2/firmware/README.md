# Firmware del cargador

ATmega328P-AU a 8 MHz con su oscilador interno, sin cristal ni *bootloader*. Ocupa 5288 bytes (16 %). Se
programa por **J3 (ISP)** con cualquier Arduino Uno o Nano.

| Archivo | Uso |
| --- | --- |
| [`cargador/cargador.ino`](cargador/cargador.ino) | Pines, ADC, PWM, LED y puerto serie |
| [`cargador/control.h`](cargador/control.h) | Carga y seguimiento del panel. La [validación](../validacion/README.md) prueba este mismo archivo |
| [`cargador.hex`](cargador.hex) | Ya compilado |

## Conexión

**Quite la celda y desconecte el panel antes de programar.** El Arduino alimenta la placa con 5 V por J3.

| J3 | Señal | Arduino Uno o Nano |
| ---: | --- | --- |
| 1 | MISO | D12 |
| 2 | VCC | 5V |
| 3 | SCK | D13 |
| 4 | MOSI | D11 |
| 5 | RESET | D10 |
| 6 | GND | GND |

El pin 1 es el de la esquina marcada con **1** en la tapa. Los impares quedan en esa misma columna. La
tabla también está impresa detrás de la placa.

## Programar

1. Cargue en el Arduino el ejemplo **ArduinoISP** (*Archivo → Ejemplos → 11.ArduinoISP*).
2. Haga las conexiones y ponga un capacitor de 10 µF entre RESET (+) y GND **del Arduino**, para que no se
   reinicie.
3. Instale [MiniCore](https://github.com/MCUdude/MiniCore) en el gestor de tarjetas y elija:

   | Opción | Valor |
   | --- | --- |
   | Placa | ATmega328 |
   | Variant | 328P / 328PA |
   | Clock | Internal 8 MHz |
   | BOD | 2.7 V |
   | EEPROM | EEPROM retained |
   | Bootloader | No bootloader |
   | Programador | Arduino as ISP (MiniCore) |

4. Solo la primera vez, use **Quemar bootloader**: no graba ninguno, solo ajusta los fusibles.
5. Abra `cargador.ino` y use **Subir usando programador** (Ctrl + Mayús + U).

Sin el IDE, con el `.hex` ya compilado:

```sh
avrdude -c stk500v1 -p m328p -b 19200 -P PUERTO -e \
  -U lfuse:w:0xE2:m -U hfuse:w:0xD7:m -U efuse:w:0xFD:m -U flash:w:cargador.hex:i
```

O con `arduino-cli`:

```sh
F="MiniCore:avr:328:variant=modelP,clock=8MHz_internal,BOD=2v7,eeprom=keep,bootloader=no_bootloader"
arduino-cli burn-bootloader --fqbn "$F" -P arduinoasisp -p PUERTO     # solo la primera vez
arduino-cli compile --fqbn "$F" cargador
arduino-cli upload  --fqbn "$F" -P arduinoasisp -p PUERTO cargador
```

## LED

| LED | Estado |
| --- | --- |
| Rojo, un destello apenas visible cada 2 s | Espera: no hay sol suficiente |
| Ámbar, un segundo sí y otro no | Precarga: la celda está por debajo de 3,0 V |
| Ámbar fijo | Cargando a 1 A o terminando a tensión constante |
| Ámbar con un parpadeo por segundo | Cargando con todo lo que da el panel |
| Verde | Carga completa |
| Rojo, 1 destello | Sin celda. Lo indica unos 5 s después de encender y empieza a cargar al ponerla |
| Rojo, 2 destellos | Celda fuera de 0 a 45 °C. Sigue cuando vuelve a 3 a 42 °C |
| Rojo, 3 destellos | Sobrecorriente. Reintenta cada 5 s |
| Rojo, 4 destellos | Una hora en precarga: celda dañada. Cámbiela y reinicie la placa |

## Puerto serie

J4 (GND, TX, RX) envía una línea por segundo a **38400 baudios**. Use un adaptador de **3,3 V**.

```
CARGA falla=0 lim=2 I=742 Vout=3861 Vp=5210 Vref=5160 u=52310 ntc=512
```

| Campo | Significado |
| --- | --- |
| `lim` | Qué limita la carga: 0 corriente, 1 tensión, 2 panel |
| `I`, `Vout`, `Vp`, `Vref` | mA, y mV en la salida, el panel y su consigna |
| `u` | Mando de la etapa: 65536 es el paso de reductor a elevador |
| `ntc` | Lectura del termistor: 512 son 25 °C, y baja al calentarse |

## Ajustes

Están al inicio de `control.h`. Si la celda es pequeña, baje `I_CARGA` a la mitad de su capacidad: 500 mA para
una de 1000 mAh. **No suba `V_CARGA`**: 4150 mV ya incluye el margen por tolerancias bajo los 4,20 V de la celda.
Tras cualquier cambio, corra `python3 ../validacion/validar.py control`.
