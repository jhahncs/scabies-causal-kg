"""Metapath extraction and candidate-path ranking (Day 10).

A metapath is a type-level pattern: node types joined by edge types, e.g.
MiteFactor -disrupts-> SkinBarrier -causes-> VisualPhenotype. For a
candidate causal pair (X, Y) we collect the concrete mechanism paths in
the graph, group them by metapath, and rank them so the most plausible
explanations come first (research-map.md: "메타패스 근거 추출").

Ranking is a transparent draft, not a causal verdict:
    score = mean(edge evidence strength) x direction consistency
Evidence strength comes from each edge's ``evidence_type`` property
(literature > transcriptome_candidate > candidate); an edge with no
recorded evidence type gets a neutral 0.5 and is flagged in the output,
so missing provenance is visible rather than silently rewarded.
Direction consistency is the fraction of steps that do not go against
the ontology tier order. Shorter paths win ties.

Only forward causal edges may appear in a metapath. Observation
bookkeeping, OptimusKG associations (``associated_with``) and backward
evidence (``indicates``) are rejected, keeping observation and inference
apart. A high score means "worth testing first", never "causal".
"""

from __future__ import annotations

from dataclasses import dataclass

from .graph import KnowledgeGraph
from .schema import CAUSAL_EDGES, TIER, Edge, EdgeType, NodeType

# Draft weights; to be replaced by calibrated values once real evidence
# grades exist. Unknown evidence types fall back to the neutral weight.
EVIDENCE_WEIGHTS: dict[str, float] = {
    "literature": 1.0,
    "transcriptome_candidate": 0.6,
    "candidate": 0.4,
    # An edge kept in the graph while no source supports it: ranked below
    # every graded type, and below the neutral weight an ungraded edge gets,
    # so a flagged claim cannot carry a path to the top.
    "unverified": 0.2,
}
NEUTRAL_EVIDENCE_WEIGHT = 0.5


@dataclass(frozen=True)
class Metapath:
    """Type-level pattern: len(node_types) == len(edge_types) + 1."""

    node_types: tuple[NodeType, ...]
    edge_types: tuple[EdgeType, ...]

    def __post_init__(self) -> None:
        if len(self.node_types) != len(self.edge_types) + 1 or not self.edge_types:
            raise ValueError(
                "Metapath needs at least one edge and exactly one more "
                f"node type than edge types, got {len(self.node_types)} "
                f"node types and {len(self.edge_types)} edge types"
            )
        bad = [e.value for e in self.edge_types if e not in CAUSAL_EDGES]
        if bad:
            raise ValueError(
                f"Non-causal edge types cannot appear in a metapath: {bad}. "
                "Observation, association and indicates edges are excluded "
                "so mechanism hypotheses stay separate from evidence."
            )

    def describe(self) -> str:
        parts = [self.node_types[0].value]
        for edge_type, node_type in zip(self.edge_types, self.node_types[1:]):
            parts.append(f"-{edge_type.value}->")
            parts.append(node_type.value)
        return " ".join(parts)


@dataclass(frozen=True)
class RankedPath:
    metapath: Metapath
    node_ids: tuple[str, ...]
    score: float
    mean_evidence: float
    direction_consistency: float
    missing_evidence_edges: int  # edges with no/unknown evidence_type

    @property
    def length(self) -> int:
        return len(self.metapath.edge_types)


def metapath_of(kg: KnowledgeGraph, path: list[Edge]) -> Metapath:
    if not path:
        raise ValueError("Cannot take the metapath of an empty path")
    node_types = [kg.nodes[path[0].source].type]
    node_types += [kg.nodes[edge.target].type for edge in path]
    return Metapath(tuple(node_types), tuple(edge.type for edge in path))


def edge_evidence_strength(edge: Edge) -> tuple[float, bool]:
    """Return (strength, known). Unknown/missing evidence is neutral."""
    evidence_type = edge.properties.get("evidence_type")
    if evidence_type in EVIDENCE_WEIGHTS:
        return EVIDENCE_WEIGHTS[evidence_type], True
    return NEUTRAL_EVIDENCE_WEIGHT, False


