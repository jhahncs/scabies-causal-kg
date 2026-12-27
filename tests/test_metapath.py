import unittest

from scabies_kg.graph import KnowledgeGraph
from scabies_kg.metapath import (
    Metapath,
    metapath_of,
    rank_candidate_paths,
    score_path,
    summarize_metapaths,
)
from scabies_kg.sample_data import build_sample_graph
from scabies_kg.schema import Edge, EdgeType, Node, NodeType


class MetapathTest(unittest.TestCase):
    def test_describe_and_shape_validation(self):
        pattern = Metapath(
            (NodeType.MITE_FACTOR, NodeType.SKIN_BARRIER, NodeType.VISUAL_PHENOTYPE),
            (EdgeType.DISRUPTS, EdgeType.CAUSES),
        )
        self.assertEqual(
            pattern.describe(),
            "MiteFactor -disrupts-> SkinBarrier -causes-> VisualPhenotype",
        )
        with self.assertRaises(ValueError):
            Metapath((NodeType.MITE_FACTOR,), (EdgeType.DISRUPTS,))

    def test_non_causal_edges_rejected(self):
        for edge_type in (
            EdgeType.ASSOCIATED_WITH,
            EdgeType.INDICATES,
            EdgeType.CONSISTENT_WITH,
            EdgeType.HAS_IMAGE,
        ):
            with self.assertRaises(ValueError):
                Metapath(
                    (NodeType.MITE_FACTOR, NodeType.VISUAL_PHENOTYPE),
                    (edge_type,),
                )

    def test_sample_ranking_orders_by_evidence(self):
        kg = build_sample_graph()
        # literature + candidate (mean 0.7) is the only protease path.
        protease = rank_candidate_paths(kg, "MITE_PROTEASE", "PHENO_PAPULE")
        self.assertEqual(len(protease), 1)
        self.assertAlmostEqual(protease[0].score, 0.7)
        self.assertEqual(protease[0].direction_consistency, 1.0)
        # The complement-inhibitor edge was flagged unverified on
        # 2026-12-27 (no source links a mite complement inhibitor to Th17),
        # so its path now scores unverified + literature: mean 0.6.
        complement = rank_candidate_paths(
            kg, "MITE_COMPLEMENT_INHIBITOR", "PHENO_PAPULE"
        )
        self.assertAlmostEqual(complement[0].score, 0.6)
        # The arginine-kinase path is literature-backed on both edges and
        # therefore ranks above it.
        arginine = rank_candidate_paths(
            kg, "MITE_ARGININE_KINASE", "PHENO_PAPULE"
        )
        self.assertAlmostEqual(arginine[0].score, 1.0)
        self.assertGreater(arginine[0].score, complement[0].score)

    def test_missing_evidence_is_neutral_and_flagged(self):
        kg = build_sample_graph()
        ranked = rank_candidate_paths(kg, "IL17A", "PHENO_PAPULE")
        self.assertEqual(len(ranked), 1)
        # participates_in has no evidence_type (neutral 0.5, flagged),
        # mediates is transcriptome_candidate (0.6): mean 0.55.
        self.assertAlmostEqual(ranked[0].mean_evidence, 0.55)
        self.assertEqual(ranked[0].missing_evidence_edges, 1)

    def test_observation_and_association_paths_never_ranked(self):
        kg = build_sample_graph()
        # Burrow -> phenotype would need indicates/consistent_with edges.
        self.assertEqual(rank_candidate_paths(kg, "B001", "PHENO_PAPULE"), [])
        self.assertEqual(rank_candidate_paths(kg, "B001", "FORM_ORDINARY"), [])

    def test_exclude_direct_and_direction_penalty(self):
        kg = KnowledgeGraph()
        kg.add_node(Node("A", NodeType.MITE_FACTOR, "A"))
        kg.add_node(Node("B", NodeType.VISUAL_PHENOTYPE, "B"))
        kg.add_node(Node("C", NodeType.SKIN_BARRIER, "C"))
        kg.add_edge(Edge("A", "B", EdgeType.CAUSES,
                         {"evidence_type": "literature"}))
        kg.add_edge(Edge("A", "C", EdgeType.DISRUPTS,
                         {"evidence_type": "literature"}))
        kg.add_edge(Edge("C", "B", EdgeType.CAUSES,
                         {"evidence_type": "literature"}))
        ranked = rank_candidate_paths(kg, "A", "B")
        self.assertEqual([r.length for r in ranked], [1, 2])  # tie: shorter first
        mediated = rank_candidate_paths(kg, "A", "B", exclude_direct=True)
        self.assertEqual([r.length for r in mediated], [2])

        # A step against tier order halves direction consistency.
        kg.add_node(Node("D", NodeType.MITE_FACTOR, "D"))
        kg.add_edge(Edge("B", "D", EdgeType.CAUSES,
                         {"evidence_type": "literature"}))
        backward = score_path(kg, [kg.edges[-1]])
        self.assertEqual(backward.direction_consistency, 0.0)
        self.assertEqual(backward.score, 0.0)

    def test_metapath_of_and_summary(self):
        kg = build_sample_graph()
        path = kg.find_causal_paths("MITE_PROTEASE", "PHENO_PAPULE")[0]
        self.assertEqual(
            metapath_of(kg, path).describe(),
            "MiteFactor -disrupts-> SkinBarrier -causes-> VisualPhenotype",
        )
        ranked = rank_candidate_paths(kg, "MITE_PROTEASE", "PHENO_PAPULE")
        summary = summarize_metapaths(ranked)
        self.assertEqual(summary[0]["instances"], 1)
        self.assertEqual(summary[0]["best_score"], 0.7)


if __name__ == "__main__":
    unittest.main()
