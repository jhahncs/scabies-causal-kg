"""OptimusKG loader: extract a keyword subgraph from OptimusKG.

OptimusKG is a multimodal biomedical labeled property graph from the
Zitnik Lab, Harvard Medical School. It supersedes PrimeKG and contains
about 190k nodes across 10 entity types and about 21.8M edges,
integrating 65 resources grounded in 18 ontologies.
Data: Harvard Dataverse, doi:10.7910/DVN/IYNGEV (Apache Parquet)
Docs: https://optimuskg.ai
Client: pip install optimuskg

Node table columns: id, label (3-letter type code), properties (JSON).
Edge table columns: from, to, label, relation, undirected, properties.

Important: OptimusKG edges are curated associations, not causal claims.
Converted edges therefore use EdgeType.ASSOCIATED_WITH and carry
evidence_type="optimuskg_association". Causal direction must come from
our ontology constraints and later statistical / literature evidence.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from typing import Any

from .graph import KnowledgeGraph
from .schema import Edge, EdgeType, Node, NodeType

# OptimusKG node label code -> our schema node type.
OPTIMUSKG_NODE_TYPE_MAP: dict[str, NodeType] = {
    "DIS": NodeType.CLINICAL_FORM,      # Disease
    "GEN": NodeType.HOST_GENE,          # Gene
    "PHE": NodeType.VISUAL_PHENOTYPE,   # Phenotype
    "BPO": NodeType.PATHWAY,            # Biological Process
    "PWY": NodeType.PATHWAY,            # Pathway
    "ANA": NodeType.BODY_SITE,          # Anatomy
    "DRG": NodeType.TREATMENT,          # Drug
    "EXP": NodeType.MITE_FACTOR,        # Exposure
    # MFN (Molecular Function) and CCO (Cellular Component) are skipped
    # until our schema needs them.
}


def _properties_dict(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str) and raw:
        try:
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            return {}
    return {}


def _node_name(row: dict[str, Any]) -> str:
    properties = _properties_dict(row.get("properties"))
    for key in ("name", "symbol", "label"):
        value = properties.get(key)
        if isinstance(value, str) and value:
            return value
    return str(row.get("id", ""))


def find_seed_nodes(
    node_rows: Iterable[dict[str, Any]],
    keywords: list[str],
) -> dict[str, dict[str, Any]]:
    """Find nodes whose name contains any keyword. Returns id -> row."""
    lowered = [keyword.lower() for keyword in keywords]
    seeds: dict[str, dict[str, Any]] = {}
    for row in node_rows:
        name = _node_name(row)
        if any(keyword in name.lower() for keyword in lowered):
            seeds[str(row["id"])] = row
    return seeds


def extract_subgraph_from_rows(
    node_rows: Iterable[dict[str, Any]],
    edge_rows: Iterable[dict[str, Any]],
    keywords: list[str],
    max_edges: int = 5000,
) -> KnowledgeGraph:
    """Extract the 1-hop subgraph around keyword-matching seed nodes.

    Works on plain row dicts so it can be tested without the optimuskg
    client, Polars, or a multi-hundred-megabyte download.
    """
    nodes_by_id = {str(row["id"]): row for row in node_rows}
    seeds = find_seed_nodes(nodes_by_id.values(), keywords)
    seed_ids = set(seeds)

    kg = KnowledgeGraph()
    seen_edges: set[tuple[str, str, str]] = set()

    def ensure_node(node_id: str) -> str | None:
        row = nodes_by_id.get(node_id)
        if row is None:
            return None
        mapped = OPTIMUSKG_NODE_TYPE_MAP.get(str(row.get("label", "")))
        if mapped is None:
            return None
        internal_id = f"optimuskg:{row.get('label')}:{node_id}"
        if internal_id not in kg.nodes:
            kg.add_node(
                Node(
                    internal_id,
                    mapped,
                    _node_name(row),
                    {
                        "optimuskg_id": node_id,
                        "optimuskg_label": row.get("label"),
                    },
                )
            )
        return internal_id

    for row in edge_rows:
        if len(kg.edges) >= max_edges:
            break
        source_raw = str(row.get("from", ""))
        target_raw = str(row.get("to", ""))
        if source_raw not in seed_ids and target_raw not in seed_ids:
            continue
        relation = str(row.get("relation", ""))
        dedupe_key = tuple(sorted([source_raw, target_raw])) + (relation,)
        if dedupe_key in seen_edges:
            continue
        seen_edges.add(dedupe_key)
        source_id = ensure_node(source_raw)
        target_id = ensure_node(target_raw)
        if source_id is None or target_id is None or source_id == target_id:
            continue
        kg.add_edge(
            Edge(
                source_id,
                target_id,
                EdgeType.ASSOCIATED_WITH,
                {
                    "evidence_type": "optimuskg_association",
                    "optimuskg_relation": relation,
                    "optimuskg_edge_label": row.get("label", ""),
                },
            )
        )
    return kg


def extract_keyword_subgraph(
    keywords: list[str],
    lcc: bool = True,
    max_edges: int = 5000,
) -> KnowledgeGraph:
    """Download (cached) OptimusKG via its client and extract a subgraph.

    Requires: pip install optimuskg
    """
    try:
        import optimuskg
    except ImportError as error:
        raise RuntimeError(
            "OptimusKG extraction requires the optimuskg client. "
            "Install it with: pip install optimuskg"
        ) from error

    nodes, edges = optimuskg.load_graph(lcc=lcc)
    node_rows = nodes.to_dicts()
    # Filter edges to seed neighborhoods before converting to dicts,
    # so we never materialize all ~21.8M edges as Python objects.
    seeds = find_seed_nodes(node_rows, keywords)
    seed_ids = list(seeds)
    try:
        import polars as pl

        filtered = edges.filter(
            pl.col("from").is_in(seed_ids) | pl.col("to").is_in(seed_ids)
        )
        edge_rows = filtered.to_dicts()
    except ImportError:
        edge_rows = [
            row
            for row in edges.to_dicts()
            if row.get("from") in seeds or row.get("to") in seeds
        ]
    return extract_subgraph_from_rows(node_rows, edge_rows, keywords, max_edges)
