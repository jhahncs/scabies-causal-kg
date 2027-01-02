"""Build the clinician viewer's data file from the repo itself.

Research prototype, not a clinical decision tool. This script does not
hold any knowledge of its own: it imports the repo's ``scabies_kg``
package, builds the same anchored graph that ``python3 main.py
--anchored`` builds, applies only the *verified* rows of
``mappings/ontology_mappings.csv``, ranks mechanism paths with the
repo's own metapath scorer, and copies literature review notes word for
word from ``paper/manuscript.md``. Nothing is added that the repo does
not already contain.

Output: ``app/generated/kg.js`` (``window.KG_DATA = {...}``) so that
``app/index.html`` also opens straight from disk (file://), plus
``app/generated/kg.json`` with the same content for other tools.

Usage (from the repo root or anywhere):
    python3 app/build_data.py
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
REPO_ROOT = APP_DIR.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scabies_kg import (  # noqa: E402  (path set above)
    build_anchored_sample_graph,
    build_sample_graph,
    load_ontology_mappings,
    summarize_mappings,
)
from scabies_kg.csv_input import load_csv_dir  # noqa: E402
from scabies_kg.graph import KnowledgeGraph  # noqa: E402
from scabies_kg.metapath import rank_candidate_paths  # noqa: E402
from scabies_kg.ontology_mapping import apply_mappings  # noqa: E402
from scabies_kg.schema import (  # noqa: E402
    CAUSAL_EDGES,
    EVIDENCE_EDGES,
    OBSERVATION_EDGES,
    TIER,
    EdgeType,
)

MANUSCRIPT = REPO_ROOT / "paper" / "manuscript.md"
REVIEWS = APP_DIR / "edge_reviews.json"
NODE_NOTES = APP_DIR / "node_notes.json"
SYNTHETIC_CSV_DIR = REPO_ROOT / "examples" / "synthetic_csv"
OUT_DIR = APP_DIR / "generated"

# Korean display names for the schema's node types (labels only; the
# English type value is kept alongside).
NODE_TYPE_KO = {
    "Episode": "진료 에피소드",
    "ClinicalImage": "임상 이미지",
    "BurrowTrack": "굴 자국",
    "Lesion": "병변",
    "BodySite": "신체 부위",
    "VisualPhenotype": "피부 소견(표현형)",
    "MiteFactor": "진드기 요인",
    "Exposure": "노출",
    "SkinBarrier": "피부 장벽",
    "HostGene": "숙주 유전자",
    "Pathway": "경로",
    "ImmuneResponse": "면역 반응",
    "Disease": "질병",
    "ClinicalForm": "임상형",
    "DiseaseCourseStage": "경과 단계",
    "Treatment": "치료",
    "Outcome": "결과",
}

# How the schema classifies each edge type (scabies_kg/schema.py).
CATEGORY_KO = {
    "mechanism": "기전(인과 가설)",
    "evidence": "증거(관측 → 원인 추정)",
    "observation": "관측·기록(인과 아님)",
    "association": "연관(인과 아님)",
}

EVIDENCE_TYPE_KO = {
    "literature": "문헌 라벨",
    "transcriptome_candidate": "전사체 후보",
    "candidate": "후보",
    "image": "이미지 관측",
    "recorded_label": "기록된 라벨",
    "unverified": "미확인",
}

# evidence_status values the repo puts on edges (review PR #5 and later).
EVIDENCE_STATUS_KO = {
    "unsupported_pending_review": "근거 확인 안 됨 (검토 대기)",
    "supported_in_vitro": "시험관 연구로 지지",
    "association_only": "연관만 확인 (인과 방향 미확인)",
}

# Edge property names that may carry source identifiers. Only values the
# repo actually put on an edge are shown; nothing is looked up or filled in.
PMID_KEYS = ("source_pmid", "source_pmids", "pmid", "pmids")
DOI_KEYS = ("source_doi", "source_dois", "doi", "dois")


def edge_category(edge_type: EdgeType) -> str:
    if edge_type in EVIDENCE_EDGES:
        return "evidence"
    if edge_type == EdgeType.ASSOCIATED_WITH:
        return "association"
    if edge_type in OBSERVATION_EDGES:
        return "observation"
    if edge_type in CAUSAL_EDGES:
        return "mechanism"
    raise ValueError(f"Unclassified edge type: {edge_type}")


def collect_ids(props: dict, keys: tuple[str, ...]) -> list[str]:
    """Identifiers stored on the edge under any of keys, de-duplicated."""
    found: list[str] = []
    for k in keys:
        value = props.get(k)
        if not value:
            continue
        items = value if isinstance(value, (list, tuple)) else re.split(r"[,;\s]+", str(value))
        for item in items:
            item = str(item).strip()
            if item and item not in found:
                found.append(item)
    return found


def node_provenance(node_id: str, sample_ids: set[str]) -> str:
    if node_id.startswith("optimuskg:"):
        return "optimuskg_anchor"
    if node_id.startswith("local:"):
        return "local_node"
    if node_id in sample_ids:
        return "synthetic_example"
    return "other"


# Photo-marking screen (2026-12-28): the clinician marks a finding and a
# body site on a photo; these are the choices offered. They come from the
# ontology mapping table. Rows that cannot be seen on a photo are left out.
PHOTO_FINDING_TYPES = ("VisualPhenotype", "BurrowTrack", "Lesion")
PHOTO_FINDING_EXCLUDE = {
    # mapping note: "Test phenotype not an image observation"
    "positive skin scabies test",
    # mapping note: "Itch symptom; recorded label not image-derived"
    "pruritus",
}


def term_matches_label(term: str, label: str) -> bool:
    """Whole-word, case-insensitive match of a mapping term in a node label."""
    return re.search(rf"\b{re.escape(term.lower())}\b", label.lower()) is not None


def photo_choices(kg: KnowledgeGraph, mappings) -> dict[str, list[dict]]:
    """Finding and body-site choices, each linked to the KG nodes whose
    label names that term (same node type). No match means the KG has no
    node for it yet, and the screen says so."""
    def rows(types, exclude=()):
        out = []
        for m in mappings:
            if m.node_type not in types or m.local_term.lower() in exclude:
                continue
            matched = [
                n.id for n in kg.nodes.values()
                if n.type.value == m.node_type and (
                    str(n.properties.get("local_term", "")).lower() == m.local_term.lower()
                    or term_matches_label(m.local_term, n.label)
                )
            ]
            out.append({
                "local_term": m.local_term,
                "node_type": m.node_type,
                "ontology_id": m.ontology_id or None,
                "ontology_label": m.ontology_label or None,
                "mapping_relation": m.mapping_relation,
                "status": m.status,
                "matched_node_ids": matched,
            })
        return out
    return {
        "findings": rows(PHOTO_FINDING_TYPES, PHOTO_FINDING_EXCLUDE),
        "body_sites": rows(("BodySite",)),
    }


def edge_key(source: str, target: str, edge_type: str) -> str:
    return f"{source}|{edge_type}|{target}"


# ---------------------------------------------------------------- manuscript

_REF_LINE = re.compile(r"^\[(\d+)\]\s+(.*)$")
_PMID = re.compile(r"PMID[:\s]+(\d+)")
_DOI = re.compile(r"doi:(\S+)")
_ARXIV = re.compile(r"arXiv:(\d{4}\.\d{4,5})")


def parse_manuscript_references(text: str) -> dict[int, dict]:
    """Numbered reference list under '## 참고문헌', exactly as written."""
    refs: dict[int, dict] = {}
    in_refs = False
    for line in text.splitlines():
        if line.startswith("## "):
            in_refs = line.strip() == "## 참고문헌"
            continue
        if not in_refs:
            continue
        match = _REF_LINE.match(line.strip())
        if not match:
            continue
        number, body = int(match.group(1)), match.group(2).strip()
        pmid = _PMID.search(body)
        doi = _DOI.search(body)
        arxiv = _ARXIV.search(body)
        refs[number] = {
            "number": number,
            "text": body,
            "pmid": pmid.group(1) if pmid else None,
            "doi": doi.group(1).rstrip(".,;") if doi else None,
            "arxiv": arxiv.group(1) if arxiv else None,
        }
    return refs


def manuscript_section(text: str, heading_prefix: str) -> tuple[str, str]:
    """Return (heading line, body) of the section starting with prefix."""
    lines = text.splitlines()
    level = heading_prefix.split(" ")[0]
    for i, line in enumerate(lines):
        if line.startswith(heading_prefix):
            body: list[str] = []
            for nxt in lines[i + 1:]:
                if nxt.startswith("#") and len(nxt.split(" ")[0]) <= len(level):
                    break
                body.append(nxt)
            return line.lstrip("# ").strip(), "\n".join(body).strip()
    raise ValueError(f"Section {heading_prefix!r} not found in {MANUSCRIPT}")


def cited_numbers(body: str) -> list[int]:
    numbers: set[int] = set()
    for group in re.findall(r"\[(\d+(?:[,–-]\s*\d+)*)\]", body):
        for part in re.split(r",\s*", group):
            if re.fullmatch(r"\d+[–-]\d+", part):
                a, b = re.split(r"[–-]", part)
                numbers.update(range(int(a), int(b) + 1))
            else:
                numbers.add(int(part))
    return sorted(numbers)


# --------------------------------------------------------------------- build

def git_head() -> str | None:
    try:
        out = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "rev-parse", "--short", "HEAD"],
            capture_output=True, text=True, check=True,
        )
        return out.stdout.strip() or None
    except (OSError, subprocess.CalledProcessError):
        return None


def mechanism_paths(kg: KnowledgeGraph, unsupported: set[str]) -> list[dict]:
    """Every mechanism path in the graph, scored by the repo's scorer."""
    rows: list[dict] = []
    for source in kg.nodes:
        for target in kg.nodes:
            if source == target:
                continue
            for entry in rank_candidate_paths(kg, source, target):
                ids = list(entry.node_ids)
                keys = []
                for a, b in zip(ids, ids[1:]):
                    edge = next(
                        e for e in kg.edges
                        if e.source == a and e.target == b and e.type in CAUSAL_EDGES
                    )
                    keys.append(edge_key(a, b, edge.type.value))
                rows.append({
                    "source": source,
                    "target": target,
                    "node_ids": ids,
                    "edge_keys": keys,
                    "metapath": entry.metapath.describe(),
                    "score": round(entry.score, 3),
                    "mean_evidence": round(entry.mean_evidence, 3),
                    "direction_consistency": round(entry.direction_consistency, 3),
                    "missing_evidence_edges": entry.missing_evidence_edges,
                    "contains_unsupported_edge": any(k in unsupported for k in keys),
                })
    rows.sort(key=lambda r: (r["target"], -r["score"], len(r["node_ids"])))
    return rows


