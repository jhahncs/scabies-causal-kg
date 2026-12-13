"""Synthetic sample data for Day 1.

This is NOT hospital data. It is a hand-made example episode so the code
can run and be tested before any clinical images arrive.
"""

from __future__ import annotations

from .graph import KnowledgeGraph
from .schema import Edge, EdgeType, Node, NodeType


def build_sample_graph() -> KnowledgeGraph:
    kg = KnowledgeGraph()

    nodes = [
        Node("E001", NodeType.EPISODE, "Episode E001 (synthetic)"),
        Node("I001", NodeType.CLINICAL_IMAGE, "Image I001 (dermoscopy, synthetic)",
             {"modality": "dermoscopy"}),
        Node("B001", NodeType.BURROW_TRACK, "Burrow track B001",
             {"length_mm": 7.0, "shape": "serpiginous", "endpoint_visible": True}),
        Node("SITE_FINGER_WEB", NodeType.BODY_SITE, "Interdigital space",
             {"ontology": "UBERON (to map)"}),
        Node("MITE_PROTEASE", NodeType.MITE_FACTOR, "Mite protease"),
        Node("MITE_COMPLEMENT_INHIBITOR", NodeType.MITE_FACTOR, "Mite complement inhibitor"),
        Node("SKIN_BARRIER", NodeType.SKIN_BARRIER, "Skin barrier"),
        Node("IL17A", NodeType.HOST_GENE, "IL17A"),
        Node("IL17_PATHWAY", NodeType.PATHWAY, "IL-17 signaling pathway"),
        Node("TH17", NodeType.IMMUNE_RESPONSE, "Th17 response", {"phase": "late"}),
        Node("PHENO_PAPULE", NodeType.VISUAL_PHENOTYPE, "Papule with excoriation"),
        Node("FORM_ORDINARY", NodeType.CLINICAL_FORM, "Ordinary scabies"),
        Node("STAGE_ACTIVE", NodeType.DISEASE_COURSE_STAGE, "Active stage"),
    ]
    for node in nodes:
        kg.add_node(node)

    edges = [
        Edge("E001", "I001", EdgeType.HAS_IMAGE),
        Edge("I001", "B001", EdgeType.CONTAINS),
        Edge("B001", "SITE_FINGER_WEB", EdgeType.LOCATED_IN),
        # The burrow is evidence pointing back to its cause.
        Edge("B001", "MITE_PROTEASE", EdgeType.INDICATES,
             {"evidence_type": "image", "confidence": 0.82}),
        Edge("MITE_PROTEASE", "SKIN_BARRIER", EdgeType.DISRUPTS,
             {"evidence_type": "literature"}),
        Edge("SKIN_BARRIER", "PHENO_PAPULE", EdgeType.CAUSES,
             {"evidence_type": "candidate", "note": "barrier disruption contributes to lesion"}),
        Edge("MITE_COMPLEMENT_INHIBITOR", "TH17", EdgeType.MODULATES,
             {"evidence_type": "literature", "time_phase": "early"}),
        Edge("IL17A", "IL17_PATHWAY", EdgeType.PARTICIPATES_IN),
        Edge("IL17_PATHWAY", "PHENO_PAPULE", EdgeType.MEDIATES,
             {"evidence_type": "transcriptome_candidate"}),
        Edge("TH17", "PHENO_PAPULE", EdgeType.CAUSES,
             {"evidence_type": "literature"}),
        Edge("PHENO_PAPULE", "FORM_ORDINARY", EdgeType.CONSISTENT_WITH),
        Edge("B001", "STAGE_ACTIVE", EdgeType.CONSISTENT_WITH),
    ]
    for edge in edges:
        kg.add_edge(edge)

    return kg
