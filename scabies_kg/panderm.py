"""PanDerm foundation-model interface for clinical image encoding.

PanDerm (Yan et al., Nature Medicine 2025) is a multimodal dermatology
foundation model pretrained with self-supervised learning on over
2 million skin images from 11 institutions across 4 modalities
(clinical, dermoscopic, total-body photography, dermatopathology).
Code and weights: https://github.com/SiyuanYan1/PanDerm

Checkpoint availability and license (checked 2026-12-15, Day 5):
- Pretrained weights ARE public. The upstream README links Google Drive
  downloads for PanDerm (ViT-L/16, paper model) and PanDerm_Base
  (ViT-B/16); there is no request form for these two.
- License: CC-BY-NC-ND 4.0, non-commercial academic research only, with
  attribution. Consequences for this project: do not commit or
  redistribute the weights, do not vendor upstream code into this public
  repository, and do not publish fine-tuned derivative weights without
  separate permission. Our own wrapper code here is unaffected.
- Upstream usage (classification/feature_extraction_and_umap.ipynb):
  ``from models import get_encoder`` inside the cloned repo's
  ``classification/`` directory, ``get_encoder(args, model_name=...)``
  with ``args.pretrained_checkpoint`` set, then
  ``model.forward_features(img_t, is_train=False)``. The Large model
  yields a 1024-dim embedding.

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
- Weights and the upstream clone live outside this repository.
"""

from __future__ import annotations

import importlib.util
import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Callable

from .graph import KnowledgeGraph
from .schema import NodeType

SOURCE_REPO = "https://github.com/SiyuanYan1/PanDerm"
LICENSE = "CC-BY-NC-ND 4.0 (non-commercial academic research, attribution)"
LICENSE_CHECKED = "2026-12-15"


@dataclass(frozen=True)
class CheckpointVariant:
    key: str
    display_name: str
    architecture: str
    upstream_model_name: str  # name passed to upstream get_encoder()
    checkpoint_filename: str  # file name from the upstream README
    embedding_dim: int | None  # None = verify on first real load
    record_model_name: str  # model name written into EmbeddingRecord / KG


CHECKPOINT_VARIANTS: dict[str, CheckpointVariant] = {
    "large": CheckpointVariant(
        key="large",
        display_name="PanDerm (paper model)",
        architecture="ViT-L/16",
        upstream_model_name="PanDerm_Large_LP",
        checkpoint_filename="panderm_ll_data6_checkpoint-499.pth",
        embedding_dim=1024,  # confirmed in upstream feature-extraction notebook
        record_model_name="PanDerm ViT-Large",
    ),
    "base": CheckpointVariant(
        key="base",
        display_name="PanDerm_Base",
        architecture="ViT-B/16",
        upstream_model_name="PanDerm_Base_LP",
        checkpoint_filename="panderm_bb_data6_checkpoint-499.pth",
        embedding_dim=None,  # not yet verified against a real checkpoint
        record_model_name="PanDerm_Base ViT-Base",
    ),
}


def resolve_variant(key: str) -> CheckpointVariant:
    try:
        return CHECKPOINT_VARIANTS[key]
    except KeyError:
        known = ", ".join(sorted(CHECKPOINT_VARIANTS))
        raise ValueError(f"Unknown PanDerm variant {key!r}; known: {known}") from None


@dataclass(frozen=True)
class PanDermConfig:
    checkpoint_path: str | None = None
    variant: str = "large"
    upstream_repo_path: str | None = None  # local clone of SiyuanYan1/PanDerm
    image_size: int = 224
    device: str = "cuda"
    # None = take the name from the variant, so a Base run is never
    # recorded as "PanDerm ViT-Large". Set explicitly only to override.
    model_name: str | None = None

    @property
    def resolved_model_name(self) -> str:
        if self.model_name:
            return self.model_name
        return resolve_variant(self.variant).record_model_name


@dataclass(frozen=True)
class EmbeddingRecord:
    image_id: str
    model_name: str
    checkpoint_path: str | None
    dimension: int
    l2_norm: float
    storage_path: str | None = None
    pooling: str = "pooled_vector"  # how forward_features output was reduced


