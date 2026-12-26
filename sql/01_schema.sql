-- Environmental monitoring database: schema (PostgreSQL 16 + PostGIS 3.4)
-- Design notes: docs/DATA_MODEL.md
-- Conventions: EPSG:4326 storage; geography for metre distances;
-- lineage on every observation; quality flags instead of silent drops.

CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE regions (
    region_id   smallint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name        text NOT NULL UNIQUE
);

CREATE TABLE data_sources (
    source_id   smallint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name        text NOT NULL UNIQUE,
    description text NOT NULL,
    licence     text NOT NULL,
    is_synthetic boolean NOT NULL DEFAULT false
);

CREATE TABLE indicators (
    indicator_code text PRIMARY KEY,
    name           text NOT NULL,
    unit           text NOT NULL,
    threshold      numeric,
    direction      text CHECK (direction IN ('above', 'below')),
    -- a threshold without a direction (or vice versa) is a modelling error
    CHECK ((threshold IS NULL) = (direction IS NULL))
);

CREATE TABLE sites (
    site_id      integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    site_code    text NOT NULL UNIQUE,
    name         text NOT NULL,
    region_id    smallint NOT NULL REFERENCES regions (region_id),
    site_type    text NOT NULL
                 CHECK (site_type IN ('air_quality', 'river', 'urban_green', 'soil')),
    geom         geometry(Point, 4326) NOT NULL,
    -- geography twin for accurate metre distances without cast noise
    geog         geography(Point, 4326)
                 GENERATED ALWAYS AS (geom::geography) STORED,
    elevation_m  integer CHECK (elevation_m BETWEEN -50 AND 5000),
    installed_on date NOT NULL,
    CHECK (ST_X(geom) BETWEEN -180 AND 180 AND ST_Y(geom) BETWEEN -90 AND 90)
);

CREATE TABLE protected_areas (
    area_id     integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name        text NOT NULL UNIQUE,
    designation text NOT NULL
                CHECK (designation IN ('nature_reserve', 'landscape_protection',
                                       'wetland_buffer')),
    geom        geometry(MultiPolygon, 4326) NOT NULL,
    geog        geography(MultiPolygon, 4326)
                GENERATED ALWAYS AS (geom::geography) STORED,
    CHECK (ST_IsValid(geom))
);

CREATE TABLE observations (
    site_id        integer NOT NULL REFERENCES sites (site_id),
    indicator_code text NOT NULL REFERENCES indicators (indicator_code),
    observed_on    date NOT NULL,
    value          numeric,
    quality_flag   text NOT NULL DEFAULT 'ok'
                   CHECK (quality_flag IN ('ok', 'missing', 'suspect', 'estimated')),
    source_id      smallint NOT NULL REFERENCES data_sources (source_id),
    ingested_at    timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (site_id, indicator_code, observed_on),
    -- a missing reading must not carry a value, and vice versa
    CHECK ((quality_flag = 'missing') = (value IS NULL))
);

-- Latest usable reading per site and indicator
CREATE VIEW latest_observations AS
SELECT DISTINCT ON (site_id, indicator_code)
       site_id, indicator_code, observed_on, value, quality_flag
FROM observations
WHERE quality_flag = 'ok'
ORDER BY site_id, indicator_code, observed_on DESC;

-- One row per site: how exposed is it to threshold exceedances in 2026?
CREATE VIEW site_exceedance_summary AS
SELECT s.site_code, r.name AS region, s.site_type,
       count(*) FILTER (
           WHERE (i.direction = 'above' AND o.value > i.threshold)
              OR (i.direction = 'below' AND o.value < i.threshold)
       ) AS exceedances,
       count(*) AS observations
FROM observations o
JOIN sites s      ON s.site_id = o.site_id
JOIN regions r    ON r.region_id = s.region_id
JOIN indicators i ON i.indicator_code = o.indicator_code
WHERE o.quality_flag = 'ok'
  AND o.observed_on >= DATE '2026-01-01'
GROUP BY s.site_code, r.name, s.site_type;
