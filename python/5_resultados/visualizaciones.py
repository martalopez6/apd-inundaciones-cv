"""
Visualizaciones del proyecto: centros vulnerables ante inundaciones (C. Valenciana).

Genera dos ficheros en la carpeta visualizaciones/:
  - mapa_centros.html     -> mapa interactivo (Folium)
  - grafico_resumen.html  -> panel con cifras clave y 4 gráficos interactivos (Plotly)

Ejecutar desde cualquier carpeta:
    python python/5_resultados/visualizaciones.py
"""

import html
import re
from pathlib import Path

import folium
import pandas as pd
import plotly.graph_objects as go
from folium.plugins import FeatureGroupSubGroup, Fullscreen, HeatMap, MarkerCluster

# ============================================================
# 1. RUTAS
# ============================================================

BASE_DIR = Path(__file__).resolve().parent.parent.parent
CSV_PATH = BASE_DIR / "datos" / "finales" / "centros_indice.csv"
OUTPUT_DIR = BASE_DIR / "visualizaciones"
OUTPUT_DIR.mkdir(exist_ok=True)

# ============================================================
# 2. ESTILO (colores y tipografías)
# ============================================================

FONDO = "#FBF6F1"          # beige muy claro (fondo general)
TARJETA = "#FFFFFF"        # fondo de las tarjetas
BEIGE = "#EADBC8"          # beige medio (bordes, detalles)
TEXTO = "#4A3540"          # ciruela oscuro (texto principal)
TEXTO_SUAVE = "#8C7480"    # texto secundario
REJILLA = "#F0E6DD"        # líneas de la rejilla de los gráficos

FUENTE_TITULOS = "Playfair Display, Georgia, serif"
FUENTE_TEXTO = "DM Sans, Helvetica, Arial, sans-serif"
GOOGLE_FONTS = (
    '<link rel="preconnect" href="https://fonts.googleapis.com">'
    '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
    '<link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;700'
    '&family=Playfair+Display:ital,wght@0,600;1,500&display=swap" rel="stylesheet">'
)

# Colores por categoría
COLOR_CATEGORIA = {
    "educativo": "#D9668C",    # rosa
    "asistencial": "#C8964F",  # beige tostado / camel
    "sanitario": "#8A5AA0",    # malva
}
ORDEN_CATEGORIAS = ["educativo", "asistencial", "sanitario"]
ORDEN_PROVINCIAS = ["Valencia", "Alicante", "Castellón"]

# Escala del índice: de beige a frambuesa (más oscuro = más prioridad)
TRAMOS_INDICE = [
    # (mínimo, máximo, color, etiqueta)
    (0, 0, "#D8CCC2", "0 · fuera de zona inundable"),
    (1, 5, "#F2C3CE", "1–5 · prioridad baja"),
    (6, 8, "#E07FA0", "6–8 · prioridad media"),
    (9, 12, "#A3365F", "9–12 · prioridad alta"),
]

# Colores de las 4 puntuaciones del índice (top 20)
COLOR_PUNTOS = {
    "puntos_vulnerabilidad": ("Vulnerabilidad", "#A3365F"),
    "puntos_capacidad": ("Capacidad", "#E99AB2"),
    "puntos_peligrosidad": ("Peligrosidad", "#8A5AA0"),
    "puntos_lluvia": ("Lluvia extrema", "#D2B48C"),
}


def color_indice(indice):
    for minimo, maximo, color, _ in TRAMOS_INDICE:
        if minimo <= indice <= maximo:
            return color
    return TRAMOS_INDICE[0][2]


SIGLAS = {"ei", "ceip", "ies", "cra", "cipfp", "cee", "cs", "csi", "ued", "cd", "cfpa"}


def texto_bonito(nombre):
    """Pasa un nombre en MAYÚSCULAS a formato título (Residencia Savia...)."""
    nombre = re.sub(r"\s+", " ", str(nombre)).strip()
    if nombre != nombre.upper():
        return nombre  # ya viene con mayúsculas y minúsculas
    minusculas = {"de", "del", "la", "las", "el", "los", "y", "i", "para", "en", "a", "con"}
    palabras = []
    for i, palabra in enumerate(nombre.lower().split(" ")):
        if re.fullmatch(r"(\w\.){2,}", palabra) or palabra in SIGLAS:  # P.M.D., CEIP, EI
            palabras.append(palabra.upper())
        elif i > 0 and palabra in minusculas:
            palabras.append(palabra)
        else:
            palabras.append(palabra[:1].upper() + palabra[1:] if palabra[:1] != '"'
                            else '"' + palabra[1:2].upper() + palabra[2:])
    return " ".join(palabras)


