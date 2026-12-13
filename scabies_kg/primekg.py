"""PrimeKG loader: stream kg.csv and extract a keyword subgraph.

PrimeKG (Chandak, Huang & Zitnik, Scientific Data 2023) contains
129,375 nodes and 4,050,249 relationships across 10 node types.
The published kg.csv is about 982 MB, so this loader streams the file
instead of loading it all into memory.

Download (Harvard Dataverse, doi:10.7910/DVN/IXA7BM):
    mkdir -p data/primekg
    wget -O data/primekg/kg.csv https://dataverse.harvard.edu/api/access/datafile/6180620

Important: PrimeKG edges are associations, not causal claims.
Converted edges therefore use EdgeType.ASSOCIATED_WITH and carry
evidence_type="primekg_association". Causal direction must come from
our ontology constraints and later statistical / literature evidence.
"""

from __future__ import annotations

import csv
from collections.abc import Iterator
from pathlib import Path

from .graph import KnowledgeGraph
from .schema import Edge, EdgeType, Node, NodeType

# PrimeKG node type -> our schema node type.
# Types with no counterpart in our schema are skipped for now.
PRIMEKG_NODE_TYPE_MAP: dict[str, NodeType] = {
    "disease": NodeType.CLINICAL_FORM,
    "gene/protein": NodeType.HOST_GENE,
    "effect/phenotype": NodeType.VISUAL_PHENOTYPE,
    "biological_process": NodeType.PATHWAY,
    "pathway": NodeType.PATHWAY,
    "anatomy": NodeType.BODY_SITE,
    "drug": NodeType.TREATMENT,
    "exposure": NodeType.MITE_FACTOR,
}


def iter_primekg_rows(path: str | Path) -> Iterator[dict[str, str]]:
    """Stream rows from a PrimeKG kg.csv file."""
    with open(path, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        yield from reader


def _node_key(row: dict[str, str], prefix: str) -> tuple[str, str, str]:
    return (row[f"{prefix}_id"], row[f"{prefix}_type"], row[f"{prefix}_name"])


def find_seed_nodes(path: str | Path, keywords: list[str]) -> set[tuple[str, str, str]]:
    """First pass: find nodes whose name contains any keyword."""
    lowered = [keyword.lower() for keyword in keywords]
    seeds: set[tuple[str, str, str]] = set()
    for row in iter_primekg_rows(path):
        for prefix in ("x", "y"):
            name = row.get(f"{prefix}_name", "")
            if any(keyword in name.lower() for keyword in lowered):
                seeds.add(_node_key(row, prefix))
    return seeds


def extract_keyword_subgraph(
    path: str | Path,
    keywords: list[str],
    max_edges: int = 5000,
) -> KnowledgeGraph:
    """Extract the 1-hop subgraph around keyword-matching seed nodes.

    Two streaming passes over kg.csv: find seeds, then collect edges
    touching a seed. Reverse duplicate rows in PrimeKG are de-duplicated.
    """
    seeds = find_seed_nodes(path, keywords)
    seed_ids = {(node_id, node_type) for node_id, node_type, _ in seeds}

    kg = KnowledgeGraph()
    seen_edges: set[tuple[str, str, str]] = set()

    def ensure_node(key: tuple[str, str, str]) -> str | None:
        node_id, node_type, name = key
        mapped = PRIMEKG_NODE_TYPE_MAP.get(node_type)
        if mapped is None:
            return None
        internal_id = f"primekg:{node_type}:{node_id}"
        if internal_id not in kg.nodes:
            kg.add_node(
                Node(
                    internal_id,
                    mapped,
                    name,
                    {"primekg_id": node_id, "primekg_type": node_type},
                )
            )
        return internal_id

    for row in iter_primekg_rows(path):
        if len(kg.edges) >= max_edges:
            break
        x_key = _node_key(row, "x")
        y_key = _node_key(row, "y")
        if (x_key[0], x_key[1]) not in seed_ids and (y_key[0], y_key[1]) not in seed_ids:
            continue
        relation = row.get("relation", "")
        dedupe_key = tuple(sorted([x_key[0], y_key[0]])) + (relation,)
        if dedupe_key in seen_edges:
            continue
        seen_edges.add(dedupe_key)
        source_id = ensure_node(x_key)
        target_id = ensure_node(y_key)
        if source_id is None or target_id is None or source_id == target_id:
            continue
        kg.add_edge(
            Edge(
                source_id,
                target_id,
                EdgeType.ASSOCIATED_WITH,
                {
                    "evidence_type": "primekg_association",
                    "primekg_relation": relation,
                    "display_relation": row.get("display_relation", ""),
                },
            )
        )
    return kg
