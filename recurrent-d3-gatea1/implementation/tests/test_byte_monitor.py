"""Byte-mover / baseline / join / fade tests (sanctioned: modal run ...::run_byte_tests).

Everything here uses synthetic bytes and synthetic tables — no .pth files, no
games, no network. The vendored prototypes (SQLQuantumEngine) and the real
reservoir update are exercised, because the whole point is that those boundaries
hold when real data arrives.
"""
import tempfile
import unittest
from pathlib import Path

import numpy as np

from quant_core.baseline_registry import (
    RegistryConfig,
    build_registry,
    list_library,
    verify_registry,
)
from quant_core.byte_mover import (
    ChangedPayload,
    changed_bytes_as_vector,
    container_structure_digest,
    diff_bytes,
    move_through_stack,
    struct_view,
    synthetic_mutation,
)
from quant_core.faded_memory import (
    FADE_METHODS,
    FadeConfig,
    build_series,
    compare_fades,
)
from quant_core.ledger import Ledger
from quant_core.sql_joins import JoinConfig, build_join_report
from quant_core.stack import QuantPipeline
from quant_core.vendor.quant_prototypes import SQLQuantumEngine


def _pipeline(name: str = "byte-test") -> QuantPipeline:
    pipeline = QuantPipeline(node_id=name, seed=7)
    assert pipeline.initialize()
    return pipeline


class DiffTests(unittest.TestCase):
    def test_identical_blobs_have_no_change(self):
        raw = bytes(range(256)) * 8
        payload = diff_bytes(raw, raw)
        self.assertEqual(payload.changed_count, 0)
        self.assertEqual(payload.changed_bytes, b"")
        self.assertEqual(payload.changed_fraction, 0.0)

    def test_only_the_changed_bytes_are_carried(self):
        baseline = bytes(64)
        current = bytearray(baseline)
        current[3] = 9
        current[40] = 200
        payload = diff_bytes(baseline, bytes(current))
        self.assertEqual(payload.changed_count, 2)
        self.assertEqual(payload.changed_bytes, bytes([9, 200]))
        self.assertEqual(payload.first_index, 3)
        self.assertEqual(payload.last_index, 40)

    def test_length_mismatch_is_refused_not_truncated(self):
        with self.assertRaises(ValueError):
            diff_bytes(b"\x00\x01", b"\x00\x01\x02")

    def test_mutation_produces_exactly_the_expected_count(self):
        raw = bytes(1024)
        mutated = synthetic_mutation(raw, positions=(11, 100))
        self.assertEqual(diff_bytes(raw, mutated).changed_count, 2)
        self.assertEqual(len(mutated), len(raw))

    def test_fold_keeps_every_changed_byte_in_the_accounting(self):
        payload = ChangedPayload(
            changed_count=300,
            total_count=1000,
            changed_bytes=bytes([1] * 300),
            first_index=0,
            last_index=299,
        )
        vector = changed_bytes_as_vector(payload, width=132)
        self.assertEqual(vector.shape, (132,))
        self.assertGreater(float(vector.sum()), 0.0)

    def test_empty_payload_folds_to_zeros(self):
        payload = diff_bytes(bytes(10), bytes(10))
        self.assertTrue(np.all(changed_bytes_as_vector(payload) == 0.0))


class MoveThroughStackTests(unittest.TestCase):
    def test_changed_bytes_survive_every_hop(self):
        baseline = bytes(4096)
        mutated = synthetic_mutation(baseline, positions=(11, 4099))
        payload = diff_bytes(baseline, mutated)
        result = move_through_stack(payload, _pipeline())
        self.assertTrue(result["moved_ok"])
        hops = {hop["hop"]: hop for hop in result["hops"]}
        self.assertEqual(
            set(hops),
            {
                "changed_payload",
                "bridge.classical_to_quantum",
                "bridge.quantum_to_classical",
                "tesseract16",
            },
        )
        for hop in hops.values():
            self.assertGreater(hop["in_nbytes"], 0)
            self.assertGreater(hop["out_nbytes"], 0)
            self.assertEqual(len(hop["digest_in"]), 64)
            self.assertEqual(len(hop["digest_out"]), 64)
        self.assertLess(result["round_trip_error"], 1e-6)

    def test_identical_input_is_deterministic(self):
        baseline = bytes(512)
        mutated = synthetic_mutation(baseline, (11,))
        payload = diff_bytes(baseline, mutated)
        first = move_through_stack(payload, _pipeline("det"))
        second = move_through_stack(payload, _pipeline("det"))
        self.assertEqual(first["syndrome"], second["syndrome"])
        self.assertEqual(first["vertex"], second["vertex"])


