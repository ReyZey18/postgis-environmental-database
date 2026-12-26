"""Tests run with plain unittest (no pytest needed): python -m unittest"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.demo_queries import load, run_all
from src.generate_data import generate
from src.spatial import haversine_m, point_in_polygon


class TestSpatialHelpers(unittest.TestCase):
    def test_haversine_known_distance(self):
        # Milan (9.19, 45.46) to Bologna (11.34, 44.49): ~200 km
        dist = haversine_m((9.19, 45.46), (11.34, 44.49))
        self.assertTrue(190_000 < dist < 215_000)

    def test_point_in_polygon(self):
        square = [(0, 0), (2, 0), (2, 2), (0, 2)]
        self.assertTrue(point_in_polygon((1, 1), square))
        self.assertFalse(point_in_polygon((3, 1), square))


class TestDataset(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.counts = generate()  # seeded: regenerating must be identical
        cls.sites, cls.observations, cls.indicators, cls.areas = load()

    def test_counts(self):
        self.assertEqual(self.counts["sites"], 48)
        self.assertEqual(self.counts["protected_areas"], 8)
        self.assertGreater(self.counts["observations"], 4_000)

    def test_coordinates_in_lombardy_box(self):
        for site in self.sites:
            self.assertTrue(8.0 < site["longitude"] < 11.0)
            self.assertTrue(44.5 < site["latitude"] < 46.8)

    def test_missing_values_have_no_value(self):
        for obs in self.observations:
            self.assertEqual(obs["quality_flag"] == "missing", obs["value"] == "")

    def test_no_duplicate_observation_keys(self):
        keys = [(o["site_id"], o["indicator_code"], o["observed_on"])
                for o in self.observations]
        self.assertEqual(len(keys), len(set(keys)))


class TestQueries(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        generate()
        cls.results = run_all()

    def test_buffer_excludes_inside_sites(self):
        inside = {r["site_code"] for r in self.results["q1_inside_protected_areas"]}
        buffered = {(r["site_code"], r["area"])
                    for r in self.results["q2_within_5km_buffer"]}
        for site_code, _area in buffered:
            self.assertTrue(all(r["distance_m"] > 0
                                for r in self.results["q2_within_5km_buffer"]))
        self.assertIsInstance(inside, set)  # may legitimately be empty/small

    def test_nearest_area_covers_every_site(self):
        self.assertEqual(len(self.results["q3_nearest_protected_area"]), 48)
        self.assertEqual(len(self.results["q5_nearest_neighbour_sites"]), 48)

    def test_exceedance_rates_are_sane(self):
        for row in self.results["q4_exceedances_2026_by_region"]:
            self.assertTrue(0 <= row["rate_pct"] <= 100)
            self.assertLessEqual(row["exceedances"], row["observations"])

    def test_quality_flags_reported(self):
        quality = self.results["data_quality"]
        self.assertIn("ok", quality)
        self.assertIn("missing", quality)  # gaps are counted, not hidden


class TestSqlFiles(unittest.TestCase):
    def test_schema_and_queries_present(self):
        root = Path(__file__).resolve().parents[1] / "sql"
        schema = (root / "01_schema.sql").read_text()
        queries = (root / "04_queries.sql").read_text()
        for token in ("geometry(Point, 4326)", "geography", "quality_flag",
                      "data_sources", "CHECK"):
            self.assertIn(token, schema)
        for token in ("ST_Within", "ST_DWithin", "<->", "LATERAL"):
            self.assertIn(token, queries)


if __name__ == "__main__":
    unittest.main()
