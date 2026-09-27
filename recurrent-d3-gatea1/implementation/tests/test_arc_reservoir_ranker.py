import unittest

import numpy as np

from arc_ranker import RidgeRanker
from arc_reservoir_features import ReservoirConfig, build_reservoir_trace, encode_grid_features, extract_lagged_states
from arc_task_schema import ArcTask, Program, ProgramStep, TaskExample, validate_grid


class ReservoirRankerTests(unittest.TestCase):
    def task(self):
        return ArcTask("t", (TaskExample(validate_grid([[1, 2], [3, 4]]), validate_grid([[2, 1], [4, 3]]), "e0"),), (validate_grid([[1, 2], [3, 4]]),), {})

    def test_fixed_features_and_trace(self):
        task = self.task()
        cfg = ReservoirConfig(reservoir_size=16, trace_window=4, observation_lag=2, seed=7)
        trace = build_reservoir_trace(task, Program((ProgramStep("objects"),)), cfg)
        self.assertEqual(trace["states"].shape[1], 16)
        self.assertEqual(encode_grid_features([[1, 2], [3, 4]]).shape, encode_grid_features([[4, 3], [2, 1]]).shape)
        self.assertEqual(extract_lagged_states(trace).shape, trace["states"].shape)

    def test_ridge_ranker(self):
        x = np.asarray([[0.0, 0.0], [1.0, 1.0], [2.0, 2.0]], dtype=float)
        y = np.asarray([0.0, 1.0, 2.0])
        ranker = RidgeRanker.fit(x, y)
        self.assertEqual(ranker.score([[1.0, 1.0]]).shape, (1,))


if __name__ == "__main__":
    unittest.main()
