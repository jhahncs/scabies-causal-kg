import unittest

from scabies_kg import EdgeType, Node, NodeType, build_sample_graph
from scabies_kg.anchors import (
    SCABIES_NODE_ID,
    anchor_node_id,
    build_anchored_sample_graph,
    merge_scabies_anchor,
)
from scabies_kg.graph import KnowledgeGraph

MITE = anchor_node_id("DIS", "MONDO_0004389")
HP_TEST = anchor_node_id("PHE", "HP_6000899")
PERMETHRIN = anchor_node_id("DRG", "CHEMBL1525")
CROTAMITON = anchor_node_id("DRG", "CHEMBL3183440")


class TestScabiesAnchor(unittest.TestCase):
    def test_anchor_alone(self):
        kg = KnowledgeGraph()
        summary = merge_scabies_anchor(kg)
        # Local scabies node + 4 OptimusKG anchors, 4 edges, and no
        # clinical-form link without the synthetic episode.
        self.assertEqual(len(kg.nodes), 5)
        self.assertEqual(len(kg.edges), 4)
        self.assertEqual(len(summary["added_nodes"]), 5)
        self.assertEqual(kg.validate_causal_direction(), [])

    def test_scabies_node_is_local_not_optimuskg(self):
        kg, _summary = build_anchored_sample_graph()
        node = kg.nodes[SCABIES_NODE_ID]
        # Disease since Day 17; ordinary scabies is its clinical form.
        self.assertEqual(node.type, NodeType.DISEASE)
        self.assertEqual(kg.nodes["FORM_ORDINARY"].type,
                         NodeType.CLINICAL_FORM)
        self.assertFalse(node.properties["optimuskg_present"])
        self.assertIsNone(node.properties["ontology_id"])

    def test_anchor_nodes_keep_optimuskg_ids_and_types(self):
        kg, _summary = build_anchored_sample_graph()
        self.assertEqual(kg.nodes[MITE].type, NodeType.DISEASE)
        self.assertEqual(kg.nodes[MITE].properties["optimuskg_id"], "MONDO_0004389")
        self.assertEqual(kg.nodes[HP_TEST].type, NodeType.VISUAL_PHENOTYPE)
        self.assertEqual(kg.nodes[PERMETHRIN].type, NodeType.TREATMENT)
        self.assertEqual(kg.nodes[CROTAMITON].type, NodeType.TREATMENT)

    def test_anchor_edges_are_not_causal(self):
        kg, _summary = build_anchored_sample_graph()
        anchor_edges = [e for e in kg.edges if e.source == SCABIES_NODE_ID]
        self.assertEqual(len(anchor_edges), 4)
        by_target = {e.target: e for e in anchor_edges}
        self.assertEqual(by_target[MITE].type, EdgeType.ASSOCIATED_WITH)
        self.assertEqual(by_target[MITE].properties["relation"], "is_a_candidate")
        self.assertEqual(by_target[HP_TEST].type, EdgeType.ASSOCIATED_WITH)
        self.assertEqual(by_target[PERMETHRIN].type, EdgeType.TREATED_BY)
        self.assertEqual(by_target[CROTAMITON].type, EdgeType.TREATED_BY)
        for edge in anchor_edges:
            self.assertIn("evidence_type", edge.properties)
        # Association paths must not leak into mechanism-only search.
        self.assertEqual(kg.find_causal_paths(SCABIES_NODE_ID, PERMETHRIN), [])

    def test_merged_with_synthetic_episode(self):
        kg, summary = build_anchored_sample_graph()
        self.assertEqual(len(kg.nodes), 13 + 5)
        self.assertEqual(len(kg.edges), 12 + 5)  # 4 anchors + form link
        self.assertEqual(summary["graph"], {"nodes": 18, "edges": 17})
        self.assertEqual(kg.validate_causal_direction(), [])
        # Burrow observation reaches the disease node and a treatment
        # through association edges (not a causal chain).
        self.assertTrue(kg.find_paths("B001", SCABIES_NODE_ID))
        self.assertTrue(kg.find_paths("B001", PERMETHRIN))
        self.assertTrue(kg.find_paths("B001", MITE))

    def test_merge_is_idempotent(self):
        kg = build_sample_graph()
        merge_scabies_anchor(kg)
        again = merge_scabies_anchor(kg)
        self.assertEqual(again["added_nodes"], [])
        self.assertEqual(again["added_edges"], [])
        self.assertEqual(len(kg.nodes), 18)
        self.assertEqual(len(kg.edges), 17)

    def test_existing_optimuskg_node_is_reused_not_overwritten(self):
        kg = KnowledgeGraph()
        # As if the mite-infestation node came from a real subgraph.
        kg.add_node(
            Node(MITE, NodeType.DISEASE, "mite infestation",
                 {"optimuskg_id": "MONDO_0004389", "from_subgraph": True})
        )
        summary = merge_scabies_anchor(kg)
        self.assertNotIn(MITE, summary["added_nodes"])
        self.assertTrue(kg.nodes[MITE].properties["from_subgraph"])
        self.assertEqual(len(kg.nodes), 5)


if __name__ == "__main__":
    unittest.main()
