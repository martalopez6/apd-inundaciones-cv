# Centros vulnerables ante inundaciones · Comunitat Valenciana

Práctica de **Adquisición y preparación de datos** (Grado en Ingeniería en Inteligencia Artificial, Universidad de Alicante, curso 2026-2027).

**Autoras:** Lucía González Mandler, Victoria Pérez Bernabeu, Sofía Pérez Vásquez y Marta López Martos.

## De qué trata

Tras la DANA de octubre de 2024 nos planteamos una pregunta: **¿qué colegios, residencias y centros sanitarios de la Comunitat Valenciana están en zona inundable, y cuáles habría que revisar primero?**

La información para responderla existe, pero está repartida entre varios organismos, cada uno con sus formatos, sus códigos y su sistema de coordenadas. En este proyecto hemos juntado cinco fuentes de datos abiertos y hemos dado a cada centro un **índice de prioridad de 0 a 12**. El índice es la suma de cuatro puntuaciones de 0 a 3:

- **Vulnerabilidad:** quién usa el centro. Por ejemplo, 3 en una residencia y 0 en un instituto.
- **Capacidad:** plazas o camas. Si no hay dato, se pone 2, el valor neutro.
- **Peligrosidad:** el nivel de la zona inundable según el PATRICOVA.
- **Lluvia extrema:** días al año con 100 mm o más en la estación de AEMET más cercana.

Si el centro está fuera de zona inundable, el índice vale 0, porque sin inundación no hay riesgo.

## Resultados principales

| Indicador | Valor |
|---|---|
| Centros analizados | 5.069 |
| En zona inundable | 1.027 (20,3 %) |
| En peligrosidad alta (PATRICOVA 1–2) | 145 |
| Con prioridad alta (índice ≥ 9) | 111 |
| Nº 1 del ranking | Residencia Savia de Benicarló (11 puntos) |
| Tripletas RDF (schema.org + Wikidata) | 214.087 |

## Diseño del almacén

El almacén de datos (MySQL) sigue un **esquema en estrella**: una tabla de hechos, con una fila por centro, y cinco dimensiones (centro, tipo de centro, ubicación, peligrosidad y estación). Los esquemas están en `docs/`:

- [Diseño conceptual](docs/esquema_conceptual.png): el hecho, las dimensiones y sus jerarquías.
- [Diseño lógico y físico](docs/esquema_logico_fisico.png): las tablas, sus columnas, tipos de dato y claves. Se crea con `sql/modelo_fisico.sql`.

## Cómo está organizado

Las carpetas siguen el camino de los datos: entran por `originales`, pasan por `intermedios` y acaban en `finales`.

```
datos/
  originales/       ficheros descargados (no se modifican nunca)
  intermedios/      1_limpieza · 2_union · 3_cruces · 4_enlazado (en el orden en que se crean)
  finales/          centros_indice.csv (el ranking)
    rdf/            centros.ttl (tripletas), sus comprobaciones y los resultados SPARQL
    consultas_sql/  resultado_consultas.pdf (resultados de las consultas SQL)
pentaho/            12 transformaciones (T1–T10b) y el job J_proceso_completo.kjb
python/             scripts por tema (el orden de uso está en python/LEEME.md):
  1_aemet/          descarga de la lluvia de AEMET
  2_patricova/      cruce de los centros con las zonas inundables
  3_wikidata/       municipios de Wikidata y municipio de cada centro
  4_rdf/            tripletas RDF y consultas SPARQL
  5_resultados/     visualizaciones e informe de las consultas SQL
sql/                modelo_fisico.sql, crear_usuario.sql y consultas.sql (MySQL)
sparql/             consultas SPARQL: a Wikidata y sobre las tripletas RDF
visualizaciones/    mapa_centros.html y grafico_resumen.html
docs/               esquemas del almacén: conceptual y lógico-físico
memoria/            Memoria_inundaciones.pdf (memoria de la práctica)
```

En `datos/originales/` solo hemos dejado los ficheros que usa el proceso. Del Ministerio de Sanidad, por ejemplo, se usan `DIRECTORIO DE CENTROS.txt` (hospitales) y `SIAP_CENTROS.txt`, `SIAP_AREASALUD_CD.txt` y `CH_MUNICIPIOS.txt` (atención primaria). El resto de ficheros de esas descargas se pueden obtener en los enlaces de las fuentes.

