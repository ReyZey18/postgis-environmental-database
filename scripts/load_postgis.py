"""Load data/ into PostGIS. Requires: docker compose up -d, psycopg installed.

Usage:
    DATABASE_URL=postgresql://env:env@localhost:5433/envdb \
        python scripts/load_postgis.py
"""
import csv
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    try:
        import psycopg
    except ImportError:
        print("Install the optional driver first: pip install 'psycopg[binary]'")
        return 1
    url = os.environ.get("DATABASE_URL",
                         "postgresql://env:env@localhost:5433/envdb")
    with psycopg.connect(url, autocommit=True) as conn:
        for name in ("01_schema.sql", "02_indexes.sql", "03_seed_reference.sql"):
            conn.execute((ROOT / "sql" / name).read_text())
            print("applied", name)
        region_ids = dict(conn.execute("SELECT name, region_id FROM regions"))
        source_id = conn.execute(
            "SELECT source_id FROM data_sources WHERE name='synthetic-generator-v1'"
        ).fetchone()[0]

        with open(ROOT / "data" / "sites.csv") as fh:
            for r in csv.DictReader(fh):
                conn.execute(
                    """INSERT INTO sites (site_code, name, region_id, site_type,
                           geom, elevation_m, installed_on)
                       VALUES (%s,%s,%s,%s,
                           ST_SetSRID(ST_MakePoint(%s,%s),4326),%s,%s)
                       ON CONFLICT (site_code) DO NOTHING""",
                    (r["site_code"], r["name"], region_ids[r["region"]],
                     r["site_type"], r["longitude"], r["latitude"],
                     r["elevation_m"], r["installed_on"]))
        site_ids = dict(conn.execute("SELECT site_code, site_id FROM sites"))
        code_of = {}
        with open(ROOT / "data" / "sites.csv") as fh:
            for r in csv.DictReader(fh):
                code_of[int(r["site_id"])] = site_ids[r["site_code"]]

        geojson = json.loads((ROOT / "data" / "protected_areas.geojson").read_text())
        for feature in geojson["features"]:
            props = feature["properties"]
            conn.execute(
                """INSERT INTO protected_areas (name, designation, geom)
                   VALUES (%s,%s, ST_Multi(ST_SetSRID(
                       ST_GeomFromGeoJSON(%s),4326)))
                   ON CONFLICT (name) DO NOTHING""",
                (props["name"], props["designation"],
                 json.dumps(feature["geometry"])))

        with open(ROOT / "data" / "observations.csv") as fh:
            rows = [(code_of[int(r["site_id"])], r["indicator_code"],
                     r["observed_on"], r["value"] or None,
                     r["quality_flag"], source_id)
                    for r in csv.DictReader(fh)]
        with conn.cursor() as cur:
            cur.executemany(
                """INSERT INTO observations
                   (site_id, indicator_code, observed_on, value,
                    quality_flag, source_id)
                   VALUES (%s,%s,%s,%s,%s,%s)
                   ON CONFLICT DO NOTHING""", rows)
        for table in ("sites", "protected_areas", "observations"):
            count = conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
            print(table, count)
    return 0


if __name__ == "__main__":
    sys.exit(main())
