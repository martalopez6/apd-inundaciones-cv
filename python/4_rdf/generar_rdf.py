"""
Genera el grafo RDF de los 5.069 centros en formato Turtle.

Ejecutar desde la raíz del proyecto:
    python python/4_rdf/generar_rdf.py
"""

from pathlib import Path
import pandas as pd
from rdflib import Graph, Namespace, URIRef, Literal
from rdflib.namespace import RDF, XSD

# Rutas del proyecto
RAIZ = Path(__file__).resolve().parents[2]
FICHERO_CENTROS = RAIZ / "datos" / "finales" / "centros_indice.csv"
FICHERO_MUNICIPIOS = RAIZ / "datos" / "intermedios" / "4_enlazado" / "3_centros" / "centros_municipio.csv"
FICHERO_SALIDA = RAIZ / "datos" / "finales" / "rdf" / "centros.ttl"

# Namespaces
SCHEMA = Namespace("https://schema.org/")
WD = Namespace("http://www.wikidata.org/entity/")
CENTRO = Namespace(
    "https://github.com/martalopez6/apd-inundaciones-cv/id/centro/"
)

# Correspondencia entre fuente y clase Schema.org
TIPOS_SCHEMA = {
    "docentes": SCHEMA.School,
    "hospitales": SCHEMA.Hospital,
    "atencion_primaria": SCHEMA.MedicalClinic,
    "inclusivos": SCHEMA.Place,
}


def texto(valor):
    """Devuelve texto limpio o None si el campo está vacío."""
    if valor is None:
        return None
    valor = str(valor).strip()
    if valor == "" or valor.lower() in {"nan", "none"}:
        return None
    return valor


def numero(valor, entero=False):
    """Convierte un valor a número RDF; devuelve None si está vacío o no es válido."""
    valor = texto(valor)
    if valor is None:
        return None
    try:
        # Los CSV pueden contener decimales con coma.
        valor = valor.replace(",", ".")
        if entero:
            return int(float(valor))
        return float(valor)
    except (ValueError, TypeError):
        return None


def anadir_propiedad(grafo, centro_uri, nombre, valor):
    """Añade una schema:additionalProperty con schema:PropertyValue."""
    if valor is None:
        return

    propiedad = URIRef(f"{centro_uri}/propiedad/{nombre}")
    grafo.add((centro_uri, SCHEMA.additionalProperty, propiedad))
    grafo.add((propiedad, RDF.type, SCHEMA.PropertyValue))
    grafo.add((propiedad, SCHEMA.name, Literal(nombre)))

    if isinstance(valor, int):
        literal = Literal(valor, datatype=XSD.integer)
    elif isinstance(valor, float):
        literal = Literal(valor, datatype=XSD.decimal)
    else:
        literal = Literal(str(valor))

    grafo.add((propiedad, SCHEMA.value, literal))


