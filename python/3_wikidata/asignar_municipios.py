import pandas as pd
import re
import unicodedata
import os
from pathlib import Path

# ============================================================
# 1. RUTAS Y CARGA DE DATOS
# ============================================================

# Las rutas son relativas a la carpeta principal del proyecto:
# así funciona igual si se lanza desde python/ (job de Pentaho) o desde la raíz.
os.chdir(Path(__file__).resolve().parents[2])

centros = pd.read_csv(
    "datos/finales/centros_indice.csv",
    sep=";",
    dtype=str,
    encoding="utf-8-sig"
)

municipios = pd.read_csv(
    "datos/intermedios/4_enlazado/1_municipios/municipios_cv_wikidata.csv",
    dtype=str,
    encoding="utf-8-sig"
)
# Completar el nombre en castellano si está vacío
municipios["nombre_es"] = municipios["nombre_es"].fillna(
    municipios["nombre_ca"]
)

# Fuentes originales
inclusivos = pd.read_csv(
    "datos/originales/inclusivos/centro_inclusivos.csv",
    dtype=str,
    encoding="utf-8-sig"
)

hospitales = pd.read_csv(
    "datos/originales/sanitarios/CNH_2024/DIRECTORIO DE CENTROS.txt",
    sep="\t",
    dtype=str,
    encoding="iso-8859-1"
)

atencion = pd.read_csv(
    "datos/originales/sanitarios/2026_C__Catalogo_de_Centros_AP_txt/SIAP_CENTROS.txt",
    sep=";",
    header=None,
    dtype=str,
    encoding="iso-8859-1",
    engine="python"
)

docentes = pd.read_csv(
    "datos/originales/docentes/centros-docentes-de-la-comunitat-valenciana.csv",
    sep=";",
    dtype=str,
    encoding="utf-8-sig"
)

# Equivalencias revisadas manualmente
equivalencias = pd.read_csv(
    "datos/intermedios/4_enlazado/2_docentes/equivalencias_docentes.csv",
    dtype=str,
    encoding="utf-8-sig"
)

print("Carga de archivos completada.")
print("Total de centros del índice:", len(centros))
print("Municipios de Wikidata:", len(municipios))
print("Equivalencias docentes:", len(equivalencias))


# ============================================================
# 2. FUNCIONES DE NORMALIZACIÓN
# ============================================================

def normalizar_nombre(nombre):
    """Normaliza nombres para comparar localidades."""

    if pd.isna(nombre):
        return ""

    nombre = str(nombre).upper().strip()

    # Colocar delante los artículos que aparecen al final:
    # VALL D'UIXÓ (LA) -> LA VALL D'UIXÓ
    # ALCÚDIA (L') -> L' ALCÚDIA
    nombre = re.sub(
        r"^(.*?)\s+\((LA|EL|L')\)$",
        lambda m: m.group(2) + " " + m.group(1),
        nombre
    )

    # Eliminar tildes
    nombre = unicodedata.normalize("NFD", nombre)
    nombre = "".join(
        caracter for caracter in nombre
        if unicodedata.category(caracter) != "Mn"
    )

    # Normalizar apóstrofos, signos y espacios
    nombre = nombre.replace("'", " ")
    nombre = re.sub(r"[^A-Z0-9 ]", " ", nombre)
    nombre = re.sub(r"\s+", " ", nombre).strip()

    return nombre


def obtener_provincia(provincia):
    """Devuelve el código INE de provincia."""

    provincia = normalizar_nombre(provincia)

    if "ALICANTE" in provincia:
        return "03"

    if "CASTELLON" in provincia:
        return "12"

    if "VALENCIA" in provincia:
        return "46"

    return None


def normalizar_ine(codigo):
    """Normaliza un código INE municipal a cinco cifras."""

    if pd.isna(codigo):
        return None

    codigo = re.sub(r"\D", "", str(codigo).strip())

    if len(codigo) == 6:
        codigo = codigo[:5]

    if len(codigo) < 5:
        codigo = codigo.zfill(5)

    if len(codigo) != 5:
        return None

    return codigo


# ============================================================
# 3. COMPROBAR LOS CRUCES DE LAS OTRAS FUENTES
# ============================================================

mapa_inclusivos = dict(zip(
    inclusivos["id"],
    inclusivos["cod_ine_mun"]
))

