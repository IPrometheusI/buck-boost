#!/usr/bin/env python3
"""Genera el BOM para la herramienta de BOM de LCSC (https://www.lcsc.com/bom).

Referencias y cantidades salen del esquemático (kicad-cli). Con --live se consultan
existencias y precios de LCSC. El modo predeterminado usa la copia local del catálogo
JLCPCB/LCSC del MCP de KiCad, configurada con JLCPCB_DB, y deja en blanco los datos
de los códigos que no estén en esa copia.

Solo incluye los componentes que se montan en la placa, con la cantidad de una placa
(columna Quantity). La columna "LCSC Min. Order" indica el pedido mínimo de LCSC;
la herramienta de BOM de LCSC lo ajusta sola al subir el archivo. La celda 18650
y la tornillería de la caja no forman parte de este BOM.

Uso, desde PCB:  python3 BOM/bom_lcsc.py --live
"""
import argparse
import csv
from datetime import date
import io
import json
import os
import re
import sqlite3
import subprocess
import tempfile
import time
from urllib.error import URLError
from urllib.request import Request, urlopen
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.dirname(HERE)
SCH = os.path.join(PCB, "cargador.kicad_sch")
CSV = os.path.join(HERE, "BOM_LCSC.csv")
DB = os.environ.get("JLCPCB_DB", os.path.expanduser("~/Library/Application Support/kicad-mcp/jlcpcb_parts.db"))
KICAD_CLI = os.environ.get("KICAD_CLI", "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli")

# Valor en el esquemático -> (código LCSC, nota)
PARTES = {
    "PANEL": ("C3819527", "Phoenix Contact PT 1,5/2-3,5-H (1984617), paso 3,5 mm"),
    "CELDA EXT": ("C3819527", "Phoenix Contact PT 1,5/2-3,5-H (1984617), paso 3,5 mm"),
    "ISP": ("C492420", "2 x 3 pines, 2,54 mm"),
    "SERIE": ("C49257", "1 x 3 pines, 2,54 mm"),
    "18650": ("C19184084", "MYOUNG BH-18650-A6AJ012. Otro modelo no calza en los agujeros"),
    "PTC": ("C960026", "BHFUSE, 2 A de sostenimiento, 30 V"),
    "68u": ("C2452974", "Sumida CDRH127/LDNP, 2,6 A, 92 mΩ. Alternativas: C339957, C9907"),
    "AO3401A": ("C15127", "AOS, SOT-23"),
    "BSS138": ("C82045", "onsemi, SOT-23"),
    "MMBT3904": ("C81464", "SOT-23"),
    "MMBT3906": ("C53444", "SOT-23"),
    "AO3400A": ("C20917", "AOS, SOT-23"),
    "SS54": ("C22452", "MDD, SMA; la banda es el cátodo"),
    "B5819W": ("C64885", "MDD, SOD-123; la banda es el cátodo"),
    "ROJO/VERDE": ("C183838", "Everlight 209-3SURSYGW, 3 mm, cátodo común al centro. Alternativa: C2895562"),
    "ATmega328P-AU": ("C14877", "Microchip, TQFP-32. Llega sin programar"),
    "INA180A1": ("C122228", "Texas Instruments INA180A1IDBVR. Alternativas: C48533472, C45351497"),
    "DW01A": ("C351410", "SOT-23-6, corte a 4,30 V"),
    "FS8205A": ("C2830320", "SOT-23-6; no sirve la versión TSSOP-8"),
    "LM4040C25": ("C47117535", "Tech Public, 0,5 %; 1 = cátodo"),
    "HT7333-A": ("C347191", "Holtek, SOT-89, entrada máxima de 12 V"),
    "10k NTC": ("C77131", "Murata NCP15XH103, 0402, 1 %, B = 3380 K. Va bajo la celda: uno más alto que 0,5 mm la levantaría"),
    "220u 25V": ("C51018389", "JIERR, 6,3 x 7,7 mm, 160 mΩ"),
    "22u 25V": ("C12891", "X5R 1206"),
    "470u 16V": ("C48615109", "JIERR, 8 x 10,5 mm, 300 mΩ"),
    "10n": ("C1710", "X7R 0805, 50 V"),
    "10u 25V": ("C13585", "X5R 1206"),
    "10k": ("C17414", "UNI-ROYAL 0805, 1 %"),
    "1k": ("C17513", "UNI-ROYAL 0805, 1 %"),
    "100k": ("C149504", "UNI-ROYAL 0805, 1 %"),
    "22": ("C17561", "UNI-ROYAL 0805, 1 %; compuerta de Q6"),
    "100": ("C17408", "UNI-ROYAL 0805, 1 %; filtro de U3"),
    "50m": ("C912768", "TA-I, 1206, 1 %; mide la corriente. Alternativa: C46961736"),
    "47k": ("C865515", "YAGEO RT0805, 0,1 %, 25 ppm. No la cambie por una de 1 %: fija la tensión final de la celda. Alternativa: C2989281"),
    "30k": ("C17621", "UNI-ROYAL 0805, 1 %"),
    "1.5k": ("C4310", "UNI-ROYAL 0805, 1 %; polariza U5"),
    "680": ("C17798", "UNI-ROYAL 0805, 1 %; LED"),
    "100n": ("C49678", "X7R 0805, 50 V"),
}

