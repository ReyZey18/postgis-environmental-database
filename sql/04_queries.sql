-- Five headline spatial queries. Each has a portable Python twin in
-- src/demo_queries.py so the logic can be reviewed without a server.

-- Q1. Which monitoring sites fall inside a protected area? (ST_Within)
SELECT s.site_code, r.name AS region, a.name AS protected_area
FROM sites s
JOIN regions r         ON r.region_id = s.region_id
JOIN protected_areas a ON ST_Within(s.geom, a.geom)
ORDER BY s.site_code;

-- Q2. Which sites sit in the 5 km buffer around a protected area
--     (near, but not inside)? ST_DWithin on geography = metres, index-backed.
SELECT s.site_code, r.name AS region, a.name AS protected_area,
       round(ST_Distance(s.geog, a.geog)) AS distance_m
FROM sites s
JOIN regions r         ON r.region_id = s.region_id
JOIN protected_areas a ON ST_DWithin(s.geog, a.geog, 5000)
WHERE NOT ST_Within(s.geom, a.geom)
ORDER BY distance_m;

-- Q3. Nearest protected area per site, and how far (KNN operator <->).
--     LATERAL + LIMIT 1 lets the GiST index answer without a full scan.
SELECT s.site_code, r.name AS region,
       nearest.name AS nearest_area, round(nearest.distance_m) AS distance_m
FROM sites s
JOIN regions r ON r.region_id = s.region_id
CROSS JOIN LATERAL (
    SELECT a.name, ST_Distance(s.geog, a.geog) AS distance_m
    FROM protected_areas a
    ORDER BY a.geom <-> s.geom
    LIMIT 1
) nearest
ORDER BY distance_m DESC;

-- Q4. Threshold exceedances in 2026 by region and indicator.
SELECT r.name AS region, o.indicator_code,
       count(*) FILTER (
           WHERE (i.direction = 'above' AND o.value > i.threshold)
              OR (i.direction = 'below' AND o.value < i.threshold)
       ) AS exceedances,
       count(*) AS observations,
       round(100.0 * count(*) FILTER (
           WHERE (i.direction = 'above' AND o.value > i.threshold)
              OR (i.direction = 'below' AND o.value < i.threshold)
       ) / count(*), 1) AS rate_pct
FROM observations o
JOIN sites s      ON s.site_id = o.site_id
JOIN regions r    ON r.region_id = s.region_id
JOIN indicators i ON i.indicator_code = o.indicator_code
WHERE o.quality_flag = 'ok'
  AND o.observed_on >= DATE '2026-01-01'
GROUP BY r.name, o.indicator_code
ORDER BY r.name, o.indicator_code;

-- Q5. Network-gap check: each site's nearest neighbouring site.
--     The most isolated sites are where coverage is thinnest.
SELECT s.site_code, r.name AS region,
       neighbour.site_code AS nearest_site,
       round(ST_Distance(s.geog, neighbour.geog)) AS distance_m
FROM sites s
JOIN regions r ON r.region_id = s.region_id
CROSS JOIN LATERAL (
    SELECT other.site_code, other.geog
    FROM sites other
    WHERE other.site_id <> s.site_id
    ORDER BY other.geom <-> s.geom
    LIMIT 1
) neighbour
ORDER BY distance_m DESC;

-- Bonus: data-quality audit. Missing readings are counted, never hidden.
SELECT quality_flag, count(*) AS rows,
       round(100.0 * count(*) / sum(count(*)) OVER (), 2) AS pct
FROM observations
GROUP BY quality_flag;
