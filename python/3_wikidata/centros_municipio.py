"""
Asigna a cada uno de los 5.069 centros su municipio oficial (código INE) y su
identificador de Wikidata.

Cómo se obtiene el municipio de cada fuente:
  - inclusivos        -> columna cod_ine_mun del original (ya es el INE de 5 cifras)
  - hospitales        -> columna "Cód. Municipio" del CNH (INE + dígito de control)
  - atencion_primaria -> columna 11 de SIAP_CENTROS.txt (INE + dígito de control)
  - docentes          -> enlaces_docentes_wikidata.csv (lo genera asignar_municipios.py,
                         por nombre de localidad + equivalencias revisadas a mano)

El nombre oficial del municipio sale de CH_MUNICIPIOS.txt (catálogo del Ministerio).

Entradas:
  datos/finales/centros_indice.csv
  datos/intermedios/4_enlazado/1_municipios/municipios_cv_wikidata.csv    (wikidata_municipios.py)
  datos/intermedios/4_enlazado/2_docentes/enlaces_docentes_wikidata.csv (asignar_municipios.py)
  datos/originales/...                                        (inclusivos, CNH, SIAP)
Salida:
  datos/intermedios/4_enlazado/3_centros/centros_municipio.csv
  (fuente;codigo_origen;cod_ine;municipio_oficial;wikidata_id)

Ejecutar desde cualquier carpeta:
    python python/3_wikidata/centros_municipio.py
"""

from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[2]
ORIG = RAIZ / "datos" / "originales"
ENLAZADO = RAIZ / "datos" / "intermedios" / "4_enlazado"
SALIDA = ENLAZADO / "3_centros" / "centros_municipio.csv"

AP = ORIG / "sanitarios" / "2026_C__Catalogo_de_Centros_AP_txt"


def leer(ruta, **opciones):
    """Lee siempre como texto para no perder ceros a la izquierda."""
    return pd.read_csv(ruta, dtype=str, keep_default_na=False, **opciones)


def ine_desde_codigo_con_control(codigo):
    """'461081' -> '46108' ; '30152' -> '03015' (quita el dígito de control)."""
    codigo = str(codigo).strip()
    return codigo[:-1].zfill(5)


def nombre_oficial(nombre):
    """'Real de Gandia, el' -> 'el Real de Gandia' ; 'Alqueria de la Comtessa, l'' -> 'l'Alqueria...'"""
    partes = []
    for parte in nombre.split("/"):
        if ", " in parte:
            base, articulo = parte.rsplit(", ", 1)
            parte = f"{articulo}{base}" if articulo.endswith("'") else f"{articulo} {base}"
        partes.append(parte)
    return "/".join(partes)


# ============================================================
# 1. CARGAR DATOS
# ============================================================

centros = leer(RAIZ / "datos" / "finales" / "centros_indice.csv", sep=";")[["fuente", "codigo_origen"]]
municipios = leer(ENLAZADO / "1_municipios" / "municipios_cv_wikidata.csv", encoding="utf-8-sig")
docentes = leer(ENLAZADO / "2_docentes" / "enlaces_docentes_wikidata.csv", encoding="utf-8-sig")

inclusivos = leer(ORIG / "inclusivos" / "centro_inclusivos.csv", encoding="utf-8-sig")
hospitales = leer(ORIG / "sanitarios" / "CNH_2024" / "DIRECTORIO DE CENTROS.txt",
                  sep="\t", encoding="iso-8859-1")
siap = leer(AP / "SIAP_CENTROS.txt", sep=";", header=None, encoding="iso-8859-1", engine="python")
catalogo = leer(AP / "CH_MUNICIPIOS.txt", sep=";", header=None, encoding="iso-8859-1")

print("Centros a enlazar:", len(centros))


# ============================================================
# 2. CÓDIGO INE DE CADA CENTRO, SEGÚN SU FUENTE
# ============================================================

partes = [
    pd.DataFrame({"fuente": "inclusivos", "codigo_origen": inclusivos["id"],
                  "cod_ine": inclusivos["cod_ine_mun"].str.strip().str.zfill(5)}),
    pd.DataFrame({"fuente": "hospitales", "codigo_origen": hospitales["CCN"],
                  "cod_ine": hospitales["Cód. Municipio"].map(ine_desde_codigo_con_control)}),
    pd.DataFrame({"fuente": "atencion_primaria", "codigo_origen": siap[0],
                  "cod_ine": siap[10].map(ine_desde_codigo_con_control)}),
    pd.DataFrame({"fuente": "docentes", "codigo_origen": docentes["codigo_origen"].str.zfill(8),
                  "cod_ine": docentes["cod_ine"].str.zfill(5)}),
]
codigos = pd.concat(partes, ignore_index=True).drop_duplicates(["fuente", "codigo_origen"])

resultado = centros.merge(codigos, on=["fuente", "codigo_origen"], how="left")


# ============================================================
# 3. AÑADIR WIKIDATA Y NOMBRE OFICIAL
# ============================================================

resultado = resultado.merge(municipios[["cod_ine", "wikidata_id"]], on="cod_ine", how="left")

catalogo["cod_ine"] = catalogo[0].map(ine_desde_codigo_con_control)
catalogo["municipio_oficial"] = catalogo[2].str.strip().map(nombre_oficial)
resultado = resultado.merge(catalogo[["cod_ine", "municipio_oficial"]], on="cod_ine", how="left")

resultado = resultado[["fuente", "codigo_origen", "cod_ine", "municipio_oficial", "wikidata_id"]]


# ============================================================
# 4. COMPROBACIONES
# ============================================================

provincia_ine = {"Alicante": "03", "Castellón": "12", "Valencia": "46"}
indice = leer(RAIZ / "datos" / "finales" / "centros_indice.csv", sep=";")
cruce = indice.merge(resultado, on=["fuente", "codigo_origen"])

assert len(resultado) == len(centros) == 5069, "No están los 5.069 centros"
assert not resultado.duplicated(["fuente", "codigo_origen"]).any(), "Hay centros repetidos"
for columna in ["cod_ine", "municipio_oficial", "wikidata_id"]:
    vacios = resultado[columna].isna().sum()
    assert vacios == 0, f"{vacios} centros sin {columna}"
assert (cruce["provincia"].map(provincia_ine) == cruce["cod_ine"].str[:2]).all(), \
    "Algún centro tiene un municipio de otra provincia"
assert resultado.loc[resultado["fuente"] == "docentes", "codigo_origen"].str.len().eq(8).all(), \
    "Algún código docente ha perdido el cero inicial"

# ============================================================
# 5. GUARDAR
# ============================================================

SALIDA.parent.mkdir(parents=True, exist_ok=True)
resultado.to_csv(SALIDA, sep=";", index=False, encoding="utf-8")
print("Centros con municipio y Wikidata:", len(resultado))
print("Municipios distintos:", resultado["cod_ine"].nunique())
print(resultado["fuente"].value_counts().to_string())
print("Archivo guardado en:", SALIDA)
