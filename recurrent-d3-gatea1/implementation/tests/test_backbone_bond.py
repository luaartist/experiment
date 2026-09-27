"""Bond-chain unit tests (sanctioned execution: `modal run ...::run_tests`)."""
import tempfile
import unittest
from pathlib import Path

import numpy as np

from quant_core.backbone import (
    COMPACT_DIM,
    MESH_CELLS,
    MESH_SHAPE,
    PADDED_EEG_DIM,
    TREE_COUNT,
    drive_bond,
    feature_chain,
    gate_key_pairs,
    gate_project_numpy,
    latents_from_compact,
    load_gate_tensors,
    pad_eeg_vector,
    synthetic_gate_tensors,
    tree_activations,
)
from quant_core.stack import QuantPipeline


class BackboneBondTests(unittest.TestCase):
    def test_pad_is_lossless_and_refuses_overflow(self):
        vec = np.arange(PADDED_EEG_DIM - 3, dtype=np.float64)
        padded = pad_eeg_vector(vec)
        self.assertEqual(padded.shape, (PADDED_EEG_DIM,))
        self.assertTrue(np.array_equal(padded[: vec.size], vec))
        self.assertTrue(np.all(padded[vec.size :] == 0.0))
        with self.assertRaises(ValueError):
            pad_eeg_vector(np.zeros(PADDED_EEG_DIM + 1))

    def test_all_22_trees_fire_and_are_finite(self):
        vec = pad_eeg_vector(np.linspace(-1.0, 1.0, PADDED_EEG_DIM - 3))
        acts = tree_activations(vec)
        self.assertEqual(acts.shape, (TREE_COUNT,))
        self.assertTrue(np.all(np.isfinite(acts)))

    def test_feature_chain_bonds_and_is_deterministic(self):
        pipeline = QuantPipeline("bond-test", seed=5)
        self.assertTrue(pipeline.initialize())
        vec = np.linspace(0.0, 60.0, PADDED_EEG_DIM - 3)
        first = feature_chain(vec, pipeline, index=0)
        second = feature_chain(vec, pipeline, index=0)
        self.assertEqual(first["compact"].shape, (COMPACT_DIM,))
        self.assertEqual(first["digests"]["compact44"], second["digests"]["compact44"])
        self.assertEqual(first["stage"]["syndrome"], second["stage"]["syndrome"])
        self.assertEqual(first["tesseract16"].shape, (16,))
        self.assertEqual(first["trees"].shape, (TREE_COUNT,))

    def test_latents_are_lossless_for_plane_zero(self):
        compact = np.arange(COMPACT_DIM, dtype=np.float64)
        latents = latents_from_compact(compact, 512)
        self.assertEqual(latents.shape, (3, 512))
        self.assertTrue(np.array_equal(latents[0][:COMPACT_DIM], compact))
        with self.assertRaises(ValueError):
            latents_from_compact(compact, COMPACT_DIM - 1)

    def test_numpy_gate_projection_shape_and_bounds(self):
        gates = synthetic_gate_tensors(latent_size=88, seed=3)
        self.assertTrue(gates["synthetic"])
        self.assertEqual(gates["model_digest"].split(":")[0], "synthetic")
        latents = latents_from_compact(np.ones(COMPACT_DIM), gates["latent_size"])
        drive = gate_project_numpy(latents, gates["weights"], gates["biases"])
        self.assertEqual(drive.shape, MESH_SHAPE)
        self.assertLessEqual(float(np.max(np.abs(drive))), 1.0)

    def test_gate_key_pairs_follow_spec_convention(self):
        pairs = gate_key_pairs()
        self.assertEqual(
            [p["weight_key"] for p in pairs],
            [
                "instance.0.variant.0.layer.0.gate.weight",
                "instance.0.variant.1.layer.2.gate.weight",
                "instance.0.variant.2.layer.4.gate.weight",
            ],
        )
        self.assertEqual(MESH_CELLS, 2187)

    def test_drive_bond_detects_mismatch(self):
        zeros = np.zeros(MESH_SHAPE, dtype=np.float32)

        class _StandIn:
            def detach(self):
                return self

            def cpu(self):
                return self

            def numpy(self):
                return zeros

        self.assertTrue(drive_bond(zeros, _StandIn())["bond_ok"])
        mismatch = np.full(MESH_SHAPE, 0.5, dtype=np.float32)
        self.assertFalse(drive_bond(mismatch, _StandIn())["bond_ok"])

    def test_load_gate_tensors_missing_root_raises(self):
        with self.assertRaises(FileNotFoundError):
            load_gate_tensors(Path(tempfile.gettempdir()) / "definitely_missing_mesh_root")


if __name__ == "__main__":
    unittest.main()
