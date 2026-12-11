"""
Ejecuta las consultas de sql/consultas.sql sobre MySQL y genera un PDF con los resultados.

Salida: datos/finales/consultas_sql/resultado_consultas.pdf

Necesita:  pip install pymysql reportlab
Ejecutar:  python python/5_resultados/informe_consultas.py
"""

import os
import re
from datetime import date
from pathlib import Path

import pymysql
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer,
                                Table, TableStyle)

RAIZ = Path(__file__).resolve().parents[2]
FICHERO_SQL = RAIZ / "sql" / "consultas.sql"
SALIDA = RAIZ / "datos" / "finales" / "consultas_sql" / "resultado_consultas.pdf"

CONEXION = dict(host="localhost", user="apd", password="apd2026",
                database="almacen_inundaciones", charset="utf8mb4")

# Colores del PDF
FRAMBUESA = colors.HexColor("#A3365F")
ROSA = colors.HexColor("#F2C3CE")
ROSA_SUAVE = colors.HexColor("#FBEFF2")
BEIGE = colors.HexColor("#EADBC8")
FONDO = colors.HexColor("#FBF6F1")
TEXTO = colors.HexColor("#4A3540")
SUAVE = colors.HexColor("#8C7480")


def registrar_fuentes():
    """Usa DejaVu si está instalada (Ubuntu la trae); si no, Helvetica/Times."""
    carpeta = "/usr/share/fonts/truetype/dejavu/"
    try:
        pdfmetrics.registerFont(TTFont("Texto", carpeta + "DejaVuSans.ttf"))
        pdfmetrics.registerFont(TTFont("Texto-Negrita", carpeta + "DejaVuSans-Bold.ttf"))
        pdfmetrics.registerFont(TTFont("Titulo", carpeta + "DejaVuSerif-Bold.ttf"))
        pdfmetrics.registerFont(TTFont("Titulo-Cursiva", carpeta + "DejaVuSerif-Italic.ttf"))
        pdfmetrics.registerFont(TTFont("Mono", carpeta + "DejaVuSansMono.ttf"))
        return "Texto", "Texto-Negrita", "Titulo", "Titulo-Cursiva", "Mono"
    except Exception:
        return "Helvetica", "Helvetica-Bold", "Times-Bold", "Times-Italic", "Courier"


TXT, TXT_B, TIT, TIT_I, MONO = registrar_fuentes()

E_ANTE = ParagraphStyle("ante", fontName=TXT_B, fontSize=8.5, textColor=colors.HexColor("#C26A8A"),
                        spaceAfter=4)
E_TITULO = ParagraphStyle("titulo", fontName=TIT, fontSize=26, leading=30, textColor=TEXTO, spaceAfter=6)
E_SUB = ParagraphStyle("sub", fontName=TIT_I, fontSize=13, leading=17, textColor=FRAMBUESA, spaceAfter=14)
E_H2 = ParagraphStyle("h2", fontName=TIT, fontSize=16, leading=20, textColor=TEXTO, spaceBefore=4, spaceAfter=2)
E_PREG = ParagraphStyle("preg", fontName=TIT_I, fontSize=11, leading=14, textColor=FRAMBUESA, spaceAfter=8)
E_NORMAL = ParagraphStyle("normal", fontName=TXT, fontSize=9.5, leading=13.5, textColor=TEXTO)
E_NOTA = ParagraphStyle("nota", fontName=TXT, fontSize=8.5, leading=12, textColor=SUAVE)
E_CELDA = ParagraphStyle("celda", fontName=TXT, fontSize=8, leading=10, textColor=TEXTO, alignment=TA_LEFT)
E_CABECERA = ParagraphStyle("cab", fontName=TXT_B, fontSize=8, leading=10, textColor=TEXTO)
E_SQL = ParagraphStyle("sql", fontName=MONO, fontSize=7.2, leading=9.2, textColor=TEXTO)

# Nombres bonitos para las columnas
NOMBRES = {
    "puesto": "Puesto", "centro": "Centro", "categoria": "Categoría", "municipio": "Municipio",
    "provincia": "Provincia", "indice": "Índice", "p_vuln": "Vuln.", "p_cap": "Cap.", "p_pelig": "Pelig.",
    "p_lluvia": "Lluvia", "comarca": "Comarca", "centros_en_zona": "Centros en zona",
    "prioridad_alta": "Prioridad alta (≥9)", "tipo": "Tipo de centro",
    "en_peligrosidad_alta": "En peligrosidad alta", "indice_medio": "Índice medio",
    "poblacion": "Población", "centros_prioridad_alta": "Centros prioridad alta",
    "por_10000_habitantes": "Por 10.000 hab.", "wikidata": "Wikidata",
    "nivel_patricova": "PATRICOVA", "frecuencia": "Frecuencia", "calado": "Calado",
    "estacion_aemet": "Estación AEMET", "distancia_km": "Distancia (km)",
    "dias_100mm_por_anyo": "Días ≥100 mm/año", "peligrosidad": "Peligrosidad", "centros": "Centros",
    "plazas_o_camas": "Plazas o camas", "centros_sin_dato_capacidad": "Sin dato de capacidad",
}

