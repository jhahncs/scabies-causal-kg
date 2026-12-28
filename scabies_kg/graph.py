"""A tiny in-memory knowledge graph with causal-direction validation."""

from __future__ import annotations

import json
from collections import defaultdict, deque
from collections.abc import Iterable
from pathlib import Path

from .schema import (
    CAUSAL_EDGES,
    EDGE_TYPE_CONSTRAINTS,
    OBSERVATION_EDGES,
    TIER,
    TIME_PHASE_ORDER,
    Edge,
    EdgeType,
    Node,
)


class KnowledgeGraph:
    def __init__(self) -> None:
        self.nodes: dict[str, Node] = {}
        self.edges: list[Edge] = []
        self._outgoing: dict[str, list[Edge]] = defaultdict(list)

    def add_node(self, node: Node) -> Node:
        if node.id in self.nodes:
            raise ValueError(f"Duplicate node id: {node.id}")
        self.nodes[node.id] = node
        return node

    def add_edge(self, edge: Edge) -> Edge:
        if edge.source not in self.nodes:
            raise KeyError(f"Unknown source node: {edge.source}")
        if edge.target not in self.nodes:
            raise KeyError(f"Unknown target node: {edge.target}")
        self.edges.append(edge)
        self._outgoing[edge.source].append(edge)
        return edge

    def validate_causal_direction(self) -> list[str]:
        """Return human-readable warnings for edges that go against tier order.

        This is a soft check for Day 1: it reports problems instead of
        rejecting edges, so we can inspect real data before hardening rules.
        """
        warnings: list[str] = []
        for edge in self.edges:
            if edge.type in OBSERVATION_EDGES:
                continue
            source = self.nodes[edge.source]
            target = self.nodes[edge.target]
            source_tier = TIER[source.type]
            target_tier = TIER[target.type]
            # BurrowTrack -indicates-> MiteFactor is a deliberate exception:
            # the track is evidence pointing back to its cause.
            if edge.type == EdgeType.INDICATES:
                continue
            # Structural nodes (Episode, ClinicalImage, BodySite) have no
            # tier, so a causal edge touching one cannot be order-checked.
            # Report it instead of letting it pass silently.
            if source_tier < 0 or target_tier < 0:
                warnings.append(
                    f"{source.id} ({source.type.value}) -{edge.type.value}-> "
                    f"{target.id} ({target.type.value}): causal edge touches a "
                    "structural node without a tier"
                )
                continue
            if source_tier >= 0 and target_tier >= 0 and source_tier > target_tier:
                warnings.append(
                    f"{source.id} ({source.type.value}, tier {source_tier}) "
                    f"-{edge.type.value}-> {target.id} ({target.type.value}, tier {target_tier})"
                )
        return warnings

    def validate_edge_types(self) -> list[str]:
        """Soft check (Day 14): warn when an edge's endpoint node types
        fall outside EDGE_TYPE_CONSTRAINTS for its edge type.

        Complements validate_causal_direction (tier order): a reversed
        disrupts edge (SkinBarrier -> MiteFactor) is caught here by type
        even before tier reasoning. Warnings only -- add_edge never
        rejects, so unexpected real data stays inspectable.
        associated_with is unconstrained (OptimusKG associations).
        """
        warnings: list[str] = []
        for edge in self.edges:
            allowed_sources, allowed_targets = EDGE_TYPE_CONSTRAINTS[edge.type]
            source = self.nodes[edge.source]
            target = self.nodes[edge.target]
            if allowed_sources is not None and source.type not in allowed_sources:
                warnings.append(
                    f"{source.id} ({source.type.value}) -{edge.type.value}-> "
                    f"{target.id} ({target.type.value}): {edge.type.value} "
                    "source should be "
                    + "/".join(sorted(t.value for t in allowed_sources))
                )
            if allowed_targets is not None and target.type not in allowed_targets:
                warnings.append(
                    f"{source.id} ({source.type.value}) -{edge.type.value}-> "
                    f"{target.id} ({target.type.value}): {edge.type.value} "
                    "target should be "
                    + "/".join(sorted(t.value for t in allowed_targets))
                )
        return warnings

    def validate_time_phases(self) -> list[str]:
        """Soft check (Day 18): node "phase" vs edge "time_phase".

        Node phase says when a response occurs; edge time_phase says
        when an effect acts. Early effect -> late response is a lag
        and passes. Warnings only, for: unknown phase values, a
        time_phase on a non-causal (observation/association/evidence)
        edge, an effect timed after its target's phase, or before
        its source's phase.
        """
        warnings: list[str] = []
        for node in self.nodes.values():
            phase = node.properties.get("phase")
            if phase is not None and phase not in TIME_PHASE_ORDER:
                warnings.append(
                    f"{node.id}: unknown node phase {phase!r} "
                    f"(expected one of {sorted(TIME_PHASE_ORDER)})"
                )
        for edge in self.edges:
            time_phase = edge.properties.get("time_phase")
            if time_phase is None:
                continue
            label = f"{edge.source} -{edge.type.value}-> {edge.target}"
            if time_phase not in TIME_PHASE_ORDER:
                warnings.append(
                    f"{label}: unknown time_phase {time_phase!r} "
                    f"(expected one of {sorted(TIME_PHASE_ORDER)})"
                )
                continue
            if edge.type not in CAUSAL_EDGES:
                warnings.append(
                    f"{label}: time_phase={time_phase} on a non-causal "
                    f"{edge.type.value} edge; timing belongs to causal "
                    "effects, not observation/association bookkeeping"
                )
                continue
            order = TIME_PHASE_ORDER[time_phase]
            source_phase = self.nodes[edge.source].properties.get("phase")
            target_phase = self.nodes[edge.target].properties.get("phase")
            if (source_phase in TIME_PHASE_ORDER
                    and order < TIME_PHASE_ORDER[source_phase]):
                warnings.append(
                    f"{label}: effect time_phase={time_phase} is before "
                    f"source phase={source_phase}"
                )
            if (target_phase in TIME_PHASE_ORDER
                    and order > TIME_PHASE_ORDER[target_phase]):
                warnings.append(
                    f"{label}: effect time_phase={time_phase} is after "
                    f"target phase={target_phase}"
                )
        return warnings

    def find_paths(
        self,
        start: str,
        goal: str,
        max_depth: int = 6,
        edge_types: Iterable[EdgeType] | None = None,
    ) -> list[list[Edge]]:
        """Breadth-first search for simple directed paths from start to goal.

        edge_types restricts which edge types may be followed; None follows
        every edge (observation, evidence and causal mixed). Paths never
        revisit a node, so self-loops and cycles are not followed.
        """
        if start not in self.nodes or goal not in self.nodes:
            return []
        allowed = None if edge_types is None else set(edge_types)
        results: list[list[Edge]] = []
        queue: deque[tuple[str, list[Edge]]] = deque([(start, [])])
        while queue:
            current, path = queue.popleft()
            if current == goal and path:
                results.append(path)
                continue
            if len(path) >= max_depth:
                continue
            visited = {start} | {e.target for e in path}
            for edge in self._outgoing.get(current, []):
                if allowed is not None and edge.type not in allowed:
                    continue
                if edge.target in visited:
                    continue  # keep paths simple
                queue.append((edge.target, path + [edge]))
        return results

    def find_causal_paths(
        self, start: str, goal: str, max_depth: int = 6
    ) -> list[list[Edge]]:
        """Paths that follow forward causal (mechanism) edges only.

        Observation bookkeeping (has_image, located_in, consistent_with, ...),
        OptimusKG associations and backward evidence (indicates) are
        excluded, so the result is a pure mechanism hypothesis chain. This
        keeps observation and inference apart, as the README requires.
        """
        return self.find_paths(start, goal, max_depth, edge_types=CAUSAL_EDGES)

    def describe_path(self, path: list[Edge]) -> str:
        if not path:
            return "(empty path)"
        parts = [self.nodes[path[0].source].label]
        for edge in path:
            # An OptimusKG association carries its curated relation in the
            # edge properties; without it every such step reads the same
            # ("associated_with") and the path says nothing about how the
            # two nodes are related.
            relation = edge.properties.get("optimuskg_relation")
            label = edge.type.value
            if relation:
                label = f"{label}:{relation}"
            parts.append(f"-{label}->")
            parts.append(self.nodes[edge.target].label)
        return " ".join(parts)

    def to_json(self, path: str | Path) -> Path:
        output = Path(path)
        output.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "nodes": [
                {
                    "id": node.id,
                    "type": node.type.value,
                    "label": node.label,
                    "properties": node.properties,
                }
                for node in self.nodes.values()
            ],
            "edges": [
                {
                    "source": edge.source,
                    "target": edge.target,
                    "type": edge.type.value,
                    "properties": edge.properties,
                }
                for edge in self.edges
            ],
        }
        output.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return output

    def summary(self) -> str:
        return f"nodes={len(self.nodes)}, edges={len(self.edges)}"