def checkpoint_status(config: PanDermConfig | None = None) -> dict:
    """Plain-Python readiness report; needs neither torch nor weights."""
    config = config or PanDermConfig()
    variant = resolve_variant(config.variant)
    path = Path(config.checkpoint_path) if config.checkpoint_path else None
    exists = bool(path and path.is_file())
    upstream = Path(config.upstream_repo_path) if config.upstream_repo_path else None
    upstream_ready = bool(
        upstream and (upstream / "classification" / "models.py").is_file()
    )
    notes = [
        f"Weights are public via Google Drive links in {SOURCE_REPO} README "
        f"({variant.checkpoint_filename}); keep them outside this repository.",
        f"License {LICENSE}, checked {LICENSE_CHECKED}: do not redistribute "
        "weights or publish fine-tuned derivative weights.",
    ]
    if path and exists and path.name != variant.checkpoint_filename:
        notes.append(
            f"Checkpoint file name {path.name!r} differs from the expected "
            f"{variant.checkpoint_filename!r} for variant {variant.key!r}; "
            "check that variant and file match."
        )
    return {
        "variant": variant.key,
        "display_name": variant.display_name,
        "architecture": variant.architecture,
        "upstream_model_name": variant.upstream_model_name,
        "expected_checkpoint_filename": variant.checkpoint_filename,
        "expected_embedding_dim": variant.embedding_dim,
        "license": LICENSE,
        "license_checked": LICENSE_CHECKED,
        "source_repo": SOURCE_REPO,
        "checkpoint_path": str(path) if path else None,
        "checkpoint_exists": exists,
        "checkpoint_size_bytes": path.stat().st_size if exists else None,
        "upstream_repo_path": str(upstream) if upstream else None,
        "upstream_ready": upstream_ready,
        "ready_for_torch_load": exists and upstream_ready,
        "notes": notes,
    }


def inference_preflight(config: PanDermConfig | None = None) -> dict:
    """Plain-Python check of everything real inference needs (Day 12).

    Reports each requirement separately so a GPU-server run fails with a
    named blocker instead of a stack trace. Torch/CUDA are probed without
    importing torch into the core process when it is absent.
    """
    config = config or PanDermConfig()
    status = checkpoint_status(config)
    torch_spec = importlib.util.find_spec("torch")
    pil_spec = importlib.util.find_spec("PIL")
    cuda_available = None
    torch_version = None
    if torch_spec is not None:
        try:
            import torch
            torch_version = torch.__version__
            cuda_available = bool(torch.cuda.is_available())
        except Exception:  # broken install: report, do not crash preflight
            cuda_available = False
    checks = {
        "torch_installed": torch_spec is not None,
        "torch_version": torch_version,
        "pillow_installed": pil_spec is not None,
        "cuda_available": cuda_available,
        "device_requested": config.device,
        "checkpoint_exists": status["checkpoint_exists"],
        "upstream_ready": status["upstream_ready"],
    }
    blockers = []
    if not checks["torch_installed"]:
        blockers.append("torch not installed (requirements-optional.txt, GPU machine)")
    if not checks["pillow_installed"]:
        blockers.append("Pillow not installed")
    if config.device.startswith("cuda") and cuda_available is False:
        blockers.append("CUDA requested but not available; use --device cpu or a GPU machine")
    if not status["checkpoint_exists"]:
        blockers.append(
            f"checkpoint missing: download {status['expected_checkpoint_filename']} "
            f"from {SOURCE_REPO} README, keep outside repo ({LICENSE})")
    if not status["upstream_ready"]:
        blockers.append(f"upstream clone missing: clone {SOURCE_REPO} outside repo, pass --upstream-repo")
    return {**status, "checks": checks, "blockers": blockers,
            "ready_for_inference": not blockers}


def pool_features(features) -> tuple[list[float], str]:
    """Reduce forward_features output to one vector (backlog 7, Day 12).

    Accepts [dim], [1, dim] (already pooled) and [1, tokens, dim] /
    [tokens, dim] (token sequence -> CLS token, the standard ViT readout).
    Which shape PanDerm Large actually returns must be confirmed on the
    first GPU run; the pooling used is recorded on the EmbeddingRecord
    either way, so a wrong assumption stays visible in the data.
    """
    data = features
    for method in ("detach", "cpu"):
        fn = getattr(data, method, None)
        if callable(fn):
            data = fn()
    if hasattr(data, "numpy"):
        data = data.numpy()
    if hasattr(data, "tolist"):
        data = data.tolist()
    if not isinstance(data, (list, tuple)) or not data:
        raise ValueError(f"Unexpected PanDerm feature output: {type(data).__name__}")
    if all(isinstance(v, (int, float)) for v in data):
        return [float(v) for v in data], "pooled_vector"
    # nested: unwrap a leading batch dim of 1
    if len(data) == 1 and isinstance(data[0], (list, tuple)):
        inner = data[0]
        if inner and all(isinstance(v, (int, float)) for v in inner):
            return [float(v) for v in inner], "pooled_vector"
        data = inner  # [tokens, dim]
    if data and all(isinstance(row, (list, tuple)) for row in data):
        cls = data[0]
        if not all(isinstance(v, (int, float)) for v in cls):
            raise ValueError("PanDerm feature output nested deeper than [tokens, dim]")
        return [float(v) for v in cls], f"cls_token_of_{len(data)}"
    raise ValueError("Unexpected PanDerm feature output shape")