## Cómo reproducirlo

1. **MySQL 8:** crear la base de datos y el usuario del proyecto:
   ```bash
   sudo mysql < sql/modelo_fisico.sql
   sudo mysql < sql/crear_usuario.sql
   ```
2. **Pentaho PDI 10:** copiar el conector `mysql-connector-j` en su carpeta `lib`.
3. **Python 3:** instalar las librerías:
   ```bash
   pip install pandas geopandas requests rdflib folium plotly pymysql reportlab
   ```
   En las versiones recientes de Ubuntu, `pip` no deja instalar librerías en el Python del sistema: hay que añadir `--break-system-packages` a la orden anterior o usar un entorno virtual.
4. **Lanzar el job:** abrir `pentaho/J_proceso_completo.kjb` en Pentaho y pulsar ▶. El job rehace todo el proceso, de los datos originales al almacén, el RDF, las visualizaciones y el informe. La búsqueda de coordenadas (unos 40 minutos) y la descarga de Wikidata se saltan si sus ficheros ya existen. Los pasos de Python del job se lanzan con `bash` y `python3`, así que el job debe ejecutarse en Linux o macOS.

Los datos de AEMET ya están descargados en `datos/originales/aemet/`. El inventario de estaciones de toda España (`estaciones_aemet.json`) se descargó desde la web de [AEMET OpenData](https://opendata.aemet.es). A partir de él, `python/1_aemet/descargar_lluvia_aemet.py` crea `estaciones_cv.json`, con las estaciones de la Comunitat (el fichero que lee la T5), y descarga la lluvia diaria en `lluvia_diaria_cv.csv`, por tramos, porque la API solo deja pedir 6 meses por petición. Para volver a descargarla hace falta una clave gratuita de AEMET OpenData, guardada en un fichero `clave_aemet.txt` en la carpeta principal. Esa clave es personal y no forma parte del repositorio. La descarga tarda varias horas y no la lanza el job.

## Fuentes y referencias

- Generalitat Valenciana: [centros docentes](https://dadesobertes.gva.es/dataset/edu-centros), [centros inclusivos](https://dadesobertes.gva.es/es/dataset/centros-inclusivos-de-la-comunitat-valenciana) y [PATRICOVA](https://dadesobertes.gva.es/dataset/patricova-peligrosidad-por-inundacion-plan-de-accion-territorial-de-caracter-sectorial-sobre-pr), descargado en GeoJSON del [servidor del Institut Cartogràfic Valencià](https://carto.icv.gva.es/arcgis/rest/services/tm_infraestructuras/ordenacion_territorial/MapServer).
- Ministerio de Sanidad: [Catálogo Nacional de Hospitales 2024 y Catálogo de Centros de Atención Primaria](https://www.sanidad.gob.es/estadisticas/microdatos.do).
- [AEMET OpenData](https://opendata.aemet.es): estaciones y lluvia diaria.
- [Wikidata](https://query.wikidata.org): municipios, códigos INE y población.
- [OpenStreetMap Nominatim](https://nominatim.openstreetmap.org) y [CartoCiudad](https://www.cartociudad.es): coordenadas de los centros sanitarios.
- Vocabulario [schema.org](https://schema.org).
- Herramientas: [Pentaho Data Integration](https://pentaho.com/products/pentaho-data-integration/), [MySQL 8](https://dev.mysql.com/doc/refman/8.0/en/) y Python con pandas, geopandas, rdflib, folium, plotly, pymysql y reportlab.

## Licencia

- **Código** (Pentaho, Python, SQL y SPARQL): licencia MIT (fichero `LICENSE`).
- **Datos derivados** (ranking, tripletas y resultados): Open Database License (ODbL 1.0). Usamos esta licencia y no otra porque las coordenadas de los centros sanitarios proceden de OpenStreetMap, cuya licencia ODbL obliga a compartir los datos derivados con esa misma licencia.
- Los **datos originales** mantienen la licencia de cada fuente: datos abiertos de la Generalitat Valenciana, del Ministerio de Sanidad y de AEMET, Wikidata (CC0) y OpenStreetMap (ODbL).

Contiene información de OpenStreetMap © colaboradores de OpenStreetMap, disponible bajo la [Open Database License](https://opendatacommons.org/licenses/odbl/).
