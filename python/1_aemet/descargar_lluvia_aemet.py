"""
Descarga la precipitación diaria de AEMET OpenData para las estaciones
de la Comunitat Valenciana (provincias de Alicante, Valencia y Castellón).

Ejecutar desde cualquier carpeta (necesita internet y la clave de AEMET):
    python python/1_aemet/descargar_lluvia_aemet.py

Necesita:
    - clave_aemet.txt   en la carpeta principal: la clave de la API (solo la clave).
                        Es personal: no se sube al repositorio (.gitignore).
    - datos/originales/aemet/estaciones_aemet.json
                        inventario de estaciones de toda España, descargado a mano
                        de AEMET OpenData (Acceso general > Valores climatológicos >
                        Inventario de estaciones).

Genera en datos/originales/aemet/:
    - estaciones_cv.json     estaciones de la Comunitat Valenciana
    - lluvia_diaria_cv.csv   lluvia diaria de todas las estaciones juntas
y, mientras descarga, un CSV por estación en descarga_aemet/lluvia_por_estacion/
(para poder reanudar si se corta). Esa carpeta se puede borrar al final.

Los datos se guardan SIN LIMPIAR (precipitación tal cual la da AEMET:
con coma decimal, "Ip" = inapreciable, "Acum" = acumulada, etc.).
La limpieza se hace después en Pentaho (T2 y T5).

Se usa Python porque AEMET exige muchas peticiones encadenadas
(dos saltos por petición, tramos de 6 meses como máximo y límite
de peticiones por minuto), algo poco práctico de controlar en Pentaho.
"""

import csv
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

# ----------------------------------------------------------------------
# Configuración
# ----------------------------------------------------------------------
ANYO_INICIO = 1996
ANYO_FIN = 2025
# AEMET no permite pedir más de 6 meses por petición: se pide por semestres
SEMESTRES = [("01-01", "06-30"), ("07-01", "12-31")]
PAUSA = 1.2                # segundos entre peticiones (límite de AEMET)
PROVINCIAS = {"ALICANTE", "VALENCIA", "CASTELLON"}

BASE = "https://opendata.aemet.es/opendata/api"
RAIZ = Path(__file__).resolve().parents[2]
CLAVE = RAIZ / "clave_aemet.txt"
SALIDA = RAIZ / "datos" / "originales" / "aemet"
TEMPORAL = RAIZ / "descarga_aemet"
INVENTARIO = SALIDA / "estaciones_aemet.json"
CARPETA_ESTACION = TEMPORAL / "lluvia_por_estacion"
COLUMNAS = ["indicativo", "nombre", "provincia", "altitud", "fecha", "prec"]


def leer_json_bytes(raw):
    """AEMET a veces envía UTF-8 y a veces ISO-8859-15."""
    try:
        return json.loads(raw.decode("utf-8"))
    except UnicodeDecodeError:
        return json.loads(raw.decode("latin-1"))


def pedir(url, intentos=5):
    """Hace una petición y devuelve el JSON, reintentando si hace falta."""
    for intento in range(1, intentos + 1):
        try:
            with urllib.request.urlopen(url, timeout=90) as resp:
                return leer_json_bytes(resp.read())
        except urllib.error.HTTPError as e:
            if e.code == 429:
                print("    Demasiadas peticiones; espero 60 s...")
                time.sleep(60)
            elif e.code == 404:
                return {"estado": 404}
            else:
                print(f"    Error HTTP {e.code}; reintento {intento}/{intentos}")
                time.sleep(10)
        except Exception as e:  # red, tiempo agotado, JSON roto...
            print(f"    Error ({e}); reintento {intento}/{intentos}")
            time.sleep(10)
    return None


