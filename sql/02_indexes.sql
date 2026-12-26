-- Indexes, each tied to a query in 04_queries.sql (no decorative indexes)

-- Q1/Q2/Q3/Q5: spatial predicates and KNN on sites and protected areas
CREATE INDEX sites_geom_gist            ON sites USING gist (geom);
CREATE INDEX sites_geog_gist            ON sites USING gist (geog);
CREATE INDEX protected_areas_geom_gist  ON protected_areas USING gist (geom);
CREATE INDEX protected_areas_geog_gist  ON protected_areas USING gist (geog);

-- Q4 + exceedance view: time-range scans over append-only observations.
-- BRIN is tiny and effective because rows arrive in date order.
CREATE INDEX observations_observed_on_brin
    ON observations USING brin (observed_on);

-- Latest-observation view and per-site history lookups
-- (the PK already covers site+indicator+date; this covers indicator-first)
CREATE INDEX observations_indicator_date_idx
    ON observations (indicator_code, observed_on DESC)
    WHERE quality_flag = 'ok';

-- Region/type filters in reporting queries
CREATE INDEX sites_region_type_idx ON sites (region_id, site_type);
