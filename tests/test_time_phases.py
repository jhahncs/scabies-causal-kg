"""Day 18: node phase vs edge time_phase (Claude backlog #4)."""

import unittest

from scabies_kg.anchors import build_anchored_sample_graph
from scabies_kg.graph import KnowledgeGraph
from scabies_kg.sample_data import build_sample_graph
from scabies_kg.schema import TIME_PHASES, Edge, EdgeType, Node, NodeType


def _graph(source_phase=None, target_phase=None, time_phase=None,
           edge_type=EdgeType.MODULATES):
    kg = KnowledgeGraph()
    kg.add_node(Node("MITE", NodeType.MITE_FACTOR, "Mite factor",
                     {"phase": source_phase} if source_phase else {}))
    kg.add_node(Node("RESP", NodeType.IMMUNE_RESPONSE, "Response",
                     {"phase": target_phase} if target_phase else {}))
    props = {"time_phase": time_phase} if time_phase else {}
    kg.add_edge(Edge("MITE", "RESP", edge_type, props))
    return kg


class TestTimePhases(unittest.TestCase):
    def test_phase_vocabulary_is_early_late(self):
        self.assertEqual(TIME_PHASES, ("early", "late"))

    def test_sample_early_effect_late_response_is_a_lag_not_a_warning(self):
        # Complement inhibitor (time_phase early) -> Th17 (phase late).
        self.assertEqual(build_sample_graph().validate_time_phases(), [])
        anchored, _ = build_anchored_sample_graph()
        self.assertEqual(anchored.validate_time_phases(), [])

    def test_effect_after_target_phase_warns(self):
        warnings = _graph(target_phase="early",
                          time_phase="late").validate_time_phases()
        self.assertEqual(len(warnings), 1)
        self.assertIn("after target phase=early", warnings[0])

    def test_effect_before_source_phase_warns(self):
        warnings = _graph(source_phase="late",
                          time_phase="early").validate_time_phases()
        self.assertEqual(len(warnings), 1)
        self.assertIn("before source phase=late", warnings[0])

    def test_unknown_phase_values_warn(self):
        warnings = _graph(source_phase="mid",
                          time_phase="middle").validate_time_phases()
        self.assertEqual(len(warnings), 2)

    def test_time_phase_on_association_warns(self):
        warnings = _graph(time_phase="early",
                          edge_type=EdgeType.ASSOCIATED_WITH
                          ).validate_time_phases()
        self.assertEqual(len(warnings), 1)
        self.assertIn("non-causal", warnings[0])

    def test_no_timing_no_warnings(self):
        self.assertEqual(_graph().validate_time_phases(), [])


if __name__ == "__main__":
    unittest.main()