def numero_es(n):
    """1027 -> '1.027' (formato español)."""
    return f"{int(n):,}".replace(",", ".")


# ============================================================
# 3. CARGAR DATOS
# ============================================================

df = pd.read_csv(CSV_PATH, sep=";", dtype={"codigo_origen": str, "codigo_postal": str})
df = df.dropna(subset=["latitud", "longitud"])
for col in ["indice_prioridad", "posicion_ranking", "en_zona_inundable", "nivel_patricova",
            "puntos_vulnerabilidad", "puntos_capacidad", "puntos_peligrosidad", "puntos_lluvia"]:
    df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0).astype(int)
df["categoria"] = df["categoria"].str.lower()
df["nombre_bonito"] = df["nombre"].map(texto_bonito)
df["municipio_bonito"] = df["municipio"].map(texto_bonito)
df["aproximado"] = df["precision_coord"].eq("municipio")

en_zona = df[df["en_zona_inundable"] == 1].copy()

print("Centros cargados:", len(df))
print("Centros en zona inundable:", len(en_zona))


# ============================================================
# 4. MAPA INTERACTIVO (Folium)
# ============================================================

mapa = folium.Map(location=[39.35, -0.45], zoom_start=8, tiles=None, control_scale=True)

folium.TileLayer(
    tiles="https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}",
    attr="Tiles © Esri", name="Mapa claro", max_zoom=16, control=True,
).add_to(mapa)
folium.TileLayer(
    tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}",
    attr="Tiles © Esri", name="Mapa callejero", control=True, show=False,
).add_to(mapa)
folium.TileLayer(
    tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
    attr="Tiles © Esri", name="Satélite", control=True, show=False,
).add_to(mapa)

# Las burbujas de los grupos toman el color del centro MÁS prioritario que contienen
ICONO_GRUPO = """
function(cluster) {
    var hijos = cluster.getAllChildMarkers();
    var maximo = 0;
    for (var i = 0; i < hijos.length; i++) {
        maximo = Math.max(maximo, hijos[i].options.indice || 0);
    }
    var clase = maximo >= 9 ? 'alta' : (maximo >= 6 ? 'media' : (maximo >= 1 ? 'baja' : 'cero'));
    var n = cluster.getChildCount();
    var tam = n < 20 ? 34 : (n < 100 ? 42 : 50);
    return L.divIcon({
        html: '<div><span>' + n + '</span></div>',
        className: 'grupo grupo-' + clase,
        iconSize: L.point(tam, tam)
    });
}
"""


def nuevo_grupo():
    return MarkerCluster(
        icon_create_function=ICONO_GRUPO,
        options={"disableClusteringAtZoom": 12, "showCoverageOnHover": False,
                 "spiderfyOnMaxZoom": True, "maxClusterRadius": 45},
    )


def barra_puntos(etiqueta, valor):
    """Mini barra 0-3 para el popup."""
    puntos = "".join(
        f'<i class="{"lleno" if k < valor else ""}"></i>' for k in range(3)
    )
    return f'<div class="fila-puntos"><span>{etiqueta}</span><b>{puntos}</b><em>{valor}/3</em></div>'


def popup_centro(c):
    nivel = f"nivel {c['nivel_patricova']}" if c["nivel_patricova"] > 0 else "fuera de zona"
    distancia = "" if pd.isna(c["distancia_km"]) else f" · a {float(c['distancia_km']):.1f} km"
    aviso = ('<div class="aviso">Ubicación aproximada (centro del municipio)</div>'
             if c["aproximado"] else "")
    return f"""
    <div class="ficha">
      <div class="ficha-cat" style="color:{COLOR_CATEGORIA.get(c['categoria'], TEXTO)}">
        {html.escape(c['categoria'].capitalize())}</div>
      <div class="ficha-nombre">{html.escape(c['nombre_bonito'])}</div>
      <div class="ficha-lugar">{html.escape(str(c['tipo']).capitalize())}<br>
        {html.escape(c['municipio_bonito'])} · {html.escape(str(c['provincia']))}</div>
      <div class="ficha-indice" style="background:{color_indice(c['indice_prioridad'])};color:{'#FFFFFF' if c['indice_prioridad'] >= 9 else TEXTO}">
        <span>Índice <b>{c['indice_prioridad']}</b>/12</span>
        <span>Puesto <b>#{c['posicion_ranking']}</b></span>
      </div>
      {barra_puntos('Vulnerabilidad', c['puntos_vulnerabilidad'])}
      {barra_puntos('Capacidad', c['puntos_capacidad'])}
      {barra_puntos('Peligrosidad', c['puntos_peligrosidad'])}
      {barra_puntos('Lluvia extrema', c['puntos_lluvia'])}
      <div class="ficha-pie">
        PATRICOVA: {nivel}<br>
        Estación AEMET: {html.escape(str(c['estacion_nombre']).title())}{distancia}
      </div>
      {aviso}
    </div>"""


