"""
¿En qué zona inundable (PATRICOVA) cae cada centro?

Lee los centros ya ubicados (salida de T7b) y las zonas de peligrosidad de
inundación del PATRICOVA (niveles 1 a 7) y, para cada centro, comprueba en qué
zona(s) cae su punto. Si cae en varias, se queda con la más peligrosa (el nivel
más bajo: 1 es el peor). Si no cae en ninguna, el nivel es 0 (fuera de zona).

Se hace en Python porque es una operación geográfica (punto dentro de polígono)
que Pentaho CE no hace de forma nativa. El resultado se vuelve a leer en Pentaho.

Ejecutar desde cualquier carpeta:
    python python/2_patricova/patricova.py

Entrada:
    datos/intermedios/3_cruces/centros_ubicados_final.csv
    datos/originales/patricova/patricova_nivel*.geojson
Salida:
    datos/intermedios/3_cruces/centros_patricova.csv
    columnas: fuente; codigo_origen; nivel_patricova
"""
import glob
import os

import geopandas as gpd
import pandas as pd

AQUI = os.path.dirname(os.path.abspath(__file__))
DATOS = os.path.join(AQUI, "..", "..", "datos")
ENTRADA = os.path.join(DATOS, "intermedios", "3_cruces", "centros_ubicados_final.csv")
PATRICOVA = os.path.join(DATOS, "originales", "patricova")
SALIDA = os.path.join(DATOS, "intermedios", "3_cruces", "centros_patricova.csv")


def main():
    # 1. Centros como puntos en el mapa (WGS84: latitud / longitud)
    centros = pd.read_csv(ENTRADA, sep=";", dtype=str, keep_default_na=False)
    centros["lat"] = pd.to_numeric(centros["latitud"], errors="coerce")
    centros["lon"] = pd.to_numeric(centros["longitud"], errors="coerce")
    con_coord = centros.dropna(subset=["lat", "lon"])
    puntos = gpd.GeoDataFrame(
        con_coord[["fuente", "codigo_origen"]],
        geometry=gpd.points_from_xy(con_coord["lon"], con_coord["lat"]),
        crs="EPSG:4326",
    )
    print(f"Centros: {len(centros)} ({len(centros) - len(con_coord)} sin coordenadas)")

    # 2. Zonas de PATRICOVA: todos los ficheros (el nivel 7 viene en 4 partes)
    capas = []
    for f in sorted(glob.glob(os.path.join(PATRICOVA, "patricova_nivel*.geojson"))):
        capa = gpd.read_file(f)[["n_pelig", "geometry"]]
        capas.append(capa)
        print(f"  {os.path.basename(f)}: {len(capa)} zonas")
    zonas = gpd.GeoDataFrame(pd.concat(capas, ignore_index=True), crs=capas[0].crs).to_crs("EPSG:4326")
    zonas["geometry"] = zonas.geometry.make_valid()  # arregla polígonos mal dibujados

    # 3. Cruce espacial: ¿qué zonas contienen (o tocan) cada punto?
    cruce = gpd.sjoin(puntos, zonas, how="left", predicate="intersects")

    # 4. Si un centro cae en varias zonas, nos quedamos con la más peligrosa (nivel más bajo)
    nivel = (cruce.groupby(["fuente", "codigo_origen"])["n_pelig"].min()
             .fillna(0).astype(int).rename("nivel_patricova").reset_index())

    # 5. Todos los centros en la salida; los que no tienen coordenadas quedan con el nivel vacío
    salida = centros[["fuente", "codigo_origen"]].merge(nivel, on=["fuente", "codigo_origen"], how="left")
    salida["nivel_patricova"] = salida["nivel_patricova"].astype("Int64")
    salida.to_csv(SALIDA, sep=";", index=False, encoding="utf-8")

    print(f"\nGuardado: {SALIDA}")
    print("Centros por nivel de PATRICOVA (0 = fuera de zona inundable):")
    print(salida["nivel_patricova"].value_counts(dropna=False).sort_index().to_string())


if __name__ == "__main__":
    main()