def main():
    if not FICHERO_CENTROS.exists():
        raise FileNotFoundError(
            f"No se encuentra {FICHERO_CENTROS}. "
            "Comprueba que centros_indice.csv está en datos/finales."
        )
    if not FICHERO_MUNICIPIOS.exists():
        raise FileNotFoundError(
            f"No se encuentra {FICHERO_MUNICIPIOS}. "
            "Ejecuta antes python/centros_municipio.py."
        )

    centros = pd.read_csv(
        FICHERO_CENTROS, sep=";", dtype=str, keep_default_na=False,
        encoding="utf-8-sig"
    )
    municipios = pd.read_csv(
        FICHERO_MUNICIPIOS, sep=";", dtype=str, keep_default_na=False,
        encoding="utf-8-sig"
    )

    columnas_centros = {
        "fuente", "codigo_origen", "nombre", "tipo", "direccion",
        "codigo_postal", "provincia", "latitud", "longitud", "capacidad",
        "posicion_ranking", "indice_prioridad", "puntos_vulnerabilidad",
        "puntos_capacidad", "puntos_peligrosidad", "puntos_lluvia",
        "nivel_patricova",
    }
    columnas_municipios = {
        "fuente", "codigo_origen", "cod_ine",
        "municipio_oficial", "wikidata_id",
    }

    faltan_centros = columnas_centros - set(centros.columns)
    faltan_municipios = columnas_municipios - set(municipios.columns)
    if faltan_centros:
        raise ValueError(f"Faltan columnas en centros_indice.csv: {sorted(faltan_centros)}")
    if faltan_municipios:
        raise ValueError(
            "Faltan columnas en centros_municipio.csv: "
            f"{sorted(faltan_municipios)}"
        )

    # En los códigos docentes puede haberse perdido el cero inicial
    # al guardar el CSV intermedio. Se normalizan a 8 caracteres.
    centros["codigo_clave"] = centros["codigo_origen"].map(texto)
    municipios["codigo_clave"] = municipios["codigo_origen"].map(texto)
    mascara_docentes = municipios["fuente"] == "docentes"
    municipios.loc[mascara_docentes, "codigo_clave"] = (
        municipios.loc[mascara_docentes, "codigo_clave"].str.zfill(8)
    )

    clave = ["fuente", "codigo_clave"]
    if centros.duplicated(clave).any():
        raise ValueError("Hay centros duplicados por fuente y codigo_origen.")
    if municipios.duplicated(clave).any():
        raise ValueError("Hay asignaciones duplicadas por fuente y codigo_origen.")

    datos = centros.merge(
        municipios,
        on=clave,
        how="left",
        validate="one_to_one",
        suffixes=("", "_municipio"),
        indicator=True,
    )

    no_enlazados = datos[datos["_merge"] != "both"]
    if not no_enlazados.empty:
        ejemplo = no_enlazados[["fuente", "codigo_origen"]].head(10)
        raise ValueError(
            f"Hay {len(no_enlazados)} centros sin municipio Wikidata. "
            f"Ejemplos:\n{ejemplo.to_string(index=False)}"
        )

    if len(datos) != 5069:
        raise ValueError(
            f"Se esperaban 5069 centros, pero se han leído {len(datos)}."
        )

    grafo = Graph()
    grafo.bind("schema", SCHEMA)
    grafo.bind("wd", WD)
    grafo.bind("c", CENTRO)
    grafo.bind("xsd", XSD)

    for _, fila in datos.iterrows():
        fuente = texto(fila["fuente"])
        codigo = texto(fila["codigo_origen"])
        nombre = texto(fila["nombre"])

        if fuente not in TIPOS_SCHEMA:
            raise ValueError(f"Fuente no reconocida: {fuente}")

        centro_uri = URIRef(f"{CENTRO}{fuente}-{codigo}")

        # Identificador, tipo y nombre
        grafo.add((centro_uri, RDF.type, TIPOS_SCHEMA[fuente]))
        grafo.add((centro_uri, SCHEMA.identifier, Literal(codigo)))

        if nombre:
            grafo.add((centro_uri, SCHEMA.name, Literal(nombre)))

        # En centros inclusivos se conserva el tipo concreto de centro.
        if fuente == "inclusivos":
            tipo_concreto = texto(fila["tipo"])
            if tipo_concreto:
                grafo.add(
                    (centro_uri, SCHEMA.additionalType, Literal(tipo_concreto))
                )

        # Dirección postal
        direccion = texto(fila["direccion"])
        codigo_postal = texto(fila["codigo_postal"])
        municipio = texto(fila["municipio_oficial"])
        provincia = texto(fila["provincia"])

        if direccion or codigo_postal or municipio or provincia:
            direccion_uri = URIRef(f"{centro_uri}/direccion")
            grafo.add((centro_uri, SCHEMA.address, direccion_uri))
            grafo.add((direccion_uri, RDF.type, SCHEMA.PostalAddress))

            if direccion:
                grafo.add((direccion_uri, SCHEMA.streetAddress, Literal(direccion)))
            if codigo_postal:
                grafo.add((direccion_uri, SCHEMA.postalCode, Literal(codigo_postal)))
            if municipio:
                grafo.add(
                    (direccion_uri, SCHEMA.addressLocality, Literal(municipio))
                )
            if provincia:
                grafo.add(
                    (direccion_uri, SCHEMA.addressRegion, Literal(provincia))
                )

        # Coordenadas geográficas
        latitud = numero(fila["latitud"])
        longitud = numero(fila["longitud"])
        if latitud is not None and longitud is not None:
            geo_uri = URIRef(f"{centro_uri}/geo")
            grafo.add((centro_uri, SCHEMA.geo, geo_uri))
            grafo.add((geo_uri, RDF.type, SCHEMA.GeoCoordinates))
            grafo.add(
                (geo_uri, SCHEMA.latitude, Literal(latitud, datatype=XSD.decimal))
            )
            grafo.add(
                (geo_uri, SCHEMA.longitude, Literal(longitud, datatype=XSD.decimal))
            )

        # Enlace al municipio oficial de Wikidata
        wikidata_id = texto(fila["wikidata_id"])
        if not wikidata_id:
            raise ValueError(f"Falta wikidata_id para {fuente}-{codigo}")
        grafo.add(
            (centro_uri, SCHEMA.containedInPlace, URIRef(f"{WD}{wikidata_id}"))
        )

        # Capacidad, si está disponible
        capacidad = numero(fila["capacidad"], entero=True)
        if capacidad is not None:
            grafo.add(
                (
                    centro_uri,
                    SCHEMA.maximumAttendeeCapacity,
                    Literal(capacidad, datatype=XSD.integer),
                )
            )

        # Índice, posición, cuatro puntuaciones y nivel PATRICOVA
        propiedades = {
            "indice_prioridad": numero(fila["indice_prioridad"], entero=True),
            "posicion_ranking": numero(fila["posicion_ranking"], entero=True),
            "puntos_vulnerabilidad": numero(fila["puntos_vulnerabilidad"], entero=True),
            "puntos_capacidad": numero(fila["puntos_capacidad"], entero=True),
            "puntos_peligrosidad": numero(fila["puntos_peligrosidad"], entero=True),
            "puntos_lluvia": numero(fila["puntos_lluvia"], entero=True),
            "nivel_patricova": numero(fila["nivel_patricova"], entero=True),
        }
        for nombre_propiedad, valor in propiedades.items():
            anadir_propiedad(grafo, centro_uri, nombre_propiedad, valor)

    FICHERO_SALIDA.parent.mkdir(parents=True, exist_ok=True)
    grafo.serialize(destination=str(FICHERO_SALIDA), format="turtle")

    print("Generación RDF completada.")
    print(f"Centros procesados: {len(datos)}")
    print(f"Tripletas RDF generadas: {len(grafo)}")
    print(f"Fichero: {FICHERO_SALIDA}")


if __name__ == "__main__":
    main()
