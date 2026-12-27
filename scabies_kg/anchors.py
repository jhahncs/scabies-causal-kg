"""Local scabies disease node anchored to OptimusKG (Day 6).

Day 4 (2026-12-14) checked the real OptimusKG and found no disease
node named "scabies". The only name-matching seed is the phenotype
HP_6000899 "Positive skin scabies test"; MONDO_0004389 "mite
infestation" exists as an anchor candidate, and two drugs mention
scabies in their properties (CHEMBL1525 PERMETHRIN, CHEMBL3183440
crotamiton). So this project creates its own scabies disease node and
links it to those OptimusKG nodes explicitly.

Anchor node ids reuse the loader's internal format
(``optimuskg:<label>:<id>``, see optimus_kg.extract_subgraph_from_rows),
so merging this anchor into a real OptimusKG subgraph later reuses the
same nodes instead of duplicating them. Merging is idempotent.

All anchor edges are associations or treated_by bookkeeping, never
causal claims: OptimusKG edges are associations, and a drug whose
definition mentions scabies is coverage evidence, not an efficacy
claim. Causal direction still has to come from our ontology
constraints and later statistical / literature evidence.
"""

from __future__ import annotations

from typing import Any

from .graph import KnowledgeGraph
from .optimus_kg import OPTIMUSKG_NODE_TYPE_MAP, node_internal_id
from .sample_data import build_sample_graph
from .schema import Edge, EdgeType, Node, NodeType

# Our own disease node. The "local:" prefix keeps it visibly distinct
# from OptimusKG ids until an ontology id is verified (Day 9 mapping).
SCABIES_NODE_ID = "local:scabies"

# OptimusKG anchor nodes verified on Day 4: (label, id, name, relation,
# evidence_type, note). Names are as reported in PROGRESS.md Day 4.
ANCHOR_NODES: list[dict[str, str]] = [
    {
        "label": "DIS",
        "id": "MONDO_0004389",
        "name": "mite infestation",
        "relation": "is_a_candidate",
        "evidence_type": "day4_anchor_design",
        "note": (
            "Parent candidate for the local scabies node; verify against "
            "the MONDO hierarchy in the Day 9 ontology mapping."
        ),
    },
    {
        "label": "PHE",
        "id": "HP_6000899",
        "name": "Positive skin scabies test",
        "relation": "has_phenotype_test",
        "evidence_type": "day4_seed_node",
        "note": (
            "Only name-matching scabies seed in OptimusKG (Day 4). "
            "Mapped to VisualPhenotype by the loader's PHE rule, but it "
            "is a test phenotype, not an image observation."
        ),
    },
    {
        "label": "DRG",
        "id": "CHEMBL1525",
        "name": "PERMETHRIN",
        "relation": "treated_by",
        "evidence_type": "day4_property_mention",
        "note": "Drug definition mentions scabies treatment (Day 4).",
    },
    {
        "label": "DRG",
        "id": "CHEMBL3183440",
        "name": "Crotamiton",
        "relation": "treated_by",
        "evidence_type": "day4_property_mention",
        "note": "Synonym/description mentions antiscabies use (Day 4).",
    },
]


def anchor_node_id(label: str, optimuskg_id: str) -> str:
    """Internal id matching the OptimusKG loader's node ids."""
    return node_internal_id(label, optimuskg_id)


def _ensure_node(kg: KnowledgeGraph, node: Node) -> bool:
    """Add node if absent; return True when it was added.

    An existing node (e.g. from a real OptimusKG subgraph) is kept
    as-is, so its OptimusKG properties are not overwritten.
    """
    if node.id in kg.nodes:
        return False
    kg.add_node(node)
    return True


def _ensure_edge(kg: KnowledgeGraph, edge: Edge) -> bool:
    """Add edge unless an identical source/target/type/relation exists."""
    relation = edge.properties.get("relation", "")
    for existing in kg.edges:
        if (
            existing.source == edge.source
            and existing.target == edge.target
            and existing.type == edge.type
            and existing.properties.get("relation", "") == relation
        ):
            return False
    kg.add_edge(edge)
    return True


def merge_scabies_anchor(kg: KnowledgeGraph) -> dict[str, Any]:
    """Merge the local scabies node and its OptimusKG anchors into kg.

    Also links the synthetic episode's clinical form (FORM_ORDINARY)
    to the scabies node when that node is present, so an image
    observation can reach the disease node and its treatments through
    association edges. Returns a small summary of what was added;
    calling it again adds nothing.
    """
    added_nodes: list[str] = []
    added_edges: list[str] = []

    scabies = Node(
        SCABIES_NODE_ID,
        # Disease, not ClinicalForm (Day 17): ordinary/crusted scabies
        # are clinical forms of this node, not synonyms for it.
        NodeType.DISEASE,
        "Scabies (local node, not in OptimusKG)",
        {
            "provenance": "local_anchor_day6",
            "optimuskg_present": False,
            "ontology_id": None,  # filled by verified mapping (MONDO:0004525, Day 11 OLS)
            "local_term": "scabies",
            "note": (
                "OptimusKG has no disease node named scabies (Day 4), "
                "so this project defines its own and anchors it."
            ),
        },
    )
    if _ensure_node(kg, scabies):
        added_nodes.append(scabies.id)

    for anchor in ANCHOR_NODES:
        node_id = anchor_node_id(anchor["label"], anchor["id"])
        node = Node(
            node_id,
            OPTIMUSKG_NODE_TYPE_MAP[anchor["label"]],
            anchor["name"],
            {
                "optimuskg_id": anchor["id"],
                "optimuskg_label": anchor["label"],
                "provenance": "optimuskg_anchor_day4",
            },
        )
        if _ensure_node(kg, node):
            added_nodes.append(node_id)

        edge_type = (
            EdgeType.TREATED_BY
            if anchor["relation"] == "treated_by"
            else EdgeType.ASSOCIATED_WITH
        )
        edge = Edge(
            SCABIES_NODE_ID,
            node_id,
            edge_type,
            {
                "relation": anchor["relation"],
                "evidence_type": anchor["evidence_type"],
                "note": anchor["note"],
            },
        )
        if _ensure_edge(kg, edge):
            added_edges.append(
                f"{SCABIES_NODE_ID} -{anchor['relation']}-> {node_id}"
            )

    # Link the synthetic episode's clinical form, when present.
    if "FORM_ORDINARY" in kg.nodes:
        edge = Edge(
            "FORM_ORDINARY",
            SCABIES_NODE_ID,
            EdgeType.ASSOCIATED_WITH,
            {
                "relation": "clinical_form_of",
                "evidence_type": "synthetic_episode",
                "note": "Ordinary scabies is a clinical form of scabies.",
            },
        )
        if _ensure_edge(kg, edge):
            added_edges.append(
                f"FORM_ORDINARY -clinical_form_of-> {SCABIES_NODE_ID}"
            )

    return {
        "scabies_node": SCABIES_NODE_ID,
        "anchor_nodes": [
            anchor_node_id(a["label"], a["id"]) for a in ANCHOR_NODES
        ],
        "added_nodes": added_nodes,
        "added_edges": added_edges,
        "graph": {"nodes": len(kg.nodes), "edges": len(kg.edges)},
        "note": (
            "Anchor edges are associations / treated_by bookkeeping, "
            "not causal claims."
        ),
    }


def build_anchored_sample_graph() -> tuple[KnowledgeGraph, dict[str, Any]]:
    """Synthetic episode merged with the scabies OptimusKG anchor."""
    kg = build_sample_graph()
    summary = merge_scabies_anchor(kg)
    return kg, summary