def miles(n):
    """5069 -> '5.069'."""
    return f"{int(n):,}".replace(",", ".")


# Lo que cuenta cada consulta (se completa con números de los resultados)
CONCLUSIONES = {
    1: lambda f: (f"El primer puesto es <b>{f[0][1]}</b> ({f[0][3]}), con índice {f[0][5]} de 12. "
                  "En los primeros puestos dominan las residencias y los centros de la Vega Baja "
                  "y la Ribera Alta."),
    2: lambda f: (f"En total hay <b>{f[-1][2]}</b> centros en zona inundable y <b>{f[-1][3]}</b> con prioridad alta. "
                  "Las comarcas con más centros afectados son las de los grandes ríos: "
                  "el Segura (Vega Baja) y el Júcar (Ribera Alta)."),
    3: lambda f: (f"El tipo con más centros en peligrosidad alta es <b>{f[0][1].lower()}</b> "
                  f"({f[0][2]} centros). Los colegios son muchos, pero los centros con índice medio más alto "
                  "son las residencias, porque su vulnerabilidad es máxima."),
    4: lambda f: (f"<b>{f[0][0]}</b> es el municipio con más centros de prioridad alta ({f[0][3]}). "
                  "En proporción a su población destacan municipios pequeños de la Vega Baja como Catral."),
    5: lambda f: (f"<b>{len(f)}</b> centros tienen a la vez la máxima puntuación de peligrosidad y de lluvia "
                  "extrema. La mayoría están en Alzira y Carcaixent, junto al Júcar."),
    6: lambda f: (f"En zona inundable hay <b>{sum(r[2] for r in f)}</b> residencias, viviendas tuteladas y hospitales, "
                  f"con unas <b>{miles(sum(r[3] or 0 for r in f))}</b> plazas o camas en total: una estimación de las "
                  "personas que habría que evacuar."),
}


def pregunta(lineas):
    """Se queda con la pregunta (hasta el '?'); el resto son notas técnicas."""
    elegidas = []
    for linea in lineas:
        elegidas.append(linea)
        if linea.endswith("?"):
            break
    return " ".join(elegidas)


def leer_consultas():
    """Separa consultas.sql en bloques: número, título, pregunta y SQL."""
    texto = FICHERO_SQL.read_text(encoding="utf-8")
    bloques = re.split(r"\n-- -{20,}\n(?=-- \d+\.)", texto)[1:]
    consultas = []
    for bloque in bloques:
        lineas = bloque.split("\n")
        cabecera = re.match(r"-- (\d+)\. (.+)", lineas[0])
        comentario, sql = [], []
        for linea in lineas[1:]:
            if linea.startswith("-- ---"):
                continue
            if linea.startswith("--") and not sql:
                comentario.append(linea[2:].strip())
            elif linea.strip():
                sql.append(linea)
        consultas.append({
            "n": int(cabecera.group(1)),
            "titulo": cabecera.group(2).strip().capitalize(),
            "pregunta": pregunta(comentario),
            "sql": "\n".join(sql).strip().rstrip(";"),
        })
    return consultas


def pregunta_corta(texto):
    return re.sub(r"\s*\(.*?\)", "", texto)


def celda(valor):
    if valor is None:
        return Paragraph("—", E_CELDA)
    if isinstance(valor, float) or type(valor).__name__ == "Decimal":
        texto = f"{valor:,}".replace(",", "X").replace(".", ",").replace("X", ".")
    elif isinstance(valor, int):
        texto = f"{valor:,}".replace(",", ".") if valor >= 10000 else str(valor)
    else:
        texto = str(valor)
    texto = texto.replace("&", "&amp;").replace("<", "&lt;")
    if texto.startswith("https://www.wikidata.org/wiki/"):
        texto = f'<link href="{texto}" color="#A3365F">{texto.rsplit("/", 1)[1]}</link>'
    return Paragraph(texto, E_CELDA)


def tabla(columnas, filas, ancho_total):
    datos = [[Paragraph(NOMBRES.get(c, c), E_CABECERA) for c in columnas]]
    datos += [[celda(v) for v in fila] for fila in filas]

    # Columnas de texto largo más anchas
    pesos = []
    for i, c in enumerate(columnas):
        datos_largo = max([len(str(f[i])) for f in filas] + [1])
        cabecera = max(len(palabra) for palabra in NOMBRES.get(c, c).split())
        pesos.append(max(min(datos_largo, 42), cabecera + 2, 5))
    total = sum(pesos)
    anchos = [ancho_total * p / total for p in pesos]

    t = Table(datos, colWidths=anchos, repeatRows=1)
    estilo = [
        ("BACKGROUND", (0, 0), (-1, 0), ROSA),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("LINEBELOW", (0, 0), (-1, 0), 0.8, FRAMBUESA),
        ("LINEBELOW", (0, 1), (-1, -1), 0.3, BEIGE),
    ]
    for i in range(1, len(datos)):
        if i % 2 == 0:
            estilo.append(("BACKGROUND", (0, i), (-1, i), FONDO))
    # Filas de totales (consulta 2) resaltadas
    for i, fila in enumerate(filas, start=1):
        if any(isinstance(v, str) and v.startswith(("Total", "TOTAL")) for v in fila):
            estilo.append(("BACKGROUND", (0, i), (-1, i), ROSA_SUAVE))
            estilo.append(("FONTNAME", (0, i), (-1, i), TXT_B))
    t.setStyle(TableStyle(estilo))
    return t


