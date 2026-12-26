# PostGIS Environmental Database: Monitoring Sites, Protected Areas, Exceedances

A PostgreSQL/PostGIS data model for environmental monitoring — sites,
protected areas, indicators, observations with lineage and quality flags —
plus five spatial queries that answer the questions ESG and environmental
teams actually ask: *what is inside a protected area, what is near one,
where are thresholds being exceeded, and where is coverage thin?*

> ⚠️ **Synthetic data.** All 48 sites, 8 protected areas and 4,752
> observations are simulated by a seeded generator
> (`src/generate_data.py`). Names are fictional; nothing here is a real
> measurement or a real protected area. The point is the database design
> and spatial SQL, ready to point at real sources (ARPA, Copernicus,
> Natura 2000) without schema changes.

## Problem

Environmental evidence usually lives in spreadsheets: one file per
indicator, coordinates as text, missing readings silently deleted, no
record of where a number came from. That breaks the moment someone asks
a spatial question ("which of our sites are within 5 km of a protected
area?") or an audit question ("show me the lineage of this figure").
This project is the small, correct core that prevents both failures.

## Data model

- `regions`, `sites` (Point, EPSG:4326, plus a generated `geography`
  twin for metre distances), `protected_areas` (MultiPolygon)
- `indicators` with unit, threshold and direction (`above`/`below` —
  NDVI fails low, PM2.5 fails high)
- `observations` in long format: one row per site × indicator × month,
  composite primary key, `quality_flag`, `source_id`, `ingested_at`
- `data_sources` for lineage, including an `is_synthetic` flag
- Views: `latest_observations`, `site_exceedance_summary`
- Indexes tied to queries: GiST (spatial/KNN), BRIN (time), partial
  index for usable rows — see `docs/DATA_MODEL.md` for the reasoning

Dataset: 48 fictional sites (air quality, river, urban green, soil)
across six Lombardy sub-regions, 8 fictional protected areas, monthly
observations Jan 2024 – Dec 2026 for PM2.5, NO2, NDVI, temperature
anomaly and river nitrate. 90 readings (1.9%) are missing — recorded as
such, not dropped.

![Site map](outputs/site_map.svg)

## The five queries (`sql/04_queries.sql`)

| # | Question | PostGIS |
|---|---|---|
| Q1 | Sites inside a protected area | `ST_Within` |
| Q2 | Sites in the 5 km buffer, not inside | `ST_DWithin` on geography |
| Q3 | Nearest protected area per site | KNN `<->` + `LATERAL` |
| Q4 | 2026 threshold exceedances by region | aggregate + `FILTER` |
| Q5 | Nearest neighbouring site (coverage gaps) | self-join KNN |

## Results (synthetic data, demo run)

- **Q1:** 8 of 48 sites fall inside a fictional protected area.
- **Q2:** 9 further site/area pairs sit within the 5 km buffer
  (closest: 1,206 m) — the "near but not in" set a due-diligence
  screen would flag first.
- **Q3:** the most remote site is 20.1 km from its nearest protected
  area (Po plain west); Alpine sites are also far from any area.
- **Q4:** 2026 exceedances concentrate where you would expect —
  Milan urban PM2.5 above 25 µg/m³ in 55% of readings and NDVI below
  0.35 in 63%, vs 0% PM2.5 exceedances in the Alps and Oltrepò.
  Temperature-anomaly exceedances (> 2 °C) run at 14–20% everywhere.
- **Q5:** coverage is thinnest in the Alps — the most isolated site's
  nearest neighbour is 14.7 km away.

![Exceedances by region](outputs/exceedances_by_region.svg)

Full output: `outputs/query_results.json`.

## How to run

No server needed (Python demo of the same five queries):

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python scripts/run_all.py        # regenerates data, queries, figures
python -m unittest discover -s tests   # 11 tests, stdlib only
```

Real PostGIS (Docker) — verified on macOS with Docker Desktop,
26 December 2026 (schema, indexes and seed applied; 48 sites,
8 protected areas, 4,752 observations loaded; queries ran):

```bash
docker compose up -d             # postgis/postgis:16-3.4 on port 5433
pip install 'psycopg[binary]'
python scripts/load_postgis.py   # schema + indexes + seed + data load
docker compose exec -T db psql -U env -d envdb < sql/04_queries.sql
# or, with a local psql client:
psql postgresql://env:env@localhost:5433/envdb -f sql/04_queries.sql
```

## Limitations

- Synthetic data with invented baselines; regional patterns are
  plausible, not measured. Thresholds are illustrative, not legal
  limits (real PM2.5/NO2 limits depend on averaging period and law).
- The Python demo approximates polygon distance by edge sampling;
  PostGIS `ST_Distance` is exact. Results can differ by a few metres.
- Monthly grain only; hourly air-quality data would want partitioning
  and a landing/validation layer (see `docs/DATA_MODEL.md`).
- No API yet — that is the next project in this series (Flask + Docker
  serving GeoJSON from this schema).

## Roadmap

1. Flask REST API + Docker on this schema (project 4).
2. Real data: ARPA Lombardia air quality, Natura 2000 polygons,
   Sentinel-2 NDVI — same tables, new `data_sources` rows.
3. Policy dashboard consuming the API (project 7).

## Licence

MIT — see `LICENSE`.
