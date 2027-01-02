import unittest

from scabies_kg.metapath import compare_paths_to
from scabies_kg.sample_data import build_sample_graph

SOURCES = [
    "MITE_PROTEASE",
    "MITE_COMPLEMENT_INHIBITOR",
    "MITE_ARGININE_KINASE",
    "IL17A",
    "B001",
]


class PathComparisonTest(unittest.TestCase):
    def setUp(self):
        self.rows = compare_paths_to(
            build_sample_graph(), "PHENO_PAPULE", SOURCES
        )

    def test_all_paths_to_one_finding_ranked_together(self):
        # Arginine kinase (literature+literature, 1.0) > protease (0.7)
        # > complement inhibitor (unverified edge, 0.6) > IL17A (0.55).
        self.assertEqual(
            [(r["rank"], r["source"], r["score"]) for r in self.rows],
            [
                (1, "MITE_ARGININE_KINASE", 1.0),
                (2, "MITE_PROTEASE", 0.7),
                (3, "MITE_COMPLEMENT_INHIBITOR", 0.6),
                (4, "IL17A", 0.55),
            ],
        )

    def test_per_edge_evidence_and_source_presence(self):
        arginine = self.rows[0]
        self.assertEqual(arginine["edges_with_source"], 2)
        self.assertEqual(
            [e["source_pmid"] for e in arginine["edges"]],
            ["36451837", "25730203"],
        )
        complement = self.rows[2]
        self.assertEqual(complement["unverified_edges"], 1)
        flagged = complement["edges"][0]
        self.assertEqual(flagged["evidence_type"], "unverified")
        self.assertFalse(flagged["has_source"])
        self.assertIsNone(flagged["source_pmid"])

    def test_missing_evidence_stays_absent_not_invented(self):
        il17a = self.rows[3]
        self.assertEqual(il17a["missing_evidence_edges"], 1)
        self.assertIsNone(il17a["edges"][0]["evidence_type"])
        self.assertEqual(il17a["edges_with_source"], 0)

    def test_observation_source_contributes_no_row(self):
        # B001 reaches the phenotype only via indicates/consistent_with.
        self.assertNotIn("B001", [r["source"] for r in self.rows])

    def test_unknown_nodes_rejected(self):
        kg = build_sample_graph()
        with self.assertRaises(ValueError):
            compare_paths_to(kg, "NOPE", SOURCES)
        with self.assertRaises(ValueError):
            compare_paths_to(kg, "PHENO_PAPULE", ["NOPE"])


if __name__ == "__main__":
    unittest.main()
