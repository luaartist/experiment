"""Unit tests for BrainPaperMonitor and DynamicFluxRiskEngine."""

import sys
import unittest
from pathlib import Path

# Add implementation folder to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from brain_paper_monitor import (
    BrainPaperMonitor,
    DynamicFluxRiskEngine,
    ModelTickEvent,
    VliwSlotMetrics,
)


class TestBrainPaperMonitor(unittest.TestCase):
    def test_dynamic_flux_update_and_alert(self):
        engine = DynamicFluxRiskEngine(initial_flux=10.0, threshold_barrier=50.0)
        flux = engine.update_flux(delta_m=1.0, u=0.5)
        self.assertGreater(flux, 10.0)

        # Trigger alert
        is_halted = engine.evaluate_alert(confidence_alert_level=60.0)
        self.assertTrue(is_halted)
        self.assertTrue(engine.regulator_active)

    def test_monitor_ticks_and_leaderboard(self):
        monitor = BrainPaperMonitor(verbose=False)
        
        # Log normal tick
        event1 = ModelTickEvent(
            tick_id=1,
            timestamp=1000.0,
            model_id="tph_head_surgery_v1",
            step_loss=0.05,
            entropy_shannon=2.1,
            spectral_gap=0.85,
            activations_norm=1.2,
            candidate_scores={"arithmetic_head": 0.95, "quimb_forensics": 0.70},
            vliw_slots=[VliwSlotMetrics(instruction_slot_id=0, slot_occupancy=0.8)],
            system_metrics={"gpu_mem_mb": 4500.0},
        )
        entry1 = monitor.log_tick(event1)
        self.assertEqual(entry1["regulator_halt"], False)

        # Log high-loss tick (trips regulator)
        event2 = ModelTickEvent(
            tick_id=2,
            timestamp=1001.0,
            model_id="tph_head_surgery_v1",
            step_loss=0.75,  # 75.0 > 50.0 threshold
            entropy_shannon=4.5,
            spectral_gap=0.10,
            activations_norm=10.5,
            candidate_scores={"arithmetic_head": 0.20, "quimb_forensics": 0.40},
            vliw_slots=[VliwSlotMetrics(instruction_slot_id=1, slot_occupancy=1.0)],
        )
        entry2 = monitor.log_tick(event2)
        self.assertEqual(entry2["regulator_halt"], True)

        leaderboard = monitor.get_leaderboard()
        self.assertEqual(len(leaderboard), 2)
        # Arithmetic head was penalized on tick 2, but scored high on tick 1
        self.assertIn("candidate", leaderboard[0])
        self.assertGreater(leaderboard[0]["ticks"], 0)


if __name__ == "__main__":
    unittest.main()