# Un único agrupador para todos los puntos (así las burbujas no se solapan)
# y, colgando de él, una capa por categoría + una con los centros fuera de zona.
agrupador = nuevo_grupo()
agrupador.control = False
mapa.add_child(agrupador)

capas = {}
for cat in ORDEN_CATEGORIAS:
    n = (en_zona["categoria"] == cat).sum()
    capas[cat] = FeatureGroupSubGroup(
        agrupador,
        name=f'<span class="punto-capa" style="background:{COLOR_CATEGORIA[cat]}"></span>'
             f'{cat.capitalize()} en zona inundable ({numero_es(n)})')

n_fuera = (df["en_zona_inundable"] == 0).sum()
capa_fuera = FeatureGroupSubGroup(
    agrupador,
    name=f'<span class="punto-capa" style="background:#D8CCC2"></span>'
         f'Centros fuera de zona ({numero_es(n_fuera)})',
    show=False)

# Se añaden de menor a mayor índice para que los importantes queden encima
for _, c in df.sort_values("indice_prioridad").iterrows():
    indice = c["indice_prioridad"]
    marcador = folium.CircleMarker(
        location=[c["latitud"], c["longitud"]],
        radius=3 if indice == 0 else 4 + indice * 0.55,
        color=TEXTO if c["aproximado"] else "#FFFFFF",
        weight=1.5 if c["aproximado"] else 1.2,
        dash_array="3 3" if c["aproximado"] else None,
        fill=True,
        fill_color=color_indice(indice),
        fill_opacity=0.92,
        indice=int(indice),
        tooltip=f"{c['nombre_bonito']} · índice {indice}",
        popup=folium.Popup(re.sub(r"\s+", " ", popup_centro(c)), max_width=320),
    )
    if c["en_zona_inundable"] == 1 and c["categoria"] in capas:
        marcador.add_to(capas[c["categoria"]])
    else:
        marcador.add_to(capa_fuera)

for cat in ORDEN_CATEGORIAS:
    capas[cat].add_to(mapa)
capa_fuera.add_to(mapa)

# Mapa de calor del riesgo (peso = índice), apagado al inicio
capa_calor = folium.FeatureGroup(
    name='<span class="punto-capa calor"></span>Mapa de calor de la prioridad', show=False)
HeatMap(
    en_zona[["latitud", "longitud", "indice_prioridad"]].values.tolist(),
    radius=18, blur=22, min_opacity=0.25, max_zoom=11,
    gradient={0.2: "#F6E3D3", 0.45: "#F2C3CE", 0.7: "#E07FA0", 1.0: "#A3365F"},
).add_to(capa_calor)
capa_calor.add_to(mapa)

folium.LayerControl(collapsed=False, position="topright").add_to(mapa)
Fullscreen(position="topleft", title="Pantalla completa", title_cancel="Salir").add_to(mapa)