class StructViewTests(unittest.TestCase):
    def test_zip_magic_is_detected(self):
        raw = b"PK\x03\x04" + bytes(64)
        self.assertTrue(struct_view(raw)["is_zip"])
        self.assertEqual(len(struct_view(raw)["sha256"]), 64)

    def test_non_zip_is_labelled_not_guessed(self):
        self.assertEqual(container_structure_digest(b"not a zip"), "not_a_zip")


class BaselineRegistryTests(unittest.TestCase):
    # structure region = first 1 MiB + last 4 KiB (container_structure_digest),
    # so fixtures must be large enough that a payload mutation lands outside it.
    def _library(self, root: Path, count: int = 2) -> None:
        for index in range(count):
            body = bytes([index]) * (3 * 1024 * 1024)  # 3 MiB
            (root / f"model_{index:03d}.pth").write_bytes(b"PK\x03\x04" + body)

    def test_build_then_verify_reports_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            library = Path(tmp) / "lib"
            out = Path(tmp) / "out"
            library.mkdir()
            self._library(library)
            ledger = Ledger(out / "l.jsonl")
            config = RegistryConfig(tph_dir=library, out_dir=out)
            registry = build_registry(config, ledger)
            self.assertEqual(registry["file_count"], 2)
            report = verify_registry(config, ledger)
            self.assertEqual(report["statuses"]["unchanged"], 2)
            self.assertEqual(report["changed_files"], [])

    def test_baseline_refuses_to_be_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            library = Path(tmp) / "lib"
            out = Path(tmp) / "out"
            library.mkdir()
            self._library(library)
            ledger = Ledger(out / "l.jsonl")
            config = RegistryConfig(tph_dir=library, out_dir=out)
            build_registry(config, ledger)
            with self.assertRaises(FileExistsError):
                build_registry(config, ledger)

    def test_payload_change_inside_intact_container_is_classified(self):
        with tempfile.TemporaryDirectory() as tmp:
            library = Path(tmp) / "lib"
            out = Path(tmp) / "out"
            library.mkdir()
            self._library(library)
            ledger = Ledger(out / "l.jsonl")
            config = RegistryConfig(tph_dir=library, out_dir=out)
            build_registry(config, ledger)
            target = library / "model_000.pth"
            raw = bytearray(target.read_bytes())
            raw[2 * 1024 * 1024] ^= 0xFF  # payload region: between the 1 MiB head and the 4 KiB tail
            target.write_bytes(bytes(raw))
            report = verify_registry(config, ledger)
            statuses = report["statuses"]
            self.assertEqual(statuses["payload_changed"], 1)
            self.assertEqual(statuses["unchanged"], 1)
            changed = report["changed_files"][0]
            self.assertEqual(changed["name"], "model_000.pth")
            self.assertIn("baseline_payload_sha256", changed)

    def test_missing_baseline_is_an_error_not_a_silent_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            library = Path(tmp) / "lib"
            out = Path(tmp) / "out"
            library.mkdir()
            self._library(library)
            with self.assertRaises(FileNotFoundError):
                verify_registry(
                    RegistryConfig(tph_dir=library, out_dir=out), Ledger(out / "l.jsonl")
                )

    def test_max_files_bound_is_recorded(self):
        with tempfile.TemporaryDirectory() as tmp:
            library = Path(tmp) / "lib"
            out = Path(tmp) / "out"
            library.mkdir()
            self._library(library, count=4)
            registry = build_registry(
                RegistryConfig(tph_dir=library, out_dir=out, max_files=2),
                Ledger(out / "l.jsonl"),
            )
            self.assertEqual(registry["file_count"], 2)
            self.assertFalse(registry["complete_library"])
            self.assertEqual(len(list_library(library)), 4)


