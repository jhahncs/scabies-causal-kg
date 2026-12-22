import tempfile
import unittest
from pathlib import Path

from scabies_kg.anchors import build_anchored_sample_graph
from scabies_kg.graph import KnowledgeGraph
from scabies_kg.ontology_mapping import (
    OntologyMappingError,
    apply_mappings,
    load_ontology_mappings,
    summarize_mappings,
)
from scabies_kg.schema import Node, NodeType

HEADER = (
    "local_term,node_type,ontology,ontology_id,ontology_label,"
    "mapping_relation,status,source,note\n"
)


def load_text(text):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "m.csv"
        path.write_text(text, encoding="utf-8")
        return load_ontology_mappings(path)


class TestOntologyMapping(unittest.TestCase):
    def test_default_table_loads_and_summarizes(self):
        mappings = load_ontology_mappings()
        summary = summarize_mappings(mappings)
        self.assertEqual(summary["total"], len(mappings))
        self.assertGreater(summary["by_status"]["verified"], 0)
        self.assertNotIn("scabies", summary["needs_lookup"])  # verified Day 11 via OLS
        self.assertNotIn("crusted scabies", summary["needs_lookup"])  # Day 13 manual review
        self.assertIn("excoriation", summary["needs_lookup"])

    def test_scabies_mondo_id_verified_via_ols(self):
        # Day 11: EBI OLS exact-label match in MONDO (defining ontology).
        mappings = {m.local_term: m for m in load_ontology_mappings()}
        self.assertEqual(mappings["scabies"].status, "verified")
        self.assertEqual(mappings["scabies"].ontology_id, "MONDO:0004525")
        self.assertIn("OLS", mappings["scabies"].source)
        self.assertEqual(
            mappings["mite infestation"].ontology_id, "MONDO:0004389"
        )

    def test_verified_without_source_rejected(self):
        with self.assertRaises(OntologyMappingError):
            load_text(
                HEADER
                + "pruritus,VisualPhenotype,HP,HP:0000989,Pruritus,exact,verified,,\n"
            )

    def test_prefix_mismatch_and_duplicate_rejected(self):
        with self.assertRaises(OntologyMappingError) as ctx:
            load_text(
                HEADER
                + "skin,BodySite,UBERON,HP:0000014,skin,exact,verified,lookup,\n"
                + "skin,BodySite,UBERON,UBERON:0000014,skin,exact,verified,lookup,\n"
            )
        self.assertEqual(len(ctx.exception.errors), 2)

    def test_unmapped_must_not_carry_id(self):
        with self.assertRaises(OntologyMappingError):
            load_text(
                HEADER
                + "papule,VisualPhenotype,HP,HP:0000001,papule,exact,unmapped,,\n"
            )

    def test_apply_only_verified_and_never_overwrite(self):
        kg, _ = build_anchored_sample_graph()
        result = apply_mappings(kg, load_ontology_mappings())
        # mite infestation, positive skin scabies test, interdigital
        # space site, and local:scabies (MONDO:0004525 since Day 11).
        self.assertEqual(len(result["applied"]), 4)
        mite = kg.nodes["optimuskg:DIS:MONDO_0004389"]
        self.assertEqual(mite.properties["ontology_id"], "MONDO:0004389")
        self.assertEqual(
            kg.nodes["local:scabies"].properties["ontology_id"], "MONDO:0004525"
        )
        # Second application overwrites nothing.
        again = apply_mappings(kg, load_ontology_mappings())
        self.assertEqual(again["applied"], [])
        self.assertEqual(len(again["skipped_existing"]), 4)

    def test_apply_respects_node_type(self):
        kg = KnowledgeGraph()
        kg.add_node(Node("X", NodeType.LESION, "Pruritus"))
        result = apply_mappings(kg, load_ontology_mappings())
        self.assertEqual(result["applied"], [])


if __name__ == "__main__":
    unittest.main()