# Título, leyenda y estilos del mapa
top1 = df.sort_values("posicion_ranking").iloc[0]
leyenda_tramos = "".join(
    f'<div class="ley-fila"><span class="ley-punto" style="background:{color}"></span>{etiqueta}</div>'
    for _, _, color, etiqueta in TRAMOS_INDICE
)
cabecera_mapa = f"""
{GOOGLE_FONTS}
<style>
  .leaflet-container {{ font-family: {FUENTE_TEXTO}; background: {FONDO}; }}
  .cabecera {{
    position: fixed; top: 14px; left: 60px; z-index: 9999; max-width: 380px;
    background: rgba(255,255,255,.94); border: 1px solid {BEIGE}; border-radius: 18px;
    padding: 16px 20px; box-shadow: 0 8px 24px rgba(163,54,95,.10); color: {TEXTO};
  }}
  .cabecera .ante {{ font-size: 11px; letter-spacing: .14em; text-transform: uppercase; color: #C26A8A; font-weight: 700; }}
  .cabecera h1 {{ font-family: {FUENTE_TITULOS}; font-size: 22px; line-height: 1.2; margin: 6px 0 8px; font-weight: 600; }}
  .cabecera h1 em {{ font-style: italic; font-weight: 500; color: #A3365F; }}
  .cabecera p {{ margin: 0; font-size: 13px; color: {TEXTO_SUAVE}; line-height: 1.45; }}
  .cabecera p b {{ color: {TEXTO}; }}
  .leyenda {{
    position: fixed; bottom: 48px; left: 14px; z-index: 9999;
    background: rgba(255,255,255,.95); border: 1px solid {BEIGE}; border-radius: 16px;
    padding: 14px 18px; font-size: 12.5px; color: {TEXTO}; box-shadow: 0 8px 24px rgba(163,54,95,.10);
  }}
  .leyenda h4 {{ font-family: {FUENTE_TITULOS}; font-size: 15px; margin: 0 0 8px; font-weight: 600; }}
  .ley-fila {{ display: flex; align-items: center; gap: 8px; margin: 4px 0; }}
  .ley-punto {{ width: 12px; height: 12px; border-radius: 50%; border: 1px solid #fff; box-shadow: 0 0 0 1px {BEIGE}; }}
  .ley-aprox {{ width: 12px; height: 12px; border-radius: 50%; border: 1.5px dashed {TEXTO}; }}
  .ley-nota {{ margin-top: 8px; padding-top: 8px; border-top: 1px solid {REJILLA}; color: {TEXTO_SUAVE}; font-size: 11.5px; }}

  .leaflet-control-layers {{ border: 1px solid {BEIGE} !important; border-radius: 16px !important;
    box-shadow: 0 8px 24px rgba(163,54,95,.10) !important; padding: 10px 14px !important;
    font-family: {FUENTE_TEXTO}; color: {TEXTO}; font-size: 12.5px; }}
  .leaflet-control-layers label {{ margin: 3px 0; }}
  .leaflet-control-layers input {{ accent-color: #A3365F; }}
  .punto-capa {{ display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin: 0 6px 0 2px; vertical-align: middle; }}
  .punto-capa.calor {{ background: linear-gradient(90deg, #F6E3D3, #E07FA0, #A3365F); width: 18px; border-radius: 6px; }}

  .grupo div {{ width: 100%; height: 100%; border-radius: 50%; display: flex; align-items: center;
    justify-content: center; font-weight: 700; font-size: 12px; border: 3px solid rgba(255,255,255,.85);
    box-shadow: 0 3px 10px rgba(74,53,64,.18); box-sizing: border-box; }}
  .grupo-alta div  {{ background: #A3365F; color: #fff; }}
  .grupo-media div {{ background: #E07FA0; color: #fff; }}
  .grupo-baja div  {{ background: #F2C3CE; color: {TEXTO}; }}
  .grupo-cero div  {{ background: #E8DED5; color: {TEXTO}; }}

  .leaflet-popup-content-wrapper {{ border-radius: 18px; box-shadow: 0 10px 30px rgba(74,53,64,.18); }}
  .leaflet-popup-content {{ margin: 16px 18px; }}
  .ficha {{ font-family: {FUENTE_TEXTO}; color: {TEXTO}; width: 260px; }}
  .ficha-cat {{ font-size: 10.5px; letter-spacing: .14em; text-transform: uppercase; font-weight: 700; }}
  .ficha-nombre {{ font-family: {FUENTE_TITULOS}; font-size: 17px; line-height: 1.25; margin: 4px 0 4px; font-weight: 600; }}
  .ficha-lugar {{ font-size: 12px; color: {TEXTO_SUAVE}; line-height: 1.4; }}
  .ficha-indice {{ display: flex; justify-content: space-between; border-radius: 12px; padding: 8px 12px;
    margin: 10px 0; font-size: 12.5px; }}
  .ficha-indice b {{ font-size: 15px; }}
  .fila-puntos {{ display: grid; grid-template-columns: 1fr auto 34px; align-items: center; gap: 8px; font-size: 12px; margin: 5px 0; }}
  .fila-puntos b {{ display: flex; gap: 3px; }}
  .fila-puntos i {{ width: 22px; height: 7px; border-radius: 4px; background: {REJILLA}; display: block; }}
  .fila-puntos i.lleno {{ background: #D9668C; }}
  .fila-puntos em {{ font-style: normal; color: {TEXTO_SUAVE}; text-align: right; }}
  .ficha-pie {{ margin-top: 10px; padding-top: 8px; border-top: 1px solid {REJILLA}; font-size: 11.5px; color: {TEXTO_SUAVE}; line-height: 1.5; }}
  .aviso {{ margin-top: 8px; background: #FBEFF2; border-radius: 10px; padding: 6px 10px; font-size: 11.5px; color: #A3365F; }}
  .leaflet-tooltip {{ font-family: {FUENTE_TEXTO}; border-radius: 10px; border: 1px solid {BEIGE}; color: {TEXTO}; }}
</style>

<div class="cabecera">
  <div class="ante">Comunitat Valenciana · APD</div>
  <h1>Centros vulnerables <em>ante inundaciones</em></h1>
  <p><b>{numero_es(len(en_zona))}</b> de {numero_es(len(df))} centros están en zona inundable.
     Pulsa un punto para ver su ficha; el tamaño y el color indican su prioridad.
     Nº 1: <b>{html.escape(top1['nombre_bonito'])}</b> ({html.escape(top1['municipio_bonito'])}).</p>
</div>

<div class="leyenda">
  <h4>Índice de prioridad</h4>
  {leyenda_tramos}
  <div class="ley-fila" style="margin-top:8px"><span class="ley-aprox"></span>Ubicación aproximada</div>
  <div class="ley-nota">Las burbujas agrupan centros y toman<br>el color del más prioritario.</div>
</div>
"""
mapa.get_root().html.add_child(folium.Element(cabecera_mapa))