def descargar_tramo(clave, indicativo, inicio, fin):
    """
    Devuelve:
      - lista de registros si va bien (puede estar vacía si no hay datos)
      - None si AEMET rechaza la petición (por ejemplo, tramo demasiado largo)
    """
    url = (
        f"{BASE}/valores/climatologicos/diarios/datos/"
        f"fechaini/{inicio}T00:00:00UTC/fechafin/{fin}T23:59:59UTC/"
        f"estacion/{indicativo}?api_key={clave}"
    )
    respuesta = pedir(url)
    time.sleep(PAUSA)
    if respuesta is None:
        return None

    estado = respuesta.get("estado")
    if estado == 200:
        datos = pedir(respuesta["datos"])  # segundo salto
        time.sleep(PAUSA)
        return datos if isinstance(datos, list) else None
    if estado == 404:
        return []  # la estación no tiene datos en ese periodo
    if estado == 429:
        print("    Límite de peticiones; espero 60 s...")
        time.sleep(60)
        return descargar_tramo(clave, indicativo, inicio, fin)

    print(f"    AEMET respondió: {respuesta.get('descripcion')}")
    return None


def main():
    # Clave de la API
    if not CLAVE.exists():
        sys.exit("Falta clave_aemet.txt con la clave de la API en la carpeta principal del proyecto.")
    clave = CLAVE.read_text(encoding="utf-8").strip()

    TEMPORAL.mkdir(exist_ok=True)
    SALIDA.mkdir(parents=True, exist_ok=True)

    # Estaciones de la Comunitat Valenciana
    if not INVENTARIO.exists():
        sys.exit("Falta datos/originales/aemet/estaciones_aemet.json (inventario de estaciones de AEMET).")
    with open(INVENTARIO, "rb") as f:
        estaciones = leer_json_bytes(f.read())
    cv = [e for e in estaciones if e.get("provincia", "").upper() in PROVINCIAS]
    with open(SALIDA / "estaciones_cv.json", "w", encoding="utf-8") as f:
        json.dump(cv, f, ensure_ascii=False, indent=2)
    print(f"Estaciones de la Comunitat Valenciana: {len(cv)}")

    os.makedirs(CARPETA_ESTACION, exist_ok=True)

    for n, est in enumerate(cv, start=1):
        ind = est["indicativo"]
        destino = os.path.join(CARPETA_ESTACION, f"{ind}.csv")
        if os.path.exists(destino):
            print(f"[{n}/{len(cv)}] {ind} ya descargada, la salto.")
            continue

        print(f"[{n}/{len(cv)}] {ind} - {est.get('nombre')}")
        filas = []
        hubo_errores = False
        for anyo in range(ANYO_INICIO, ANYO_FIN + 1):
            dias_anyo = 0
            for ini, fin in SEMESTRES:
                datos = descargar_tramo(clave, ind, f"{anyo}-{ini}", f"{anyo}-{fin}")
                if datos is None:
                    hubo_errores = True
                    continue
                for d in datos:
                    filas.append({
                        "indicativo": d.get("indicativo", ind),
                        "nombre": d.get("nombre", est.get("nombre")),
                        "provincia": d.get("provincia", est.get("provincia")),
                        "altitud": d.get("altitud", est.get("altitud")),
                        "fecha": d.get("fecha"),
                        "prec": d.get("prec"),  # sin limpiar
                    })
                dias_anyo += len(datos)
            print(f"    {anyo}: {dias_anyo} días")

        if hubo_errores:
            # No se guarda: así, al volver a ejecutar, se reintenta esta estación
            print(f"    {ind} tuvo errores; no se guarda y se reintentará en la próxima ejecución.")
            continue

        with open(destino, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=COLUMNAS)
            w.writeheader()
            w.writerows(filas)

    # Unir todas las estaciones en un único CSV
    total = 0
    with open(SALIDA / "lluvia_diaria_cv.csv", "w", newline="", encoding="utf-8") as salida:
        w = csv.DictWriter(salida, fieldnames=COLUMNAS)
        w.writeheader()
        for fichero in sorted(os.listdir(CARPETA_ESTACION)):
            with open(os.path.join(CARPETA_ESTACION, fichero), encoding="utf-8") as f:
                for fila in csv.DictReader(f):
                    w.writerow(fila)
                    total += 1
    print(f"Listo: datos/originales/aemet/lluvia_diaria_cv.csv con {total} filas.")


if __name__ == "__main__":
    main()
