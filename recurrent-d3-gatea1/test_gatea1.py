import sys
import json
import math
import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock

import torch
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))

import modal_d3_recurrent_loop as mdr

def test_stats_function():
    z = torch.zeros(2, 729)
    tel = mdr.stats(z)
    assert tel['finite'] == True
    assert math.isclose(tel['entropy'], math.log(729), rel_tol=1e-6)
    assert tel['rms'] == 0.0

    o = torch.ones(2, 729)
    tel = mdr.stats(o)
    assert tel['finite'] == True
    assert math.isclose(tel['entropy'], math.log(729), rel_tol=1e-6)
    assert tel['rms'] == 1.0

    n = torch.full((2, 729), float('nan'))
    tel = mdr.stats(n)
    assert tel['finite'] == False
    assert tel['entropy'] is None
    assert tel['rms'] is None

def test_experiment_with_mocks_entropy_failure():
    # Mock the typesafe_addons module
    mock_decision_logger = MagicMock()
    mock_confidence_tracker = MagicMock()
    mock_fallback_router = MagicMock()
    mock_fallback_router.fallback_route.return_value = "proceed_as_advised"
    mock_typesafe_addons = MagicMock()
    mock_typesafe_addons.decision_logger = mock_decision_logger
    mock_typesafe_addons.confidence_tracker = mock_confidence_tracker
    mock_typesafe_addons.fallback_router = mock_fallback_router

    # Mock the heavy components
    dummy_tph_model = MagicMock()
    dummy_tph_model.config.vocab_size = 729
    dummy_tph_model.config.hidden_dim = 729
    dummy_tph_model.eval.return_value = dummy_tph_model
    dummy_tph_model.to.return_value = dummy_tph_model

    dummy_stitched_head = MagicMock()
    dummy_stitched_head.return_value = torch.full((2, 5, 729), 0.5)
    dummy_stitched_head.eval.return_value = dummy_stitched_head
    dummy_stitched_head.to.return_value = dummy_stitched_head

    # Dummy tree function that returns zeros of same shape as input
    def dummy_tree_func(x):
        return torch.zeros_like(x)

    with tempfile.TemporaryDirectory() as tmpdir, \
         patch.dict("sys.modules", {"typesafe_addons": mock_typesafe_addons}), \
         patch.object(mdr, "NUM_STEPS", 2), \
         patch.object(mdr, "BATCH_SIZE", 2), \
         patch.object(mdr, "SEQ_LEN", 5), \
         patch.object(mdr, "DEVICE", torch.device("cpu")), \
         patch.object(mdr, "OUTPUT_ROOT", Path(tmpdir)), \
         patch.object(mdr, "load_tph_and_stitched_head", return_value=(dummy_tph_model, dummy_stitched_head)), \
         patch.object(mdr, "load_mesh_weights", return_value={
             "w_q": torch.ones(729, 729) * 0.1,
             "w_k": torch.ones(729, 729) * 0.1,
             "w_v": torch.ones(729, 729) * 0.1,
             "w_o": torch.ones(729, 729) * 0.1,
         }), \
         patch.object(mdr, "tree_bridge_process", return_value=torch.full((2, 729), 0.5)), \
         patch.object(mdr, "mesh_forward", side_effect=lambda x, _: x), \
         patch.object(mdr, "load_tree_functions", return_value=[(f"tree_{i}", dummy_tree_func) for i in range(400)]):

        run_id = 'test_run'
        result = mdr.experiment(run_id)

        # Check that the result is a report dict
        assert isinstance(result, dict)
        assert result['status'] == 'COMPLETED'
        assert 'steps' in result
        assert len(result['steps']) == 2

        # Check gate A.1 status: should fail due to entropy
        assert result['gate_a1_status'] == 'GATE_A1_NUMERICAL_STABILITY_FAIL'
        gate = result['gate_a1']
        assert gate['all_finite'] is True
        assert gate['all_rms_in_range'] is True
        assert gate['all_entropy_below_threshold'] is False

        # Expected telemetry values for each step
        expected_finite = True
        expected_rms = 0.5
        expected_entropy = math.log(729)
        expected_entropy_ratio = 1.0  # entropy / log(729)

        for i, step in enumerate(result['steps']):
            tel = step['telemetry']
            assert tel['finite'] == expected_finite, f"Step {i} finite"
            assert math.isclose(tel['rms'], expected_rms, rel_tol=1e-6), f"Step {i} rms"
            assert math.isclose(tel['entropy'], expected_entropy, rel_tol=1e-6), f"Step {i} entropy"
            # Note: the telemetry does not contain entropy_ratio; it's computed in the experiment function.
            # But we can compute it from the tel.
            if tel['entropy'] is not None:
                entropy_ratio = tel['entropy'] / math.log(729)
                assert math.isclose(entropy_ratio, expected_entropy_ratio, rel_tol=1e-6), f"Step {i} entropy_ratio"
            else:
                assert False, f"Step {i} entropy is None"

        # Check report.json
        report_path = Path(tmpdir) / run_id / 'report.json'
        assert report_path.exists()
        assert json.loads(report_path.read_text()) == result

        # Check decision_logger called twice (for two steps)
        assert mock_decision_logger.log_decision.call_count == 3

if __name__ == '__main__':
    test_stats_function()
    test_experiment_with_mocks_entropy_failure()
    print('All tests passed')