mapa_hospitales = dict(zip(
    hospitales["CCN"],
    hospitales["Cód. Municipio"]
))

mapa_atencion = dict(zip(
    atencion.iloc[:, 0],
    atencion.iloc[:, 10]
))

print("\n--- COMPROBACIÓN DE OTRAS FUENTES ---")

for fuente, mapa in [
    ("inclusivos", mapa_inclusivos),
    ("hospitales", mapa_hospitales),
    ("atencion_primaria", mapa_atencion)
]:
    subconjunto = centros[centros["fuente"] == fuente]

    encontrados = subconjunto["codigo_origen"].isin(mapa).sum()

    print(
        f"{fuente}: {encontrados}/{len(subconjunto)} "
        "centros encontrados"
    )


# ============================================================
# 4. PREPARAR LOS MUNICIPIOS DE WIKIDATA
# ============================================================

municipios["cod_ine"] = municipios["cod_ine"].apply(normalizar_ine)
municipios["provincia_ine"] = municipios["cod_ine"].str[:2]

# Diccionario de nombres oficiales en castellano y valenciano
mapa_nombres = {}

for _, fila in municipios.iterrows():

    provincia = fila["provincia_ine"]

    for columna in ["nombre_es", "nombre_ca"]:

        if pd.isna(fila[columna]):
            continue

        variantes = str(fila[columna]).split("/")

        for variante in variantes:

            clave = (
                provincia,
                normalizar_nombre(variante)
            )

            mapa_nombres.setdefault(clave, []).append(fila)


# ============================================================
# 5. PREPARAR LOS CENTROS DOCENTES
# ============================================================

docentes_finales = centros[
    centros["fuente"] == "docentes"
].copy()

# Recuperar localidad y provincia del archivo original
docentes_originales = docentes[
    ["codigo", "localidad", "provincia"]
].rename(columns={
    "localidad": "localidad_docente",
    "provincia": "provincia_docente"
})

docentes_finales = docentes_finales.merge(
    docentes_originales,
    left_on="codigo_origen",
    right_on="codigo",
    how="left"
)

docentes_finales["nombre_normalizado"] = (
    docentes_finales["localidad_docente"].apply(normalizar_nombre)
)

docentes_finales["provincia_ine"] = (
    docentes_finales["provincia_docente"].apply(obtener_provincia)
)


# ============================================================
# 6. ENLACE AUTOMÁTICO POR NOMBRE DE MUNICIPIO
# ============================================================

coincidencias = []
sin_coincidencia = []

for _, centro in docentes_finales.iterrows():

    clave = (
        centro["provincia_ine"],
        centro["nombre_normalizado"]
    )

    candidatos = mapa_nombres.get(clave, [])

    # Eliminar posibles duplicados del mismo municipio
    candidatos_unicos = {
        candidato["wikidata_id"]: candidato
        for candidato in candidatos
    }

    if len(candidatos_unicos) == 1:

        municipio = list(candidatos_unicos.values())[0]

        coincidencias.append({
            "codigo_origen": centro["codigo_origen"],
            "cod_ine": municipio["cod_ine"],
            "municipio_oficial": municipio["nombre_es"],
            "wikidata_id": municipio["wikidata_id"],
            "metodo_enlace": "automatico"
        })

    else:

        sin_coincidencia.append({
            "codigo_origen": centro["codigo_origen"],
            "localidad": centro["localidad_docente"],
            "provincia": centro["provincia_docente"],
            "numero_candidatos": len(candidatos_unicos)
        })


coincidencias_df = pd.DataFrame(coincidencias)
pendientes = pd.DataFrame(sin_coincidencia)

print("\n--- RESULTADO DEL ENLACE AUTOMÁTICO ---")
print("Centros docentes:", len(docentes_finales))
print("Coincidencias únicas:", len(coincidencias_df))
print("Pendientes:", len(pendientes))


# ============================================================
# 7. APLICAR LAS EQUIVALENCIAS A LOS PENDIENTES
# ============================================================

# Crear claves normalizadas en los dos archivos
pendientes["localidad_clave"] = (
    pendientes["localidad"].apply(normalizar_nombre)
)

pendientes["provincia_clave"] = (
    pendientes["provincia"].apply(normalizar_nombre)
)

equivalencias["localidad_clave"] = (
    equivalencias["localidad"].apply(normalizar_nombre)
)

