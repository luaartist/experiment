"""Active-system tests part 1: components (DSP, mesh, flux, observer, SQL)."""
import unittest

import numpy as np

from quant_core.active_system import (
    FluxConfig,
    FluxTick,
    MeshConfig,
    ObserverThreshold,
    SQLCoordination,
    ToroidalMesh,
    dsp_features,
)


def _alpha_signal(n=128, freq=10.0, seed=7):
    rng = np.random.default_rng(seed)
    t = np.arange(n) / 128.0
    return np.sin(2 * np.pi * freq * t) + 0.3 * rng.standard_normal(n)


class DSPFeatureTests(unittest.TestCase):
    def test_alpha_peak_detected_from_alpha_band_sine(self):
        features = dsp_features(_alpha_signal())
        self.assertAlmostEqual(features["alpha_peak_freq"], 10.0, places=4)

    def test_all_five_features_present_and_finite(self):
        features = dsp_features(_alpha_signal(freq=6.0))
        for key in ("shannon_entropy", "spectral_entropy", "sample_entropy",
                    "theta_beta_ratio", "alpha_peak_freq"):
            self.assertIn(key, features)
            self.assertTrue(np.isfinite(features[key]), f"{key} not finite")

    def test_too_short_signal_is_refused(self):
        with self.assertRaises(ValueError):
            dsp_features(np.zeros(4))


class MeshTests(unittest.TestCase):
    def test_729_nodes_each_with_26_toroidal_neighbors(self):
        mesh = ToroidalMesh(MeshConfig())
        self.assertEqual(len(mesh.neighbors), 729)
        for neighbors in mesh.neighbors:
            self.assertEqual(len(neighbors), 26)
            self.assertEqual(len(set(neighbors)), 26)

    def test_chain_inject_returns_the_full_state_matrix(self):
        mesh = ToroidalMesh(MeshConfig())
        state = mesh.chain_inject(np.zeros(256))
        self.assertEqual(state.shape, (729, 256))
        self.assertTrue(np.all(np.isfinite(state)))

    def test_kappa_and_coupling_come_from_the_launcher(self):
        mesh = ToroidalMesh(MeshConfig())
        self.assertEqual(mesh.config.kappa, -6847.56)
        self.assertEqual(mesh.config.coupling, 0.729)

    def test_state_dict_weights_override_synthetic(self):
        rng = np.random.default_rng(1)
        state = {
            f"folder_layers.{i}.connection_weights.weight": rng.standard_normal((256, 256))
            for i in range(5)
        }
        mesh = ToroidalMesh(MeshConfig(), state_dict=state)
        self.assertEqual(mesh.weights_source, "state_dict")
        self.assertTrue(np.allclose(
            mesh.layer_weights[0], state["folder_layers.0.connection_weights.weight"]))


class FluxTickTests(unittest.TestCase):
    def test_prime_matches_the_dll_formula(self):
        tick = FluxTick(FluxConfig(S=2.0, alpha=0.1))
        # G=5, F=0: 2.0 - 0.1*5 + 0.5 + 1.0 - 0 = 3.0
        self.assertAlmostEqual(tick.flux_prime(0.5, 1.0), 3.0)

    def test_regulator_halts_growth_and_safe_recovery_resets(self):
        tick = FluxTick()
        tick.evaluate_alert(80.0)
        self.assertTrue(tick.regulator_active)
        tick.update(0.5, 1.0)
        self.assertAlmostEqual(tick.G, 5.0)  # prime zeroed under F
        tick.current_alert = 20.0
        for _ in range(3):
            tick.safe_recovery_tick()
        self.assertFalse(tick.regulator_active)

    def test_threshold_barrier_rolls_back(self):
        tick = FluxTick(FluxConfig(threshold_barrier=6.0))
        before = tick.G
        tick.update(5.0, 5.0)
        self.assertEqual(tick.G, before)
        self.assertEqual(tick.rollbacks, 1)

    def test_flux_converges_to_its_fixed_point(self):
        tick = FluxTick()
        for _ in range(400):
            tick.update(0.5, 1.0)
        # fixed point: S + DeltaM + U = alpha*G -> G = 3.5/0.1 = 35
        self.assertAlmostEqual(tick.G, 35.0, places=2)


class ObserverAndSQLTests(unittest.TestCase):
    def test_observer_collapses_at_epoch_boundaries(self):
        obs = ObserverThreshold(observation_epoch=8, max_buffer=64)
        collapses = 0
        for step in range(25):  # steps_seen reaches 8, 16, 24 -> three collapses
            collapsed = obs.should_observe()
            collapses += 1 if collapsed else 0
            obs.record(collapsed)
        self.assertEqual(collapses, 3)  # steps_seen 8, 16, 24

    def test_sql_buffers_then_collapses(self):
        sql = SQLCoordination(":memory:")
        sql.register(0)
        for step in range(5):
            sql.buffer(0, step, {"v": step})
        state = sql.state(0)
        self.assertEqual(state["total_samples_processed"], 5)
        rows = sql.collapse(0)
        self.assertEqual(len(rows), 5)
        self.assertEqual(rows[0]["v"], 0)
        after = sql.state(0)
        self.assertEqual(after["current_epoch"], 1)
        self.assertEqual(after["coherence_buffer_size"], 0)


# --- part 2: the wired system, ARC adapter, and the result slots -----------
from quant_core.active_system import (  # noqa: E402
    ActiveSystem,
    ActiveSystemConfig,
    ArcStepSource,
    ReadoutMonitor,
    arc_frame_to_signal,
    echo_state_check,
    memory_capacity,
)
from quant_core.ledger import Ledger  # noqa: E402
from quant_core.stack import QuantPipeline  # noqa: E402

