"""Day 16: OptimusKG undirected column + dropped-edge counts.

Real LCC v3.2 (checked 2026-12-26): 19,495,372 undirected=true and
2,338,258 false of 21,833,630 edges; directed edges include PARENT
hierarchy, so reverse directed edges must not be merged.
"""

import json
import unittest

from scabies_kg.optimus_kg import extract_subgraph_from_rows, inspect_from_rows

NODES = [
    {"id": "MONDO_0004389", "label": "DIS",
     "properties": json.dumps({"name": "mite infestation"})},
    {"id": "MONDO_0002875", "label": "DIS",
     "properties": json.dumps({"name": "parasitic disease"})},
    {"id": "ENSG1", "label": "GEN",
     "properties": json.dumps({"symbol": "IL31"})},
    {"id": "GO_1", "label": "MFN",
     "properties": json.dumps({"name": "some function"})},
]


def edge(source, target, relation, undirected):
    return {"from": source, "to": target, "label": "X-Y",
            "relation": relation, "undirected": undirected}


class TestUndirectedColumn(unittest.TestCase):
    def test_undirected_reverse_duplicate_merged(self):
        rows = [edge("MONDO_0004389", "ENSG1", "ASSOCIATED_WITH", True),
                edge("ENSG1", "MONDO_0004389", "ASSOCIATED_WITH", True)]
        kg = extract_subgraph_from_rows(NODES, rows, ["mite infestation"])
        self.assertEqual(len(kg.edges), 1)
        self.assertTrue(kg.edges[0].properties["optimuskg_undirected"])

    def test_directed_reverse_edge_kept_separate(self):
        rows = [edge("MONDO_0002875", "MONDO_0004389", "PARENT", False),
                edge("MONDO_0004389", "MONDO_0002875", "PARENT", False)]
        kg = extract_subgraph_from_rows(NODES, rows, ["mite infestation"])
        self.assertEqual(len(kg.edges), 2)
        directions = {(e.source, e.target) for e in kg.edges}
        self.assertEqual(len(directions), 2)
        self.assertFalse(kg.edges[0].properties["optimuskg_undirected"])

    def test_directed_exact_duplicate_still_deduped(self):
        rows = [edge("MONDO_0002875", "MONDO_0004389", "PARENT", False)] * 2
        kg = extract_subgraph_from_rows(NODES, rows, ["mite infestation"])
        self.assertEqual(len(kg.edges), 1)

    def test_missing_column_keeps_legacy_undirected(self):
        rows = [{"from": "MONDO_0004389", "to": "ENSG1",
                 "label": "DIS-GEN", "relation": "ASSOCIATED_WITH"},
                {"from": "ENSG1", "to": "MONDO_0004389",
                 "label": "DIS-GEN", "relation": "ASSOCIATED_WITH"}]
        kg = extract_subgraph_from_rows(NODES, rows, ["mite infestation"])
        self.assertEqual(len(kg.edges), 1)

    def test_extraction_stats_count_dropped(self):
        rows = [
            edge("MONDO_0004389", "ENSG1", "ASSOCIATED_WITH", True),
            edge("ENSG1", "MONDO_0004389", "ASSOCIATED_WITH", True),
            edge("MONDO_0002875", "MONDO_0004389", "PARENT", False),
            edge("MONDO_0004389", "GO_1", "HAS_FUNCTION", True),
            edge("MONDO_0004389", "MISSING", "ASSOCIATED_WITH", True),
        ]
        kg, summary = inspect_from_rows(NODES, rows, ["mite infestation"])
        stats = summary["subgraph"]["extraction"]
        self.assertEqual(len(kg.edges), 2)
        self.assertEqual(stats["seed_touching_rows"], 5)
        self.assertEqual(stats["kept_directed"], 1)
        self.assertEqual(stats["kept_undirected"], 1)
        self.assertEqual(stats["deduped_rows"], 1)
        self.assertEqual(stats["dropped_unmapped_label"], 1)
        self.assertEqual(stats["dropped_unmapped_by_label"], {"MFN": 1})
        self.assertEqual(stats["dropped_missing_node"], 1)


if __name__ == "__main__":
    unittest.main()