def serialize_nodes(kg: KnowledgeGraph, provenance) -> list[dict]:
    """Node rows for the viewer; provenance(node_id) names the source."""
    return [{
        "id": node.id,
        "label": node.label,
        "type": node.type.value,
        "type_ko": NODE_TYPE_KO.get(node.type.value, node.type.value),
        "tier": TIER[node.type],
        "provenance": provenance(node.id),
        "properties": node.properties,
    } for node in kg.nodes.values()]


def serialize_edges(kg: KnowledgeGraph, reviews: dict | None = None) -> list[dict]:
    """Edge rows for the viewer, classified by the schema categories."""
    reviews = reviews or {}
    edges = []
    for edge in kg.edges:
        key = edge_key(edge.source, edge.target, edge.type.value)
        category = edge_category(edge.type)
        props = dict(edge.properties)
        ev = props.get("evidence_type")
        source_ids = {
            # A PMID/DOI is shown only if the repo put one on the edge.
            "pmid": collect_ids(props, PMID_KEYS),
            "doi": collect_ids(props, DOI_KEYS),
        }
        status = props.get("evidence_status")
        review = reviews.get(key)
        flagged_unsupported = bool(
            (review and review["status"] == "unsupported")
            or (status and str(status).startswith("unsupported"))
        )
        edges.append({
            "key": key,
            "source": edge.source,
            "target": edge.target,
            "type": edge.type.value,
            "relation": props.get("relation"),
            "category": category,
            "category_ko": CATEGORY_KO[category],
            "evidence_type": ev,
            "evidence_type_ko": EVIDENCE_TYPE_KO.get(ev, ev) if ev else None,
            "source_ids": source_ids,
            "has_source_ids": bool(source_ids["pmid"] or source_ids["doi"]),
            "evidence_status": status,
            "evidence_status_ko": EVIDENCE_STATUS_KO.get(status, status) if status else None,
            "flagged_unsupported": flagged_unsupported,
            "review": review,
            "properties": props,
        })
    return edges


