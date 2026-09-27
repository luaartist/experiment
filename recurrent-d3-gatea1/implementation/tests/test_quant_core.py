import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from quant_core.config import SmokeConfig
from quant_core.ledger import Ledger
from quant_core.run import run_smoke
from quant_core.sample_points import load_points
from quant_core.stack import QuantPipeline

ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN_IN_CORE = ("modal", "requests", "openai", "httpx", "huggingface_hub", "langchain", "langgraph", "socket", "urllib.request")

FIXTURE = {
    "timestamp": "fixture",
    "frames": 10,
    "substeps": 5,
    "total_points": 50,
    "dominant_period": 2.0,
    "structure_distribution": {"transitioning": 1, "triple_helix": 2, "collapsed": 1},
    "consciousness_markers": [
        {"frame": 20.0, "g_value": 30.0, "stability": 67.0, "structure": "triple_helix"},
        {"frame": 22.0, "g_value": 25.0, "stability": 69.0, "structure": "triple_helix"},
        {"frame": 77.6, "g_value": 5.8, "stability": 69.4, "structure": "transitioning"},
        {"frame": 78.6, "g_value": 5.9, "stability": 68.7, "structure": "collapsed"},
    ],
}


def _write_fixture(directory: Path) -> Path:
    path = directory / "evolution_data.json"
    path.write_text(json.dumps(FIXTURE), encoding="utf-8")
    return path


class QuantCoreTests(unittest.TestCase):
    def test_core_imports_are_offline(self):
        violations = []
        for path in sorted((ROOT / "quant_core").rglob("*.py")):
            text = path.read_text(encoding="utf-8")
            for name in FORBIDDEN_IN_CORE:
                if __import__("re").search(rf"^\s*(?:import|from)\s+{name}\b", text, flags=__import__("re").M):
                    violations.append(f"{path.relative_to(ROOT)}: {name}")
        self.assertEqual(violations, [], f"quant_core must stay host-agnostic: {violations}")

    def test_kaggle_entry_has_no_modal(self):
        text = (ROOT / "adapters" / "kaggle_entry.py").read_text(encoding="utf-8")
        self.assertNotIn("import modal", text)
        from adapters.kaggle_entry import offline_selfcheck

        self.assertTrue(offline_selfcheck()["offline_clean"])

    def test_ledger_parent_chain(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = Ledger(Path(tmp) / "ledger.jsonl")
            first = ledger.append("a", {"x": 1})
            second = ledger.append("b", {"x": 2})
            self.assertIsNone(first["parent_event_id"])
            self.assertEqual(second["parent_event_id"], first["event_id"])
            self.assertEqual(len(ledger.read_all()), 2)

    def test_sample_points_sampling(self):
        with tempfile.TemporaryDirectory() as tmp:
            points = load_points(_write_fixture(Path(tmp)), n=3)
            self.assertEqual(points["sampled"].shape, (3, 4))
            self.assertEqual(len(points["markers"]), 4)
            self.assertEqual(points["structure_codes"]["triple_helix"], 3)

    def test_pipeline_verify_and_determinism(self):
        vector = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
        first, second = QuantPipeline("node-a", seed=7), QuantPipeline("node-a", seed=7)
        self.assertTrue(first.initialize() and second.initialize())
        self.assertTrue(all(first.verify()[key] for key in ("initialized", "bridge", "tesseract")))
        a = first.process_point(vector, 0)
        b = second.process_point(vector, 0)
        self.assertEqual(a["syndrome"], b["syndrome"])
        self.assertEqual(a["quantum_digest"], b["quantum_digest"])
        self.assertEqual(a["coords5d"], b["coords5d"])
        self.assertLess(a["round_trip_error"], 1e-9)
        self.assertGreater(a["quantum_bytes"], 0)

    def test_run_smoke_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            points_path = _write_fixture(Path(tmp))
            out_dir = Path(tmp) / "out"
            report = run_smoke(SmokeConfig(node_id="fixture-node", points_path=points_path, out_dir=out_dir, max_points=3))
            self.assertEqual(report["aggregates"]["points_processed"], 3)
            self.assertIsNotNone(report["aggregates"]["round_trip_error_max"])
            report_path = Path(report["report_path"])
            self.assertTrue(report_path.exists())
            saved = json.loads(report_path.read_text())
            self.assertEqual(saved["node_id"], "fixture-node")
            ledger_lines = (out_dir / "quant_ledger.jsonl").read_text().strip().splitlines()
            self.assertEqual(len(ledger_lines), 5)  # run_start + 3 points + run_end
            self.assertEqual(report["ledger"]["events"], 5)
            self.assertEqual(saved["ledger"]["events"], 5)


if __name__ == "__main__":
    unittest.main()
