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
from scabies_kg import build_anchored_sample_graph, load_csv_dir  # noqa: E402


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

    def test_counts_and_pr5_evidence_reflected(self) -> None:
        # Day 20: after PR #5 merged, the viewer data must reflect the
        # new graph (19 nodes / 18 edges), not the pre-merge 18/17.
        self.assertEqual(self.data["meta"]["counts"],
                         {"nodes": 19, "edges": 18})
        node_ids = {n["id"] for n in self.data["nodes"]}
        self.assertIn("MITE_ARGININE_KINASE", node_ids)
        with_ids = {e["key"]: e["source_ids"]["pmid"]
                    for e in self.data["edges"] if e["has_source_ids"]}
        self.assertEqual(with_ids, {
            "MITE_ARGININE_KINASE|modulates|TH17": ["36451837"],
            "TH17|causes|PHENO_PAPULE": ["25730203"],
        })
        scores = {p["source"]: p["score"]
                  for p in self.data["mechanism_paths"]
                  if p["target"] == "PHENO_PAPULE"}
        self.assertAlmostEqual(scores["MITE_COMPLEMENT_INHIBITOR"], 0.6)
        self.assertAlmostEqual(scores["MITE_ARGININE_KINASE"], 1.0)
        self.assertLess(scores["MITE_COMPLEMENT_INHIBITOR"],
                        scores["MITE_ARGININE_KINASE"])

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
        # Shown ids must be stored on that same edge in the repo; the
        # viewer never fills one in.
        kg, _ = build_anchored_sample_graph()
        keys = build_data.PMID_KEYS + build_data.DOI_KEYS
        repo_ids = {
            (e.source, e.type.value, e.target): sorted(
                str(e.properties[k]) for k in keys if e.properties.get(k)
            )
            for e in kg.edges
        }
        for edge in self.data["edges"]:
            shown = sorted(edge["source_ids"]["pmid"] + edge["source_ids"]["doi"])
            stored = repo_ids[(edge["source"], edge["type"], edge["target"])]
            # Each shown id must be stored on that same edge in the repo.
            for value in shown:
                self.assertTrue(any(value in s for s in stored), (edge["key"], value))
            self.assertEqual(edge["has_source_ids"], bool(stored))

    def test_collect_ids_reads_repo_property_names(self) -> None:
        props = {"source_pmid": "36451837", "source_doi": "10.3389/fimmu.2022.1035729",
                 "pmids": ["25730203", "36451837"]}
        self.assertEqual(build_data.collect_ids(props, build_data.PMID_KEYS),
                         ["36451837", "25730203"])
        self.assertEqual(build_data.collect_ids(props, build_data.DOI_KEYS),
                         ["10.3389/fimmu.2022.1035729"])
        self.assertEqual(build_data.collect_ids({}, build_data.PMID_KEYS), [])

    def test_evidence_status_flag_marks_edge_unsupported(self) -> None:
        for edge in self.data["edges"]:
            status = edge["evidence_status"] or ""
            if status.startswith("unsupported"):
                self.assertTrue(edge["flagged_unsupported"])
        key = "MITE_COMPLEMENT_INHIBITOR|modulates|TH17"
        edge = next(e for e in self.data["edges"] if e["key"] == key)
        self.assertTrue(edge["flagged_unsupported"])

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

    def test_synthetic_csv_dataset_is_observation_only(self) -> None:
        # Day 21: second dataset, exactly the repo's synthetic CSV graph.
        csv_kg, _ = load_csv_dir(build_data.SYNTHETIC_CSV_DIR)
        ds = self.data["synthetic_csv"]
        self.assertEqual({n["id"] for n in ds["nodes"]}, set(csv_kg.nodes))
        self.assertEqual(
            sorted((e["source"], e["type"], e["target"]) for e in ds["edges"]),
            sorted((e.source, e.type.value, e.target) for e in csv_kg.edges))
        self.assertTrue(ds["meta"]["all_data_synthetic"])
        self.assertEqual(ds["meta"]["counts"], {"nodes": 19, "edges": 18})
        self.assertEqual(ds["meta"]["causal_edges"], 0)
        self.assertEqual(ds["mechanism_paths"], [])
        self.assertEqual({e["category"] for e in ds["edges"]}, {"observation"})
        self.assertEqual(ds["meta"]["causal_direction_warnings"], [])
        self.assertEqual(ds["meta"]["edge_type_warnings"], [])
        self.assertTrue(all(n["provenance"] == "synthetic_csv"
                            for n in ds["nodes"]))

    def test_synthetic_csv_burrow_geometry_rides_along(self) -> None:
        ds = self.data["synthetic_csv"]
        burrows = {n["id"]: n["properties"] for n in ds["nodes"]
                   if n["type"] == "BurrowTrack"}
        self.assertAlmostEqual(burrows["SYN_B001"]["computed_length_px"],
                               82.51, places=2)
        self.assertAlmostEqual(burrows["SYN_B001"]["tortuosity"], 1.083, places=3)
        self.assertAlmostEqual(burrows["SYN_B002"]["computed_length_px"],
                               95.37, places=2)
        # No polyline -> no invented geometry.
        self.assertNotIn("computed_length_px", burrows["SYN_B003"])
        self.assertEqual([g["burrow_id"] for g in ds["burrow_geometry"]],
                         ["SYN_B001", "SYN_B002"])
        self.assertTrue(all(g["within_tolerance"]
                            for g in ds["burrow_geometry"]))


    def test_photo_choices_link_only_to_existing_nodes(self) -> None:
        photo = self.data["photo"]
        nodes = {n["id"]: n for n in self.data["nodes"]}
        terms = {r["local_term"] for r in photo["findings"]}
        self.assertNotIn("pruritus", terms)
        self.assertNotIn("positive skin scabies test", terms)
        self.assertIn("burrow track", terms)
        mapping_terms = {r["local_term"] for r in self.data["ontology_mappings"]}
        for row in photo["findings"] + photo["body_sites"]:
            self.assertIn(row["local_term"], mapping_terms)
            for node_id in row["matched_node_ids"]:
                self.assertEqual(nodes[node_id]["type"], row["node_type"])
        papule = next(r for r in photo["findings"] if r["local_term"] == "papule")
        self.assertEqual(papule["matched_node_ids"], ["PHENO_PAPULE"])
        nodule = next(r for r in photo["findings"] if r["local_term"] == "nodule")
        self.assertEqual(nodule["matched_node_ids"], [])

    def test_photo_never_leaves_the_browser(self) -> None:
        js = (APP_DIR / "app.js").read_text(encoding="utf-8")
        for forbidden in ("fetch(", "XMLHttpRequest", "sendBeacon", "localStorage",
                          "sessionStorage", "indexedDB", "WebSocket", "FileReader"):
            self.assertNotIn(forbidden, js)
        html = (APP_DIR / "index.html").read_text(encoding="utf-8")
        self.assertIn("어디에도 업로드·저장되지 않습니다", html)
        self.assertIn("자동으로 판독하지 않습니다", html)
        self.assertNotIn("<form", html)
        # The print summary is empty until the user asks for it, and the
        # photo goes in only when the user ticks the box (unticked by default).
        self.assertIn('<section id="print-summary" class="print-only" aria-hidden="true"></section>', html)
        self.assertIn('<input type="checkbox" id="print-include-photo">', html)

    def test_dataset_picker_and_burrow_geometry_ui(self) -> None:
        html = (APP_DIR / "index.html").read_text(encoding="utf-8")
        self.assertIn('<select id="dataset-select">', html)
        self.assertIn('<option value="synthetic_csv">', html)
        js = (APP_DIR / "app.js").read_text(encoding="utf-8")
        # Graph tab switches datasets; photo marking keeps the anchored maps.
        self.assertIn("D.synthetic_csv.nodes", js)
        self.assertIn("const nodesById = new Map(D.nodes", js)
        self.assertIn("인과 간선은 0개라 기전 경로는 없습니다", js)
        self.assertIn("굴 자국 기하 (관측 측정)", js)
        self.assertIn("mm로 환산하지 않으며", js)

    def test_node_note_comes_from_manuscript(self) -> None:
        note = self.data["node_notes"]["local:scabies"]
        self.assertTrue(note["manuscript_heading"].startswith("4.1"))
        self.assertIn(note["manuscript_text"], self.manuscript)
        self.assertIn("HP_6000899", note["manuscript_text"])
        node_ids = {n["id"] for n in self.data["nodes"]}
        for node_id in self.data["node_notes"]:
            self.assertIn(node_id, node_ids)

    def test_node_note_for_missing_node_is_rejected(self) -> None:
        bad = {"notes": [{"node": "NOT_A_NODE", "manuscript_heading": "### 4.1"}]}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "node_notes.json"
            path.write_text(json.dumps(bad), encoding="utf-8")
            original = build_data.NODE_NOTES
            build_data.NODE_NOTES = path
            try:
                with self.assertRaises(ValueError):
                    build_data.build()
            finally:
                build_data.NODE_NOTES = original

    def test_narrow_screen_layout_and_detail_print(self) -> None:
        css = (APP_DIR / "style.css").read_text(encoding="utf-8")
        self.assertIn("@media (max-width: 700px)", css)
        js = (APP_DIR / "app.js").read_text(encoding="utf-8")
        self.assertIn("detail-print", js)
        # The detail print copy carries the research-prototype disclaimer.
        self.assertIn("임상 의사결정 도구가 아닙니다", js.split("function detailPrintHtml")[1][:800])

    def test_written_js_is_valid_payload(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            json_path, js_path = build_data.write(self.data, Path(tmp))
            js = js_path.read_text(encoding="utf-8")
            match = re.search(r"window\.KG_DATA = (.*);\s*$", js, re.S)
            self.assertIsNotNone(match)
            self.assertEqual(json.loads(match.group(1)), json.loads(json_path.read_text(encoding="utf-8")))


if __name__ == "__main__":
    unittest.main()
