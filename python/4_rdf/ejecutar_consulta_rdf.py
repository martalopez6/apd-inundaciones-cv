"""
Comprueba que las tripletas de centros.ttl son correctas y ejecuta las consultas
SPARQL de demostración, guardando cada resultado.

  comprobaciones (recuentos)       -> datos/finales/rdf/comprobaciones_rdf.csv
  sparql/consulta_rdf.sparql      -> datos/finales/rdf/resultado_consulta_rdf.csv  (top 10)
  sparql/consulta_paiporta.sparql -> datos/finales/rdf/resultado_paiporta.csv      (centros de Paiporta)

Ejecutar desde cualquier carpeta:
    python python/4_rdf/ejecutar_consulta_rdf.py
"""
from pathlib import Path
import csv
from rdflib import Graph, Namespace
from rdflib.namespace import RDF

RAIZ = Path(__file__).resolve().parents[2]
FICHERO_RDF = RAIZ / "datos" / "finales" / "rdf" / "centros.ttl"
FICHERO_COMPROBACIONES = RAIZ / "datos" / "finales" / "rdf" / "comprobaciones_rdf.csv"
SCHEMA = Namespace("https://schema.org/")
WIKIDATA = "http://www.wikidata.org/entity/"
CENTROS_ESPERADOS = 5069
CONSULTAS = {
    "consulta_rdf.sparql": "resultado_consulta_rdf.csv",
    "consulta_paiporta.sparql": "resultado_paiporta.csv",
}


def contar_clase(grafo, clase):
    return len(set(grafo.subjects(RDF.type, clase)))


def comprobaciones(grafo):
    """Recuentos para comprobar que el grafo está completo y bien formado."""
    centros = {s for clase in (SCHEMA.School, SCHEMA.Hospital, SCHEMA.MedicalClinic, SCHEMA.Place)
               for s in grafo.subjects(RDF.type, clase)}
    municipios = {str(o) for o in grafo.objects(None, SCHEMA.containedInPlace)}
    filas = [
        ("Tripletas", len(grafo)),
        ("Centros (School + Hospital + MedicalClinic + Place)", len(centros)),
        ("  School (colegios)", contar_clase(grafo, SCHEMA.School)),
        ("  Hospital (hospitales)", contar_clase(grafo, SCHEMA.Hospital)),
        ("  MedicalClinic (atención primaria)", contar_clase(grafo, SCHEMA.MedicalClinic)),
        ("  Place (centros inclusivos)", contar_clase(grafo, SCHEMA.Place)),
        ("Propiedades distintas", len(set(grafo.predicates()))),
        ("Direcciones (PostalAddress)", contar_clase(grafo, SCHEMA.PostalAddress)),
        ("Coordenadas (GeoCoordinates)", contar_clase(grafo, SCHEMA.GeoCoordinates)),
        ("Puntuaciones e índice (PropertyValue)", contar_clase(grafo, SCHEMA.PropertyValue)),
        ("Centros sin municipio enlazado",
         sum(1 for c in centros if grafo.value(c, SCHEMA.containedInPlace) is None)),
        ("Municipios de Wikidata enlazados", len(municipios)),
    ]

    # Comprobaciones que tienen que cumplirse siempre
    assert len(centros) == CENTROS_ESPERADOS, f"Hay {len(centros)} centros y se esperaban {CENTROS_ESPERADOS}"
    assert all(m.startswith(WIKIDATA) for m in municipios), "Algún municipio no enlaza con Wikidata"
    assert filas[10][1] == 0, "Hay centros sin municipio enlazado"

    with FICHERO_COMPROBACIONES.open("w", newline="", encoding="utf-8") as archivo:
        escritor = csv.writer(archivo, delimiter=";")
        escritor.writerow(["comprobacion", "valor"])
        escritor.writerows((nombre.strip(), valor) for nombre, valor in filas)

    print("Comprobaciones del grafo:")
    for nombre, valor in filas:
        print(f"  {nombre}: {valor}")
    print(f"-> {FICHERO_COMPROBACIONES.name}")


def main():
    grafo = Graph()
    grafo.parse(FICHERO_RDF, format="turtle")
    print(f"Grafo cargado: {len(grafo)} tripletas")
    comprobaciones(grafo)

    for fichero_consulta, fichero_resultado in CONSULTAS.items():
        consulta = (RAIZ / "sparql" / fichero_consulta).read_text(encoding="utf-8")
        resultados = grafo.query(consulta)
        columnas = [str(v) for v in resultados.vars]
        filas = [[str(valor) for valor in fila] for fila in resultados]

        salida = RAIZ / "datos" / "finales" / "rdf" / fichero_resultado
        with salida.open("w", newline="", encoding="utf-8") as archivo:
            escritor = csv.writer(archivo, delimiter=";")
            escritor.writerow(columnas)
            escritor.writerows(filas)

        print(f"\n{fichero_consulta}: {len(filas)} resultados -> {salida.name}")
        for fila in filas[:3]:
            print("   ", " | ".join(fila[1:]))


if __name__ == "__main__":
    main()