ruta_mapa = OUTPUT_DIR / "mapa_centros.html"
mapa.save(ruta_mapa)
print("Mapa guardado en:", ruta_mapa)


# ============================================================
# 5. PANEL DE GRÁFICOS (Plotly)
# ============================================================

def estilo_grafico(fig, alto):
    """Aplica el estilo común (fuentes, colores, márgenes) a un gráfico."""
    fig.update_layout(
        height=alto,
        paper_bgcolor=TARJETA,
        plot_bgcolor=TARJETA,
        font=dict(family=FUENTE_TEXTO, size=13, color=TEXTO),
        hoverlabel=dict(bgcolor="#FFFFFF", bordercolor=BEIGE,
                        font=dict(family=FUENTE_TEXTO, size=13, color=TEXTO)),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0,
                    font=dict(size=12.5), title_text=""),
        margin=dict(l=10, r=20, t=40, b=10),
    )
    fig.update_xaxes(gridcolor=REJILLA, zerolinecolor=BEIGE, linecolor=BEIGE, tickcolor=BEIGE)
    fig.update_yaxes(gridcolor=REJILLA, zerolinecolor=BEIGE, linecolor=BEIGE, tickcolor=BEIGE)
    return fig


# ---------- 5.1 Barras por provincia con filtro ----------

filtros = {
    "Todos los centros en zona": en_zona,
    "Solo peligrosidad alta (niveles 1–2)": en_zona[en_zona["nivel_patricova"] <= 2],
    "Solo prioridad alta (índice ≥ 9)": en_zona[en_zona["indice_prioridad"] >= 9],
}


def conteos(datos, cat):
    return [int(((datos["provincia"] == p) & (datos["categoria"] == cat)).sum())
            for p in ORDEN_PROVINCIAS]


fig_barras = go.Figure()
primero = list(filtros.values())[0]
for cat in ORDEN_CATEGORIAS:
    fig_barras.add_trace(go.Bar(
        x=ORDEN_PROVINCIAS, y=conteos(primero, cat), name=cat.capitalize(),
        marker=dict(color=COLOR_CATEGORIA[cat], line=dict(color=TARJETA, width=2)),
        hovertemplate=f"<b>%{{x}}</b><br>{cat.capitalize()}: %{{y}} centros<extra></extra>",
    ))
botones = []
for etiqueta, datos in filtros.items():
    totales = [int((datos["provincia"] == p).sum()) for p in ORDEN_PROVINCIAS]
    botones.append(dict(
        label=etiqueta, method="update",
        args=[{"y": [conteos(datos, cat) for cat in ORDEN_CATEGORIAS]},
              {"annotations": [dict(x=p, y=t, text=f"<b>{t}</b>", showarrow=False, yshift=12,
                                    font=dict(size=13, color=TEXTO))
                               for p, t in zip(ORDEN_PROVINCIAS, totales)]}],
    ))
fig_barras.update_layout(
    barmode="stack", bargap=0.45, barcornerradius=6,
    annotations=botones[0]["args"][1]["annotations"],
    updatemenus=[dict(type="dropdown", direction="down", x=0, xanchor="left", y=1.25, yanchor="top",
                      buttons=botones, showactive=True, bgcolor="#FBEFF2", bordercolor=BEIGE,
                      font=dict(size=12, color=TEXTO), pad=dict(r=6, t=4, b=4, l=6))],
)
estilo_grafico(fig_barras, 440)
fig_barras.update_layout(margin=dict(t=95), legend=dict(y=1.0, x=1, xanchor="right", traceorder="normal"))
fig_barras.update_yaxes(title_text="Número de centros")


# ---------- 5.2 Top 20 con el desglose del índice ----------

top20 = df.sort_values("posicion_ranking").head(20).copy()


