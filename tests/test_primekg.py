import csv
import tempfile
import unittest
from pathlib import Path

from scabies_kg import EdgeType, extract_keyword_subgraph, find_seed_nodes

FIELDS = [
    "relation", "display_relation",
    "x_id", "x_type", "x_name", "x_source",
    "y_id", "y_type", "y_name", "y_source",
]

ROWS = [
    {
        "relation": "disease_phenotype_positive",
        "display_relation": "phenotype present",
        "x_id": "MONDO_001", "x_type": "disease", "x_name": "scabies",
        "x_source": "MONDO",
        "y_id": "HP_001", "y_type": "effect/phenotype", "y_name": "Pruritus",
        "y_source": "HPO",
    },
    {
        # Reverse duplicate of the row above; must be de-duplicated.
        "relation": "disease_phenotype_positive",
        "display_relation": "phenotype present",
        "x_id": "HP_001", "x_type": "effect/phenotype", "x_name": "Pruritus",
        "x_source": "HPO",
        "y_id": "MONDO_001", "y_type": "disease", "y_name": "scabies",
        "y_source": "MONDO",
    },
    {
        "relation": "disease_protein",
        "display_relation": "associated with",
        "x_id": "MONDO_001", "x_type": "disease", "x_name": "scabies",
        "x_source": "MONDO",
        "y_id": "1234", "y_type": "gene/protein", "y_name": "IL17A",
        "y_source": "NCBI",
    },
    {
        # Unrelated row; must not be extracted.
        "relation": "disease_protein",
        "display_relation": "associated with",
        "x_id": "MONDO_999", "x_type": "disease", "x_name": "other disease",
        "x_source": "MONDO",
        "y_id": "5678", "y_type": "gene/protein", "y_name": "OTHER",
        "y_source": "NCBI",
    },
]


class TestPrimeKGLoader(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "kg.csv"
        with open(self.path, "w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows(ROWS)

    def tearDown(self):
        self.tmp.cleanup()

    def test_find_seed_nodes(self):
        seeds = find_seed_nodes(self.path, ["scabies"])
        self.assertEqual(seeds, {("MONDO_001", "disease", "scabies")})

    def test_extract_subgraph_dedupes_and_maps(self):
        kg = extract_keyword_subgraph(self.path, ["scabies"])
        self.assertEqual(len(kg.nodes), 3)  # scabies, Pruritus, IL17A
        self.assertEqual(len(kg.edges), 2)  # reverse duplicate removed
        for edge in kg.edges:
            self.assertEqual(edge.type, EdgeType.ASSOCIATED_WITH)
            self.assertEqual(edge.properties["evidence_type"], "primekg_association")


if __name__ == "__main__":
    unittest.main()