POR_HUELLA = {}
IDENTIDAD = {}


def precio(escalones, cantidad):
    """Precio unitario del escalón que corresponde; si el siguiente sale más barato en total, lo usa."""
    escalones = sorted((e["qty"], e["price"]) for e in escalones)
    pedido = max(cantidad, escalones[0][0])
    unitario = [u for q, u in escalones if q <= pedido][-1]
    for q, u in escalones:
        if q > pedido and q * u < pedido * unitario:
            pedido, unitario = q, u
    return pedido, unitario


def componentes():
    """{(valor, huella): [referencias]} de las piezas que van en el BOM del esquemático."""
    with tempfile.TemporaryDirectory() as tmp:
        ruta = os.path.join(tmp, "bom.csv")
        subprocess.run([KICAD_CLI, "sch", "export", "bom", "--fields", "Reference,Value,Footprint",
                        "--group-by", "", "--exclude-dnp", "-o", ruta, SCH], capture_output=True, check=True)
        with open(ruta, encoding="utf-8") as fh:
            salida = fh.read()
    grupos = defaultdict(list)
    for fila in csv.DictReader(io.StringIO(salida)):
        for ref in re.split(r"\s*,\s*", fila["Reference"]):
            grupos[(fila["Value"], fila["Footprint"])].append(ref)
    return grupos


