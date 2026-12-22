"""Day 12: PanDerm Large inference wiring (no torch/GPU/weights needed)."""
import sys, tempfile, types, unittest
from pathlib import Path
from unittest import mock
from scabies_kg.panderm import (PanDermConfig, PanDermEncoder, inference_preflight,
    load_embedding, pool_features, save_embedding, summarize_embedding)

class TestPoolFeatures(unittest.TestCase):
    def test_pooled_shapes(self):
        self.assertEqual(pool_features([1.0, 2.0]), ([1.0, 2.0], "pooled_vector"))
        self.assertEqual(pool_features([[1.0, 2.0]]), ([1.0, 2.0], "pooled_vector"))
    def test_token_sequence_uses_cls(self):
        vec, pooling = pool_features([[[1.0, 0.0], [9.0, 9.0], [8.0, 8.0]]])
        self.assertEqual(vec, [1.0, 0.0]); self.assertEqual(pooling, "cls_token_of_3")
    def test_bad_shape_rejected(self):
        with self.assertRaises(ValueError): pool_features([])
        with self.assertRaises(ValueError): pool_features([[[[1.0]]]])

class TestPreflightAndStorage(unittest.TestCase):
    def test_preflight_names_blockers_here(self):
        report = inference_preflight(PanDermConfig())
        self.assertFalse(report["ready_for_inference"])
        joined = " ".join(report["blockers"])
        self.assertIn("checkpoint missing", joined)
        self.assertIn("upstream clone missing", joined)
    def test_embedding_json_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            record = summarize_embedding("SYN_I001", [3.0, 4.0], pooling="cls_token_of_197")
            out = save_embedding([3.0, 4.0], record, Path(tmp) / "emb" / "SYN_I001.json")
            loaded, vector = load_embedding(out)
            self.assertEqual(vector, [3.0, 4.0])
            self.assertEqual(loaded.dimension, 2)
            self.assertEqual(loaded.pooling, "cls_token_of_197")
    def test_encode_with_vector_saves_and_records_pooling(self):
        class FakeTensor:
            def unsqueeze(self, d): return self
            def to(self, d): return self
            def detach(self): return self
            def cpu(self): return self
            def tolist(self): return [[[1.0] + [0.0] * 1023, [5.0] * 1024]]
        class FakeModel:
            def forward_features(self, t, is_train=False):
                assert is_train is False; return FakeTensor()
        fake_torch = types.ModuleType("torch")
        fake_torch.no_grad = lambda: __import__("contextlib").nullcontext()
        fake_pil = types.ModuleType("PIL"); fake_img = types.ModuleType("PIL.Image")
        class FakeImage:
            def convert(self, m): return self
        fake_img.open = lambda path: FakeImage(); fake_pil.Image = fake_img
        encoder = PanDermEncoder(PanDermConfig(checkpoint_path="fake.pth"),
            encoder_factory=lambda c, v: (FakeModel(), lambda im: FakeTensor()))
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(sys.modules,
                {"torch": fake_torch, "PIL": fake_pil, "PIL.Image": fake_img}):
            out = Path(tmp) / "SYN_I001.json"
            record, vector = encoder.encode_with_vector(
                "synthetic.jpg", image_id="SYN_I001", embedding_out=out)
            self.assertEqual(record.dimension, 1024)
            self.assertEqual(record.pooling, "cls_token_of_2")
            self.assertEqual(record.storage_path, str(out))
            loaded, saved = load_embedding(out)
            self.assertEqual(saved, vector)

if __name__ == "__main__":
    unittest.main()