def save_embedding(vector: list[float], record: EmbeddingRecord, out_path) -> str:
    """Save a raw embedding outside the KG/repo as JSON (backlog 6, Day 12).

    JSON float list + provenance header: readable with plain Python on any
    machine, no numpy needed. Embeddings of clinical images are derived
    clinical data: keep the file outside this public repository
    (.gitignore already excludes embeddings/ and output/).
    """
    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "image_id": record.image_id, "model_name": record.model_name,
        "checkpoint_file": Path(record.checkpoint_path).name if record.checkpoint_path else None,
        "dimension": record.dimension, "l2_norm": record.l2_norm,
        "pooling": record.pooling, "vector": [float(v) for v in vector],
    }
    if len(payload["vector"]) != record.dimension:
        raise ValueError("vector length does not match record dimension")
    path.write_text(json.dumps(payload), encoding="utf-8")
    return str(path)


def load_embedding(path) -> tuple[EmbeddingRecord, list[float]]:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    vector = [float(v) for v in payload["vector"]]
    record = EmbeddingRecord(
        image_id=payload["image_id"], model_name=payload["model_name"],
        checkpoint_path=payload.get("checkpoint_file"),
        dimension=int(payload["dimension"]), l2_norm=float(payload["l2_norm"]),
        storage_path=str(path), pooling=payload.get("pooling", "pooled_vector"))
    if len(vector) != record.dimension:
        raise ValueError(f"stored vector length {len(vector)} != dimension {record.dimension}")
    return record, vector


def _to_vector(features) -> list[float]:
    """Flatten a torch tensor (or nested list) into a plain float list."""
    tensor = features
    for method in ("squeeze", "cpu", "detach"):
        fn = getattr(tensor, method, None)
        if callable(fn):
            tensor = fn()
    if hasattr(tensor, "numpy"):
        tensor = tensor.numpy()
    if hasattr(tensor, "tolist"):
        tensor = tensor.tolist()
    vector: list[float] = []

    def flatten(value) -> None:
        if isinstance(value, (list, tuple)):
            for item in value:
                flatten(item)
        else:
            vector.append(float(value))

    flatten(tensor)
    return vector


