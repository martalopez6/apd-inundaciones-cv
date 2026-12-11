# Scripts de Python

Cada script está en la subcarpeta de su tema. Este es el orden en que se usan y qué crea cada uno.

| Orden | Script | Qué hace | Crea |
|---|---|---|---|
| 0 | `1_aemet/descargar_lluvia_aemet.py` | Descarga la lluvia diaria de las estaciones (solo se usó una vez; necesita la clave de AEMET) | `datos/originales/aemet/estaciones_cv.json` y `lluvia_diaria_cv.csv` |
| 1 | `2_patricova/patricova.py` | Mira en qué zona inundable cae cada centro (va entre la T7b y la T8) | `datos/intermedios/3_cruces/centros_patricova.csv` |
| 2 | `3_wikidata/wikidata_municipios.py` | Descarga los 542 municipios de la Comunitat | `datos/intermedios/4_enlazado/1_municipios/municipios_cv_wikidata.csv` |
| 3 | `3_wikidata/asignar_municipios.py` | Asigna su municipio a cada colegio (por nombre y con `equivalencias_docentes.csv`) | en `datos/intermedios/4_enlazado/2_docentes/`: `enlaces_docentes_wikidata.csv`, `docentes_enlazados.csv`, `docentes_pendientes.csv` |
| 4 | `3_wikidata/centros_municipio.py` | Municipio oficial de todos los centros | `datos/intermedios/4_enlazado/3_centros/centros_municipio.csv` |
| 5 | `4_rdf/generar_rdf.py` | Crea las tripletas | `datos/finales/rdf/centros.ttl` |
| 6 | `4_rdf/ejecutar_consulta_rdf.py` | Comprueba las tripletas (recuentos de clases, propiedades y enlaces) y lanza las consultas SPARQL de `sparql/` | `datos/finales/rdf/comprobaciones_rdf.csv`, `resultado_consulta_rdf.csv` y `resultado_paiporta.csv` |
| 7 | `5_resultados/visualizaciones.py` | Mapa y panel de gráficos | `visualizaciones/mapa_centros.html` y `grafico_resumen.html` |
| 8 | `5_resultados/informe_consultas.py` | PDF con los resultados de las consultas SQL (necesita MySQL) | `datos/finales/consultas_sql/resultado_consultas.pdf` |

Del 1 al 8 los lanza el job de Pentaho (`pentaho/J_proceso_completo.kjb`), en este orden.
