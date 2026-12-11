"""
Descarga de Wikidata los 542 municipios de la Comunitat Valenciana.

Ejecuta la consulta sparql/wikidata_municipios.sparql contra el servicio público
de Wikidata y guarda el resultado limpio en:
    datos/intermedios/4_enlazado/1_municipios/municipios_cv_wikidata.csv
    (wikidata_id, cod_ine, nombre_es, nombre_ca, poblacion)

Ejecutar desde cualquier carpeta (necesita internet):
    python python/3_wikidata/wikidata_municipios.py
"""

from pathlib import Path

import pandas as pd
import requests

RAIZ = Path(__file__).resolve().parents[2]
CONSULTA = RAIZ / "sparql" / "wikidata_municipios.sparql"
SALIDA = RAIZ / "datos" / "intermedios" / "4_enlazado" / "1_municipios" / "municipios_cv_wikidata.csv"
ENDPOINT = "https://query.wikidata.org/sparql"

# 1. Lanzar la consulta (Wikidata pide identificarse con un User-Agent)
respuesta = requests.get(
    ENDPOINT,
    params={"query": CONSULTA.read_text(encoding="utf-8"), "format": "json"},
    headers={"User-Agent": "APD-inundaciones-CV/1.0 (proyecto universitario)"},
    timeout=120,
)
respuesta.raise_for_status()
filas = respuesta.json()["results"]["bindings"]


def valor(fila, campo):
    return fila[campo]["value"] if campo in fila else None


df = pd.DataFrame([{
    "wikidata_id": valor(f, "municipio").rsplit("/", 1)[-1],      # .../entity/Q618588 -> Q618588
    "cod_ine": valor(f, "ine")[:5].zfill(5),                      # quitar dígito de control si lo hay
    "nombre_es": valor(f, "nombre_es"),
    "nombre_ca": valor(f, "nombre_ca"),
    "poblacion": valor(f, "poblacion"),
    "directo": valor(f, "directo"),
} for f in filas])

# Si una ficha sale repetida (varias etiquetas), quedarse con una fila
df = df.drop_duplicates("wikidata_id")
df["poblacion"] = pd.to_numeric(df["poblacion"], errors="coerce").astype("Int64")
df["directo"] = pd.to_numeric(df["directo"], errors="coerce").fillna(0)

# Si dos fichas comparten código INE, quedarse con la que es directamente
# "municipio de España" y, si empatan, con la de más población
repetidos = df[df.duplicated("cod_ine", keep=False)].sort_values("cod_ine")
if not repetidos.empty:
    print("Códigos INE con varias fichas en Wikidata (se elige la primera de cada uno):")
    repetidos = repetidos.sort_values(["cod_ine", "directo", "poblacion"], ascending=[True, False, False])
    print(repetidos[["cod_ine", "wikidata_id", "nombre_es", "poblacion", "directo"]].to_string(index=False))
df = (df.sort_values(["cod_ine", "directo", "poblacion"], ascending=[True, False, False])
        .drop_duplicates("cod_ine")
        .drop(columns="directo")
        .reset_index(drop=True))

# 2. Comprobaciones
if len(df) != 542 and SALIDA.exists():
    # Decir qué municipios faltan o sobran respecto al fichero que ya tenemos
    anterior = pd.read_csv(SALIDA, dtype=str, encoding="utf-8-sig")
    faltan = anterior[~anterior["cod_ine"].isin(df["cod_ine"])]
    sobran = df[~df["cod_ine"].isin(anterior["cod_ine"])]
    print("Faltan:\n", faltan[["cod_ine", "wikidata_id", "nombre_es"]].to_string(index=False))
    print("Sobran:\n", sobran[["cod_ine", "wikidata_id", "nombre_es"]].to_string(index=False))
assert len(df) == 542, f"Se esperaban 542 municipios y hay {len(df)}"
assert df["cod_ine"].is_unique, "Hay códigos INE repetidos"
assert df["cod_ine"].str.fullmatch(r"(03|12|46)\d{3}").all(), "Hay códigos INE raros"

# Avisar si algún municipio cambia de ficha respecto al fichero que ya teníamos
if SALIDA.exists():
    anterior = pd.read_csv(SALIDA, dtype=str, encoding="utf-8-sig")
    cruce = anterior.merge(df, on="cod_ine", suffixes=("_antes", "_ahora"))
    cambios = cruce[cruce["wikidata_id_antes"] != cruce["wikidata_id_ahora"]]
    print("Municipios que cambian de ficha de Wikidata:", len(cambios))
    if len(cambios):
        print(cambios[["cod_ine", "nombre_es_ahora", "wikidata_id_antes", "wikidata_id_ahora"]].to_string(index=False))

# 3. Guardar
SALIDA.parent.mkdir(parents=True, exist_ok=True)
df.to_csv(SALIDA, index=False, encoding="utf-8-sig")
print("Municipios descargados:", len(df))
print("Archivo guardado en:", SALIDA)
