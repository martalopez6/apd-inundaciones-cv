-- =====================================================================
-- Modelo físico del almacén de datos
-- Proyecto: Centros vulnerables ante inundaciones en la Comunitat Valenciana
-- Gestor:   MySQL 8.0 o superior
-- Esquema:  estrella (1 tabla de hechos + 5 dimensiones)
-- =====================================================================

-- ---------------------------------------------------------------------
-- 1. Base de datos
-- utf8mb4 para guardar correctamente tildes, ñ y caracteres en valenciano
-- ---------------------------------------------------------------------
SET NAMES utf8mb4;   -- que las tildes del script se lean bien, sea cual sea el idioma del sistema

DROP DATABASE IF EXISTS almacen_inundaciones;
CREATE DATABASE almacen_inundaciones
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_spanish_ci;

USE almacen_inundaciones;

-- ---------------------------------------------------------------------
-- 2. Dimensiones
-- Se crean antes que la tabla de hechos porque esta apunta a ellas
-- ---------------------------------------------------------------------

-- Dimensión centro: un registro por centro, unificando las cuatro fuentes
CREATE TABLE dim_centro (
  id_centro      INT UNSIGNED  NOT NULL AUTO_INCREMENT,
  codigo_origen  VARCHAR(50)   NOT NULL,          -- código del centro en su dataset original
  nombre         VARCHAR(255)  NOT NULL,
  direccion      VARCHAR(255)  NULL,
  codigo_postal  VARCHAR(5)    NULL,
  latitud        DECIMAL(9,6)  NULL,              -- WGS84 (EPSG:4326); nulo si no se pudo ubicar
  longitud       DECIMAL(9,6)  NULL,
  precision_coord VARCHAR(25)  NOT NULL,          -- original, direccion, direccion_cartociudad, municipio, no_encontrado
  fuente         VARCHAR(50)   NOT NULL,          -- docentes, inclusivos, hospitales, atencion_primaria
  PRIMARY KEY (id_centro),
  UNIQUE KEY uq_centro_origen (fuente, codigo_origen),
  CONSTRAINT chk_centro_latitud  CHECK (latitud  BETWEEN 37.8 AND 40.8),
  CONSTRAINT chk_centro_longitud CHECK (longitud BETWEEN -1.8 AND 0.6),
  CONSTRAINT chk_centro_precision CHECK (precision_coord IN ('original', 'direccion', 'direccion_cartociudad', 'municipio', 'no_encontrado'))
) ENGINE = InnoDB;

-- Dimensión tipo de centro. Jerarquía: tipo -> categoría
CREATE TABLE dim_tipo_centro (
  id_tipo       SMALLINT UNSIGNED NOT NULL AUTO_INCREMENT,
  tipo          VARCHAR(200)      NOT NULL,       -- p. ej. RESIDENCIAS PARA PERSONAS MAYORES DEPENDIENTES
  categoria     VARCHAR(20)       NOT NULL,       -- educativo, sanitario, asistencial
  titularidad   VARCHAR(20)       NOT NULL,       -- Pública, Privada, Concertada o Sin dato (unificada en T10a)
  PRIMARY KEY (id_tipo),
  UNIQUE KEY uq_tipo (tipo, titularidad),
  CONSTRAINT chk_tipo_categoria CHECK (categoria IN ('educativo', 'sanitario', 'asistencial')),
  CONSTRAINT chk_tipo_titularidad CHECK (titularidad IN ('Pública', 'Privada', 'Concertada', 'Sin dato'))
) ENGINE = InnoDB;

-- Dimensión ubicación. Jerarquía: municipio -> comarca -> provincia
-- Un registro por municipio oficial (código INE), con su enlace a Wikidata
CREATE TABLE dim_ubicacion (
  id_ubicacion  SMALLINT UNSIGNED NOT NULL AUTO_INCREMENT,
  cod_ine       CHAR(5)           NOT NULL,       -- código INE del municipio, p. ej. 46190
  municipio     VARCHAR(100)      NOT NULL,       -- nombre oficial (catálogo del Ministerio)
  comarca       VARCHAR(100)      NULL,
  provincia     VARCHAR(20)       NOT NULL,
  poblacion     INT UNSIGNED      NULL,           -- población según Wikidata
  wikidata_id   VARCHAR(20)       NOT NULL,       -- p. ej. Q102848 (enlace del apartado 5)
  PRIMARY KEY (id_ubicacion),
  UNIQUE KEY uq_ubicacion_ine (cod_ine),
  CONSTRAINT chk_ubicacion_provincia CHECK (provincia IN ('Alicante', 'Valencia', 'Castellón'))
) ENGINE = InnoDB;

-- Dimensión peligrosidad (niveles del PATRICOVA). Jerarquía: nivel -> grupo de riesgo
-- Sin AUTO_INCREMENT: el identificador coincide con el nivel del PATRICOVA
CREATE TABLE dim_peligrosidad (
  id_peligrosidad  TINYINT UNSIGNED NOT NULL,
  nivel_patricova  TINYINT UNSIGNED NOT NULL,     -- 0 = fuera de zona inundable
  frecuencia       VARCHAR(30)      NULL,
  calado           VARCHAR(30)      NULL,
  grupo_riesgo     VARCHAR(20)      NOT NULL,     -- Alto, Medio, Bajo, Sin riesgo
  PRIMARY KEY (id_peligrosidad),
  CONSTRAINT chk_peligrosidad_nivel CHECK (nivel_patricova BETWEEN 0 AND 7),
  CONSTRAINT chk_peligrosidad_grupo CHECK (grupo_riesgo IN ('Alto', 'Medio', 'Bajo', 'Sin riesgo'))
) ENGINE = InnoDB;

