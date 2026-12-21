import unittest

from scabies_kg.ols_lookup import (
    classify_docs,
    lookup_candidates,
    search_url,
    summarize_lookup,
)
from scabies_kg.ontology_mapping import OntologyMapping


def mapping(term="papule", ontology="HP", status="candidate"):
    return OntologyMapping(
        local_term=term, node_type="VisualPhenotype", ontology=ontology,
        ontology_id="", ontology_label="", mapping_relation="exact",
        status=status, source="", note="",
    )


def doc(obo_id, label, synonyms=None, defining=True):
    return {"obo_id": obo_id, "label": label, "synonym": synonyms or [],
            "is_defining_ontology": defining}


class OlsLookupTests(unittest.TestCase):
    def test_exact_label_is_promotable(self):
        r = classify_docs(mapping(), [doc("HP:0000001", "Papule")])
        self.assertEqual(r.classification, "exact_label")
        self.assertTrue(r.promotable)
        self.assertEqual(r.ontology_id, "HP:0000001")

    def test_imported_copy_is_ignored(self):
        r = classify_docs(mapping(), [doc("HP:0000001", "Papule", defining=False)])
        self.assertEqual(r.classification, "no_exact_match")
        self.assertFalse(r.promotable)

    def test_wrong_prefix_is_ignored(self):
        r = classify_docs(mapping(), [doc("MONDO:0000001", "Papule")])
        self.assertEqual(r.classification, "no_exact_match")

    def test_synonym_match_needs_human_decision(self):
        r = classify_docs(
            mapping("ordinary scabies", "MONDO"),
            [doc("MONDO:0000002", "scabies", ["ordinary scabies"])],
        )
        self.assertEqual(r.classification, "exact_synonym")
        self.assertFalse(r.promotable)

    def test_token_neighbour_is_not_exact(self):
        # OLS exact=true is token matching: "scabies" hits must not verify
        # the distinct local term "crusted scabies".
        r = classify_docs(
            mapping("crusted scabies", "MONDO"),
            [doc("MONDO:0000002", "scabies")],
        )
        self.assertEqual(r.classification, "no_exact_match")
        self.assertEqual(r.neighbours, ("MONDO:0000002 scabies",))

    def test_lookup_skips_verified_rows(self):
        calls = []

        def fake_fetch(url):
            calls.append(url)
            return {"response": {"docs": [doc("HP:0000001", "Papule")]}}

        results = lookup_candidates(
            [mapping(), mapping("pruritus", status="verified")],
            fetcher=fake_fetch,
        )
        self.assertEqual(len(results), 1)
        self.assertEqual(len(calls), 1)
        self.assertIn("ontology=hp", calls[0])

    def test_summary_groups_results(self):
        results = [
            classify_docs(mapping(), [doc("HP:0000001", "Papule")]),
            classify_docs(mapping("burrow track"), []),
        ]
        summary = summarize_lookup(results)
        self.assertEqual(summary["queried"], 2)
        self.assertEqual(summary["still_unresolved"], ["burrow track"])
        self.assertEqual(len(summary["promotable"]), 1)

    def test_search_url_restricts_fields(self):
        url = search_url("crusted scabies", "MONDO")
        self.assertIn("ontology=mondo", url)
        self.assertIn("queryFields=label%2Csynonym", url)


if __name__ == "__main__":
    unittest.main()
