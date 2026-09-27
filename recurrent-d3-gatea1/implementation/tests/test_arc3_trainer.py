"""ARC-3 mutagen trainer tests (sanctioned execution: `modal run ...::run_arc3_tests`).

A fake game wrapper is used everywhere instead of a real ``arc_agi`` environment,
so the whole capture -> bond -> cull -> export -> report path is exercised without
touching the network and without depending on a particular game's frames. The one
thing deliberately *not* faked is the 22-tree/tesseract/mesh bond: those run the
real vendored code, because the point of the test is that the bond holds on game
vectors too.
"""
import tempfile
import unittest
from pathlib import Path

import numpy as np

from quant_core.arc3_features import (
    CHANNEL_DIM,
    GRID_FEATURE_DIM,
    bridge_vector,
    channel_vector,
    frames_to_grids,
    game_frame_from_response,
    grid_change_fraction,
    quantize_to_arc_colors,
)
from quant_core.arc3_trainer import (
    COHERENCE_FLOOD_TOP,
    ELITE_TREES_FINAL,
    BoardEvent,
    TrainerConfig,
    _keep_top,
    build_matrices,
    choose_action,
    correlation_report,
    discover_games,
    export_forest_python,
    progress_score,
    run_episode,
    stage_1_mass_generation,
    stage_5_final_selection,
)
from quant_core.backbone import PADDED_EEG_DIM, TREE_COUNT
from quant_core.stack import QuantPipeline


def _board(rows: int = 6, cols: int = 6, seed: int = 0) -> np.ndarray:
    """A small 0-9 grid with a couple of solid objects (ARC colours, in range)."""
    grid = np.zeros((rows, cols), dtype=np.int64)
    grid[1, 1] = 4
    grid[1, 2] = 4
    grid[rows - 2, cols - 3] = 7 + (seed % 3)
    return grid


class _FakeResponse:
    """Duck-typed stand-in for ``arcengine.FrameDataRaw``."""

    def __init__(self, grid, *, levels=0, wins=0, state="PLAYING", actions=(1, 2, 3)):
        self.frame = [grid]
        self.levels_completed = levels
        self.win_levels = wins
        self.state = state
        self.available_actions = list(actions)
        self.full_reset = False
        self.guid = "fake-guid"


class _FakeWrapper:
    """Minimal local-wrapper stand-in: reset/step, advancing progress on demand."""

    def __init__(self, advance_at=None):
        self.grid = _board()
        self.levels = 0
        self.wins = 0
        self.steps = 0
        self.advance_at = set(advance_at or ())

    def reset(self):
        self.grid = _board()
        self.levels = 0
        self.wins = 0
        self.steps = 0
        return _FakeResponse(self.grid)

    def step(self, action):
        self.steps += 1
        if self.steps in self.advance_at:
            self.levels += 1
        if self.steps % 2 == 0:
            self.grid = np.roll(self.grid, 1, axis=1)
        return _FakeResponse(
            self.grid, levels=self.levels, wins=self.wins, actions=(1, 2, 3, 4),
        )


class Arc3FeatureTests(unittest.TestCase):
    def test_quantize_keeps_in_range_values_untouched(self):
        arr = np.array([[0, 3, 9]], dtype=np.int64)
        self.assertTrue(np.array_equal(quantize_to_arc_colors(arr), arr))

    def test_quantize_maps_byte_frames_into_arc_range(self):
        arr = np.array([[0, 128, 255]], dtype=np.float64)
        out = quantize_to_arc_colors(arr)
        self.assertEqual(int(out.min()), 0)
        self.assertEqual(int(out.max()), 9)
        self.assertTrue(np.all(out <= 9))

    def test_frames_to_grids_reduces_colour_to_2d(self):
        rgb = np.stack([_board(), _board() + 1, _board() + 2], axis=-1)
        grids = frames_to_grids([rgb])
        self.assertEqual(len(grids), 1)
        self.assertEqual(grids[0].ndim, 2)
        self.assertLessEqual(int(grids[0].max()), 9)

    def test_channel_vector_is_64_and_bridge_is_132(self):
        frame = game_frame_from_response(_FakeResponse(_board(), levels=2))
        vector = channel_vector(frame)
        self.assertEqual(vector.shape, (CHANNEL_DIM,))
        bridge = bridge_vector(frame)
        self.assertEqual(bridge.shape, (PADDED_EEG_DIM,))
        self.assertTrue(np.all(bridge[CHANNEL_DIM:] == 0.0))

    def test_delta_slot_captures_board_motion(self):
        first = game_frame_from_response(_FakeResponse(_board()))
        second = game_frame_from_response(_FakeResponse(np.roll(_board(), 1, axis=1)))
        delta = channel_vector(second, first)[GRID_FEATURE_DIM : 2 * GRID_FEATURE_DIM]
        self.assertGreater(float(np.max(np.abs(delta))), 0.0)

    def test_change_fraction_is_zero_for_identical_grids(self):
        grid = _board()
        self.assertEqual(grid_change_fraction(grid, grid.copy()), 0.0)
        self.assertEqual(grid_change_fraction(None, grid), 1.0)

    def test_progress_score_weights_wins_double(self):
        frame = game_frame_from_response(_FakeResponse(_board(), levels=1, wins=1))
        self.assertEqual(progress_score(frame), 3)


