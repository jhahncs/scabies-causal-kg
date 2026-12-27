"""Day 14: soft edge-type node-type constraints (Claude backlog #5)."""

import unittest
from pathlib import Path

from scabies_kg import build_anchored_sample_graph, build_sample_graph, load_csv_dir
from scabies_kg.graph import KnowledgeGraph
from scabies_kg.schema import EDGE_TYPE_CONSTRAINTS, Edge, EdgeType, Node, NodeType

EXAMPLES = Path(__file__).parent.parent / "examples" / "synthetic_csv"


def graph_with(source_type, edge_type, target_type):
    kg = KnowledgeGraph()
    kg.add_node(Node("A", source_type, "A"))
    kg.add_node(Node("B", target_type, "B"))
    kg.add_edge(Edge("A", "B", edge_type))
    return kg


class TestEdgeTypeConstraints(unittest.TestCase):
    def test_every_edge_type_has_a_constraint_entry(self):
        self.assertEqual(set(EDGE_TYPE_CONSTRAINTS), set(EdgeType))

    def test_existing_graphs_are_clean(self):
        self.assertEqual(build_sample_graph().validate_edge_types(), [])
        anchored, _ = build_anchored_sample_graph()
        self.assertEqual(anchored.validate_edge_types(), [])
        csv_graph, _ = load_csv_dir(EXAMPLES)
        self.assertEqual(csv_graph.validate_edge_types(), [])

    def test_reversed_disrupts_is_flagged(self):
        kg = graph_with(NodeType.SKIN_BARRIER, EdgeType.DISRUPTS,
                        NodeType.MITE_FACTOR)
        warnings = kg.validate_edge_types()
        self.assertEqual(len(warnings), 2)  # source and target both wrong
        self.assertIn("disrupts source should be MiteFactor", warnings[0])
        self.assertIn("disrupts target should be SkinBarrier", warnings[1])

    def test_observation_and_evidence_misuse_is_flagged(self):
        # has_image from an image, indicates from an episode.
        self.assertEqual(len(graph_with(
            NodeType.CLINICAL_IMAGE, EdgeType.HAS_IMAGE,
            NodeType.CLINICAL_IMAGE).validate_edge_types()), 1)
        self.assertEqual(len(graph_with(
            NodeType.EPISODE, EdgeType.INDICATES,
            NodeType.MITE_FACTOR).validate_edge_types()), 1)

    def test_precedes_only_between_course_stages(self):
        self.assertEqual(graph_with(
            NodeType.DISEASE_COURSE_STAGE, EdgeType.PRECEDES,
            NodeType.DISEASE_COURSE_STAGE).validate_edge_types(), [])
        self.assertEqual(len(graph_with(
            NodeType.CLINICAL_FORM, EdgeType.PRECEDES,
            NodeType.DISEASE_COURSE_STAGE).validate_edge_types()), 1)

    def test_associated_with_is_unconstrained(self):
        # OptimusKG associations span all mapped types, including the
        # Disease/Exposure types separated out on Day 17 (backlog #2).
        kg = graph_with(NodeType.EPISODE, EdgeType.ASSOCIATED_WITH,
                        NodeType.TREATMENT)
        self.assertEqual(kg.validate_edge_types(), [])

    def test_soft_check_never_rejects_edges(self):
        kg = graph_with(NodeType.SKIN_BARRIER, EdgeType.DISRUPTS,
                        NodeType.MITE_FACTOR)
        self.assertEqual(len(kg.edges), 1)  # added despite the warning


if __name__ == "__main__":
    unittest.main()