def recorta(texto, n=40):
    return texto if len(texto) <= n else texto[: n - 1].rstrip() + "…"


top20["etiqueta"] = [
    f"{p}. {recorta(n)} <span style='color:{TEXTO_SUAVE}'>· {recorta(m, 16)}</span>"
    for p, n, m in zip(top20["posicion_ranking"], top20["nombre_bonito"], top20["municipio_bonito"])
]
fig_top = go.Figure()
for col, (nombre_p, color_p) in COLOR_PUNTOS.items():
    fig_top.add_trace(go.Bar(
        y=top20["etiqueta"], x=top20[col], orientation="h", name=nombre_p,
        marker=dict(color=color_p, line=dict(color=TARJETA, width=2)),
        customdata=top20[["nombre_bonito", "municipio_bonito", "categoria", "indice_prioridad"]].values,
        hovertemplate=("<b>%{customdata[0]}</b><br>%{customdata[1]} · %{customdata[2]}<br>"
                       f"{nombre_p}: <b>%{{x}}</b>/3 · Índice total: %{{customdata[3]}}/12<extra></extra>"),
    ))
for _, fila in top20.iterrows():
    fig_top.add_annotation(x=fila["indice_prioridad"], y=fila["etiqueta"], text=f"<b>{fila['indice_prioridad']}</b>",
                           showarrow=False, xanchor="left", xshift=6, font=dict(size=12, color=TEXTO))
fig_top.update_layout(barmode="stack", bargap=0.32, barcornerradius=4)
estilo_grafico(fig_top, 700)
fig_top.update_layout(legend=dict(traceorder="normal"))
fig_top.update_yaxes(autorange="reversed", showgrid=False, ticks="")
fig_top.update_xaxes(range=[0, 12.6], dtick=3, title_text="Índice de prioridad (0–12)")


# ---------- 5.3 Gráfico solar: provincia → categoría → peligrosidad ----------

def grupo_peligro(nivel):
    if nivel <= 2:
        return "Peligrosidad alta"
    if nivel <= 4:
        return "Peligrosidad media"
    return "Peligrosidad baja"


COLOR_PELIGRO = {"Peligrosidad alta": "#A3365F", "Peligrosidad media": "#E07FA0", "Peligrosidad baja": "#F2C3CE"}
COLOR_PROVINCIA = {"Valencia": "#E3D0BA", "Alicante": "#EADBC8", "Castellón": "#F1E6D8"}

en_zona["peligro"] = en_zona["nivel_patricova"].map(grupo_peligro)
ids, etiquetas, padres, valores, colores = [], [], [], [], []
for prov in ORDEN_PROVINCIAS:
    d_prov = en_zona[en_zona["provincia"] == prov]
    ids.append(prov); etiquetas.append(prov); padres.append(""); valores.append(len(d_prov))
    colores.append(COLOR_PROVINCIA[prov])
    for cat in ORDEN_CATEGORIAS:
        d_cat = d_prov[d_prov["categoria"] == cat]
        if d_cat.empty:
            continue
        id_cat = f"{prov}/{cat}"
        ids.append(id_cat); etiquetas.append(cat.capitalize()); padres.append(prov)
        valores.append(len(d_cat)); colores.append(COLOR_CATEGORIA[cat])
        for peligro in COLOR_PELIGRO:
            n = int((d_cat["peligro"] == peligro).sum())
            if n == 0:
                continue
            ids.append(f"{id_cat}/{peligro}"); etiquetas.append(peligro.replace("Peligrosidad ", "").capitalize())
            padres.append(id_cat); valores.append(n); colores.append(COLOR_PELIGRO[peligro])

fig_solar = go.Figure(go.Sunburst(
    ids=ids, labels=etiquetas, parents=padres, values=valores, branchvalues="total",
    marker=dict(colors=colores, line=dict(color=TARJETA, width=2)),
    insidetextfont=dict(family=FUENTE_TEXTO, size=13),
    hovertemplate="<b>%{label}</b><br>%{value} centros<br>%{percentParent:.0%} del nivel anterior<extra></extra>",
    insidetextorientation="horizontal", maxdepth=2,
))
estilo_grafico(fig_solar, 470)
fig_solar.update_layout(margin=dict(t=10, b=10, l=10, r=10))


# ---------- 5.4 Vista 3D: el riesgo en relieve ----------

