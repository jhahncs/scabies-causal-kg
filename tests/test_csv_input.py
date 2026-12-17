"""Day 7: CSV input format validation and observation-layer build."""

import shutil
import tempfile
import unittest
from pathlib import Path

from scabies_kg.csv_input import (
    CsvValidationError,
    load_csv_dir,
    parse_polyline,
    read_tables,
)
from scabies_kg.schema import CAUSAL_EDGES, EdgeType, NodeType

EXAMPLES = Path(__file__).parent.parent / "examples" / "synthetic_csv"


class CsvInputTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        shutil.copytree(EXAMPLES, self.tmp, dirs_exist_ok=True)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def rewrite(self, name, text):
        (self.tmp / name).write_text(text, encoding="utf-8")

    def test_synthetic_example_loads(self):
        kg, summary = load_csv_dir(EXAMPLES)
        self.assertEqual(
            summary["rows"],
            {"episodes": 2, "images": 3, "burrow_tracks": 3,
             "lesions": 3, "treatments": 2},
        )
        self.assertEqual(kg.nodes["SYN_B001"].type, NodeType.BURROW_TRACK)
        self.assertEqual(kg.nodes["SYN_B001"].properties["length_mm"], 7.0)
        self.assertEqual(len(kg.nodes["SYN_B001"].properties["polyline_xy"]), 4)
        self.assertEqual(kg.validate_causal_direction(), [])

    def test_observation_layer_only_no_causal_edges(self):
        kg, _ = load_csv_dir(EXAMPLES)
        self.assertFalse([e for e in kg.edges if e.type in CAUSAL_EDGES])
        self.assertFalse([e for e in kg.edges if e.type == EdgeType.INDICATES])
        recorded = [e for e in kg.edges
                    if e.properties.get("evidence_type") == "recorded_label"]
        self.assertTrue(recorded)

    def test_identifier_and_absolute_date_columns_rejected(self):
        self.rewrite(
            "episodes.csv",
            "episode_id,patient_name\nSYN_E001,Someone\n",
        )
        with self.assertRaises(CsvValidationError) as ctx:
            read_tables(self.tmp)
        self.assertTrue(any("patient_name" in e for e in ctx.exception.errors))

    def test_unknown_column_and_bad_enum_and_range_reported_together(self):
        self.rewrite(
            "images.csv",
            "image_id,episode_id,file_name,modality,body_site,"
            "captured_day_offset,quality_score,extra\n"
            "SYN_I001,SYN_E001,a.jpg,microscope,back,-1,1.5,x\n",
        )
        with self.assertRaises(CsvValidationError) as ctx:
            read_tables(self.tmp)
        joined = "\n".join(ctx.exception.errors)
        self.assertIn("unknown column 'extra'", joined)
        self.assertIn("modality", joined)
        self.assertIn("captured_day_offset", joined)
        self.assertIn("quality_score", joined)

    def test_duplicate_id_and_broken_foreign_key(self):
        self.rewrite(
            "lesions.csv",
            "lesion_id,image_id,lesion_type\n"
            "SYN_L001,SYN_I001,papule\n"
            "SYN_L001,SYN_NOPE,crust\n",
        )
        with self.assertRaises(CsvValidationError) as ctx:
            read_tables(self.tmp)
        joined = "\n".join(ctx.exception.errors)
        self.assertIn("duplicate lesion_id", joined)
        self.assertIn("no matching images row", joined)

    def test_scale_consistency_and_basename_only(self):
        self.rewrite(
            "burrow_tracks.csv",
            "burrow_id,image_id,length_mm,scale_unknown\n"
            "SYN_B001,SYN_I001,,false\n",
        )
        with self.assertRaises(CsvValidationError) as ctx:
            read_tables(self.tmp)
        self.assertTrue(any("requires length_mm" in e
                            for e in ctx.exception.errors))

    def test_parse_polyline(self):
        self.assertEqual(parse_polyline("0,0;3,4"), [(0.0, 0.0), (3.0, 4.0)])
        with self.assertRaises(ValueError):
            parse_polyline("1,2")


if __name__ == "__main__":
    unittest.main()