equivalencias["provincia_clave"] = (
    equivalencias["provincia"].apply(normalizar_nombre)
)

equivalencias["cod_ine"] = (
    equivalencias["cod_ine"].apply(normalizar_ine)
)

# Comprobar que no hay equivalencias duplicadas
duplicadas = equivalencias.duplicated(
    subset=["localidad_clave", "provincia_clave"],
    keep=False
)

if duplicadas.any():
    raise ValueError(
        "Hay localidades duplicadas en equivalencias_docentes.csv. "
        "Revísalas antes de continuar."
    )

# Asignar código INE a los centros pendientes
pendientes_enlazados = pendientes.merge(
    equivalencias[
        ["localidad_clave", "provincia_clave", "cod_ine"]
    ],
    on=["localidad_clave", "provincia_clave"],
    how="left"
)

# Incorporar los identificadores de Wikidata
pendientes_enlazados = pendientes_enlazados.merge(
    municipios[
        ["cod_ine", "nombre_es", "wikidata_id"]
    ].rename(columns={
        "nombre_es": "municipio_oficial"
    }),
    on="cod_ine",
    how="left"
)

pendientes_enlazados["metodo_enlace"] = "equivalencia_manual"

# Comprobar si queda algún centro sin enlazar
sin_enlace = pendientes_enlazados[
    pendientes_enlazados["wikidata_id"].isna()
]

print("\n--- RESULTADO DE LAS EQUIVALENCIAS ---")
print("Centros pendientes originales:", len(pendientes))
print(
    "Centros enlazados mediante equivalencias:",
    pendientes_enlazados["wikidata_id"].notna().sum()
)
print("Centros que siguen sin enlazar:", len(sin_enlace))

if len(sin_enlace) > 0:
    print("\nCentros que necesitan revisión:")
    print(
        sin_enlace[
            ["codigo_origen", "localidad", "provincia", "cod_ine"]
        ].to_string(index=False)
    )

    raise ValueError(
        "No se han podido enlazar todos los centros pendientes. "
        "Revisa las equivalencias indicadas arriba."
    )


# ============================================================
# 8. UNIR LOS ENLACES AUTOMÁTICOS Y MANUALES
# ============================================================

enlaces_manuales = pendientes_enlazados[
    [
        "codigo_origen",
        "cod_ine",
        "municipio_oficial",
        "wikidata_id",
        "metodo_enlace"
    ]
]

enlaces = pd.concat(
    [coincidencias_df, enlaces_manuales],
    ignore_index=True
)

# Comprobar que no hay códigos de centro duplicados
duplicados = enlaces["codigo_origen"].duplicated(keep=False)

if duplicados.any():
    print("\nAdvertencia: hay códigos de centro duplicados.")
    print(
        enlaces.loc[duplicados, "codigo_origen"].to_list()
    )
    raise ValueError("Hay centros docentes duplicados en el resultado.")

# Añadir los datos de enlace al índice original de centros docentes
resultado_final = docentes_finales.merge(
    enlaces,
    on="codigo_origen",
    how="left"
)


# ============================================================
# 9. GUARDAR RESULTADOS
# ============================================================

carpeta_salida = Path("datos/intermedios/4_enlazado/2_docentes")
carpeta_salida.mkdir(parents=True, exist_ok=True)

# Guardar los centros docentes enlazados
resultado_final.to_csv(
    carpeta_salida / "docentes_enlazados.csv",
    index=False,
    encoding="utf-8-sig"
)

# Guardar también los enlaces utilizados
enlaces.to_csv(
    carpeta_salida / "enlaces_docentes_wikidata.csv",
    index=False,
    encoding="utf-8-sig"
)

# Guardar pendientes para poder revisarlos
pendientes.to_csv(
    carpeta_salida / "docentes_pendientes.csv",
    index=False,
    encoding="utf-8-sig"
)

print("\n--- RESULTADO FINAL ---")
print("Total de centros docentes:", len(resultado_final))
print(
    "Centros con identificador Wikidata:",
    resultado_final["wikidata_id"].notna().sum()
)
print(
    "Centros sin identificador Wikidata:",
    resultado_final["wikidata_id"].isna().sum()
)

print("\nArchivos generados:")
print("- docentes_enlazados.csv")
print("- enlaces_docentes_wikidata.csv")
print("- docentes_pendientes.csv")