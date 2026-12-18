"""Day 8: burrow-track geometry from centerline polylines."""

import math
import unittest
from pathlib import Path

from scabies_kg.burrow_geometry import (
    burrow_geometry,
    compare_recorded_length,
    polyline_length,
)
from scabies_kg.csv_input import load_csv_dir

EXAMPLES = Path(__file__).parent.parent / "examples" / "synthetic_csv"


class BurrowGeometryTest(unittest.TestCase):
    def test_straight_line_tortuosity_one(self):
        geom = burrow_geometry([(0, 0), (3, 4)])
        self.assertEqual(geom.length_px, 5.0)
        self.assertEqual(geom.chord_px, 5.0)
        self.assertEqual(geom.tortuosity, 1.0)
        self.assertIsNone(geom.mean_turn_angle_deg)
        self.assertIsNone(geom.length_mm)  # no scale supplied

    def test_right_angle_turn_and_tortuosity(self):
        geom = burrow_geometry([(0, 0), (10, 0), (10, 10)])
        self.assertAlmostEqual(geom.length_px, 20.0)
        self.assertAlmostEqual(geom.chord_px, math.sqrt(200))
        self.assertAlmostEqual(geom.tortuosity, 20.0 / math.sqrt(200))
        self.assertAlmostEqual(geom.mean_turn_angle_deg, 90.0)
        self.assertEqual((geom.bbox_width_px, geom.bbox_height_px), (10.0, 10.0))

    def test_mm_only_with_scale(self):
        geom = burrow_geometry([(0, 0), (100, 0)], mm_per_px=0.05)
        self.assertAlmostEqual(geom.length_mm, 5.0)
        with self.assertRaises(ValueError):
            burrow_geometry([(0, 0), (1, 0)], mm_per_px=0)

    def test_closed_loop_tortuosity_none_not_inf(self):
        geom = burrow_geometry([(0, 0), (10, 0), (0, 0)])
        self.assertEqual(geom.chord_px, 0.0)
        self.assertIsNone(geom.tortuosity)
        self.assertAlmostEqual(geom.max_turn_angle_deg, 180.0)

    def test_duplicate_points_collapsed_and_bad_input_rejected(self):
        self.assertEqual(polyline_length([(0, 0), (0, 0), (3, 4)]), 5.0)
        with self.assertRaises(ValueError):
            burrow_geometry([(1, 1), (1, 1)])
        with self.assertRaises(ValueError):
            burrow_geometry([(0, 0), (float("nan"), 1)])

    def test_compare_recorded_length(self):
        ok = compare_recorded_length(95.4, 95.0)
        self.assertTrue(ok["within_tolerance"])
        bad = compare_recorded_length(82.5, 140.0)
        self.assertFalse(bad["within_tolerance"])
        self.assertAlmostEqual(bad["ratio"], 82.5 / 140.0)
        self.assertIsNone(compare_recorded_length(10.0, None)["ratio"])

    def test_csv_load_attaches_geometry_and_summary(self):
        kg, summary = load_csv_dir(EXAMPLES)
        props = kg.nodes["SYN_B001"].properties
        self.assertAlmostEqual(props["computed_length_px"], 82.51, places=2)
        self.assertAlmostEqual(props["tortuosity"], 1.083, places=3)
        # Recorded fields stay as recorded, separate from computed ones.
        self.assertEqual(props["length_mm"], 7.0)
        entries = {e["burrow_id"]: e for e in summary["burrow_geometry"]}
        self.assertEqual(set(entries), {"SYN_B001", "SYN_B002"})
        self.assertTrue(all(e["within_tolerance"] for e in entries.values()))
        # SYN_B003 has no polyline, so no geometry is invented for it.
        self.assertNotIn("computed_length_px",
                         kg.nodes["SYN_B003"].properties)


if __name__ == "__main__":
    unittest.main()