class ActionPolicyTests(unittest.TestCase):
    def test_choose_action_only_picks_legal_actions(self):
        rng = np.random.default_rng(0)
        for step in range(30):
            self.assertIn(choose_action((2, 5, 7), step, rng), (2, 5, 7))

    def test_choose_action_never_returns_reset(self):
        rng = np.random.default_rng(1)
        self.assertNotEqual(choose_action((0, 3), 0, rng), 0)

    def test_choose_action_falls_back_when_none_legal(self):
        self.assertEqual(choose_action((), 0, np.random.default_rng(0)), 1)


class CaptureTests(unittest.TestCase):
    def test_run_episode_labels_only_the_advancing_action(self):
        config = TrainerConfig(max_actions=6, seed=3).resolve()
        pipeline = QuantPipeline("arc3-capture", seed=3)
        self.assertTrue(pipeline.initialize())
        events = run_episode(_FakeWrapper(advance_at={3}), "fake-0000", 0, config, pipeline)
        self.assertTrue(events)
        self.assertEqual(sum(e.label for e in events), 1)
        self.assertEqual([e.step for e in events], list(range(len(events))))

    def test_every_event_carries_the_full_bond(self):
        config = TrainerConfig(max_actions=3, seed=4).resolve()
        pipeline = QuantPipeline("arc3-bond", seed=4)
        self.assertTrue(pipeline.initialize())
        events = run_episode(_FakeWrapper(), "fake-0000", 0, config, pipeline)
        self.assertTrue(events)
        for event in events:
            self.assertEqual(event.bridge.shape, (PADDED_EEG_DIM,))
            self.assertEqual(len(event.trees22), TREE_COUNT)
            self.assertEqual(len(event.compact44), 44)
            self.assertEqual(len(event.tesseract16), 16)
            self.assertEqual(len(event.coords6), 6)
            self.assertTrue(event.syndrome)

    def test_build_matrices_shapes_and_rejects_empty(self):
        config = TrainerConfig(max_actions=4, seed=5).resolve()
        pipeline = QuantPipeline("arc3-mat", seed=5)
        self.assertTrue(pipeline.initialize())
        events = run_episode(_FakeWrapper(), "fake-0000", 0, config, pipeline)
        bridge, trees, labels = build_matrices(events)
        self.assertEqual(bridge.shape, (len(events), PADDED_EEG_DIM))
        self.assertEqual(trees.shape, (len(events), TREE_COUNT))
        self.assertEqual(labels.shape, (len(events),))
        with self.assertRaises(ValueError):
            build_matrices([])


class CullStageTests(unittest.TestCase):
    def test_keep_top_respects_percentage_and_never_empties(self):
        from quant_core.arc3_trainer import ForestRecord

        records = [ForestRecord(index=i, forest=None, val_score=i / 10.0) for i in range(10)]
        self.assertEqual(len(_keep_top(records, "val_score", 0.30)), 3)
        self.assertEqual(_keep_top(records[:1], "val_score", 0.30)[0].index, 0)
        self.assertEqual(_keep_top([], "val_score", 0.30), [])

    def test_final_selection_caps_at_22(self):
        from quant_core.arc3_trainer import ForestRecord

        config = TrainerConfig(elite_trees=ELITE_TREES_FINAL).resolve()
        records = [
            ForestRecord(index=i, forest=None, mutation_score=1.0 - i / 100.0)
            for i in range(40)
        ]
        elite = stage_5_final_selection(records, config)
        self.assertEqual(len(elite), ELITE_TREES_FINAL)
        self.assertEqual(elite[0].mutation_score, max(r.mutation_score for r in records))
        self.assertTrue(all(r.stage_reached == 5 for r in elite))

    def test_cull_percentages_match_the_eeg_original(self):
        self.assertEqual(COHERENCE_FLOOD_TOP, 0.30)
        self.assertEqual(ELITE_TREES_FINAL, 22)

    def test_stage_one_fits_every_requested_forest(self):
        rng = np.random.default_rng(0)
        X = rng.normal(0.0, 1.0, (60, 20))
        y = (X[:, 0] + rng.normal(0.0, 0.3, 60) > 0.0).astype(np.int64)
        config = TrainerConfig(n_forests=10, trees_per_forest=3, seed=2).resolve()
        records = stage_1_mass_generation(X, y, config)
        self.assertEqual(len(records), 10)
        self.assertTrue(all(record.train_score >= 0.0 for record in records))
        self.assertTrue(all(record.stage_reached == 1 for record in records))


