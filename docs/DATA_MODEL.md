# Data model

```
regions ──< sites >── observations >── indicators
                │            │
protected_areas │            └── data_sources (lineage)
                └── geom Point(4326) + generated geography twin
```

## Decisions worth defending in an interview

1. **Geometry + geography twins.** `geom` (EPSG:4326) serves topology
   (`ST_Within`, KNN `<->`); a generated `geog` column serves metre
   distances (`ST_Distance`, `ST_DWithin`) without repeated casts.
   Storage cost is trivial at this scale; correctness is not.
2. **Long-format observations.** One row per site × indicator × month.
   Adding an indicator is an INSERT, not a migration. The composite
   primary key makes duplicate ingestion impossible, not just unlikely.
3. **Thresholds live with the indicator**, including direction
   (`above`/`below`), because NDVI fails low while PM2.5 fails high.
   A CHECK constraint forbids a threshold without a direction.
4. **Quality flags, not silent drops.** Missing readings are rows with
   `quality_flag='missing'` and a NULL value (enforced by CHECK), so
   completeness is auditable: 90 of 4,752 rows (1.9%) in this dataset.
5. **Lineage on every row.** `source_id` + `ingested_at` on each
   observation; `data_sources.is_synthetic` makes the synthetic origin
   queryable, not just documented.
6. **Indexes tied to queries.** GiST on geometry/geography (Q1–Q3, Q5),
   BRIN on `observed_on` for append-only time scans (Q4), a partial
   index for indicator-first lookups of usable rows. No decorative
   indexes; see `sql/02_indexes.sql`.

## What changes with real data

- Partition `observations` by year once rows reach tens of millions.
- Store raw payloads in a landing table; promote to `observations`
  only after validation, keeping rejected rows with their error.
- Add `valid_from`/`valid_to` to `sites` if stations move or close.
- Real protected areas (e.g. Natura 2000) arrive as MultiPolygons with
  their own source row and licence; nothing else in the schema changes.