fig_3d = go.Figure()
for minimo, maximo, color, etiqueta in TRAMOS_INDICE[1:]:
    d = en_zona[(en_zona["indice_prioridad"] >= minimo) & (en_zona["indice_prioridad"] <= maximo)]
    fig_3d.add_trace(go.Scatter3d(
        x=d["longitud"], y=d["latitud"], z=d["indice_prioridad"], mode="markers", name=etiqueta,
        marker=dict(size=3 + d["indice_prioridad"] * 0.45, color=color, opacity=0.9,
                    line=dict(color="#FFFFFF", width=0.5)),
        customdata=d[["nombre_bonito", "municipio_bonito", "categoria"]].values,
        hovertemplate="<b>%{customdata[0]}</b><br>%{customdata[1]} · %{customdata[2]}<br>Índice: %{z}/12<extra></extra>",
    ))
eje_3d = dict(backgroundcolor=FONDO, gridcolor=BEIGE, zerolinecolor=BEIGE, showspikes=False)
fig_3d.update_layout(scene=dict(
    xaxis=dict(title="Longitud", **eje_3d), yaxis=dict(title="Latitud", **eje_3d),
    zaxis=dict(title="Índice", range=[0, 12], dtick=3, **eje_3d),
    aspectmode="manual", aspectratio=dict(x=1.0, y=1.5, z=0.55),
    camera=dict(eye=dict(x=1.15, y=-0.95, z=0.55), center=dict(x=0, y=0, z=-0.12)),
))
estilo_grafico(fig_3d, 560)
fig_3d.update_layout(margin=dict(t=30, b=0, l=0, r=0), legend=dict(traceorder="normal"))


# ---------- 5.5 Montar la página ----------

config = {"displaylogo": False, "responsive": True,
          "modeBarButtonsToRemove": ["select2d", "lasso2d", "autoScale2d"],
          "toImageButtonOptions": {"format": "png", "scale": 2}}
html_barras = fig_barras.to_html(full_html=False, include_plotlyjs="cdn", config=config)
html_top = fig_top.to_html(full_html=False, include_plotlyjs=False, config=config)
html_solar = fig_solar.to_html(full_html=False, include_plotlyjs=False, config=config)
html_3d = fig_3d.to_html(full_html=False, include_plotlyjs=False, config=config)

n_total = len(df)
n_zona = len(en_zona)
n_peligro_alto = int((en_zona["nivel_patricova"] <= 2).sum())
n_prioridad_alta = int((en_zona["indice_prioridad"] >= 9).sum())
pct_zona = f"{n_zona / n_total * 100:.1f}".replace(".", ",")

