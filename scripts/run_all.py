"""Regenerate data, run the five demo queries, write outputs + figures.

No database server needed. For the real PostGIS path see README.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.demo_queries import run_all
from src.figures import make_figures
from src.generate_data import generate

if __name__ == "__main__":
    print("data:", generate())
    results = run_all()
    out = Path(__file__).resolve().parents[1] / "outputs"
    out.mkdir(exist_ok=True)
    (out / "query_results.json").write_text(json.dumps(results, indent=1))
    for key, rows in results.items():
        print(key, len(rows) if isinstance(rows, list) else rows)
    print("figures:", [str(p) for p in make_figures()])
