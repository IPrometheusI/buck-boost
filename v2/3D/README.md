# Carcasa del cargador solar · v2

Caja para la [placa rev 2.0](../PCB/README.md), de **98 × 66 × 31 mm**. Son tres piezas impresas, sin soportes.
La celda se cambia quitando solo la cubierta amarilla, con dos tornillos.

![Vistas de la carcasa](docs/vistas.png)

**Aún no se ha impreso.** El encaje se comprobó en Fusion con el modelo STEP de la placa; ver
[Comprobaciones](#comprobaciones).

| Archivo | Uso |
| --- | --- |
| [`cargador_v2.f3d`](cargador_v2.f3d) | Diseño editable de Fusion. |
| [`cargador_v2.step`](cargador_v2.step) | Conjunto para otros programas CAD. |
| [`stl/`](stl) | Las tres piezas, ya orientadas para imprimir. |

## Lista de compra

| Cantidad | Pieza | Dónde va |
| ---: | --- | --- |
| 2 | Tornillo de botón M3 × 20 (ISO 7380) | Tapa |
| 2 | Tornillo de botón M3 × 25 (ISO 7380) | Cubierta de la celda |
| 4 | Inserto térmico ruthex RX-M3x5.7 | Base |

Todo sale del catálogo de fijaciones de Astra3D y está modelado en el ensamble. Los tornillos se aprietan con una
llave Allen de 2 mm.

## Impresión

PETG o ASA: el PLA se ablanda al sol. Capa de 0,2 mm, boquilla de 0,4 mm y sin soportes.

| Pieza | Volumen | Notas |
| --- | ---: | --- |
| `base` | 27,1 cm³ | |
| `cubierta_celda` | 12,8 cm³ | La cara con las letras va en la cama. |
| `tapa` | 10,8 cm³ | La cara con las letras va en la cama. |

Son unos 65 g si se imprime todo macizo.

## Armado

<img src="docs/explosion.png" alt="Vista explosionada" width="520">

1. Meta los cuatro insertos en la base con el cautín, a ras. Déjelos enfriar.
2. **LED.** Suelde el resto de la placa primero. Ponga D4 sin soldar, coloque la placa y la tapa, y empuje el LED
   hasta que asome unos 2 mm. Suelde una pata, quite la tapa y suelde las demás. La punta queda a 16,5 mm de la
   placa. El orificio no lo sujeta: solo lo guía.
3. Recorte a 3 mm las patas que salen por debajo de la placa.
4. Ponga la placa en la base. Pase los cables por las ventanas laterales y atorníllelos **antes de cerrar**: las
   borneras quedan debajo de la tapa.
5. Ponga la tapa con los dos M3 × 20.
6. Ponga la celda, con el positivo hacia el lado de J2, y la cubierta: sus dos trabas entran en los costados de la
   base. Cierre con los dos M3 × 25.

![Cortes de la carcasa](docs/corte.png)

Los pines de programación y el puerto serie se alcanzan por la ventana **ISP · SERIE** sin abrir la caja. Para
programar, quite antes la celda.

No es impermeable. Déjela a la sombra, detrás del panel: por encima de 45 °C el cargador se detiene.

## Comprobaciones

| Comprobación | Resultado |
| --- | --- |
| Choques entre las piezas, la placa, la celda y los tornillos | ninguno |
| Rosca de cada tornillo dentro del inserto | 5,5 mm |
| Espacio sobre la celda (18,4 mm de diámetro) | 0,8 mm |
| Espacio sobre el componente más alto, C3 | 2,2 mm |
| Espacio bajo los pines de la placa | 2 mm |
| Mallas STL | cerradas; voladizos de hasta 1,6 mm y puentes de hasta 8,6 mm |

**Pendiente en físico:** el ajuste de los insertos y las trabas en su impresora, y la altura del portapilas, que puede
variar un poco.
