"""Two SVG figures: site map and 2026 exceedance rates by region."""
from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MplPolygon

from src.demo_queries import load, q4_exceedances_by_region

ROOT = Path(__file__).resolve().parents[1]
TYPE_COLOURS = {"air_quality": "#c0392b", "river": "#2471a3",
                "urban_green": "#229954", "soil": "#b7950b"}


def make_figures(out_dir: Path | None = None) -> list[Path]:
    out = out_dir or (ROOT / "outputs")
    out.mkdir(parents=True, exist_ok=True)
    sites, observations, indicators, areas = load()

    fig, ax = plt.subplots(figsize=(8, 6))
    for area in areas:
        ax.add_patch(MplPolygon(area["ring"], closed=True, facecolor="#a9dfbf",
                                edgecolor="#1e8449", alpha=0.55, linewidth=1))
    for site_type, colour in TYPE_COLOURS.items():
        pts = [s for s in sites if s["site_type"] == site_type]
        ax.scatter([s["longitude"] for s in pts], [s["latitude"] for s in pts],
                   s=42, c=colour, edgecolors="white", linewidths=0.6,
                   label=site_type.replace("_", " "), zorder=3)
    ax.set_xlabel("Longitude"); ax.set_ylabel("Latitude")
    ax.set_title("Fictional monitoring sites and protected areas (synthetic, Lombardy)")
    ax.legend(frameon=True, fontsize=8, loc="lower left")
    ax.grid(alpha=0.25)
    map_path = out / "site_map.svg"
    fig.tight_layout(); fig.savefig(map_path, format="svg"); plt.close(fig)

    rows = [r for r in q4_exceedances_by_region(sites, observations, indicators)
            if r["indicator"] in ("pm25", "ndvi")]
    regions = sorted({r["region"] for r in rows})
    fig, ax = plt.subplots(figsize=(8, 4.2))
    width = 0.38
    for offset, code, colour in ((-width / 2, "pm25", "#c0392b"),
                                 (width / 2, "ndvi", "#229954")):
        rates = [next((r["rate_pct"] for r in rows
                       if r["region"] == region and r["indicator"] == code), 0)
                 for region in regions]
        ax.bar([i + offset for i in range(len(regions))], rates, width=width,
               label=f"{code} exceedance rate", color=colour)
    ax.set_xticks(range(len(regions)))
    ax.set_xticklabels(regions, rotation=18, ha="right", fontsize=8)
    ax.set_ylabel("% of 2026 observations beyond threshold")
    ax.set_title("2026 threshold exceedances by region (synthetic data)")
    ax.legend(fontsize=8); ax.grid(axis="y", alpha=0.25)
    chart_path = out / "exceedances_by_region.svg"
    fig.tight_layout(); fig.savefig(chart_path, format="svg"); plt.close(fig)
    return [map_path, chart_path]
