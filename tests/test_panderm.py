import unittest

from scabies_kg import build_sample_graph
from scabies_kg.panderm import (
    PanDermConfig,
    PanDermEncoder,
    attach_embedding_record,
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


if __name__ == "__main__":
    unittest.main()
