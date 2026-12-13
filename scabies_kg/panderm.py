"""PanDerm foundation-model interface for clinical image encoding.

PanDerm (Yan et al., Nature Medicine 2025) is a multimodal dermatology
foundation model pretrained with self-supervised learning on over
2 million skin images from 11 institutions across 4 modalities
(clinical, dermoscopic, total-body photography, dermatopathology).
Code: https://github.com/SiyuanYan1/PanDerm

Role in this project:
    ClinicalImage
      -> PanDerm encoder (frozen first, linear probing)
      -> image embedding + patch tokens
      -> visual phenotype heads (burrow presence, lesion type,
         clinical form, disease course stage)
      -> VisualPhenotype / BurrowTrack nodes in the causal KG

Design rules:
- Torch is imported lazily. The core KG code must keep running with
  plain Python; PanDerm inference runs where torch and a GPU exist.
- Raw embedding vectors are NOT stored inside the KG. The graph stores
  a reference (model, checkpoint, dimension, norm, storage path) so the
  graph stays small and shareable without clinical data.
- Checkpoint download and license terms must be checked against the
  PanDerm repository before first real use. Do not commit weights.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

from .graph import KnowledgeGraph


@dataclass(frozen=True)
class PanDermConfig:
    checkpoint_path: str | None = None
    image_size: int = 224
    device: str = "cuda"
    model_name: str = "PanDerm ViT-Large"


@dataclass(frozen=True)
class EmbeddingRecord:
    image_id: str
    model_name: str
    checkpoint_path: str | None
    dimension: int
    l2_norm: float
    storage_path: str | None = None


class PanDermEncoder:
    """Thin wrapper around a PanDerm checkpoint.

    The actual model construction follows the PanDerm repository and is
    filled in once the checkpoint and its license terms are confirmed.
    Until then, calling encode() raises an informative error instead of
    silently returning fake embeddings.
    """

    def __init__(self, config: PanDermConfig | None = None) -> None:
        self.config = config or PanDermConfig()
        self._model = None

    def _load(self):
        try:
            import torch  # noqa: F401
        except ImportError as error:
            raise RuntimeError(
                "PanDerm inference requires PyTorch. Install the optional "
                "dependencies (see requirements-optional.txt) on a machine "
                "with a GPU, or run the KG code without image encoding."
            ) from error
        if not self.config.checkpoint_path:
            raise RuntimeError(
                "PanDerm checkpoint path is not set. Download the weights "
                "from the PanDerm repository after checking its license "
                "terms, then pass PanDermConfig(checkpoint_path=...)."
            )
        if not Path(self.config.checkpoint_path).exists():
            raise RuntimeError(
                f"PanDerm checkpoint not found: {self.config.checkpoint_path}"
            )
        raise NotImplementedError(
            "Model construction will follow the PanDerm repository code "
            "once the checkpoint format is confirmed."
        )

    def encode(self, image_path: str | Path) -> EmbeddingRecord:
        """Encode one clinical image. Not yet wired to real weights."""
        self._load()
        raise NotImplementedError  # pragma: no cover


def summarize_embedding(
    image_id: str,
    vector: list[float],
    config: PanDermConfig | None = None,
    storage_path: str | None = None,
) -> EmbeddingRecord:
    """Build the KG-safe summary of an embedding vector."""
    config = config or PanDermConfig()
    norm = math.sqrt(sum(value * value for value in vector))
    return EmbeddingRecord(
        image_id=image_id,
        model_name=config.model_name,
        checkpoint_path=config.checkpoint_path,
        dimension=len(vector),
        l2_norm=norm,
        storage_path=storage_path,
    )


def attach_embedding_record(
    kg: KnowledgeGraph,
    image_node_id: str,
    record: EmbeddingRecord,
) -> None:
    """Attach embedding metadata to a ClinicalImage node in the KG."""
    if image_node_id not in kg.nodes:
        raise KeyError(f"Unknown image node: {image_node_id}")
    node = kg.nodes[image_node_id]
    node.properties["panderm_embedding"] = {
        "model_name": record.model_name,
        "checkpoint_path": record.checkpoint_path,
        "dimension": record.dimension,
        "l2_norm": record.l2_norm,
        "storage_path": record.storage_path,
    }
