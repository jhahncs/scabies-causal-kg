"""Tests for the 2026-12-15 review fixes (kept in their own file so the
daily test files stay untouched)."""

import unittest

from scabies_kg import Edge, EdgeType, Node, NodeType, build_sample_graph
from scabies_kg.graph import KnowledgeGraph
from scabies_kg.panderm import (
    PanDermConfig,
    attach_embedding_record,
    summarize_embedding,
)
from scabies_kg.schema import CAUSAL_EDGES, OBSERVATION_EDGES


class TestCausalPathSeparation(unittest.TestCase):
    def test_causal_edges_exclude_observation_and_evidence(self):
        self.assertFalse(CAUSAL_EDGES & OBSERVATION_EDGES)
        self.assertNotIn(EdgeType.INDICATES, CAUSAL_EDGES)
        self.assertIn(EdgeType.CAUSES, CAUSAL_EDGES)

    def test_mixed_path_exists_but_causal_path_does_not(self):
        # B001 reaches the clinical form only through indicates (evidence)
        # and consistent_with (observation); that is not a causal chain.
        kg = build_sample_graph()
        self.assertTrue(kg.find_paths("B001", "FORM_ORDINARY"))
        self.assertEqual(kg.find_causal_paths("B001", "FORM_ORDINARY"), [])

    def test_causal_paths_to_phenotype(self):
        kg = build_sample_graph()
        paths = kg.find_causal_paths("MITE_COMPLEMENT_INHIBITOR", "PHENO_PAPULE")
        self.assertEqual(len(paths), 1)
        self.assertEqual(
            [edge.type for edge in paths[0]], [EdgeType.MODULATES, EdgeType.CAUSES]
        )

    def test_self_loop_is_not_followed(self):
        kg = KnowledgeGraph()
        kg.add_node(Node("A", NodeType.MITE_FACTOR, "A"))
        kg.add_node(Node("B", NodeType.SKIN_BARRIER, "B"))
        kg.add_edge(Edge("A", "A", EdgeType.MODULATES))
        kg.add_edge(Edge("A", "B", EdgeType.DISRUPTS))
        paths = kg.find_paths("A", "B")
        self.assertEqual([len(path) for path in paths], [1])

    def test_max_depth_is_respected(self):
        kg = KnowledgeGraph()
        for name in "ABCD":
            kg.add_node(Node(name, NodeType.PATHWAY, name))
        kg.add_edge(Edge("A", "B", EdgeType.MEDIATES))
        kg.add_edge(Edge("B", "C", EdgeType.MEDIATES))
        kg.add_edge(Edge("C", "D", EdgeType.MEDIATES))
        self.assertEqual(kg.find_paths("A", "D", max_depth=2), [])
        self.assertEqual(len(kg.find_paths("A", "D", max_depth=3)), 1)


class TestStructuralNodeWarning(unittest.TestCase):
    def test_causal_edge_into_structural_node_is_reported(self):
        kg = KnowledgeGraph()
        kg.add_node(Node("M1", NodeType.MITE_FACTOR, "Mite factor"))
        kg.add_node(Node("S1", NodeType.BODY_SITE, "Finger web"))
        kg.add_edge(Edge("M1", "S1", EdgeType.CAUSES))
        warnings = kg.validate_causal_direction()
        self.assertEqual(len(warnings), 1)
        self.assertIn("structural node", warnings[0])

    def test_sample_graph_still_clean(self):
        self.assertEqual(build_sample_graph().validate_causal_direction(), [])


class TestPanDermRecordFixes(unittest.TestCase):
    def test_model_name_follows_variant(self):
        large = summarize_embedding("I001", [1.0], config=PanDermConfig())
        base = summarize_embedding("I001", [1.0], config=PanDermConfig(variant="base"))
        self.assertEqual(large.model_name, "PanDerm ViT-Large")
        self.assertEqual(base.model_name, "PanDerm_Base ViT-Base")

    def test_explicit_model_name_override(self):
        record = summarize_embedding(
            "I001", [1.0], config=PanDermConfig(model_name="custom")
        )
        self.assertEqual(record.model_name, "custom")

    def test_kg_stores_checkpoint_file_name_not_local_path(self):
        kg = build_sample_graph()
        config = PanDermConfig(
            checkpoint_path="/home/someone/weights/panderm_ll_data6_checkpoint-499.pth"
        )
        record = summarize_embedding("I001", [1.0], config=config)
        attach_embedding_record(kg, "I001", record)
        attached = kg.nodes["I001"].properties["panderm_embedding"]
        self.assertEqual(attached["checkpoint_file"], "panderm_ll_data6_checkpoint-499.pth")
        self.assertNotIn("checkpoint_path", attached)

    def test_attach_rejects_non_image_node(self):
        kg = build_sample_graph()
        record = summarize_embedding("B001", [1.0])
        with self.assertRaises(ValueError):
            attach_embedding_record(kg, "B001", record)


if __name__ == "__main__":
    unittest.main()
