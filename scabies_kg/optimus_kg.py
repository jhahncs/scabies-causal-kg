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
import re
from collections import Counter
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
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


def find_property_mentions(
    node_rows: Iterable[dict[str, Any]],
    keywords: list[str],
) -> dict[str, dict[str, Any]]:
    """Find nodes whose raw properties mention a keyword anywhere.

    This is a coverage check, not seed selection: a drug whose definition
    mentions scabies, or a parent disease whose description lists scabies
    as an example, shows up here even though its name does not match.
    Day 4 (2026-12-14) found OptimusKG has no disease node named
    "scabies", so this distinction matters for anchoring our own nodes.
    """
    lowered = [keyword.lower() for keyword in keywords]
    mentions: dict[str, dict[str, Any]] = {}
    for row in node_rows:
        raw = row.get("properties")
        text = raw if isinstance(raw, str) else json.dumps(raw or {})
        if any(keyword in text.lower() for keyword in lowered):
            mentions[str(row["id"])] = row
    return mentions


def _row_brief(row: dict[str, Any]) -> dict[str, str]:
    return {
        "id": str(row.get("id", "")),
        "label": str(row.get("label", "")),
        "name": _node_name(row),
    }


def summarize_coverage(
    kg: KnowledgeGraph,
    keywords: list[str],
    seed_rows: Iterable[dict[str, Any]],
    mention_rows: Iterable[dict[str, Any]],
) -> dict[str, Any]:
    """Summarize keyword coverage and the extracted 1-hop subgraph."""
    seeds = [_row_brief(row) for row in seed_rows]
    seed_ids = {seed["id"] for seed in seeds}
    mentions_not_seed = [
        _row_brief(row) for row in mention_rows if str(row.get("id")) not in seed_ids
    ]
    return {
        "keywords": keywords,
        "seed_nodes": seeds,
        "property_mentions_not_seed": mentions_not_seed,
        "subgraph": {
            "nodes": len(kg.nodes),
            "edges": len(kg.edges),
            "nodes_by_type": dict(
                sorted(Counter(node.type.value for node in kg.nodes.values()).items())
            ),
            "edges_by_relation": dict(
                sorted(
                    Counter(
                        str(edge.properties.get("optimuskg_relation", ""))
                        for edge in kg.edges
                    ).items()
                )
            ),
            "sample_edges": [
                {
                    "source": kg.nodes[edge.source].label,
                    "relation": edge.properties.get("optimuskg_relation", ""),
                    "target": kg.nodes[edge.target].label,
                }
                for edge in kg.edges[:20]
            ],
        },
        "note": (
            "OptimusKG edges are associations, not causal claims. "
            "Seed nodes match on name only; property mentions are "
            "reported separately as coverage evidence."
        ),
    }


def inspect_from_rows(
    node_rows: list[dict[str, Any]],
    edge_rows: Iterable[dict[str, Any]],
    keywords: list[str],
    max_edges: int = 5000,
    mention_rows: list[dict[str, Any]] | None = None,
) -> tuple[KnowledgeGraph, dict[str, Any]]:
    """Extract the 1-hop subgraph and summarize keyword coverage.

    mention_rows defaults to node_rows; the lazy loader passes only
    keyword-candidate rows so neighbor properties cannot add mentions.
    """
    kg = extract_subgraph_from_rows(node_rows, edge_rows, keywords, max_edges)
    summary = summarize_coverage(
        kg,
        keywords,
        find_seed_nodes(node_rows, keywords).values(),
        find_property_mentions(
            node_rows if mention_rows is None else mention_rows, keywords
        ).values(),
    )
    return kg, summary


@contextmanager
def _dataverse_user_agent() -> Iterator[None]:
    """Send a descriptive User-Agent for Dataverse downloads.

    Harvard Dataverse returned HTTP 403 for the optimuskg client's
    default python-requests User-Agent on 2026-12-14; the same request
    with a descriptive agent succeeded. The client exposes no header
    option, so patch requests' default headers for the download only
    and restore them afterwards.
    """
    try:
        import requests.sessions
    except ImportError:
        yield
        return
    original = requests.sessions.default_headers

    def patched() -> Any:
        headers = original()
        headers["User-Agent"] = (
            "scabies-causal-kg/0.1 "
            "(+https://github.com/jhahncs/scabies-causal-kg)"
        )
        return headers

    requests.sessions.default_headers = patched  # type: ignore[assignment]
    try:
        yield
    finally:
        requests.sessions.default_headers = original  # type: ignore[assignment]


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


def inspect_keyword_subgraph(
    keywords: list[str],
    lcc: bool = True,
    max_edges: int = 5000,
) -> tuple[KnowledgeGraph, dict[str, Any]]:
    """Download (cached) OptimusKG and inspect keyword coverage + 1-hop.

    Requires: pip install optimuskg

    Uses lazy Polars scans over the cached Parquet files instead of
    materializing all ~192k nodes / ~21.8M edges: only keyword-mention
    candidate nodes, seed-touching edges, and their neighbor nodes are
    collected. Loading both full tables plus a lowercase copy of the
    properties column exhausted memory in this environment (Day 4).
    Set OPTIMUSKG_CACHE_DIR to choose where downloads are cached;
    keep that directory outside this repository.
    """
    try:
        import optimuskg
        import polars as pl
    except ImportError as error:
        raise RuntimeError(
            "OptimusKG extraction requires the optimuskg client. "
            "Install it with: pip install optimuskg"
        ) from error

    prefix = "largest_connected_component_" if lcc else ""
    with _dataverse_user_agent():
        nodes_path = optimuskg.get_file(f"{prefix}nodes.parquet")
        edges_path = optimuskg.get_file(f"{prefix}edges.parquet")

    pattern = "(?i)" + "|".join(re.escape(keyword) for keyword in keywords)
    candidate_rows = (
        pl.scan_parquet(nodes_path)
        .filter(pl.col("properties").str.contains(pattern))
        .collect(engine="streaming")
        .to_dicts()
    )
    seeds = find_seed_nodes(candidate_rows, keywords)
    seed_ids = list(seeds)

    edge_rows: list[dict[str, Any]] = []
    neighbor_rows: list[dict[str, Any]] = []
    if seed_ids:
        edge_rows = (
            pl.scan_parquet(edges_path)
            .filter(pl.col("from").is_in(seed_ids) | pl.col("to").is_in(seed_ids))
            .select(["from", "to", "label", "relation", "undirected"])
            .collect(engine="streaming")
            .to_dicts()
        )
        neighbor_ids = sorted(
            {str(row["from"]) for row in edge_rows}
            | {str(row["to"]) for row in edge_rows}
        )
        neighbor_rows = (
            pl.scan_parquet(nodes_path)
            .filter(pl.col("id").is_in(neighbor_ids))
            .collect(engine="streaming")
            .to_dicts()
        )

    # Candidate rows carry the property mentions; neighbor rows complete
    # the 1-hop subgraph. De-duplicate by id before extraction.
    rows_by_id = {str(row["id"]): row for row in candidate_rows + neighbor_rows}
    return inspect_from_rows(
        list(rows_by_id.values()),
        edge_rows,
        keywords,
        max_edges,
        mention_rows=candidate_rows,
    )


def extract_keyword_subgraph(
    keywords: list[str],
    lcc: bool = True,
    max_edges: int = 5000,
) -> KnowledgeGraph:
    """Download (cached) OptimusKG via its client and extract a subgraph.

    Requires: pip install optimuskg
    """
    kg, _summary = inspect_keyword_subgraph(keywords, lcc=lcc, max_edges=max_edges)
    return kg