pagina = f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Centros vulnerables ante inundaciones · Panel</title>
{GOOGLE_FONTS}
<style>
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; background: {FONDO}; color: {TEXTO}; font-family: {FUENTE_TEXTO};
         background-image: radial-gradient(circle at 10% 0%, #F9E4EA 0, transparent 40%),
                           radial-gradient(circle at 95% 10%, #F3E7DA 0, transparent 35%); }}
  .contenedor {{ max-width: 1180px; margin: 0 auto; padding: 48px 28px 60px; }}
  .ante {{ font-size: 12px; letter-spacing: .18em; text-transform: uppercase; color: #C26A8A; font-weight: 700; }}
  h1 {{ font-family: {FUENTE_TITULOS}; font-weight: 600; font-size: 44px; line-height: 1.1; margin: 10px 0 12px; }}
  h1 em {{ font-style: italic; font-weight: 500; color: #A3365F; }}
  .intro {{ max-width: 720px; color: {TEXTO_SUAVE}; font-size: 16px; line-height: 1.6; margin: 0 0 32px; }}
  .cifras {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-bottom: 26px; }}
  .cifra {{ background: {TARJETA}; border: 1px solid {BEIGE}; border-radius: 20px; padding: 20px 22px;
           box-shadow: 0 8px 24px rgba(163,54,95,.06); }}
  .cifra .num {{ font-family: {FUENTE_TITULOS}; font-size: 38px; font-weight: 600; line-height: 1; }}
  .cifra .num small {{ font-family: {FUENTE_TEXTO}; font-size: 15px; color: {TEXTO_SUAVE}; font-weight: 500; margin-left: 4px; }}
  .cifra .txt {{ margin-top: 8px; font-size: 13.5px; color: {TEXTO_SUAVE}; line-height: 1.4; }}
  .cifra.destacada {{ background: linear-gradient(135deg, #FBEFF2, #F7E9E0); }}
  .cifra.destacada .num {{ color: #A3365F; }}
  .rejilla {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }}
  .tarjeta {{ background: {TARJETA}; border: 1px solid {BEIGE}; border-radius: 22px; padding: 24px 24px 14px;
             box-shadow: 0 8px 24px rgba(163,54,95,.06); margin-bottom: 20px; min-width: 0; }}
  .tarjeta h2 {{ font-family: {FUENTE_TITULOS}; font-size: 24px; font-weight: 600; margin: 0 0 4px; }}
  .tarjeta h2 em {{ font-style: italic; font-weight: 500; color: #A3365F; }}
  .tarjeta p {{ margin: 0 0 8px; color: {TEXTO_SUAVE}; font-size: 14px; line-height: 1.5; }}
  .pista {{ display: inline-block; background: #FBEFF2; color: #A3365F; border-radius: 999px;
           padding: 3px 12px; font-size: 12px; font-weight: 500; margin-bottom: 6px; }}
  footer {{ margin-top: 24px; color: {TEXTO_SUAVE}; font-size: 12.5px; line-height: 1.6; border-top: 1px solid {BEIGE}; padding-top: 16px; }}
  @media (max-width: 900px) {{ .cifras {{ grid-template-columns: 1fr 1fr; }} .rejilla {{ grid-template-columns: 1fr; }} h1 {{ font-size: 34px; }} }}
</style>
</head>
<body>
<div class="contenedor">
  <div class="ante">Comunitat Valenciana · Proyecto APD</div>
  <h1>Centros vulnerables <em>ante inundaciones</em></h1>
  <p class="intro">Colegios, residencias, centros de día y centros sanitarios cruzados con las zonas
     inundables del PATRICOVA y las lluvias extremas de AEMET. Cada centro tiene un índice de
     prioridad de 0 a 12: cuanto más alto, antes debería revisarse.</p>

  <div class="cifras">
    <div class="cifra"><div class="num">{numero_es(n_total)}</div><div class="txt">centros analizados</div></div>
    <div class="cifra destacada"><div class="num">{numero_es(n_zona)}<small>{pct_zona} %</small></div>
      <div class="txt">están en zona inundable</div></div>
    <div class="cifra"><div class="num">{n_peligro_alto}</div><div class="txt">en peligrosidad alta (PATRICOVA 1–2)</div></div>
    <div class="cifra"><div class="num">{n_prioridad_alta}</div><div class="txt">con prioridad alta (índice 9 o más)</div></div>
  </div>

  <div class="rejilla">
    <div class="tarjeta">
      <h2>¿Dónde <em>están</em>?</h2>
      <p>Centros en zona inundable por provincia y tipo.</p>
      <span class="pista">Usa el desplegable para filtrar · pulsa la leyenda para ocultar un tipo</span>
      {html_barras}
    </div>
    <div class="tarjeta">
      <h2>De lo general <em>a lo concreto</em></h2>
      <p>Provincia → tipo de centro → nivel de peligrosidad (alta = PATRICOVA 1–2, media = 3–4, baja = 5–7).</p>
      <span class="pista">Pulsa un sector para entrar · pulsa el centro para volver</span>
      {html_solar}
    </div>
  </div>

  <div class="tarjeta">
    <h2>Los 20 centros <em>más prioritarios</em></h2>
    <p>Cada barra muestra de qué se compone su índice: las cuatro puntuaciones (0–3 cada una) se suman.
       Con empate, decide la peligrosidad, luego la vulnerabilidad y la capacidad.</p>
    <span class="pista">Pasa el ratón por una barra para ver el detalle</span>
    {html_top}
  </div>

  <div class="tarjeta">
    <h2>El riesgo <em>en relieve</em></h2>
    <p>Los {numero_es(n_zona)} centros en zona inundable situados sobre el mapa: la altura es su índice de prioridad.
       Se ven de un vistazo los focos de la Vega Baja, la Ribera y el litoral.</p>
    <span class="pista">Arrastra para girar · rueda para acercar · doble clic para volver</span>
    {html_3d}
  </div>

  <footer>Fuentes: Conselleria de Educación (centros docentes), Conselleria de Servicios Sociales (centros
    inclusivos), Ministerio de Sanidad (hospitales y SIAP), PATRICOVA (zonas inundables) y AEMET
    (lluvia diaria 2009–2025). Elaboración propia.</footer>
</div>
</body>
</html>"""

ruta_grafico = OUTPUT_DIR / "grafico_resumen.html"
ruta_grafico.write_text(pagina, encoding="utf-8")
print("Panel guardado en:", ruta_grafico)


# ============================================================
# 6. COMPROBACIONES
# ============================================================

print("\nCOMPROBACIÓN DE CENTROS INUNDABLES")
print("Total:", n_zona)
print("Por categoría:", en_zona["categoria"].value_counts().reindex(ORDEN_CATEGORIAS).to_dict())
print("Por provincia:", en_zona["provincia"].value_counts().reindex(ORDEN_PROVINCIAS).to_dict())
print("Primer centro del ranking:", top1["nombre"], "· índice", top1["indice_prioridad"])
