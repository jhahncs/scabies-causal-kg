"""A tiny in-memory knowledge graph with causal-direction validation."""

from __future__ import annotations

import json
from collections import defaultdict, deque
from pathlib import Path

from .schema import OBSERVATION_EDGES, TIER, Edge, EdgeType, Node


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
            if source_tier >= 0 and target_tier >= 0 and source_tier > target_tier:
                warnings.append(
                    f"{source.id} ({source.type.value}, tier {source_tier}) "
                    f"-{edge.type.value}-> {target.id} ({target.type.value}, tier {target_tier})"
                )
        return warnings

    def find_paths(self, start: str, goal: str, max_depth: int = 6) -> list[list[Edge]]:
        """Breadth-first search for directed paths from start to goal."""
        if start not in self.nodes or goal not in self.nodes:
            return []
        results: list[list[Edge]] = []
        queue: deque[tuple[str, list[Edge]]] = deque([(start, [])])
        while queue:
            current, path = queue.popleft()
            if len(path) > max_depth:
                continue
            if current == goal and path:
                results.append(path)
                continue
            for edge in self._outgoing.get(current, []):
                if any(e.source == edge.target for e in path):
                    continue  # avoid simple cycles
                queue.append((edge.target, path + [edge]))
        return results

    def describe_path(self, path: list[Edge]) -> str:
        if not path:
            return "(empty path)"
        parts = [self.nodes[path[0].source].label]
        for edge in path:
            parts.append(f"-{edge.type.value}->")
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
