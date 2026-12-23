<div align="center">

# Cargador solar buck-boost

Carga una celda Li-ion a 1 A desde un panel solar de 6 W, con control de corriente y tensión constantes (CC-CV).
El repositorio reúne dos versiones del proyecto.

![KiCad](https://img.shields.io/badge/KiCad-PCB%20rev.%202.0-314CB0?logo=kicad&logoColor=white)
![ngspice](https://img.shields.io/badge/ngspice-simulaci%C3%B3n-e16737)
![Autodesk Fusion](https://img.shields.io/badge/Fusion-dise%C3%B1o%203D-0696D7?logo=autodesk&logoColor=white)
![Control](https://img.shields.io/badge/control-ATmega328P-1f6feb)
![Estado](https://img.shields.io/badge/estado-v1%20simulada%20%C2%B7%20v2%20simulada-yellow)
![Licencia](https://img.shields.io/badge/licencia-MIT-6E40C9)

<table>
  <tr>
    <th align="center" width="50%">Versión 1</th>
    <th align="center" width="50%">Versión 2 (actual)</th>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="v1/Reporte/Images/pcb_3d_kicad.png" alt="PCB de la versión 1" width="420"><br>
      <sub>ESP32 DevKit, piezas through-hole de Mouser</sub>
    </td>
    <td align="center" width="50%">
      <img src="v2/PCB/docs/render_3d_top.png" alt="PCB de la versión 2" width="420"><br>
      <sub>ATmega328P y piezas SMD de LCSC, con carcasa</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <a href="v1/README.md"><b>Ver versión 1</b></a> ·
      <a href="v1/Reporte/main.pdf">Reporte</a>
    </td>
    <td align="center" width="50%">
      <a href="v2/README.md"><b>Ver versión 2</b></a> ·
      <a href="v2/paper/Cargador_Solar_v2.pdf">Paper</a> ·
      <a href="v2/PCB/README.md">PCB</a> ·
      <a href="v2/firmware/README.md">Firmware</a> ·
      <a href="v2/validacion/README.md">Validación</a> ·
      <a href="v2/3D/README.md">Diseño 3D</a>
    </td>
  </tr>
</table>

</div>

## Principio de funcionamiento

Las dos versiones usan un convertidor **buck-boost no inversor**: baja o sube la tensión del panel hasta la que
pide la celda, sin invertir la polaridad. Un microcontrolador mide la corriente y la tensión, y ajusta el ciclo de
trabajo. Primero carga a corriente constante y, al final, a tensión constante.

Lo que cambia es cómo se manejan los transistores, qué pasa cuando el sol no alcanza y quién protege la celda.

## Diferencias entre versiones

| | Versión 1 | Versión 2 |
| --- | --- | --- |
| Microcontrolador | ESP32 DevKit V1 | ATmega328P-AU, programado por ISP con un Arduino |
| Excitación del transistor de lado alto | 3,3 V directos a un canal N: no llega a encender | Canal P con su circuito de excitación |
| Corriente de carga en ngspice, con 5,2 V → 3,7 V | 0,003 A con el ciclo del informe; 0,13 A con el máximo del firmware | 1,0 A |
| Conmutación | Los dos transistores a la vez | Solo uno: reductor o elevador |
| Rendimiento a 1 A, 5,2 V → 3,7 V | 64 %, con las piezas de la v2 y su forma de conmutar | 88 % |
| Con poco sol | Ajusta solo la corriente; el panel puede hundirse | Sigue el punto de máxima potencia |
| Tensión final | 4,2 V | 4,15 V; 4,18 V en el peor caso con tolerancias |
| Protección de la celda | El firmware; un módulo BMS opcional | DW01A independiente, fusible rearmable y termistor |
| Polaridad inversa del panel | Sin protección | Protegida |
| Placa | 139 × 109 mm; quedaron 3 conexiones sin rutear, entre ellas la señal PWM | 92 × 60 mm, sin errores de DRC |
| Compra | Mouser | LCSC, unos 8,2 USD por placa |
| Mecánica | Sin carcasa | Carcasa para impresión 3D |
| Simulación | Simulink, con excitación ideal | ngspice y el código real del firmware |
| Estado | Diseñada y simulada | Diseñada y simulada; falta armarla y probarla en físico |

## Autores

- Maickol Andrés Fernández Obando
- Jordi Pérez Barquero
- Pablo José Navarro Robles
- Vladimir González Morera

*Instituto Tecnológico de Costa Rica*

## Licencia

[MIT](LICENSE).
