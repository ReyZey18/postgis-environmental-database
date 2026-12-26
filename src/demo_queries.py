"""Run the five headline spatial queries without a PostGIS server.

Each function mirrors one query in sql/04_queries.sql; the SQL is the
production version, this is the portable demo of the same logic.
"""
from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

from src.spatial import distance_point_to_polygon_m, haversine_m, nearest, point_in_polygon

ROOT = Path(__file__).resolve().parents[1]


def load(data_dir: Path | None = None):
    data = data_dir or (ROOT / "data")
    with open(data / "sites.csv") as fh:
        sites = [{**r, "site_id": int(r["site_id"]),
                  "longitude": float(r["longitude"]), "latitude": float(r["latitude"])}
                 for r in csv.DictReader(fh)]
    with open(data / "observations.csv") as fh:
        observations = list(csv.DictReader(fh))
    with open(data / "indicators.csv") as fh:
        indicators = {r["indicator_code"]: r for r in csv.DictReader(fh)}
    areas = []
    for feature in json.loads((data / "protected_areas.geojson").read_text())["features"]:
        ring = [tuple(p) for p in feature["geometry"]["coordinates"][0][:-1]]
        areas.append({**feature["properties"], "ring": ring})
    return sites, observations, indicators, areas


def q1_sites_inside_protected_areas(sites, areas):
    """ST_Within(site.geom, area.geom)"""
    return [{"site_code": s["site_code"], "region": s["region"], "area": a["name"]}
            for s in sites for a in areas
            if point_in_polygon((s["longitude"], s["latitude"]), a["ring"])]


def q2_sites_within_buffer(sites, areas, buffer_m=5_000):
    """ST_DWithin(site.geog, area.geog, 5000) and not already inside"""
    rows = []
    for s in sites:
        point = (s["longitude"], s["latitude"])
        for a in areas:
            dist = distance_point_to_polygon_m(point, a["ring"])
            if 0 < dist <= buffer_m:
                rows.append({"site_code": s["site_code"], "region": s["region"],
                             "area": a["name"], "distance_m": round(dist)})
    return sorted(rows, key=lambda r: r["distance_m"])


def q3_nearest_protected_area(sites, areas):
    """KNN: ORDER BY area.geom <-> site.geom LIMIT 1, per site"""
    rows = []
    for s in sites:
        point = (s["longitude"], s["latitude"])
        best = min(areas, key=lambda a: distance_point_to_polygon_m(point, a["ring"]))
        rows.append({"site_code": s["site_code"], "region": s["region"],
                     "nearest_area": best["name"],
                     "distance_m": round(distance_point_to_polygon_m(point, best["ring"]))})
    return sorted(rows, key=lambda r: r["distance_m"], reverse=True)


def q4_exceedances_by_region(sites, observations, indicators):
    """Aggregate: threshold exceedances per region and indicator (2026)"""
    region_of = {s["site_id"]: s["region"] for s in sites}
    counts, totals = Counter(), Counter()
    for obs in observations:
        if obs["quality_flag"] != "ok" or not obs["observed_on"].startswith("2026"):
            continue
        meta = indicators[obs["indicator_code"]]
        threshold, value = float(meta["threshold"]), float(obs["value"])
        key = (region_of[int(obs["site_id"])], obs["indicator_code"])
        totals[key] += 1
        if (meta["direction"] == "above" and value > threshold) or \
           (meta["direction"] == "below" and value < threshold):
            counts[key] += 1
    return [{"region": region, "indicator": code, "exceedances": counts[(region, code)],
             "observations": totals[(region, code)],
             "rate_pct": round(100 * counts[(region, code)] / totals[(region, code)], 1)}
            for (region, code) in sorted(totals)]


def q5_nearest_neighbour_sites(sites):
    """Self-join KNN: each site's nearest other site (network-gap check)"""
    rows = []
    for s in sites:
        others = [(o, (o["longitude"], o["latitude"])) for o in sites
                  if o["site_id"] != s["site_id"]]
        other, dist = nearest((s["longitude"], s["latitude"]), others)
        rows.append({"site_code": s["site_code"], "region": s["region"],
                     "nearest_site": other["site_code"], "distance_m": round(dist)})
    return sorted(rows, key=lambda r: r["distance_m"], reverse=True)


def run_all(data_dir: Path | None = None) -> dict:
    sites, observations, indicators, areas = load(data_dir)
    return {
        "q1_inside_protected_areas": q1_sites_inside_protected_areas(sites, areas),
        "q2_within_5km_buffer": q2_sites_within_buffer(sites, areas),
        "q3_nearest_protected_area": q3_nearest_protected_area(sites, areas),
        "q4_exceedances_2026_by_region": q4_exceedances_by_region(
            sites, observations, indicators),
        "q5_nearest_neighbour_sites": q5_nearest_neighbour_sites(sites),
        "data_quality": dict(Counter(o["quality_flag"] for o in observations)),
    }
