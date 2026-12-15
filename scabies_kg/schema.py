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
    SKIN_BARRIER = "SkinBarrier"
    HOST_GENE = "HostGene"
    PATHWAY = "Pathway"
    IMMUNE_RESPONSE = "ImmuneResponse"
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
    NodeType.SKIN_BARRIER: 2,
    NodeType.HOST_GENE: 2,
    NodeType.PATHWAY: 3,
    NodeType.IMMUNE_RESPONSE: 3,
    NodeType.VISUAL_PHENOTYPE: 4,
    NodeType.BURROW_TRACK: 4,
    NodeType.LESION: 4,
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
