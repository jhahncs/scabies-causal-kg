"""Schema for the scabies image-causal knowledge graph.

Day 1 goal: define node/edge types and ontology order tiers only.
No external dependencies, so this runs with a plain Python 3.10+ install.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class NodeType(str, Enum):
    EPISODE = "Episode"
    CLINICAL_IMAGE = "ClinicalImage"
    BURROW_TRACK = "BurrowTrack"
    LESION = "Lesion"
    BODY_SITE = "BodySite"
    VISUAL_PHENOTYPE = "VisualPhenotype"
    MITE_FACTOR = "MiteFactor"
    # Generic OptimusKG exposures are not mite-derived factors (Day 17,
    # Claude backlog #2); keep the provenance distinction in the type.
    EXPOSURE = "Exposure"
    SKIN_BARRIER = "SkinBarrier"
    HOST_GENE = "HostGene"
    PATHWAY = "Pathway"
    IMMUNE_RESPONSE = "ImmuneResponse"
    # A disease (scabies itself) is not one of its clinical forms
    # (ordinary/crusted scabies), so DIS maps here, not ClinicalForm.
    DISEASE = "Disease"
    CLINICAL_FORM = "ClinicalForm"
    DISEASE_COURSE_STAGE = "DiseaseCourseStage"
    TREATMENT = "Treatment"
    OUTCOME = "Outcome"


class EdgeType(str, Enum):
    HAS_IMAGE = "has_image"
    CONTAINS = "contains"
    EXTRACTED_FROM = "extracted_from"
    LOCATED_IN = "located_in"
    INDICATES = "indicates"          # burrow track -> mite activity (causal trace)
    DISRUPTS = "disrupts"            # mite factor -> skin barrier
    MODULATES = "modulates"          # mite factor -> immune response
    PARTICIPATES_IN = "participates_in"  # host gene -> pathway
    MEDIATES = "mediates"            # pathway -> visual phenotype
    CAUSES = "causes"                # immune response -> visual phenotype
    CONSISTENT_WITH = "consistent_with"  # visual phenotype -> clinical form
    PRECEDES = "precedes"            # course stage -> course stage
    REDUCES = "reduces"              # treatment -> mite activity / phenotype
    TREATED_BY = "treated_by"
    ASSOCIATED_WITH = "associated_with"  # OptimusKG association, NOT causal


# Ontology order tiers for causal direction checks.
# A causal edge should generally go from a lower tier to a higher tier.
# Observation edges (extracted_from, located_in, has_image, contains)
# are exempt because they describe where evidence was seen, not causation.
TIER: dict[NodeType, int] = {
    NodeType.TREATMENT: 0,
    NodeType.MITE_FACTOR: 1,
    NodeType.EXPOSURE: 1,
    NodeType.SKIN_BARRIER: 2,
    NodeType.HOST_GENE: 2,
    NodeType.PATHWAY: 3,
    NodeType.IMMUNE_RESPONSE: 3,
    NodeType.VISUAL_PHENOTYPE: 4,
    NodeType.BURROW_TRACK: 4,
    NodeType.LESION: 4,
    NodeType.DISEASE: 5,
    NodeType.CLINICAL_FORM: 5,
    NodeType.DISEASE_COURSE_STAGE: 5,
    NodeType.OUTCOME: 6,
    # Non-causal / structural nodes
    NodeType.EPISODE: -1,
    NodeType.CLINICAL_IMAGE: -1,
    NodeType.BODY_SITE: -1,
}

OBSERVATION_EDGES = {
    EdgeType.HAS_IMAGE,
    EdgeType.CONTAINS,
    EdgeType.EXTRACTED_FROM,
    EdgeType.LOCATED_IN,
    EdgeType.CONSISTENT_WITH,
    EdgeType.TREATED_BY,
    EdgeType.ASSOCIATED_WITH,
}

# Evidence edges point from an observation back to its presumed cause
# (BurrowTrack -indicates-> MiteFactor). They are neither observation
# bookkeeping nor forward causal claims, so causal path search skips them.
EVIDENCE_EDGES = {EdgeType.INDICATES}

# Forward causal (mechanism) edges: everything that is not observation
# bookkeeping, an association, or backward evidence.
CAUSAL_EDGES = frozenset(set(EdgeType) - OBSERVATION_EDGES - EVIDENCE_EDGES)

# Soft node-type constraints per edge type (Day 14, Claude backlog #5):
# edge type -> (allowed source types, allowed target types).
# None means unconstrained. This is a warning check, not a hard schema:
# add_edge still accepts violating edges so real data can be inspected
# before rules are hardened. associated_with stays unconstrained because
# OptimusKG associations span every mapped node type. Since Day 17 the
# broad DIS/EXP labels land on their own Disease/Exposure types
# (backlog #2), so mechanism edges below can stay specific: only a
# MiteFactor disrupts/modulates, and a burrow indicates a MiteFactor,
# never a generic Exposure.
EDGE_TYPE_CONSTRAINTS: dict[
    EdgeType, tuple[frozenset[NodeType] | None, frozenset[NodeType] | None]
] = {
    EdgeType.HAS_IMAGE: (
        frozenset({NodeType.EPISODE}),
        frozenset({NodeType.CLINICAL_IMAGE}),
    ),
    EdgeType.CONTAINS: (
        frozenset({NodeType.CLINICAL_IMAGE}),
        frozenset({NodeType.BURROW_TRACK, NodeType.LESION,
                   NodeType.VISUAL_PHENOTYPE}),
    ),
    EdgeType.EXTRACTED_FROM: (
        frozenset({NodeType.BURROW_TRACK, NodeType.LESION,
                   NodeType.VISUAL_PHENOTYPE}),
        frozenset({NodeType.CLINICAL_IMAGE}),
    ),
    EdgeType.LOCATED_IN: (
        frozenset({NodeType.BURROW_TRACK, NodeType.LESION,
                   NodeType.VISUAL_PHENOTYPE, NodeType.CLINICAL_IMAGE}),
        frozenset({NodeType.BODY_SITE}),
    ),
    # Evidence points back from an observation to its presumed cause.
    EdgeType.INDICATES: (
        frozenset({NodeType.BURROW_TRACK, NodeType.LESION,
                   NodeType.VISUAL_PHENOTYPE}),
        frozenset({NodeType.MITE_FACTOR}),
    ),
    EdgeType.DISRUPTS: (
        frozenset({NodeType.MITE_FACTOR}),
        frozenset({NodeType.SKIN_BARRIER}),
    ),
    EdgeType.MODULATES: (
        frozenset({NodeType.MITE_FACTOR}),
        frozenset({NodeType.IMMUNE_RESPONSE, NodeType.PATHWAY}),
    ),
    EdgeType.PARTICIPATES_IN: (
        frozenset({NodeType.HOST_GENE}),
        frozenset({NodeType.PATHWAY}),
    ),
    EdgeType.MEDIATES: (
        frozenset({NodeType.PATHWAY, NodeType.IMMUNE_RESPONSE}),
        frozenset({NodeType.VISUAL_PHENOTYPE, NodeType.LESION}),
    ),
    EdgeType.CAUSES: (
        frozenset({NodeType.MITE_FACTOR, NodeType.EXPOSURE,
                   NodeType.SKIN_BARRIER, NodeType.HOST_GENE,
                   NodeType.PATHWAY, NodeType.IMMUNE_RESPONSE}),
        frozenset({NodeType.VISUAL_PHENOTYPE, NodeType.LESION,
                   NodeType.BURROW_TRACK, NodeType.DISEASE,
                   NodeType.CLINICAL_FORM,
                   NodeType.DISEASE_COURSE_STAGE, NodeType.OUTCOME}),
    ),
    # Episode is allowed as source: CSV input attaches recorded
    # clinical-form / course-stage labels to the episode (Day 7).
    EdgeType.CONSISTENT_WITH: (
        frozenset({NodeType.VISUAL_PHENOTYPE, NodeType.BURROW_TRACK,
                   NodeType.LESION, NodeType.EPISODE}),
        frozenset({NodeType.DISEASE, NodeType.CLINICAL_FORM,
                   NodeType.DISEASE_COURSE_STAGE}),
    ),
    EdgeType.PRECEDES: (
        frozenset({NodeType.DISEASE_COURSE_STAGE}),
        frozenset({NodeType.DISEASE_COURSE_STAGE}),
    ),
    EdgeType.REDUCES: (
        frozenset({NodeType.TREATMENT}),
        frozenset({NodeType.MITE_FACTOR, NodeType.VISUAL_PHENOTYPE,
                   NodeType.LESION, NodeType.BURROW_TRACK,
                   NodeType.IMMUNE_RESPONSE}),
    ),
    # Episode is allowed as source: CSV input records the treatment
    # given in that episode (Day 7); anchors use ClinicalForm (Day 6).
    EdgeType.TREATED_BY: (
        frozenset({NodeType.DISEASE, NodeType.CLINICAL_FORM,
                   NodeType.EPISODE, NodeType.DISEASE_COURSE_STAGE}),
        frozenset({NodeType.TREATMENT}),
    ),
    EdgeType.ASSOCIATED_WITH: (None, None),
}


# Time axis (Day 18, Claude backlog #4). Two different placements, kept
# apart on purpose:
# - Node property "phase": when the thing itself characteristically
#   occurs (design doc: ImmuneResponse phase early/late -- early immune
#   suppression vs late inflammation).
# - Edge property "time_phase": when the causal effect acts.
# An early effect on a late-phase response is a forward lag, not an
# inconsistency (early mite modulation, late Th17 inflammation). Only
# the reverse -- an effect timed after its target's phase, or before
# its source's phase -- is flagged by validate_time_phases().
TIME_PHASES = ("early", "late")
TIME_PHASE_ORDER = {phase: i for i, phase in enumerate(TIME_PHASES)}


@dataclass(frozen=True)
class Node:
    id: str
    type: NodeType
    label: str
    properties: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Edge:
    source: str
    target: str
    type: EdgeType
    properties: dict[str, Any] = field(default_factory=dict)