def synthetic_csv_dataset() -> dict:
    """Second viewer dataset: the synthetic CSV observation graph.

    Observation layer only -- the CSV loader creates no causal or
    ``indicates`` edges, so this dataset carries no mechanism paths.
    Burrow geometry computed by the loader rides on the burrow nodes'
    properties and is also summarized here. Synthetic example data,
    not hospital data.
    """
    kg, summary = load_csv_dir(SYNTHETIC_CSV_DIR)
    return {
        "meta": {
            "graph": "synthetic CSV observation graph "
                     "(python3 main.py --csv-dir examples/synthetic_csv)",
            "all_data_synthetic": True,
            "counts": {"nodes": len(kg.nodes), "edges": len(kg.edges)},
            "rows": summary["rows"],
            "causal_edges": summary["causal_edges"],
            "causal_direction_warnings": kg.validate_causal_direction(),
            "edge_type_warnings": kg.validate_edge_types(),
        },
        "nodes": serialize_nodes(kg, lambda _node_id: "synthetic_csv"),
        "edges": serialize_edges(kg),
        "burrow_geometry": summary["burrow_geometry"],
        "mechanism_paths": [],
    }


def build() -> dict:
    kg, _merge_summary = build_anchored_sample_graph()
    mappings = load_ontology_mappings()
    applied = apply_mappings(kg, mappings)
    sample_ids = set(build_sample_graph().nodes)

    text = MANUSCRIPT.read_text(encoding="utf-8")
    all_refs = parse_manuscript_references(text)

    review_spec = json.loads(REVIEWS.read_text(encoding="utf-8"))["reviews"]
    edge_keys_present = {
        edge_key(e.source, e.target, e.type.value) for e in kg.edges
    }
    reviews: dict[str, dict] = {}
    used_refs: set[int] = set()
    for spec in review_spec:
        key = edge_key(spec["source"], spec["target"], spec["type"])
        if key not in edge_keys_present:
            raise ValueError(f"edge_reviews.json names an edge not in the KG: {key}")
        heading, body = manuscript_section(text, spec["manuscript_heading"])
        numbers = cited_numbers(body)
        missing = [n for n in numbers if n not in all_refs]
        if missing:
            raise ValueError(f"{heading} cites references not in the list: {missing}")
        used_refs.update(numbers)
        reviews[key] = {
            "status": spec["status"],
            "manuscript_heading": heading,
            "manuscript_text": body,
            "references": numbers,
        }
    unsupported = {k for k, r in reviews.items() if r["status"] == "unsupported"}
    unsupported |= {
        edge_key(e.source, e.target, e.type.value) for e in kg.edges
        if str(e.properties.get("evidence_status", "")).startswith("unsupported")
    }

    # Node notes (2027-01-01): manuscript sections about one node, copied
    # verbatim, e.g. the OptimusKG coverage negative result for local:scabies.
    node_notes: dict[str, dict] = {}
    if NODE_NOTES.exists():
        for spec in json.loads(NODE_NOTES.read_text(encoding="utf-8"))["notes"]:
            if spec["node"] not in kg.nodes:
                raise ValueError(f"node_notes.json names a node not in the KG: {spec['node']}")
            heading, body = manuscript_section(text, spec["manuscript_heading"])
            numbers = cited_numbers(body)
            missing = [n for n in numbers if n not in all_refs]
            if missing:
                raise ValueError(f"{heading} cites references not in the list: {missing}")
            used_refs.update(numbers)
            node_notes[spec["node"]] = {
                "title_ko": spec.get("why_ko"),
                "manuscript_heading": heading,
                "manuscript_text": body,
                "references": numbers,
            }

    nodes = serialize_nodes(
        kg, lambda node_id: node_provenance(node_id, sample_ids))
    edges = serialize_edges(kg, reviews)

    mapping_rows = [
        {
            "local_term": m.local_term,
            "node_type": m.node_type,
            "ontology": m.ontology,
            "ontology_id": m.ontology_id or None,
            "ontology_label": m.ontology_label or None,
            "mapping_relation": m.mapping_relation,
            "status": m.status,
            "source": m.source,
            "note": m.note,
        }
        for m in mappings
    ]

    return {
        "meta": {
            "built_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "repo_commit": git_head(),
            "graph": "anchored synthetic sample (python3 main.py --anchored)",
            "all_data_synthetic": True,
            "disclaimer_ko": (
                "연구용 시제품입니다. 임상 의사결정 도구가 아니며, 진단이나 "
                "치료 권고를 하지 않습니다. 현재 그래프는 합성 예시 데이터이고 "
                "실제 환자 데이터는 쓰이지 않았습니다."
            ),
            "counts": {"nodes": len(nodes), "edges": len(edges)},
            "causal_direction_warnings": kg.validate_causal_direction(),
            "edge_type_warnings": kg.validate_edge_types(),
            "ontology_applied_to": applied["applied"],
            "ontology_summary": summarize_mappings(mappings),
        },
        "nodes": nodes,
        "edges": edges,
        "mechanism_paths": mechanism_paths(kg, unsupported),
        "synthetic_csv": synthetic_csv_dataset(),
        "ontology_mappings": mapping_rows,
        "photo": photo_choices(kg, mappings),
        "node_notes": node_notes,
        "references": {str(n): all_refs[n] for n in sorted(used_refs)},
        "labels": {"category_ko": CATEGORY_KO},
    }


