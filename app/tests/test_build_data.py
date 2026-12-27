"""Tests for the clinician viewer's data build (app/build_data.py).

Run from the repo root:
    python3 -m unittest discover -s app/tests -v

The main guarantee: the viewer shows only what the repo contains. Every
node and edge must come from the repo's anchored graph, and every
literature source must come from paper/manuscript.md.
"""

from __future__ import annotations

import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

APP_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = APP_DIR.parent
for p in (str(APP_DIR), str(REPO_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

import build_data  # noqa: E402
from scabies_kg import build_anchored_sample_graph  # noqa: E402


class BuildDataTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.data = build_data.build()
        cls.manuscript = build_data.MANUSCRIPT.read_text(encoding="utf-8")

    def test_graph_is_exactly_the_repo_anchored_graph(self) -> None:
        kg, _ = build_anchored_sample_graph()
        self.assertEqual({n["id"] for n in self.data["nodes"]}, set(kg.nodes))
        repo_edges = sorted(
            (e.source, e.type.value, e.target) for e in kg.edges
        )
        app_edges = sorted(
            (e["source"], e["type"], e["target"]) for e in self.data["edges"]
        )
        self.assertEqual(app_edges, repo_edges)

    def test_marked_synthetic_with_disclaimer(self) -> None:
        meta = self.data["meta"]
        self.assertTrue(meta["all_data_synthetic"])
        self.assertIn("임상 의사결정 도구가 아니", meta["disclaimer_ko"])
        html = (APP_DIR / "index.html").read_text(encoding="utf-8")
        self.assertIn("임상 의사결정 도구가 아닙니다", html)
        self.assertIn("합성 예시 데이터", html)

    def test_every_edge_is_classified(self) -> None:
        cats = {e["category"] for e in self.data["edges"]}
        self.assertLessEqual(
            cats, {"mechanism", "evidence", "observation", "association"}
        )
        by_type = {e["type"]: e["category"] for e in self.data["edges"]}
        self.assertEqual(by_type["indicates"], "evidence")
        self.assertEqual(by_type["associated_with"], "association")
        self.assertEqual(by_type["disrupts"], "mechanism")
        self.assertEqual(by_type["treated_by"], "observation")

    def test_no_source_ids_invented(self) -> None:
        # The repo's KG edges carry no PMID/DOI today; the viewer must
        # say so rather than fill one in.
        kg, _ = build_anchored_sample_graph()
        repo_has_ids = any(
            any(k in e.properties for k in ("pmid", "pmids", "doi", "dois"))
            for e in kg.edges
        )
        app_has_ids = any(e["has_source_ids"] for e in self.data["edges"])
        self.assertEqual(app_has_ids, repo_has_ids)

    def test_unsupported_edge_review_comes_from_manuscript(self) -> None:
        key = "MITE_COMPLEMENT_INHIBITOR|modulates|TH17"
        edge = next(e for e in self.data["edges"] if e["key"] == key)
        review = edge["review"]
        self.assertEqual(review["status"], "unsupported")
        self.assertTrue(review["manuscript_heading"].startswith("4.6"))
        self.assertIn(review["manuscript_text"], self.manuscript)
        self.assertEqual(review["references"], [14, 15, 16, 18, 19, 20])
        others = [e for e in self.data["edges"] if e["review"] and e["key"] != key]
        self.assertEqual(others, [])

    def test_references_match_manuscript_list(self) -> None:
        for number, ref in self.data["references"].items():
            line = f"[{number}] {ref['text']}"
            self.assertIn(line, self.manuscript)
            if ref["pmid"]:
                self.assertIn(f"PMID {ref['pmid']}", ref["text"])
            if ref["doi"]:
                self.assertIn(f"doi:{ref['doi']}", ref["text"])

    def test_paths_flag_the_unsupported_edge(self) -> None:
        paths = [
            p for p in self.data["mechanism_paths"]
            if p["source"] == "MITE_COMPLEMENT_INHIBITOR"
            and p["target"] == "PHENO_PAPULE"
        ]
        self.assertEqual(len(paths), 1)
        self.assertTrue(paths[0]["contains_unsupported_edge"])
        protease = next(
            p for p in self.data["mechanism_paths"]
            if p["source"] == "MITE_PROTEASE" and p["target"] == "PHENO_PAPULE"
        )
        self.assertFalse(protease["contains_unsupported_edge"])
        self.assertAlmostEqual(protease["score"], 0.7)

    def test_only_verified_ontology_ids_applied(self) -> None:
        verified = {
            r["ontology_id"] for r in self.data["ontology_mappings"]
            if r["status"] == "verified"
        }
        for node in self.data["nodes"]:
            oid = node["properties"].get("ontology_id")
            if oid:
                self.assertIn(oid, verified)
        scabies = next(n for n in self.data["nodes"] if n["id"] == "local:scabies")
        self.assertEqual(scabies["properties"]["ontology_id"], "MONDO:0004525")

    def test_review_for_missing_edge_is_rejected(self) -> None:
        bad = {"reviews": [{
            "source": "MITE_PROTEASE", "target": "TH17", "type": "modulates",
            "status": "unsupported", "manuscript_heading": "### 4.6",
        }]}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "edge_reviews.json"
            path.write_text(json.dumps(bad), encoding="utf-8")
            original = build_data.REVIEWS
            build_data.REVIEWS = path
            try:
                with self.assertRaises(ValueError):
                    build_data.build()
            finally:
                build_data.REVIEWS = original

    def test_written_js_is_valid_payload(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            json_path, js_path = build_data.write(self.data, Path(tmp))
            js = js_path.read_text(encoding="utf-8")
            match = re.search(r"window\.KG_DATA = (.*);\s*$", js, re.S)
            self.assertIsNotNone(match)
            self.assertEqual(json.loads(match.group(1)), json.loads(json_path.read_text(encoding="utf-8")))


if __name__ == "__main__":
    unittest.main()
