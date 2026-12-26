"""Small spatial helpers mirroring the PostGIS queries in sql/04_queries.sql.

Pure standard library, so the demo runs without a PostGIS server.
Coordinates are (longitude, latitude) in EPSG:4326 throughout.
"""
from __future__ import annotations

import math

EARTH_RADIUS_M = 6_371_008.8


def haversine_m(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Great-circle distance in metres (~ ST_Distance on geography)."""
    lon1, lat1 = map(math.radians, a)
    lon2, lat2 = map(math.radians, b)
    dlon, dlat = lon2 - lon1, lat2 - lat1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(h))


def point_in_polygon(point: tuple[float, float], ring: list[tuple[float, float]]) -> bool:
    """Ray-casting test (~ ST_Within for a point and a simple polygon)."""
    x, y = point
    inside = False
    n = len(ring)
    for i in range(n):
        x1, y1 = ring[i]
        x2, y2 = ring[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            x_cross = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x_cross > x:
                inside = not inside
    return inside


def distance_point_to_polygon_m(
    point: tuple[float, float], ring: list[tuple[float, float]]
) -> float:
    """0 if inside, else min distance to a vertex/edge sample.

    Approximation for the demo only; PostGIS ST_Distance is exact.
    Edges are sampled every ~200 m, plenty at this scale.
    """
    if point_in_polygon(point, ring):
        return 0.0
    best = math.inf
    n = len(ring)
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]
        steps = max(2, int(haversine_m(a, b) // 200) + 1)
        for s in range(steps + 1):
            t = s / steps
            sample = (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
            best = min(best, haversine_m(point, sample))
    return best


def nearest(point, candidates):
    """Return (candidate, distance_m) for the closest candidate point.

    Mirrors the PostGIS KNN operator: ORDER BY geom <-> point LIMIT 1.
    `candidates` is an iterable of (item, (lon, lat)).
    """
    return min(((item, haversine_m(point, coord)) for item, coord in candidates),
               key=lambda pair: pair[1])
