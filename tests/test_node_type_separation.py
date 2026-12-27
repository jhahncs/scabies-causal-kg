"""Day 17: Disease/Exposure separation (Claude backlog #2).

OptimusKG DIS used to fold into ClinicalForm and EXP into MiteFactor.
Both folds are semantically too broad: scabies is a disease whose
clinical forms are ordinary/crusted, and a generic exposure is not a
mite-derived factor. These tests pin the separated types so an
association neighbor cannot masquerade as a mechanism node.
"""

import json
import unittest

from scabies_kg import build_anchored_sample_graph, load_ontology_mappings
from scabies_kg.graph import KnowledgeGraph
from scabies_kg.optimus_kg import (
    OPTIMUSKG_NODE_TYPE_MAP,
    extract_subgraph_from_rows,
)
from scabies_kg.schema import Edge, EdgeType, Node, NodeType


def graph_with(source_type, edge_type, target_type):
    kg = KnowledgeGraph()
    kg.add_node(Node("A", source_type, "A"))
    kg.add_node(Node("B", target_type, "B"))
    kg.add_edge(Edge("A", "B", edge_type))
    return kg


class TestNodeTypeSeparation(unittest.TestCase):
    def test_optimuskg_map_uses_separated_types(self):
        self.assertEqual(OPTIMUSKG_NODE_TYPE_MAP["DIS"], NodeType.DISEASE)
        self.assertEqual(OPTIMUSKG_NODE_TYPE_MAP["EXP"], NodeType.EXPOSURE)
        self.assertNotIn(NodeType.CLINICAL_FORM,
                         OPTIMUSKG_NODE_TYPE_MAP.values())
        self.assertNotIn(NodeType.MITE_FACTOR,
                         OPTIMUSKG_NODE_TYPE_MAP.values())

    def test_extraction_keeps_disease_and_exposure_distinct(self):
        node_rows = [
            {"id": "MONDO:001", "label": "DIS",
             "properties": json.dumps({"name": "scabies"})},
            {"id": "EXP:001", "label": "EXP",
             "properties": json.dumps({"name": "crowded housing"})},
        ]
        edge_rows = [
            {"from": "EXP:001", "to": "MONDO:001", "label": "EXP-DIS",
             "relation": "ASSOCIATED_WITH", "undirected": True},
        ]
        kg = extract_subgraph_from_rows(node_rows, edge_rows, ["scabies"])
        self.assertEqual(kg.nodes["optimuskg:DIS:MONDO:001"].type,
                         NodeType.DISEASE)
        self.assertEqual(kg.nodes["optimuskg:EXP:EXP:001"].type,
                         NodeType.EXPOSURE)
        # Association only: no mechanism path is created by the fold.
        self.assertEqual(
            kg.find_causal_paths("optimuskg:EXP:EXP:001",
                                 "optimuskg:DIS:MONDO:001"),
            [],
        )

    def test_local_scabies_is_disease_form_is_clinical_form(self):
        kg, _summary = build_anchored_sample_graph()
        self.assertEqual(kg.nodes["local:scabies"].type, NodeType.DISEASE)
        self.assertEqual(kg.nodes["FORM_ORDINARY"].type,
                         NodeType.CLINICAL_FORM)
        self.assertEqual(kg.validate_edge_types(), [])
        self.assertEqual(kg.validate_causal_direction(), [])

    def test_mechanism_edges_stay_mite_factor_specific(self):
        # A generic exposure must not silently act as a mite factor.
        warnings = graph_with(
            NodeType.EXPOSURE, EdgeType.DISRUPTS,
            NodeType.SKIN_BARRIER).validate_edge_types()
        self.assertEqual(len(warnings), 1)
        self.assertIn("disrupts source should be MiteFactor", warnings[0])
        warnings = graph_with(
            NodeType.BURROW_TRACK, EdgeType.INDICATES,
            NodeType.EXPOSURE).validate_edge_types()
        self.assertEqual(len(warnings), 1)
        self.assertIn("indicates target should be MiteFactor", warnings[0])

    def test_disease_level_edges_are_allowed(self):
        self.assertEqual(graph_with(
            NodeType.DISEASE, EdgeType.TREATED_BY,
            NodeType.TREATMENT).validate_edge_types(), [])
        self.assertEqual(graph_with(
            NodeType.VISUAL_PHENOTYPE, EdgeType.CONSISTENT_WITH,
            NodeType.DISEASE).validate_edge_types(), [])
        self.assertEqual(graph_with(
            NodeType.EXPOSURE, EdgeType.CAUSES,
            NodeType.DISEASE).validate_edge_types(), [])

    def test_ontology_table_uses_disease_for_disease_terms(self):
        by_term = {m.local_term: m for m in load_ontology_mappings()}
        self.assertEqual(by_term["scabies"].node_type, "Disease")
        self.assertEqual(by_term["mite infestation"].node_type, "Disease")
        self.assertEqual(by_term["ordinary scabies"].node_type,
                         "ClinicalForm")
        self.assertEqual(by_term["crusted scabies"].node_type,
                         "ClinicalForm")


if __name__ == "__main__":
    unittest.main()