def write(data: dict, out_dir: Path = OUT_DIR) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(data, ensure_ascii=False, indent=2)
    json_path = out_dir / "kg.json"
    js_path = out_dir / "kg.js"
    json_path.write_text(payload + "\n", encoding="utf-8")
    js_path.write_text(
        "// Generated by app/build_data.py from the repo's KG code. Do not edit.\n"
        f"window.KG_DATA = {payload};\n",
        encoding="utf-8",
    )
    return json_path, js_path


def main() -> None:
    data = build()
    json_path, js_path = write(data)
    c = data["meta"]["counts"]
    print(f"Built {js_path.relative_to(REPO_ROOT)} and "
          f"{json_path.relative_to(REPO_ROOT)}: nodes={c['nodes']}, "
          f"edges={c['edges']}, mechanism paths={len(data['mechanism_paths'])}, "
          f"reviewed edges={sum(1 for e in data['edges'] if e['review'])}, "
          f"edges with PMID/DOI={sum(1 for e in data['edges'] if e['has_source_ids'])}, "
          f"synthetic_csv nodes={data['synthetic_csv']['meta']['counts']['nodes']}, "
          f"edges={data['synthetic_csv']['meta']['counts']['edges']}, "
          f"burrow geometry={len(data['synthetic_csv']['burrow_geometry'])}")


if __name__ == "__main__":
    main()
