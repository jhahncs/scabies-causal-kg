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
        Node("MITE_ARGININE_KINASE", NodeType.MITE_FACTOR, "Mite arginine kinase (SsAK-1)"),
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
        # Evidence review 2026-12-27: no published work links a scabies mite
        # complement inhibitor to Th17/IL-17. The serpin SMSB4 is reported to
        # interfere with complement-mediated neutrophil functions only
        # (PMID 24945501), and the host-immunity review (PMID 28797273)
        # discusses mite complement inhibition and Th17 separately without
        # connecting them. General immunology points the other way: complement
        # promotes Th17 differentiation (PMID 19491392), so inhibiting
        # complement would be expected to lower, not raise, Th17. Kept for now
        # and flagged; removing or re-wiring it is a research decision.
        Edge("MITE_COMPLEMENT_INHIBITOR", "TH17", EdgeType.MODULATES,
             {"evidence_type": "unverified", "time_phase": "early",
              "evidence_status": "unsupported_pending_review",
              "note": "No source found linking a mite complement inhibitor "
                      "to Th17; see sources in the surrounding comment."}),
        # Better-supported mite factor for the Th17 arm: recombinant
        # S. scabiei arginine kinase rSsAK-1 increased IL-17 secretion by host
        # PBMCs, "significantly increased only by 80 ug/mL rSsAK-1 (P < 0.001)".
        # In vitro, cytokine level only (Th17 cells were not counted), and only
        # at the highest dose, so this is a candidate, not a settled mechanism.
        Edge("MITE_ARGININE_KINASE", "TH17", EdgeType.MODULATES,
             {"evidence_type": "literature",
              "evidence_status": "supported_in_vitro",
              "source_pmid": "36451837",
              "source_doi": "10.3389/fimmu.2022.1035729",
              "note": "rSsAK-1 raised IL-17 in host PBMCs at 80 ug/mL only; "
                      "cytokine readout, not Th17 cell counts."}),
        Edge("IL17A", "IL17_PATHWAY", EdgeType.PARTICIPATES_IN),
        Edge("IL17_PATHWAY", "PHENO_PAPULE", EdgeType.MEDIATES,
             {"evidence_type": "transcriptome_candidate"}),
        # Association, not a demonstrated cause: the porcine model found
        # "up-regulation of the Th17 cytokines IL-17 and IL-23 in pigs with
        # crusted scabies", with IL-17 tracking clinical severity.
        Edge("TH17", "PHENO_PAPULE", EdgeType.CAUSES,
             {"evidence_type": "literature",
              "evidence_status": "association_only",
              "source_pmid": "25730203",
              "source_doi": "10.1371/journal.pntd.0003498",
              "note": "IL-17/IL-23 raised in crusted scabies (porcine model); "
                      "severity association, causal direction not shown."}),
        Edge("PHENO_PAPULE", "FORM_ORDINARY", EdgeType.CONSISTENT_WITH),
        Edge("B001", "STAGE_ACTIVE", EdgeType.CONSISTENT_WITH),
    ]
    for edge in edges:
        kg.add_edge(edge)

    return kg