class GankExportTests(unittest.TestCase):
    def test_exported_python_runs_with_numpy_only(self):
        rng = np.random.default_rng(1)
        X = rng.normal(0.0, 1.0, (50, 12))
        y = (X[:, 1] > 0.0).astype(np.int64)
        config = TrainerConfig(n_forests=3, trees_per_forest=2, seed=3).resolve()
        records = stage_1_mass_generation(X, y, config)
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "evolved_arc3_forest.py"
            info = export_forest_python(records, target, config)
            self.assertFalse(info["pickle_used"])
            self.assertEqual(info["trees"], 6)
            self.assertNotIn("pickle", target.read_text(encoding="utf-8"))

            namespace: dict = {}
            source = target.read_text(encoding="utf-8")
            exec(compile(source, str(target), "exec"), namespace)  # noqa: S102
            value = namespace["predict"](list(rng.normal(0.0, 1.0, 12)))
            self.assertIsInstance(value, float)
            self.assertGreaterEqual(value, 0.0)
            self.assertLessEqual(value, 1.0)


class ActivationReportTests(unittest.TestCase):
    def _events(self, count: int = 12):
        rng = np.random.default_rng(0)
        events = []
        for index in range(count):
            events.append(
                BoardEvent(
                    game_id="fake-0000", episode=0, step=index, action_id=1,
                    bridge=rng.normal(0.0, 0.1, PADDED_EEG_DIM),
                    progress=0, changed=0.1, label=index % 2,
                    levels_completed=0, win_levels=0, state_code=1,
                    trees22=list(rng.normal(1.5, 0.2, TREE_COUNT)),
                )
            )
        return events

    def test_report_flags_inert_trees_instead_of_hiding_them(self):
        events = self._events()
        for event in events:  # tree 7 is constant -> must be reported inert
            event.trees22[7] = 0.42
        report = correlation_report(events, np.zeros((len(events), 3, 27, 27)))
        self.assertEqual(report["events"], len(events))
        self.assertFalse(report["eeg_trees"]["all_responsive"])
        self.assertIn("elite_tree_007", report["eeg_trees"]["inert_trees"])
        self.assertTrue(report["mesh"]["available"])
        self.assertEqual(report["mesh"]["active_cells"], 0)

    def test_report_lists_top_mesh_cells_with_coordinates(self):
        events = self._events()
        drives = np.zeros((len(events), 3, 27, 27))
        drives[:, 1, 13, 13] = 0.9
        report = correlation_report(events, drives)
        top = report["mesh"]["top_cells"][0]
        self.assertEqual((top["plane"], top["row"], top["column"]), (1, 13, 13))
        self.assertEqual(top["cell_index"], 1 * 729 + 13 * 27 + 13)
        self.assertEqual(report["mesh"]["active_cells"], 1)

    def test_empty_event_list_is_reported_not_crashed(self):
        self.assertEqual(correlation_report([], np.zeros((0, 3, 27, 27)))["events"], 0)


class DiscoveryTests(unittest.TestCase):
    def test_discover_games_finds_nothing_in_an_empty_tree(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(discover_games(Path(tmp)), [])

    def test_discover_games_requires_metadata_and_python(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            good = root / "ls20" / "9607627b"
            good.mkdir(parents=True)
            (good / "metadata.json").write_text('{"game_id": "ls20-9607627b"}', encoding="utf-8")
            (good / "ls20.py").write_text("# game\n", encoding="utf-8")

            incomplete = root / "cd82" / "fb555c5d"
            incomplete.mkdir(parents=True)
            (incomplete / "metadata.json").write_text('{"game_id": "cd82-fb555c5d"}', encoding="utf-8")

            self.assertEqual(discover_games(root), ["ls20-9607627b"])


if __name__ == "__main__":
    unittest.main()