class PanDermEncoder:
    """Thin wrapper around a PanDerm checkpoint.

    Real loading delegates model construction to the upstream repository
    (``classification/models.py:get_encoder``) instead of copying its
    CC-BY-NC-ND code here. ``encoder_factory`` is injectable so the wiring
    can be unit-tested without torch, weights, or a GPU: it receives the
    config and variant and returns ``(model, eval_transform)``.
    """

    def __init__(
        self,
        config: PanDermConfig | None = None,
        encoder_factory: Callable[[PanDermConfig, CheckpointVariant], tuple] | None = None,
    ) -> None:
        self.config = config or PanDermConfig()
        self.variant = resolve_variant(self.config.variant)
        self._encoder_factory = encoder_factory
        self._model = None
        self._transform = None
        self._device = self.config.device

    def _load(self):
        if self._model is not None:
            return self._model, self._transform
        if self._encoder_factory is not None:
            self._model, self._transform = self._encoder_factory(
                self.config, self.variant
            )
            return self._model, self._transform

        try:
            import torch
        except ImportError as error:
            raise RuntimeError(
                "PanDerm inference requires PyTorch. Install the optional "
                "dependencies (see requirements-optional.txt) on a machine "
                "with a GPU, or run the KG code without image encoding."
            ) from error
        status = checkpoint_status(self.config)
        if not status["checkpoint_exists"]:
            raise RuntimeError(
                "PanDerm checkpoint not found: "
                f"{self.config.checkpoint_path!r}. Download "
                f"{self.variant.checkpoint_filename} from the Google Drive "
                f"link in {SOURCE_REPO} ({LICENSE}) and keep it outside "
                "this repository."
            )
        if not status["upstream_ready"]:
            raise RuntimeError(
                "PanDerm upstream clone not found: set "
                "PanDermConfig(upstream_repo_path=...) to a local clone of "
                f"{SOURCE_REPO} (classification/models.py must exist). "
                "Upstream code is not vendored here because of its "
                "CC-BY-NC-ND license."
            )
        classification_dir = str(
            Path(self.config.upstream_repo_path) / "classification"
        )
        if classification_dir not in sys.path:
            sys.path.insert(0, classification_dir)
        from models import get_encoder  # upstream PanDerm code

        args = SimpleNamespace(pretrained_checkpoint=self.config.checkpoint_path)
        model, eval_transform = get_encoder(
            args, model_name=self.variant.upstream_model_name
        )
        if self._device.startswith("cuda") and not torch.cuda.is_available():
            self._device = "cpu"
        model = model.to(self._device)
        model.eval()
        self._model, self._transform = model, eval_transform
        return self._model, self._transform

    def encode_with_vector(
        self, image_path: str | Path, image_id: str | None = None,
        embedding_out: str | Path | None = None,
    ) -> tuple[EmbeddingRecord, list[float]]:
        """Encode one image; optionally save the raw vector outside the KG."""
        model, transform = self._load()
        import torch
        from PIL import Image

        image = Image.open(image_path).convert("RGB")
        tensor = transform(image).unsqueeze(0).to(self._device)
        with torch.no_grad():
            features = model.forward_features(tensor, is_train=False)
        vector, pooling = pool_features(features)
        expected = self.variant.embedding_dim
        if expected is not None and len(vector) != expected:
            raise RuntimeError(
                f"PanDerm {self.variant.key} embedding has dimension "
                f"{len(vector)}, expected {expected}; checkpoint and "
                "variant probably do not match."
            )
        record = summarize_embedding(
            image_id or Path(image_path).stem, vector,
            config=self.config, pooling=pooling,
        )
        if embedding_out is not None:
            saved = save_embedding(vector, record, embedding_out)
            record = EmbeddingRecord(
                image_id=record.image_id, model_name=record.model_name,
                checkpoint_path=record.checkpoint_path,
                dimension=record.dimension, l2_norm=record.l2_norm,
                storage_path=saved, pooling=record.pooling)
        return record, vector

    def encode(
        self, image_path: str | Path, image_id: str | None = None
    ) -> EmbeddingRecord:
        """Encode one image and return the KG-safe embedding summary."""
        record, _ = self.encode_with_vector(image_path, image_id=image_id)
        return record


def summarize_embedding(
    image_id: str,
    vector: list[float],
    config: PanDermConfig | None = None,
    storage_path: str | None = None,
    pooling: str = "pooled_vector",
) -> EmbeddingRecord:
    """Build the KG-safe summary of an embedding vector."""
    config = config or PanDermConfig()
    norm = math.sqrt(sum(value * value for value in vector))
    return EmbeddingRecord(
        image_id=image_id,
        model_name=config.resolved_model_name,
        checkpoint_path=config.checkpoint_path,
        dimension=len(vector),
        l2_norm=norm,
        storage_path=storage_path,
        pooling=pooling,
    )


def attach_embedding_record(
    kg: KnowledgeGraph,
    image_node_id: str,
    record: EmbeddingRecord,
) -> None:
    """Attach embedding metadata to a ClinicalImage node in the KG.

    Only the checkpoint file name goes into the graph, not its local path:
    exported KG JSON is meant to be shareable, and an absolute path such
    as /home/<user>/... says nothing useful to other readers.
    """
    if image_node_id not in kg.nodes:
        raise KeyError(f"Unknown image node: {image_node_id}")
    node = kg.nodes[image_node_id]
    if node.type != NodeType.CLINICAL_IMAGE:
        raise ValueError(
            f"Node {image_node_id!r} is {node.type.value}, not "
            f"{NodeType.CLINICAL_IMAGE.value}; embeddings describe images."
        )
    node.properties["panderm_embedding"] = {
        "model_name": record.model_name,
        "checkpoint_file": (
            Path(record.checkpoint_path).name if record.checkpoint_path else None
        ),
        "dimension": record.dimension,
        "l2_norm": record.l2_norm,
        "storage_path": record.storage_path,
        "pooling": record.pooling,
    }
