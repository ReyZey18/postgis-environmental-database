"""Generate the synthetic environmental-monitoring dataset.

48 fictional monitoring sites across six Lombardy sub-regions, 8 fictional
protected areas, and monthly observations (2024-2026) for five indicators.
Seeded and reproducible. No real sites, measurements or protected areas:
names are invented and coordinates are jittered around regional centres.
"""
from __future__ import annotations

import csv
import json
import math
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEED = 20261226

REGIONS = {  # name: (lon, lat) centre, spread in degrees
    "Milan urban": (9.19, 45.46, 0.10),
    "Po plain west": (8.85, 45.25, 0.18),
    "Po plain east": (10.35, 45.15, 0.20),
    "Pre-Alps": (9.45, 45.85, 0.20),
    "Alps": (9.85, 46.25, 0.22),
    "Oltrepo Pavese": (9.15, 44.95, 0.15),
}
SITE_TYPES = ["air_quality", "river", "urban_green", "soil"]
INDICATORS = [
    # code, name, unit, threshold (None = no exceedance concept), direction
    ("pm25", "PM2.5 monthly mean", "ug/m3", 25.0, "above"),
    ("no2", "NO2 monthly mean", "ug/m3", 40.0, "above"),
    ("ndvi", "NDVI monthly median", "index", 0.35, "below"),
    ("temp_anomaly", "Temperature anomaly", "degC", 2.0, "above"),
    ("nitrate", "River nitrate", "mg/L", 25.0, "above"),
]
# Which indicators each site type reports
TYPE_INDICATORS = {
    "air_quality": ["pm25", "no2", "temp_anomaly"],
    "river": ["nitrate", "temp_anomaly", "ndvi"],
    "urban_green": ["ndvi", "temp_anomaly", "pm25"],
    "soil": ["ndvi", "temp_anomaly"],
}
REGION_BASE = {  # plausible regional baselines, invented for the simulation
    "Milan urban": {"pm25": 27, "no2": 38, "ndvi": 0.32, "nitrate": 14},
    "Po plain west": {"pm25": 22, "no2": 28, "ndvi": 0.45, "nitrate": 18},
    "Po plain east": {"pm25": 24, "no2": 26, "ndvi": 0.47, "nitrate": 21},
    "Pre-Alps": {"pm25": 13, "no2": 16, "ndvi": 0.58, "nitrate": 9},
    "Alps": {"pm25": 8, "no2": 9, "ndvi": 0.52, "nitrate": 5},
    "Oltrepo Pavese": {"pm25": 16, "no2": 18, "ndvi": 0.50, "nitrate": 12},
}


def _polygon(rng, centre, radius_deg, vertices=9):
    ring = []
    for i in range(vertices):
        angle = 2 * math.pi * i / vertices
        r = radius_deg * rng.uniform(0.75, 1.25)
        ring.append([round(centre[0] + r * math.cos(angle), 6),
                     round(centre[1] + r * 0.72 * math.sin(angle), 6)])
    ring.append(ring[0][:])
    return ring


def generate(out_dir: Path | None = None) -> dict:
    out = out_dir or (ROOT / "data")
    out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)

    sites, site_id = [], 1
    for region, (lon, lat, spread) in REGIONS.items():
        for i in range(8):
            sites.append({
                "site_id": site_id,
                "site_code": f"SYN-{site_id:03d}",
                "name": f"Fictional {region} site {i + 1}",
                "region": region,
                "site_type": SITE_TYPES[(site_id - 1) % len(SITE_TYPES)],
                "longitude": round(lon + rng.uniform(-spread, spread), 6),
                "latitude": round(lat + rng.uniform(-spread * 0.7, spread * 0.7), 6),
                "elevation_m": round(rng.uniform(60, 1600) if region in ("Alps", "Pre-Alps")
                                     else rng.uniform(60, 300)),
                "installed_on": f"20{rng.choice([21, 22, 23])}-{rng.randint(1, 12):02d}-01",
            })
            site_id += 1

    areas = []
    area_centres = [(9.30, 45.55), (8.95, 45.35), (10.45, 45.25), (9.55, 45.90),
                    (9.95, 46.30), (9.05, 45.02), (9.65, 45.65), (10.10, 45.55)]
    for i, centre in enumerate(area_centres, start=1):
        areas.append({
            "area_id": i,
            "name": f"Fictional Protected Area {i}",
            "designation": rng.choice(["nature_reserve", "landscape_protection",
                                       "wetland_buffer"]),
            "ring": _polygon(rng, centre, rng.uniform(0.06, 0.11)),
        })

    observations = []
    for site in sites:
        base = REGION_BASE[site["region"]]
        for year in (2024, 2025, 2026):
            for month in range(1, 13):
                season = math.sin(2 * math.pi * (month - 1) / 12)
                for code in TYPE_INDICATORS[site["site_type"]]:
                    if code == "pm25":
                        value = base["pm25"] * (1 - 0.35 * season) + rng.gauss(0, 3.5)
                    elif code == "no2":
                        value = base["no2"] * (1 - 0.25 * season) + rng.gauss(0, 4)
                    elif code == "ndvi":
                        value = base["ndvi"] + 0.13 * season + rng.gauss(0, 0.035)
                        value = min(0.92, max(0.05, value))
                    elif code == "nitrate":
                        value = base["nitrate"] * (1 + 0.2 * season) + rng.gauss(0, 2.5)
                    else:  # temp_anomaly, warming trend + summer peaks
                        value = 0.7 + 0.25 * (year - 2024) + 0.9 * max(season, 0) \
                            + rng.gauss(0, 0.45)
                    # ~2% missing readings, recorded as quality flag, not dropped
                    missing = rng.random() < 0.02
                    observations.append({
                        "site_id": site["site_id"],
                        "indicator_code": code,
                        "observed_on": f"{year}-{month:02d}-01",
                        "value": "" if missing else round(max(value, 0.0), 3),
                        "quality_flag": "missing" if missing else "ok",
                        "source_id": 1,
                    })

    with open(out / "sites.csv", "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(sites[0]))
        writer.writeheader(); writer.writerows(sites)
    with open(out / "observations.csv", "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(observations[0]))
        writer.writeheader(); writer.writerows(observations)
    with open(out / "indicators.csv", "w", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["indicator_code", "name", "unit", "threshold", "direction"])
        writer.writerows(INDICATORS)
    geojson = {"type": "FeatureCollection", "features": [
        {"type": "Feature",
         "properties": {k: a[k] for k in ("area_id", "name", "designation")},
         "geometry": {"type": "Polygon", "coordinates": [a["ring"]]}}
        for a in areas]}
    (out / "protected_areas.geojson").write_text(json.dumps(geojson, indent=1))

    return {"sites": len(sites), "protected_areas": len(areas),
            "observations": len(observations), "indicators": len(INDICATORS)}


if __name__ == "__main__":
    print(generate())