import tempfile  # noqa: E402
from pathlib import Path  # noqa: E402


class ResultSlotTests(unittest.TestCase):
    def test_memory_capacity_measures_against_the_theory_bound(self):
        rng = np.random.default_rng(5)
        states = np.tanh(0.9 * rng.standard_normal((60, 100)))
        drive = rng.standard_normal(60)
        mc = memory_capacity(states, drive, max_delay=10)
        self.assertGreater(mc["memory_capacity"], 0.0)
        self.assertEqual(mc["theory_bound"], 100)
        self.assertEqual(len(mc["per_delay"]), 10)

    def test_memory_capacity_refuses_short_streams(self):
        with self.assertRaises(ValueError):
            memory_capacity(np.zeros((5, 10)), np.zeros(5), max_delay=20)

    def test_echo_state_check_reports_the_gap(self):
        a = ActiveSystem(ActiveSystemConfig())
        b = ActiveSystem(ActiveSystemConfig(seed=99))
        signals = [_alpha_signal(seed=s) for s in range(3)]
        result = echo_state_check(a, b, signals)
        self.assertIn("echo_state_holds", result)
        self.assertIn("final_gap", result)

    def test_readout_reports_null_for_single_class(self):
        monitor = ReadoutMonitor()
        for i in range(20):
            monitor.record(np.zeros(10), 0)
        self.assertIsNone(monitor.balanced_accuracy())
        self.assertIn("single-class", monitor.summary()["verdict"])

    def test_readout_computes_when_both_classes_present(self):
        monitor = ReadoutMonitor()
        rng = np.random.default_rng(2)
        for i in range(40):
            state = rng.standard_normal(10)
            state[0] = 5.0 if i % 4 == 0 else -5.0
            monitor.record(state, 1 if i % 4 == 0 else 0)
        accuracy = monitor.balanced_accuracy()
        self.assertIsNotNone(accuracy)
        self.assertGreater(accuracy, 0.5)


class ArcAdapterTests(unittest.TestCase):
    def test_board_becomes_a_signal(self):
        board = np.arange(64).reshape(8, 8)
        signal = arc_frame_to_signal(board)
        self.assertEqual(signal.shape, (64,))
        self.assertEqual(signal[9], 9.0)

    def test_tiny_board_is_padded_not_crashed(self):
        signal = arc_frame_to_signal(np.array([[1, 2], [3, 4]]))
        self.assertGreaterEqual(signal.size, 8)

    def test_source_carries_labels_through(self):
        source = ArcStepSource()
        for i in range(10):
            source.add(np.full((4, 4), i), i % 3 == 0)
        self.assertEqual(len(source.signals()), 10)
        self.assertEqual(source.labels().sum(), 4)

    def test_source_bulk_loads_event_dicts(self):
        events = [
            {"grid": np.zeros((4, 4)), "label": 0},
            {"board": [[1, 2], [3, 4]], "label": 1},
            {"label": 1},
        ]
        source = ArcStepSource()
        self.assertEqual(source.add_events(events), 2)


class ActiveSystemTests(unittest.TestCase):
    def _system(self, with_pipeline=True):
        pipeline = None
        if with_pipeline:
            pipeline = QuantPipeline(node_id="active-test", seed=42)
            assert pipeline.initialize()
        tmp = Path(tempfile.mkdtemp())
        ledger = Ledger(tmp / "active_ledger.jsonl")
        return ActiveSystem(ActiveSystemConfig(), pipeline=pipeline, ledger=ledger), ledger

    def test_every_component_moves_in_one_step(self):
        system, ledger = self._system()
        record = system.step(_alpha_signal())
        self.assertEqual(record["step"], 0)
        for key in ("shannon_entropy", "alpha_peak_freq"):
            self.assertIn(key, record["features"])
        self.assertEqual(record["mesh_source"], "synthetic")
        self.assertEqual(len(record["reservoir_digest"]), 64)
        self.assertEqual(len(record["argmax"]), 2)
        self.assertEqual(ledger.count, 1)

    def test_thirty_steps_tick_every_layer(self):
        system, _ = self._system()
        for _ in range(30):
            record = system.step(_alpha_signal())
        state = system.system_state()
        self.assertEqual(state["steps"], 30)
        self.assertTrue(record["quant"]["moved"])
        self.assertGreater(record["quant"]["changed_count"], 0)
        self.assertLess(record["quant"]["round_trip_error"], 1e-6)
        self.assertNotEqual(state["flux"]["G"], 5.0)
        self.assertEqual(state["observer"]["collapses"], 3)
        self.assertEqual(state["sql"]["total_samples_processed"], 27)
        self.assertGreater(state["reservoir_norm"], 0.0)

    def test_arc_labels_flow_to_the_result_slot(self):
        system, _ = self._system()
        rng = np.random.default_rng(3)
        for step in range(40):
            board = rng.integers(0, 10, size=(8, 8)).astype(float)
            label = 1 if step % 5 == 0 else 0
            system.step_with_label(arc_frame_to_signal(board), label, sampling_rate=64.0)
        report = system.result_report()
        self.assertEqual(report["readout"]["samples"], 40)
        self.assertEqual(report["readout"]["positive_labels"], 8)
        self.assertIn(report["verdict"], (
            "result slot empty: label stream single-class or too short",
            "result slot filled: compare balanced_accuracy to 0.5",
        ))

    def test_deterministic_given_seed(self):
        a, _ = self._system()
        b, _ = self._system()
        for _ in range(5):
            ra = a.step(_alpha_signal())
            rb = b.step(_alpha_signal())
        self.assertEqual(ra["reservoir_digest"], rb["reservoir_digest"])
        self.assertEqual(ra["argmax"], rb["argmax"])


if __name__ == "__main__":
    unittest.main()


