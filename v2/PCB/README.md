# PCB del cargador solar · revisión 2.0

Proyecto KiCad 10 de la [versión 2](../README.md). La placa mide **92 × 60 mm**, tiene 2 capas y todas las
piezas van en la cara superior. Usa 62 componentes de LCSC, unos **8,23 USD por placa**.

<table>
  <tr>
    <td align="center" width="50%">
      <img src="docs/render_3d_top.png" alt="Cara superior de la PCB" width="420"><br>
      <sub>Cara superior: potencia arriba, control al centro y celda abajo</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/render_3d_bottom.png" alt="Cara inferior de la PCB" width="420"><br>
      <sub>Cara inferior: plano de tierra, conexión del ISP y ecuaciones</sub>
    </td>
  </tr>
</table>

| Archivo | Uso |
| --- | --- |
| [Proyecto KiCad](cargador.kicad_pro) | Esquemático y placa. |
| [Esquemático PDF](docs/esquematico.pdf) | Conexiones y notas de diseño. |
| [Gerbers para fabricar](fabricacion/cargador_gerbers.zip) | Paquete listo para JLCPCB. |
| [BOM de la placa](BOM/BOM.csv) | Valores, referencias y huellas. |
| [BOM de compra LCSC](BOM/BOM_LCSC.csv) | Códigos, existencias y precios. Se actualiza con `python3 BOM/bom_lcsc.py --live`. |
| [Validación en ngspice](../validacion/README.md) | Potencia, control, protecciones y tolerancias. |

## Conexiones

| Conector | Pines |
| --- | --- |
| J1 PANEL | Panel de 5,5 a 9 V **en vacío**. Al revés no pasa nada: Q1 lo bloquea. |
| BT1 | Celda 18650. |
| J2 CELDA | Celda externa. **Use BT1 o J2, nunca los dos.** |
| J3 ISP | [Programación con un Arduino](../firmware/README.md). |
| J4 | Puerto serie de 3,3 V: GND, TX, RX. |

> [!WARNING]
> **Respete la polaridad de la celda.** Al revés circulan unos 13 A hasta que actúa el fusible rearmable F1, y
> la salida queda en −1 V. Es suficiente para dañar la celda y la placa.

## Compra

Los precios y las existencias son del 23 de diciembre de 2026. Respetando los mínimos de LCSC, el pedido de
una placa sale en **24,02 USD** sin envío, y sobran piezas pequeñas para varias más. Dos partes merecen
cuidado:

- **U2 (INA180A1)** tenía solo 59 unidades. En el BOM hay dos alternativas.
- **R13 y R14** deben ser de 0,1 %: fijan la tensión final de la celda.

La celda, el panel y el Arduino no están incluidos.

## Montaje

Se puede soldar a mano: los pasivos son 0805 o mayores, salvo RT1. Orden sugerido:

1. **RT1**, un 0402 que queda bajo la celda. No lo cambie por uno más alto: levantaría la celda.
2. U1 y los demás integrados y transistores. El triángulo blanco marca el pin 1.
3. Pasivos, diodos, L1, C1 y C3.
4. J1 a J4. El portapilas y el LED, al final. La altura del LED se ajusta con
   [la tapa puesta](../3D/README.md#armado).

### Primer encendido

1. Sin celda, compruebe que no haya cortocircuito entre GND y +3V3, VIN o VOUT.
2. [Programe el microcontrolador](../firmware/README.md) y desconecte el Arduino.
3. Conecte a J1 una fuente de 6 V limitada a 0,2 A. Mida 3,3 V en C12 y 2,50 V en C13. A los 5 s,
   el LED debe dar **un destello rojo** cada 2 s: falta la celda.
4. Ponga la celda y suba el límite a 1,2 A. El LED pasa a ámbar. Compruebe que la corriente no pase de 1,05 A y
   vigile la primera carga completa: la tensión de la celda debe quedar entre 4,11 y 4,19 V.

## Diseño

| | |
| --- | --- |
| Conmutación | 31,25 kHz |
| Bobina | 68 µH, 2,6 A; el pico llega a 1,5 A |
| Lazos de potencia | en la cara superior, con el plano de tierra casi entero debajo |
| Cobre entre la entrada y la celda | de 0,2 a 6 mΩ por tramo; 27 mΩ hasta J2 |
| Medida de corriente | R11 de 50 mΩ e INA180A1: 1 V por amperio |
| Tensión de referencia | LM4040 de 2,500 V y 0,5 % |

## Comprobaciones

| | |
| --- | --- |
| ERC | 0 errores, 0 avisos |
| DRC con las reglas de JLCPCB | 0 errores, 0 avisos |
| Conexiones sin rutear | 0 |
| Diferencias entre esquemático y placa | 0 |
| Diferencias entre esquemático y circuito simulado | 0 (102 comprobaciones) |

**Pendiente en físico:** la placa no se ha fabricado. Antes de soldar D4, compruebe con un multímetro sus
patas: el diseño supone rojo, cátodo común y verde, y no fue posible consultar su hoja de datos.