-- Dimensión estación meteorológica (AEMET)
CREATE TABLE dim_estacion (
  id_estacion   SMALLINT UNSIGNED NOT NULL AUTO_INCREMENT,
  codigo_aemet  VARCHAR(10)       NOT NULL,       -- indicativo de la estación, p. ej. 8025
  nombre        VARCHAR(100)      NOT NULL,
  altitud       SMALLINT          NULL,           -- metros
  latitud       DECIMAL(9,6)      NOT NULL,
  longitud      DECIMAL(9,6)      NOT NULL,
  PRIMARY KEY (id_estacion),
  UNIQUE KEY uq_estacion_aemet (codigo_aemet)
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- 3. Tabla de hechos
-- Granularidad: una fila por centro
-- ---------------------------------------------------------------------
CREATE TABLE hecho_vulnerabilidad (
  id_centro              INT UNSIGNED      NOT NULL,
  id_tipo                SMALLINT UNSIGNED NOT NULL,
  id_ubicacion           SMALLINT UNSIGNED NOT NULL,
  id_peligrosidad        TINYINT UNSIGNED  NOT NULL,
  id_estacion            SMALLINT UNSIGNED NULL,     -- nulo si el centro no se pudo ubicar

  -- Medidas
  capacidad              INT UNSIGNED      NULL,     -- plazas o camas; nulo en colegios y centros de salud
  en_zona_inundable      TINYINT UNSIGNED  NOT NULL, -- 1 = sí, 0 = no
  distancia_estacion_km  DECIMAL(6,2)      NULL,     -- distancia a la estación AEMET más cercana
  dias_lluvia_extrema    DECIMAL(6,3)      NULL,     -- media de días/año con 100 mm o más (2009-2025)
  puntos_peligrosidad    TINYINT UNSIGNED  NOT NULL,
  puntos_vulnerabilidad  TINYINT UNSIGNED  NOT NULL,
  puntos_capacidad       TINYINT UNSIGNED  NOT NULL,
  puntos_lluvia          TINYINT UNSIGNED  NOT NULL,
  indice_prioridad       TINYINT UNSIGNED  NOT NULL, -- suma de puntos; 0 si está fuera de zona inundable
  posicion_ranking       SMALLINT UNSIGNED NOT NULL, -- puesto en el ranking (1 = más prioritario)

  -- Clave primaria: cada centro aparece una sola vez
  PRIMARY KEY (id_centro),
  UNIQUE KEY uq_hecho_ranking (posicion_ranking),

  -- Claves foráneas hacia las dimensiones
  CONSTRAINT fk_hecho_centro       FOREIGN KEY (id_centro)       REFERENCES dim_centro (id_centro),
  CONSTRAINT fk_hecho_tipo         FOREIGN KEY (id_tipo)         REFERENCES dim_tipo_centro (id_tipo),
  CONSTRAINT fk_hecho_ubicacion    FOREIGN KEY (id_ubicacion)    REFERENCES dim_ubicacion (id_ubicacion),
  CONSTRAINT fk_hecho_peligrosidad FOREIGN KEY (id_peligrosidad) REFERENCES dim_peligrosidad (id_peligrosidad),
  CONSTRAINT fk_hecho_estacion     FOREIGN KEY (id_estacion)     REFERENCES dim_estacion (id_estacion),

  -- Reglas de validación de las medidas
  CONSTRAINT chk_zona          CHECK (en_zona_inundable IN (0, 1)),
  CONSTRAINT chk_lluvia        CHECK (dias_lluvia_extrema >= 0),
  CONSTRAINT chk_distancia     CHECK (distancia_estacion_km >= 0),
  CONSTRAINT chk_p_peligro     CHECK (puntos_peligrosidad   BETWEEN 0 AND 3),
  CONSTRAINT chk_p_vulnerab    CHECK (puntos_vulnerabilidad BETWEEN 0 AND 3),
  CONSTRAINT chk_p_capacidad   CHECK (puntos_capacidad      BETWEEN 1 AND 3),
  CONSTRAINT chk_p_lluvia      CHECK (puntos_lluvia         BETWEEN 0 AND 3),
  CONSTRAINT chk_indice        CHECK (indice_prioridad      BETWEEN 0 AND 12)
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- 4. Datos fijos de la dimensión peligrosidad
-- Son valores conocidos de antemano (clasificación oficial del PATRICOVA),
-- por eso se cargan aquí y no con Pentaho.
-- Frecuencia (periodo de retorno) y calado comprobados con el campo d_pelig
-- de los ficheros del PATRICOVA.
-- ---------------------------------------------------------------------
INSERT INTO dim_peligrosidad (id_peligrosidad, nivel_patricova, frecuencia, calado, grupo_riesgo) VALUES
  (0, 0, NULL,                 NULL,            'Sin riesgo'),
  (1, 1, 'Alta (25 años)',     'Alto (>0,8 m)', 'Alto'),
  (2, 2, 'Media (100 años)',   'Alto (>0,8 m)', 'Alto'),
  (3, 3, 'Alta (25 años)',     'Bajo (<0,8 m)', 'Medio'),
  (4, 4, 'Media (100 años)',   'Bajo (<0,8 m)', 'Medio'),
  (5, 5, 'Baja (500 años)',    'Alto (>0,8 m)', 'Bajo'),
  (6, 6, 'Baja (500 años)',    'Bajo (<0,8 m)', 'Bajo'),
  (7, 7, 'Geomorfológica',     NULL,            'Bajo');
