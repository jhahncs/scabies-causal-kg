import json
import unittest

from scabies_kg import EdgeType
from scabies_kg.optimus_kg import extract_subgraph_from_rows, find_seed_nodes

NODE_ROWS = [
    {"id": "MONDO:001", "label": "DIS",
     "properties": json.dumps({"name": "scabies"})},
    {"id": "HP:001", "label": "PHE",
     "properties": json.dumps({"name": "Pruritus"})},
    {"id": "ENSG001", "label": "GEN",
     "properties": json.dumps({"symbol": "IL17A"})},
    {"id": "MONDO:999", "label": "DIS",
     "properties": json.dumps({"name": "other disease"})},
]

EDGE_ROWS = [
    {"from": "MONDO:001", "to": "HP:001", "label": "DIS-PHE",
     "relation": "HAS_PHENOTYPE"},
    # Reverse duplicate; must be de-duplicated.
    {"from": "HP:001", "to": "MONDO:001", "label": "DIS-PHE",
     "relation": "HAS_PHENOTYPE"},
    {"from": "MONDO:001", "to": "ENSG001", "label": "DIS-GEN",
     "relation": "ASSOCIATED_WITH"},
    # Unrelated edge; must not be extracted.
    {"from": "MONDO:999", "to": "ENSG001", "label": "DIS-GEN",
     "relation": "ASSOCIATED_WITH"},
]


class TestOptimusKGLoader(unittest.TestCase):
    def test_find_seed_nodes(self):
        seeds = find_seed_nodes(NODE_ROWS, ["scabies"])
        self.assertEqual(set(seeds), {"MONDO:001"})

    def test_extract_subgraph_dedupes_and_maps(self):
        kg = extract_subgraph_from_rows(NODE_ROWS, EDGE_ROWS, ["scabies"])
        self.assertEqual(len(kg.nodes), 3)  # scabies, Pruritus, IL17A
        self.assertEqual(len(kg.edges), 2)  # reverse duplicate removed
        for edge in kg.edges:
            self.assertEqual(edge.type, EdgeType.ASSOCIATED_WITH)
            self.assertEqual(
                edge.properties["evidence_type"], "optimuskg_association"
            )


if __name__ == "__main__":
    unittest.main()


class TestCoverageSummary(unittest.TestCase):
    def test_mentions_are_not_seeds(self):
        from scabies_kg.optimus_kg import inspect_from_rows

        rows = NODE_ROWS + [
            {"id": "CHEMBL1", "label": "DRG",
             "properties": json.dumps(
                 {"name": "PERMETHRIN",
                  "mrdef": "used in the treatment of scabies"})},
        ]
        kg, summary = inspect_from_rows(rows, EDGE_ROWS, ["scabies"])
        self.assertEqual(
            [seed["id"] for seed in summary["seed_nodes"]], ["MONDO:001"]
        )
        self.assertEqual(
            [m["id"] for m in summary["property_mentions_not_seed"]],
            ["CHEMBL1"],
        )
        self.assertEqual(summary["subgraph"]["nodes"], len(kg.nodes))
        self.assertEqual(
            summary["subgraph"]["edges_by_relation"],
            {"ASSOCIATED_WITH": 1, "HAS_PHENOTYPE": 1},
        )
