import unittest

from scabies_kg import Edge, EdgeType, Node, NodeType, build_sample_graph
from scabies_kg.graph import KnowledgeGraph


class TestSampleGraph(unittest.TestCase):
    def test_sample_graph_builds(self):
        kg = build_sample_graph()
        # 14/13 since PR #5 added the arginine kinase (SsAK-1) node and edge.
        self.assertEqual(len(kg.nodes), 14)
        self.assertEqual(len(kg.edges), 13)

    def test_no_causal_direction_warnings(self):
        kg = build_sample_graph()
        self.assertEqual(kg.validate_causal_direction(), [])

    def test_burrow_indicates_mite_factor(self):
        kg = build_sample_graph()
        paths = kg.find_paths("B001", "MITE_PROTEASE")
        self.assertEqual(len(paths), 1)
        self.assertEqual(paths[0][0].type, EdgeType.INDICATES)

    def test_reverse_causal_edge_is_flagged(self):
        kg = KnowledgeGraph()
        kg.add_node(Node("P1", NodeType.VISUAL_PHENOTYPE, "Papule"))
        kg.add_node(Node("M1", NodeType.MITE_FACTOR, "Mite factor"))
        # Phenotype causing a mite factor goes against the tier order.
        kg.add_edge(Edge("P1", "M1", EdgeType.CAUSES))
        self.assertEqual(len(kg.validate_causal_direction()), 1)


if __name__ == "__main__":
    unittest.main()
