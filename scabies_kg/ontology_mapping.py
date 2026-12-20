"""Ontology mapping table (Day 9): HPO / UBERON / MONDO term mapping.

The mapping lives in ``mappings/ontology_mappings.csv`` so it can be
reviewed and edited without touching code. Each row maps one local term
(as used in the synthetic sample / CSV input) to an ontology term.

Honesty rule: a row is ``verified`` only when its ontology id and label
were actually checked against a source recorded in the ``source``
column. Terms we still need to look up stay ``candidate`` (a proposed
id may be recorded, but it is never applied to the graph) or
``unmapped``. In particular there is still no verified MONDO id for
scabies itself: Day 4 found no scabies disease node in OptimusKG, and
we do not invent an id here.

Mapping is bookkeeping about what a term means; it adds no causal
edges and does not turn an observation into an inference.
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .graph import KnowledgeGraph
from .schema import NodeType

DEFAULT_MAPPING_PATH = (
    Path(__file__).resolve().parent.parent / "mappings" / "ontology_mappings.csv"
)

COLUMNS = [
    "local_term",
    "node_type",
    "ontology",
    "ontology_id",
    "ontology_label",
    "mapping_relation",
    "status",
    "source",
    "note",
]

ONTOLOGIES = {"HP", "UBERON", "MONDO"}
RELATIONS = {"exact", "broad", "narrow", "related"}
STATUSES = {"verified", "candidate", "unmapped"}

# CURIE like HP:0000989 / UBERON:0000014 / MONDO:0004389.
_CURIE = re.compile(r"^(HP|UBERON|MONDO):[0-9]+$")


class OntologyMappingError(ValueError):
    """Raised with every validation problem found, not just the first."""

    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("; ".join(errors))


@dataclass(frozen=True)
class OntologyMapping:
    local_term: str
    node_type: str
    ontology: str
    ontology_id: str  # "" when not (yet) known
    ontology_label: str
    mapping_relation: str
    status: str  # verified | candidate | unmapped
    source: str
    note: str


def _validate(rows: list[dict[str, str]]) -> list[str]:
    errors: list[str] = []
    seen: set[tuple[str, str]] = set()
    valid_node_types = {t.value for t in NodeType}
    for i, row in enumerate(rows, start=2):  # line 1 is the header
        where = f"line {i} ({row.get('local_term') or '?'})"
        term = row["local_term"].strip().lower()
        if not term:
            errors.append(f"{where}: local_term is empty")
        if row["node_type"] not in valid_node_types:
            errors.append(f"{where}: unknown node_type {row['node_type']!r}")
        if row["ontology"] not in ONTOLOGIES:
            errors.append(f"{where}: unknown ontology {row['ontology']!r}")
        if row["mapping_relation"] not in RELATIONS:
            errors.append(
                f"{where}: unknown mapping_relation {row['mapping_relation']!r}"
            )
        if row["status"] not in STATUSES:
            errors.append(f"{where}: unknown status {row['status']!r}")
        key = (term, row["ontology"])
        if key in seen:
            errors.append(f"{where}: duplicate mapping for {key}")
        seen.add(key)

        oid = row["ontology_id"].strip()
        if oid:
            if not _CURIE.match(oid):
                errors.append(f"{where}: ontology_id {oid!r} is not a CURIE")
            elif oid.split(":")[0] != row["ontology"]:
                errors.append(
                    f"{where}: ontology_id prefix does not match "
                    f"ontology {row['ontology']!r}"
                )
        if row["status"] == "verified":
            if not oid or not row["ontology_label"].strip():
                errors.append(f"{where}: verified rows need id and label")
            if not row["source"].strip():
                errors.append(f"{where}: verified rows need a source")
        if row["status"] == "unmapped" and oid:
            errors.append(f"{where}: unmapped rows must not carry an id")
    return errors


def load_ontology_mappings(
    path: str | Path = DEFAULT_MAPPING_PATH,
) -> list[OntologyMapping]:
    """Load and validate the mapping CSV; raise listing all problems."""
    with open(path, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames != COLUMNS:
            raise OntologyMappingError(
                [f"header must be {COLUMNS}, got {reader.fieldnames}"]
            )
        rows = [
            {col: (row.get(col) or "").strip() for col in COLUMNS}
            for row in reader
            if any((row.get(col) or "").strip() for col in COLUMNS)
        ]
    errors = _validate(rows)
    if errors:
        raise OntologyMappingError(errors)
    return [OntologyMapping(**row) for row in rows]


def summarize_mappings(mappings: list[OntologyMapping]) -> dict[str, Any]:
    by_status: dict[str, int] = {}
    by_ontology: dict[str, int] = {}
    for m in mappings:
        by_status[m.status] = by_status.get(m.status, 0) + 1
        by_ontology[m.ontology] = by_ontology.get(m.ontology, 0) + 1
    total = len(mappings)
    verified = by_status.get("verified", 0)
    return {
        "total": total,
        "by_status": by_status,
        "by_ontology": by_ontology,
        "verified_coverage": round(verified / total, 3) if total else 0.0,
        "needs_lookup": [
            m.local_term for m in mappings if m.status != "verified"
        ],
    }


def apply_mappings(
    kg: KnowledgeGraph, mappings: list[OntologyMapping]
) -> dict[str, Any]:
    """Attach verified ontology ids to matching graph nodes.

    A node matches when its ``local_term`` property or its label equals
    the mapping's local term (case-insensitive) and the node type
    agrees. Candidate/unmapped rows are never applied, and an existing
    non-empty ``ontology_id`` property is never overwritten.
    """
    verified = {
        m.local_term.lower(): m for m in mappings if m.status == "verified"
    }
    applied: list[str] = []
    skipped_existing: list[str] = []
    for node in kg.nodes.values():
        term = str(node.properties.get("local_term", node.label)).strip().lower()
        mapping = verified.get(term)
        if mapping is None or mapping.node_type != node.type.value:
            continue
        if node.properties.get("ontology_id"):
            skipped_existing.append(node.id)
            continue
        node.properties["ontology_id"] = mapping.ontology_id
        node.properties["ontology"] = mapping.ontology
        node.properties["ontology_label"] = mapping.ontology_label
        node.properties["mapping_relation"] = mapping.mapping_relation
        node.properties["mapping_source"] = mapping.source
        applied.append(node.id)
    return {"applied": applied, "skipped_existing": skipped_existing}
