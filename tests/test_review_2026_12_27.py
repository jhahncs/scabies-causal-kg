"""Review fixes, 2026-12-27.

Kept in its own file so the daily test files stay untouched. Covers the
CSV loader guards (cross-table ID collision, header whitespace, ragged
rows, non-finite numbers), the shared OptimusKG node-id helper, the
anchor/loader merge, and relation-aware path descriptions.
"""

import csv
import shutil
import tempfile
import unittest
from pathlib import Path

from scabies_kg import Edge, EdgeType, Node, NodeType
from scabies_kg.anchors import anchor_node_id, merge_scabies_anchor
from scabies_kg.csv_input import (
    CsvValidationError,
    build_graph_from_tables,
    read_tables,
)
from scabies_kg.graph import KnowledgeGraph
from scabies_kg.optimus_kg import extract_subgraph_from_rows, node_internal_id

SYNTHETIC_CSV = Path(__file__).resolve().parent.parent / "examples" / "synthetic_csv"


def _copy_csv_dir(target: Path) -> Path:
    for path in SYNTHETIC_CSV.glob("*.csv"):
        shutil.copy(path, target / path.name)
    return target


def _rewrite(path: Path, transform) -> None:
    lines = path.read_text(encoding="utf-8").splitlines()
    path.write_text("\n".join(transform(lines)) + "\n", encoding="utf-8")


class CsvGuardTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.csv_dir = _copy_csv_dir(Path(self._tmp.name))

    def tearDown(self):
        self._tmp.cleanup()

    def test_synthetic_csv_still_loads(self):
        tables = read_tables(self.csv_dir)
        self.assertTrue(tables["episodes"])
        build_graph_from_tables(tables)

    def test_id_reused_across_tables_is_a_validation_error(self):
        with (self.csv_dir / "episodes.csv").open(encoding="utf-8") as handle:
            episode_id = next(csv.DictReader(handle))["episode_id"]
        # Rows referencing the old image_id would break the foreign key,
        # so keep only the headers of the dependent tables.
        for table in ("burrow_tracks", "lesions"):
            _rewrite(self.csv_dir / f"{table}.csv", lambda lines: lines[:1])

        def set_first_image_id(lines):
            header = lines[0].split(",")
            index = header.index("image_id")
            cells = lines[1].split(",")
            cells[index] = episode_id
            lines[1] = ",".join(cells)
            return lines

        _rewrite(self.csv_dir / "images.csv", set_first_image_id)
        with self.assertRaises(CsvValidationError) as caught:
            read_tables(self.csv_dir)
        self.assertIn("unique across tables", str(caught.exception))

    def test_header_whitespace_is_stripped_from_row_keys(self):
        _rewrite(
            self.csv_dir / "episodes.csv",
            lambda lines: [lines[0].replace("episode_id", " episode_id")] + lines[1:],
        )
        tables = read_tables(self.csv_dir)  # must not report empty ids
        self.assertTrue(all(row["episode_id"] for row in tables["episodes"]))

    def test_row_with_extra_fields_is_reported(self):
        _rewrite(
            self.csv_dir / "episodes.csv",
            lambda lines: [lines[0], lines[1] + ",junk"] + lines[2:],
        )
        with self.assertRaises(CsvValidationError) as caught:
            read_tables(self.csv_dir)
        self.assertIn("extra field", str(caught.exception))

    def test_short_row_is_reported(self):
        _rewrite(
            self.csv_dir / "episodes.csv",
            lambda lines: [lines[0], lines[1].rsplit(",", 1)[0]] + lines[2:],
        )
        with self.assertRaises(CsvValidationError) as caught:
            read_tables(self.csv_dir)
        self.assertIn("shorter than the header", str(caught.exception))

    def test_non_finite_number_is_rejected(self):
        def set_first_size(lines):
            header = lines[0].split(",")
            index = header.index("size_mm")
            cells = lines[1].split(",")
            cells[index] = "nan"
            lines[1] = ",".join(cells)
            return lines

        _rewrite(self.csv_dir / "lesions.csv", set_first_size)
        with self.assertRaises(CsvValidationError) as caught:
            read_tables(self.csv_dir)
        self.assertIn("finite number", str(caught.exception))


class NodeIdHelperTest(unittest.TestCase):
    def test_loader_and_anchors_share_one_id_format(self):
        self.assertEqual(
            node_internal_id("DIS", "MONDO_0004389"),
            anchor_node_id("DIS", "MONDO_0004389"),
        )

    def test_loader_built_nodes_use_the_helper_id(self):
        node_rows = [
            {"id": "HP_6000899", "label": "PHE",
             "properties": '{"name": "Positive skin scabies test"}'},
            {"id": "HP_0430117", "label": "PHE",
             "properties": '{"name": "Positive skin infectious agent test"}'},
        ]
        edge_rows = [{"from": "HP_6000899", "to": "HP_0430117",
                      "label": "phenotype_phenotype", "relation": "parent-child"}]
        kg = extract_subgraph_from_rows(node_rows, edge_rows, ["scabies"])
        self.assertIn(node_internal_id("PHE", "HP_6000899"), kg.nodes)

    def test_anchor_merges_into_a_loader_subgraph_without_duplicates(self):
        node_rows = [
            {"id": "HP_6000899", "label": "PHE",
             "properties": '{"name": "Positive skin scabies test"}'},
            {"id": "HP_0430117", "label": "PHE",
             "properties": '{"name": "Positive skin infectious agent test"}'},
        ]
        edge_rows = [{"from": "HP_6000899", "to": "HP_0430117",
                      "label": "phenotype_phenotype", "relation": "parent-child"}]
        kg = extract_subgraph_from_rows(node_rows, edge_rows, ["scabies"])
        before = len(kg.nodes)
        summary = merge_scabies_anchor(kg)
        seed_id = node_internal_id("PHE", "HP_6000899")
        # The phenotype the loader already provided is reused, not added
        # again, and its OptimusKG properties survive the merge.
        self.assertNotIn(seed_id, summary["added_nodes"])
        self.assertEqual(len(kg.nodes), before + len(summary["added_nodes"]))
        self.assertEqual(kg.nodes[seed_id].properties.get("optimuskg_id"), "HP_6000899")
        self.assertEqual(kg.validate_causal_direction(), [])
        # Merging twice changes nothing.
        again = merge_scabies_anchor(kg)
        self.assertEqual(again["added_nodes"], [])
        self.assertEqual(again["added_edges"], [])


class DescribePathTest(unittest.TestCase):
    def test_association_path_shows_the_curated_relation(self):
        kg = KnowledgeGraph()
        kg.add_node(Node("A", NodeType.DISEASE, "mite infestation"))
        kg.add_node(Node("B", NodeType.HOST_GENE, "IL31"))
        kg.add_edge(Edge("A", "B", EdgeType.ASSOCIATED_WITH,
                         {"optimuskg_relation": "disease_protein"}))
        described = kg.describe_path(kg.find_paths("A", "B")[0])
        self.assertIn("associated_with:disease_protein", described)

    def test_plain_edge_keeps_its_type_only(self):
        kg = KnowledgeGraph()
        kg.add_node(Node("M", NodeType.MITE_FACTOR, "Mite protease"))
        kg.add_node(Node("S", NodeType.SKIN_BARRIER, "Skin barrier"))
        kg.add_edge(Edge("M", "S", EdgeType.DISRUPTS))
        described = kg.describe_path(kg.find_paths("M", "S")[0])
        self.assertIn("-disrupts->", described)
        self.assertNotIn(":", described)


if __name__ == "__main__":
    unittest.main()