def score_path(kg: KnowledgeGraph, path: list[Edge]) -> RankedPath:
    if not path:
        raise ValueError("Cannot score an empty path")
    strengths = [edge_evidence_strength(edge) for edge in path]
    mean_evidence = sum(s for s, _ in strengths) / len(strengths)
    missing = sum(1 for _, known in strengths if not known)
    consistent = 0
    for edge in path:
        source_tier = TIER[kg.nodes[edge.source].type]
        target_tier = TIER[kg.nodes[edge.target].type]
        if source_tier >= 0 and target_tier >= 0 and source_tier <= target_tier:
            consistent += 1
    direction_consistency = consistent / len(path)
    return RankedPath(
        metapath=metapath_of(kg, path),
        node_ids=(path[0].source,) + tuple(edge.target for edge in path),
        score=mean_evidence * direction_consistency,
        mean_evidence=mean_evidence,
        direction_consistency=direction_consistency,
        missing_evidence_edges=missing,
    )


def rank_candidate_paths(
    kg: KnowledgeGraph,
    source: str,
    target: str,
    max_depth: int = 4,
    exclude_direct: bool = False,
) -> list[RankedPath]:
    """Rank mechanism paths from source to target, best first.

    exclude_direct drops the length-1 path so mediated explanations can
    be inspected on their own (the direct-edge ablation in the research
    map). Ties break toward shorter paths, then node ids, so the order
    is deterministic.
    """
    ranked = [
        score_path(kg, path)
        for path in kg.find_causal_paths(source, target, max_depth=max_depth)
        if not (exclude_direct and len(path) == 1)
    ]
    ranked.sort(key=lambda r: (-r.score, r.length, r.node_ids))
    return ranked


def compare_paths_to(
    kg: KnowledgeGraph,
    target: str,
    sources: list[str],
    max_depth: int = 4,
) -> list[dict]:
    """Compare mechanism paths from several sources to one target.

    app/PLAN.md item 3 (path comparison), data side: every path to the
    same finding, ranked together, with each edge's evidence label and
    source presence side by side so a well-sourced path and a flagged
    one are distinguishable at a glance. Values are copied from the
    graph as recorded; a missing evidence type or source stays ``None``
    (shown as absent, never invented). Observation/association edges
    cannot appear, because only causal paths are collected.
    """
    if target not in kg.nodes:
        raise ValueError(f"Unknown target node: {target}")
    unknown = [s for s in sources if s not in kg.nodes]
    if unknown:
        raise ValueError(f"Unknown source node(s): {unknown}")
    rows: list[dict] = []
    for source in sources:
        for path in kg.find_causal_paths(source, target, max_depth=max_depth):
            ranked = score_path(kg, path)
            edges = [
                {
                    "source": edge.source,
                    "target": edge.target,
                    "type": edge.type.value,
                    "evidence_type": edge.properties.get("evidence_type"),
                    "evidence_status": edge.properties.get("evidence_status"),
                    "source_pmid": edge.properties.get("source_pmid"),
                    "source_doi": edge.properties.get("source_doi"),
                    "has_source": bool(
                        edge.properties.get("source_pmid")
                        or edge.properties.get("source_doi")
                    ),
                }
                for edge in path
            ]
            rows.append(
                {
                    "source": source,
                    "target": target,
                    "score": round(ranked.score, 3),
                    "length": ranked.length,
                    "node_ids": list(ranked.node_ids),
                    "metapath": ranked.metapath.describe(),
                    "missing_evidence_edges": ranked.missing_evidence_edges,
                    "unverified_edges": sum(
                        1 for e in edges if e["evidence_type"] == "unverified"
                    ),
                    "edges_with_source": sum(1 for e in edges if e["has_source"]),
                    "edges": edges,
                }
            )
    rows.sort(key=lambda r: (-r["score"], r["length"], r["node_ids"]))
    for rank, row in enumerate(rows, start=1):
        row["rank"] = rank
    return rows


def summarize_metapaths(ranked: list[RankedPath]) -> list[dict]:
    """Per-metapath instance count and best/mean score, best first."""
    groups: dict[Metapath, list[RankedPath]] = {}
    for entry in ranked:
        groups.setdefault(entry.metapath, []).append(entry)
    summary = [
        {
            "metapath": metapath.describe(),
            "instances": len(entries),
            "best_score": round(max(e.score for e in entries), 3),
            "mean_score": round(
                sum(e.score for e in entries) / len(entries), 3
            ),
        }
        for metapath, entries in groups.items()
    ]
    summary.sort(key=lambda row: (-row["best_score"], row["metapath"]))
    return summary