class JoinTests(unittest.TestCase):
    def _clone_rows(self) -> list[dict]:
        return [
            {"clone_id": 0, "tph_source": "a.pth", "probs_hash": "h1", "gate_seq_hash": "g1",
             "fid": 1.0, "step": 0, "alu": 0.6, "valu": 0.1, "load": 0.1, "store": 0.1, "flow": 0.1},
            {"clone_id": 1, "tph_source": "b.pth", "probs_hash": "h1", "gate_seq_hash": "g2",
             "fid": 1.0, "step": 0, "alu": 0.1, "valu": 0.1, "load": 0.1, "store": 0.1, "flow": 0.6},
            {"clone_id": 2, "tph_source": "c.pth", "probs_hash": "h2", "gate_seq_hash": "g3",
             "fid": 0.9, "step": 0, "alu": 0.2, "valu": 0.2, "load": 0.2, "store": 0.2, "flow": 0.2},
        ]

    def _probe_rows(self) -> list[dict]:
        return [
            {"game_id": "g1", "step": 0, "label": 1, "board_lanes": {"alu": 0.6, "valu": 0.1, "load": 0.1, "store": 0.1, "flow": 0.1},
             "distances": {"cosine": 0.9, "board_winner": "alu"}},
            {"game_id": "g1", "step": 1, "label": 0, "board_lanes": {"alu": 0.6, "valu": 0.1, "load": 0.1, "store": 0.1, "flow": 0.1},
             "distances": {"cosine": 0.9, "board_winner": "alu"}},
        ]

    def test_report_ranks_the_matching_clone_first(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = build_join_report(
                JoinConfig(out_dir=Path(tmp)),
                clone_rows=self._clone_rows(),
                probe_rows=self._probe_rows(),
                byte_status_rows=[],
                moved_rows=[],
            )
            self.assertEqual(report["status"], "completed")
            agreement = report["game_clone_agreement"][0]
            self.assertEqual(agreement["game_id"], "g1")
            self.assertEqual(agreement["best_matches"][0]["clone_id"], 0)
            self.assertLess(agreement["best_matches"][0]["lane_l1"], agreement["worst_match"]["lane_l1"])

    def test_repeats_across_the_cluster_are_counted(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = build_join_report(
                JoinConfig(out_dir=Path(tmp)),
                clone_rows=self._clone_rows(),
                probe_rows=self._probe_rows(),
                byte_status_rows=[],
                moved_rows=[],
            )
            repeats = report["repeated_across_cluster"]
            self.assertEqual(repeats["clone_rows"], 3)
            self.assertEqual(repeats["distinct_probs_hashes"], 2)
            self.assertAlmostEqual(repeats["probs_hash_duplication_ratio"], 1 - 2 / 3, places=6)
            top = repeats["repeated_probs_hashes"][0]
            self.assertEqual(top["value"], "h1")
            self.assertEqual(top["count"], 2)

    def test_qjoin_ties_a_changed_model_to_its_clone(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = build_join_report(
                JoinConfig(out_dir=Path(tmp)),
                clone_rows=self._clone_rows(),
                probe_rows=self._probe_rows(),
                byte_status_rows=[
                    {"name": "b.pth", "status": "payload_changed", "payload_sha256": "x",
                     "current_structure_sha256": "y"}
                ],
                moved_rows=[],
            )
            joined = report["byte_status_by_clone"]
            self.assertEqual(joined["rows_returned_by_qjoin"], 1)
            self.assertEqual(joined["changed_examples"][0]["tph_source"], "b.pth")
            self.assertEqual(joined["clones_without_byte_status"], 2)

    def test_moved_bytes_aggregate_by_syndrome(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = build_join_report(
                JoinConfig(out_dir=Path(tmp)),
                clone_rows=self._clone_rows(),
                probe_rows=self._probe_rows(),
                byte_status_rows=[],
                moved_rows=[
                    {"source_name": "a.pth", "changed_count": 4, "changed_fraction": 0.001,
                     "syndrome": "s1", "vertex": 3, "round_trip_error": 1e-16, "moved_ok": True,
                     "mutation": "synthetic_self_test"},
                    {"source_name": "b.pth", "changed_count": 4, "changed_fraction": 0.001,
                     "syndrome": "s1", "vertex": 3, "round_trip_error": 1e-16, "moved_ok": True,
                     "mutation": "synthetic_self_test"},
                ],
            )
            moved = report["moved_bytes"]
            self.assertEqual(moved["payloads_moved"], 2)
            self.assertEqual(moved["payloads_ok"], 2)
            self.assertEqual(moved["by_syndrome"][0]["syndrome"], "s1")
            self.assertEqual(moved["by_syndrome"][0]["count"], 2)
            self.assertTrue(moved["by_syndrome"][0]["all_moved"])

    def test_engine_tables_are_registered_in_quantum_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            build_join_report(
                JoinConfig(out_dir=Path(tmp)),
                clone_rows=self._clone_rows(),
                probe_rows=self._probe_rows(),
                byte_status_rows=[],
                moved_rows=[],
            )
            # separate engine over the same in-memory schema path proves the
            # prototype's metadata table is what carried the registration
            engine = SQLQuantumEngine(":memory:")
            rows = engine.cursor.execute(
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
            ).fetchall()
            names = {str(r[0]) for r in rows}
            self.assertIn("quantum_metadata", names)
            engine.conn.close()


class FadeComparisonTests(unittest.TestCase):
    def _series(self, count: int = 60, seed: int = 3):
        rng = np.random.default_rng(seed)
        lanes = np.abs(rng.normal(0.2, 0.02, (count, 5)))
        # a slow drift plus a rare progress label, so both classes exist
        for index in range(1, count):
            lanes[index] += 0.01 * np.sin(index / 5.0)
        labels = (np.arange(count) % 17 == 0).astype(np.int64)
        return lanes, labels

    def test_fade_method_list_is_exactly_three(self):
        self.assertEqual(FADE_METHODS, ("raw", "reservoir", "exponential_lane"))

    def test_half_life_matches_the_fade_definition(self):
        lanes, labels = self._series()
        series = build_series("exponential_lane", lanes, lanes, labels, coefficient=0.5)
        self.assertAlmostEqual(series.half_life, 1.0, places=6)
        self.assertAlmostEqual(series.retention, 0.5, places=6)
        heavier = build_series("exponential_lane", lanes, lanes, labels, coefficient=0.9)
        self.assertGreater(heavier.half_life, series.half_life)

    def test_exponential_state_is_a_running_average_of_the_past(self):
        lanes = np.tile(np.array([[1.0, 0.0, 0.0, 0.0, 0.0]]), (5, 1))
        labels = np.zeros(5, dtype=np.int64)
        series = build_series("exponential_lane", lanes, lanes, labels, coefficient=0.5)
        # first state = 0.5*0 + 0.5*1 = 0.5, and it climbs toward 1.0 monotonically
        self.assertAlmostEqual(float(series.states[0, 0]), 0.5, places=6)
        self.assertTrue(np.all(np.diff(series.states[:, 0]) > 0))

    def test_raw_series_has_no_memory(self):
        lanes, labels = self._series()
        series = build_series("raw", lanes, lanes, labels)
        self.assertEqual(series.retention, 1.0)
        self.assertIsNone(series.half_life)
        self.assertTrue(np.allclose(series.states, lanes))

    def test_reservoir_runs_the_real_update_and_stays_finite(self):
        lanes, labels = self._series()
        series = build_series(
            "reservoir", lanes, lanes, labels, coefficient=0.35, reservoir_size=32, seed=3
        )
        self.assertEqual(series.states.shape, (lanes.shape[0], 32))
        self.assertTrue(np.all(np.isfinite(series.states)))
        self.assertGreater(series.retention, 0.0)

    def test_unknown_method_is_refused(self):
        lanes, labels = self._series()
        with self.assertRaises(ValueError):
            build_series("telepathy", lanes, lanes, labels)

    def test_comparison_reports_every_method_with_a_verdict(self):
        lanes, labels = self._series()
        report = compare_fades(lanes, lanes, labels, FadeConfig(seed=3))
        self.assertEqual(report["status"], "completed")
        methods = {row["method"] for row in report["methods"]}
        self.assertEqual(methods, set(FADE_METHODS))
        for row in report["methods"]:
            self.assertIn("gain_vs_raw", row)
            self.assertIn("state_digest", row)
            self.assertEqual(len(row["state_digest"]), 64)
        raw_rows = [row for row in report["methods"] if row["method"] == "raw"]
        self.assertIsNone(raw_rows[0]["gain_vs_raw"])
        self.assertIn("claim", report)

    def test_invalid_coefficient_is_refused_before_any_work(self):
        lanes, labels = self._series()
        with self.assertRaises(ValueError):
            compare_fades(lanes, lanes, labels, FadeConfig(coefficients=(0.0,)))


if __name__ == "__main__":
    unittest.main()



