import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

from scabies_kg import build_sample_graph
from scabies_kg.panderm import (
    PanDermConfig,
    PanDermEncoder,
    attach_embedding_record,
    checkpoint_status,
    resolve_variant,
    summarize_embedding,
)


class TestPanDermInterface(unittest.TestCase):
    def test_summarize_embedding(self):
        record = summarize_embedding("I001", [3.0, 4.0])
        self.assertEqual(record.dimension, 2)
        self.assertAlmostEqual(record.l2_norm, 5.0)
        self.assertEqual(record.model_name, "PanDerm ViT-Large")

    def test_attach_embedding_record_to_graph(self):
        kg = build_sample_graph()
        record = summarize_embedding("I001", [1.0, 0.0], storage_path="embeddings/I001.npy")
        attach_embedding_record(kg, "I001", record)
        attached = kg.nodes["I001"].properties["panderm_embedding"]
        self.assertEqual(attached["dimension"], 2)
        self.assertEqual(attached["storage_path"], "embeddings/I001.npy")

    def test_encode_without_torch_or_checkpoint_fails_clearly(self):
        encoder = PanDermEncoder(PanDermConfig())
        with self.assertRaises((RuntimeError, NotImplementedError)):
            encoder.encode("nonexistent.jpg")

    def test_checkpoint_registry_matches_upstream_readme(self):
        large = resolve_variant("large")
        self.assertEqual(large.checkpoint_filename, "panderm_ll_data6_checkpoint-499.pth")
        self.assertEqual(large.upstream_model_name, "PanDerm_Large_LP")
        self.assertEqual(large.embedding_dim, 1024)
        base = resolve_variant("base")
        self.assertEqual(base.checkpoint_filename, "panderm_bb_data6_checkpoint-499.pth")
        with self.assertRaises(ValueError):
            resolve_variant("huge")

    def test_checkpoint_status_without_weights(self):
        status = checkpoint_status(PanDermConfig())
        self.assertFalse(status["checkpoint_exists"])
        self.assertFalse(status["ready_for_torch_load"])
        self.assertIn("CC-BY-NC-ND", status["license"])

    def test_checkpoint_status_with_local_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            checkpoint = root / "panderm_ll_data6_checkpoint-499.pth"
            checkpoint.write_bytes(b"fake-weights")
            (root / "classification").mkdir()
            (root / "classification" / "models.py").write_text("# fake upstream\n")
            status = checkpoint_status(
                PanDermConfig(
                    checkpoint_path=str(checkpoint),
                    upstream_repo_path=str(root),
                )
            )
            self.assertTrue(status["checkpoint_exists"])
            self.assertEqual(status["checkpoint_size_bytes"], len(b"fake-weights"))
            self.assertTrue(status["upstream_ready"])
            self.assertTrue(status["ready_for_torch_load"])

    def test_encode_wiring_with_fake_upstream(self):
        # Fake torch/PIL/upstream so the loading+encode path is tested
        # without real weights, torch, or a GPU.
        class FakeTensor:
            def unsqueeze(self, dim):
                return self

            def to(self, device):
                return self

            def squeeze(self):
                return self

            def cpu(self):
                return self

            def detach(self):
                return self

            def tolist(self):
                return [1.0] + [0.0] * 1023

        class FakeModel:
            def forward_features(self, tensor, is_train=False):
                assert is_train is False
                return FakeTensor()

        fake_torch = types.ModuleType("torch")
        fake_torch.no_grad = lambda: __import__("contextlib").nullcontext()
        fake_pil = types.ModuleType("PIL")
        fake_image_module = types.ModuleType("PIL.Image")

        class FakeImage:
            def convert(self, mode):
                return self

        fake_image_module.open = lambda path: FakeImage()
        fake_pil.Image = fake_image_module

        encoder = PanDermEncoder(
            PanDermConfig(checkpoint_path="fake.pth"),
            encoder_factory=lambda config, variant: (
                FakeModel(),
                lambda image: FakeTensor(),
            ),
        )
        with mock.patch.dict(
            sys.modules, {"torch": fake_torch, "PIL": fake_pil, "PIL.Image": fake_image_module}
        ):
            record = encoder.encode("synthetic.jpg", image_id="I001")
        self.assertEqual(record.image_id, "I001")
        self.assertEqual(record.dimension, 1024)
        self.assertAlmostEqual(record.l2_norm, 1.0)


if __name__ == "__main__":
    unittest.main()