def pie(canvas, doc):
    canvas.saveState()
    canvas.setFont(TXT, 7.5)
    canvas.setFillColor(SUAVE)
    canvas.drawString(1.6 * cm, 1.0 * cm, "Centros vulnerables ante inundaciones · Comunitat Valenciana · APD")
    canvas.drawRightString(doc.pagesize[0] - 1.6 * cm, 1.0 * cm, f"Página {doc.page}")
    canvas.setStrokeColor(BEIGE)
    canvas.line(1.6 * cm, 1.35 * cm, doc.pagesize[0] - 1.6 * cm, 1.35 * cm)
    canvas.restoreState()


def main():
    consultas = leer_consultas()
    conexion = pymysql.connect(**CONEXION)
    cursor = conexion.cursor()

    pagina = landscape(A4)
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(SALIDA), pagesize=pagina, leftMargin=1.6 * cm, rightMargin=1.6 * cm,
                            topMargin=1.4 * cm, bottomMargin=1.8 * cm,
                            title="Resultados de las consultas", author="Proyecto APD")
    ancho = pagina[0] - 3.2 * cm
    historia = []

    # Portada breve
    cursor.execute("SELECT COUNT(*), SUM(en_zona_inundable), SUM(indice_prioridad >= 9) FROM hecho_vulnerabilidad")
    total, en_zona, alta = cursor.fetchone()
    historia += [
        Paragraph("COMUNITAT VALENCIANA · PROYECTO APD", E_ANTE),
        Paragraph("Resultados de las consultas", E_TITULO),
        Paragraph("Centros vulnerables ante inundaciones", E_SUB),
        Paragraph(
            f"Este documento recoge las respuestas del almacén de datos (MySQL) a los seis casos de uso del "
            f"proyecto. El almacén contiene <b>{miles(total)}</b> centros, de los que <b>{miles(en_zona)}</b> están "
            f"en zona inundable y <b>{int(alta)}</b> tienen prioridad alta (índice 9 o más). "
            f"Generado el {date.today().strftime('%d/%m/%Y')}.", E_NORMAL),
        Spacer(1, 10),
        Paragraph("Cómo leer el índice: suma de cuatro puntuaciones de 0 a 3 (vulnerabilidad del centro, "
                  "capacidad, peligrosidad PATRICOVA y lluvia extrema AEMET). Máximo 12; vale 0 si el centro "
                  "está fuera de zona inundable.", E_NOTA),
        Spacer(1, 16),
        Paragraph("Contenido", E_H2),
        Spacer(1, 4),
    ]
    for c in consultas:
        historia.append(Paragraph(f"<b>{c['n']}. {c['titulo']}</b> — {pregunta_corta(c['pregunta'])}", E_NORMAL))
        historia.append(Spacer(1, 3))
    historia += [Spacer(1, 6), Paragraph("Anexo: el código SQL de cada consulta.", E_NOTA), PageBreak()]

    for i, c in enumerate(consultas):
        cursor.execute(c["sql"])
        columnas = [d[0] for d in cursor.description]
        filas = cursor.fetchall()
        bloque = [
            Paragraph(f"{c['n']}. {c['titulo']}", E_H2),
            Paragraph(c["pregunta"], E_PREG),
            tabla(columnas, filas, ancho),
            Spacer(1, 8),
        ]
        if c["n"] in CONCLUSIONES and filas:
            bloque.append(Paragraph("<b>Qué nos dice:</b> " + CONCLUSIONES[c["n"]](filas), E_NORMAL))
        historia.append(KeepTogether(bloque[:3]))
        historia += bloque[3:]
        if i < len(consultas) - 1:
            historia.append(PageBreak())

    # Anexo con el SQL
    historia += [PageBreak(), Paragraph("Anexo · SQL de cada consulta", E_H2), Spacer(1, 6)]
    for c in consultas:
        sql = c["sql"].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        sql = sql.replace("\n", "<br/>").replace("  ", "&nbsp;&nbsp;")
        historia.append(KeepTogether([
            Paragraph(f"{c['n']}. {c['titulo']}", E_CABECERA), Spacer(1, 3),
            Paragraph(sql, E_SQL), Spacer(1, 12)]))

    doc.build(historia, onFirstPage=pie, onLaterPages=pie)
    conexion.close()
    print("PDF guardado en:", SALIDA)


if __name__ == "__main__":
    main()
