-- =====================================================================
-- Consultas sobre el almacén de datos (casos de uso)
-- Proyecto: Centros vulnerables ante inundaciones en la Comunitat Valenciana
--
-- Ejecutar todas:   mysql -u apd -p almacen_inundaciones < consultas.sql
-- O copiar y pegar cada una en MySQL Workbench / terminal.
-- =====================================================================

SET NAMES utf8mb4;
USE almacen_inundaciones;


-- ---------------------------------------------------------------------
-- 1. RANKING
-- ¿Cuáles son los 20 centros que habría que revisar primero?
-- (el puesto ya resuelve los empates: peligrosidad > vulnerabilidad > capacidad)
-- ---------------------------------------------------------------------
SELECT h.posicion_ranking      AS puesto,
       c.nombre                AS centro,
       t.categoria,
       u.municipio,
       u.provincia,
       h.indice_prioridad      AS indice,
       h.puntos_vulnerabilidad AS p_vuln,
       h.puntos_capacidad      AS p_cap,
       h.puntos_peligrosidad   AS p_pelig,
       h.puntos_lluvia         AS p_lluvia
FROM hecho_vulnerabilidad h
JOIN dim_centro      c USING (id_centro)
JOIN dim_tipo_centro t USING (id_tipo)
JOIN dim_ubicacion   u USING (id_ubicacion)
ORDER BY h.posicion_ranking
LIMIT 20;


-- ---------------------------------------------------------------------
-- 2. POR TERRITORIO
-- ¿Cuántos centros hay en zona inundable en cada provincia y comarca?
-- WITH ROLLUP añade el subtotal de cada provincia y el total general.
-- ---------------------------------------------------------------------
SELECT IF(GROUPING(provincia), 'TOTAL C. VALENCIANA', provincia) AS provincia,
       IF(GROUPING(comarca), IF(GROUPING(provincia), '', 'Total provincia'), comarca) AS comarca,
       COUNT(*)                     AS centros_en_zona,
       SUM(indice_prioridad >= 9)   AS prioridad_alta
FROM (
    SELECT u.provincia,
           COALESCE(u.comarca, '(sin comarca en los datos)') AS comarca,
           h.indice_prioridad
    FROM hecho_vulnerabilidad h
    JOIN dim_ubicacion u USING (id_ubicacion)
    WHERE h.en_zona_inundable = 1
) AS centros_en_zona
GROUP BY provincia, comarca WITH ROLLUP
ORDER BY GROUPING(provincia), provincia, GROUPING(comarca), centros_en_zona DESC;


-- ---------------------------------------------------------------------
-- 3. POR TIPO DE CENTRO
-- ¿Qué tipos de centro tienen más centros en peligrosidad alta (PATRICOVA 1-2)?
-- ---------------------------------------------------------------------
SELECT t.categoria,
       t.tipo,
       COUNT(*)                                                    AS en_peligrosidad_alta,
       ROUND(AVG(h.indice_prioridad), 1)                           AS indice_medio
FROM hecho_vulnerabilidad h
JOIN dim_tipo_centro  t USING (id_tipo)
JOIN dim_peligrosidad p USING (id_peligrosidad)
WHERE p.grupo_riesgo = 'Alto'
GROUP BY t.categoria, t.tipo
ORDER BY en_peligrosidad_alta DESC
LIMIT 15;


-- ---------------------------------------------------------------------
-- 4. MUNICIPIOS CRÍTICOS
-- ¿Qué municipios concentran más centros de prioridad alta (índice >= 9)?
-- Se añade la población (Wikidata) y el enlace a su ficha.
-- ---------------------------------------------------------------------
SELECT u.municipio,
       u.provincia,
       u.poblacion,
       COUNT(*)                                                    AS centros_prioridad_alta,
       ROUND(COUNT(*) * 10000 / u.poblacion, 2)                    AS por_10000_habitantes,
       CONCAT('https://www.wikidata.org/wiki/', u.wikidata_id)     AS wikidata
FROM hecho_vulnerabilidad h
JOIN dim_ubicacion u USING (id_ubicacion)
WHERE h.indice_prioridad >= 9
GROUP BY u.id_ubicacion, u.municipio, u.provincia, u.poblacion, u.wikidata_id
ORDER BY centros_prioridad_alta DESC, u.municipio
LIMIT 15;


-- ---------------------------------------------------------------------
-- 5. LLUVIA Y PELIGROSIDAD
-- ¿Qué centros tienen a la vez la máxima peligrosidad y la máxima lluvia extrema?
-- Se muestra la estación AEMET de referencia y su distancia.
-- ---------------------------------------------------------------------
SELECT c.nombre                    AS centro,
       u.municipio,
       p.nivel_patricova,
       p.frecuencia,
       p.calado,
       e.nombre                    AS estacion_aemet,
       h.distancia_estacion_km     AS distancia_km,
       h.dias_lluvia_extrema       AS dias_100mm_por_anyo,
       h.indice_prioridad          AS indice
FROM hecho_vulnerabilidad h
JOIN dim_centro       c USING (id_centro)
JOIN dim_ubicacion    u USING (id_ubicacion)
JOIN dim_peligrosidad p USING (id_peligrosidad)
JOIN dim_estacion     e USING (id_estacion)
WHERE h.puntos_peligrosidad = 3
  AND h.puntos_lluvia = 3
ORDER BY h.indice_prioridad DESC, h.dias_lluvia_extrema DESC, c.nombre;


-- ---------------------------------------------------------------------
-- 6. RESIDENCIAS Y HOSPITALES EN RIESGO
-- Centros de vulnerabilidad máxima (residencias, viviendas tuteladas, hospitales)
-- en zona inundable: ¿cuántos hay y cuántas plazas/camas suman?
-- Es una estimación de las personas que habría que evacuar.
-- ---------------------------------------------------------------------
SELECT u.provincia,
       p.grupo_riesgo                       AS peligrosidad,
       COUNT(*)                             AS centros,
       SUM(h.capacidad)                     AS plazas_o_camas,
       SUM(h.capacidad IS NULL)             AS centros_sin_dato_capacidad
FROM hecho_vulnerabilidad h
JOIN dim_ubicacion    u USING (id_ubicacion)
JOIN dim_peligrosidad p USING (id_peligrosidad)
WHERE h.en_zona_inundable = 1
  AND h.puntos_vulnerabilidad = 3
GROUP BY u.provincia, p.grupo_riesgo
ORDER BY u.provincia, FIELD(p.grupo_riesgo, 'Alto', 'Medio', 'Bajo');
