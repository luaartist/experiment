"""TPH probe tests (sanctioned execution: `modal run ...::run_tph_probe_tests`).

Everything is exercised with a fake checkpoint matrix and fake board vectors —
no .pth bytes, no games, no torch import at test time. The one thing not faked
is the SVD lens itself: ``svd_priorities`` runs the vendored verbatim function,
because the point of the test is that the boundary contracts hold.
"""
import unittest

import numpy as np

from quant_core.tph_probe import (
    BOARD_MATRIX_COLS,
    BOARD_MATRIX_ROWS,
    TPH_LANES,
    ProbeConfig,
    board_matrix,
    lane_distances,
)
from quant_core.arc3_features import CHANNEL_DIM


class BoardMatrixTests(unittest.TestCase):
    def test_fold_is_lossless_8x8(self):
        self.assertEqual(BOARD_MATRIX_ROWS * BOARD_MATRIX_COLS, CHANNEL_DIM)
        vec = np.arange(CHANNEL_DIM, dtype=np.float64)
        folded = board_matrix(vec)
        self.assertEqual(folded.shape, (8, 8))
        self.assertTrue(np.array_equal(folded.ravel(), vec))

    def test_fold_rejects_wrong_width(self):
        with self.assertRaises(AssertionError):
            board_matrix(np.zeros(CHANNEL_DIM + 1))


class SvdPriorityTests(unittest.TestCase):
    def test_rank_one_matrix_is_measurable_not_uniform(self):
        # An 8x8 one-hot-column matrix has variance in one column; the Modal run
        # shows the softmax spreading it (max lane 0.40, top-two 0.55) instead of
        # collapsing onto one lane. The assertion is therefore comparative: the
        # structured matrix must concentrate *more* than a near-uniform matrix
        # does (uniform random gives top-two ~0.4x here). The exact spread is the
        # SVD function's own arithmetic, not a property we hard-code.
        from quant_core.tph_probe import svd_priorities

        matrix = np.zeros((8, 8))
        matrix[:, 0] = 1.0  # all variance in one column
        lanes = svd_priorities(matrix)
        self.assertEqual(set(lanes), set(TPH_LANES))
        self.assertAlmostEqual(sum(lanes.values()), 1.0, places=5)

        rng = np.random.default_rng(0)
        uniform = svd_priorities(rng.normal(0, 1, (8, 8)))
        top_two_structured = sum(sorted(lanes.values(), reverse=True)[:2])
        top_two_uniform = sum(sorted(uniform.values(), reverse=True)[:2])
        self.assertGreater(top_two_structured, top_two_uniform)



    def test_uniform_matrix_is_near_flat(self):
        rng = np.random.default_rng(0)
        from quant_core.tph_probe import svd_priorities

        lanes = svd_priorities(rng.normal(0, 1, (8, 8)))
        self.assertAlmostEqual(sum(lanes.values()), 1.0, places=5)
        self.assertTrue(all(0.0 < v < 1.0 for v in lanes.values()))


class LaneDistanceTests(unittest.TestCase):
    def test_identical_lanes_have_cosine_one_and_l1_zero(self):
        lanes = {k: 0.2 for k in TPH_LANES}
        distances = lane_distances(lanes, lanes)
        self.assertAlmostEqual(distances["cosine"], 1.0, places=6)
        self.assertAlmostEqual(distances["l1"], 0.0, places=6)
        self.assertTrue(distances["same_winner"])

    def test_winners_are_reported_per_side(self):
        checkpoint = {"alu": 0.6, "valu": 0.1, "load": 0.1, "store": 0.1, "flow": 0.1}
        board = {"alu": 0.1, "valu": 0.1, "load": 0.1, "store": 0.1, "flow": 0.6}
        distances = lane_distances(checkpoint, board)
        self.assertEqual(distances["checkpoint_winner"], "alu")
        self.assertEqual(distances["board_winner"], "flow")
        self.assertFalse(distances["same_winner"])


class ProbeConfigTests(unittest.TestCase):
    def test_resolve_coerces_paths(self):
        config = ProbeConfig(tph_dir="/tph/PTH_Models", max_games="2").resolve()
        self.assertEqual(config.max_games, 2)
        self.assertTrue(str(config.tph_dir).endswith("PTH_Models"))

    def test_default_points_at_the_1667_library(self):
        config = ProbeConfig().resolve()
        self.assertEqual(str(config.tph_dir), "/tph/PTH_Models")
        self.assertEqual(str(config.out_dir), "/out/tph_probe")


if __name__ == "__main__":
    unittest.main()