def detalle_lcsc(codigo):
    url = f"https://wmsc.lcsc.com/ftps/wm/product/detail?productCode={codigo}"
    solicitud = Request(url, headers={"Accept": "application/json", "User-Agent": "Mozilla/5.0"})
    with urlopen(solicitud, timeout=12) as respuesta:
        datos = json.load(respuesta)
    producto = datos.get("result") or {}
    if datos.get("code") != 200 or producto.get("productCode") != codigo:
        raise ValueError(f"respuesta sin ficha verificable de {codigo}")
    return producto


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Consulta LCSC directamente")
    args = parser.parse_args()
    con = sqlite3.connect(DB) if os.path.exists(DB) else None
    if con is None and not args.live:
        raise SystemExit(f"No está la base de piezas en {DB}. Indica JLCPCB_DB o usa --live.")
    fecha_local = (
        con.execute("select date(max(last_updated), 'unixepoch') from components").fetchone()[0]
        if con else None
    )
    hoy = date.today().isoformat()
    grupos = componentes()

    def fila_lcsc(codigo, cantidad, refs, valor, huella, nota):
        datos = None
        if args.live:
            try:
                datos = detalle_lcsc(codigo)
            except (URLError, TimeoutError, ValueError) as error:
                print(f"{codigo}: {error}; se consulta la copia local si existe.")
            time.sleep(0.5)
        if datos is not None:
            parte, fabricante = datos["productModel"], datos.get("brandNameEn") or ""
            existencias = datos.get("stockNumber")
            compra_minima = datos.get("minBuyNumber") or 1
            escalones = [
                {"qty": punto["ladder"], "price": punto["usdPrice"]}
                for punto in datos.get("productPriceList") or [] if punto.get("usdPrice") is not None
            ]
            fuente = f"LCSC {hoy}"
        else:
            fila = con.execute(
                "select mfr_part, manufacturer, stock, price_json, datasheet from components where lcsc=?",
                (codigo,),
            ).fetchone() if con else None
            if fila:
                parte, fabricante, existencias, datos_precio, hoja = fila
                if not fabricante and "ti.com" in (hoja or ""):
                    fabricante = "Texas Instruments"
                escalones = json.loads(datos_precio or "[]")
            else:
                parte, fabricante = IDENTIDAD.get(codigo, ("", ""))
                existencias, escalones = None, []
            compra_minima = 1
            fuente = f"Copia JLCPCB {fecha_local}" if fila else "Cotización pendiente"
        # Quantity es lo que lleva una placa; el pedido real respeta el mínimo de LCSC.
        minimo = max(compra_minima, min((p["qty"] for p in escalones), default=1))
        pedido = max(cantidad, minimo)
        unitario = subtotal = compra = ""
        disponibles = [p for p in escalones if existencias is not None and p["qty"] <= existencias]
        if disponibles and existencias >= pedido:
            pedido, importe = precio(disponibles, pedido)
            unitario, subtotal, compra = f"{importe:.4f}", f"{cantidad * importe:.2f}", f"{pedido * importe:.2f}"
        estado = " Agotado." if existencias == 0 else ""
        enlace = f"https://www.lcsc.com/product-detail/{codigo}.html"
        observacion = " ".join(p for p in (nota, f"[{fuente}]{estado}", enlace) if p)
        return [cantidad, codigo, parte, fabricante, refs, valor, huella,
                "" if existencias is None else existencias, unitario, subtotal, pedido, compra, observacion]

    orden = lambda r: (re.sub(r"\d", "", r), int(re.sub(r"\D", "", r) or 0))
    # Una fila por código LCSC: valores distintos con la misma parte (p. ej. J4 y J5) se juntan
    por_codigo = {}
    for (valor, huella), refs in grupos.items():
        entrada = POR_HUELLA.get((valor, huella)) or PARTES.get(valor)
        if entrada is None:
            raise SystemExit(f"Sin código LCSC para {valor} ({huella})")
        codigo, nota = entrada
        g = por_codigo.setdefault(codigo, dict(refs=[], valores=[], huella=huella, nota=nota))
        g["refs"] += refs
        g["valores"].append(valor)
    filas = []
    for codigo, g in sorted(por_codigo.items(), key=lambda kv: orden(sorted(kv[1]["refs"], key=orden)[0])):
        refs = sorted(g["refs"], key=orden)
        valores = ", ".join(sorted(set(g["valores"])))
        filas.append(fila_lcsc(codigo, len(refs), ", ".join(refs), valores, g["huella"], g["nota"]))
    faltan = [f"{f[1]} ({f[7]} < {f[10]})" for f in filas if f[7] == "" or f[7] < f[10]]
    por_placa = sum(float(f[9]) for f in filas if f[9])
    con_minimos = sum(float(f[11]) for f in filas if f[11])
    os.makedirs(os.path.dirname(CSV), exist_ok=True)
    # Encabezados en inglés: son los que la herramienta de BOM de LCSC reconoce sola al subir el archivo
    with open(CSV, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["Quantity", "LCSC Part Number", "Manufacture Part Number", "Manufacturer", "Designator", "Value",
                    "Footprint", "Stock", "Unit Price (USD)", "Subtotal (USD)", "LCSC Min. Order", "Order Cost (USD)", "Nota"])
        w.writerows(filas)
    for f in filas:
        print(f"{f[1]:10} {f[2][:24]:24} x{f[0]:<3} mín.{f[10]:<4} {f[8] or '—':>7} {f[9] or '—':>6} USD  existencias {f[7]}")
    print(f"{len(filas)} líneas, {sum(f[0] for f in filas)} componentes por placa.")
    print(f"Costo de una placa: {por_placa:.2f} USD. Pedido respetando los mínimos de LCSC: {con_minimos:.2f} USD, sin envío.")
    if faltan:
        print("SIN EXISTENCIAS SUFICIENTES:", ", ".join(faltan))
    print(f"Escrito {os.path.relpath(CSV)}")


if __name__ == "__main__":
    main()
