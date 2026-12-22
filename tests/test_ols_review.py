"""Day 13: manual-review variant terms for candidate mappings."""

import unittest
import urllib.parse

from scabies_kg.ols_lookup import REVIEWED_VARIANTS, lookup_reviewed_variants
from scabies_kg.ontology_mapping import load_ontology_mappings, summarize_mappings


def fake_fetcher_factory(docs_by_query):
    def fetch(url):
        query = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)["q"][0]
        return {"response": {"docs": docs_by_query.get(query, [])}}

    return fetch


def doc(obo_id, label):
    return {"obo_id": obo_id, "label": label, "synonym": [],
            "is_defining_ontology": True}


class ReviewedVariantsTest(unittest.TestCase):
    def setUp(self):
        self.mappings = load_ontology_mappings()
        self.by_term = {m.local_term: m for m in self.mappings}

    def test_reviewed_rows_are_verified_with_matching_relation(self):
        for local_term, (variant, relation, _why) in REVIEWED_VARIANTS.items():
            row = self.by_term[local_term]
            self.assertEqual(row.status, "verified", local_term)
            self.assertEqual(row.ontology_label, variant, local_term)
            self.assertEqual(row.mapping_relation, relation, local_term)
            self.assertIn("2026-12-23", row.source, local_term)

    def test_coverage_after_review(self):
        summary = summarize_mappings(self.mappings)
        self.assertEqual(summary["by_status"], {"verified": 13, "candidate": 3})
        self.assertEqual(summary["verified_coverage"], 0.812)
        self.assertEqual(
            summary["needs_lookup"],
            ["ordinary scabies", "excoriation", "back"],
        )

    def test_unpromoted_rows_carry_no_invented_id(self):
        for term in ("ordinary scabies", "excoriation"):
            self.assertEqual(self.by_term[term].ontology_id, "", term)
        # back keeps its proposed id but stays candidate pending Ahn.
        self.assertEqual(self.by_term["back"].status, "candidate")
        self.assertEqual(self.by_term["back"].ontology_id, "UBERON:0001137")

    def test_lookup_reviewed_variants_exact_label(self):
        docs = {
            variant: [doc(self.by_term[term].ontology_id, variant)]
            for term, (variant, _r, _w) in REVIEWED_VARIANTS.items()
        }
        results = lookup_reviewed_variants(
            self.mappings, fetcher=fake_fetcher_factory(docs))
        self.assertEqual(len(results), len(REVIEWED_VARIANTS))
        for r in results:
            self.assertEqual(r.classification, "exact_label", r.local_term)
            self.assertEqual(r.ontology_id,
                             self.by_term[r.local_term].ontology_id)

    def test_lookup_reviewed_variants_detects_drift(self):
        # If OLS stops returning the variant label, the row must not
        # silently stay verified: result is no_exact_match.
        results = lookup_reviewed_variants(
            self.mappings, fetcher=fake_fetcher_factory({}))
        self.assertTrue(all(r.classification == "no_exact_match"
                            for r in results))


if __name__ == "__main__":
    unittest.main()
