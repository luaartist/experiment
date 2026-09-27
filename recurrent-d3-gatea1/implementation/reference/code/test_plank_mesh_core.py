import torch

from backend.internal.cloud.plank_mesh_core import (
    PlankMeshConfig,
    PlankMeshState,
    cell_metric_records,
    initialize_state,
    step_plank_mesh,
)
from backend.internal.cloud.plank_mesh_models import (
    DEFAULT_GATE_SPECS,
    QuantumMeshGateProjection,
)


def test_default_mesh_has_2187_vectorized_cells() -> None:
    config = PlankMeshConfig()
    state = initialize_state(config)

    result = step_plank_mesh(state, config)

    assert result.state.flux.shape == (3, 27, 27)
    assert result.metrics["cell_count"] == 2187
    assert result.metrics["triggered_count"] == 0
    assert len(result.metrics["state_checksum"]) == 64


def test_model_drive_triggers_only_target_cell() -> None:
    config = PlankMeshConfig(source=0.0, time_step=1.0)
    state = initialize_state(config)
    drive = torch.zeros(config.shape)
    drive[1, 13, 13] = 1.0

    result = step_plank_mesh(state, config, model_drive=drive)

    assert result.metrics["triggered_count"] == 1
    assert result.state.regulator_active[1, 13, 13]
    assert not result.state.regulator_active[0, 13, 13]


def test_regulator_requires_sustained_safe_recovery() -> None:
    config = PlankMeshConfig(
        source=0.0,
        alpha=(0.0, 0.0, 0.0),
        regulator_strength=0.0,
        recovery_periods=2,
    )
    state = initialize_state(config, initial_flux=0.1)
    active = state.regulator_active.clone()
    active[0, 0, 0] = True
    state = PlankMeshState(state.flux, state.phase, active, state.safe_periods)

    first = step_plank_mesh(state, config)
    second = step_plank_mesh(first.state, config)

    assert first.state.regulator_active[0, 0, 0]
    assert first.state.safe_periods[0, 0, 0] == 1
    assert not second.state.regulator_active[0, 0, 0]
    assert second.recovered[0, 0, 0]


def test_cell_records_cover_every_coordinate_once() -> None:
    config = PlankMeshConfig()
    result = step_plank_mesh(initialize_state(config), config)

    records = cell_metric_records(result)

    assert len(records) == config.cell_count
    assert records[0]["cell_index"] == 0
    assert records[-1]["cell_index"] == config.cell_count - 1
    assert records[-1]["plane"] == 2
    assert records[-1]["row"] == 26
    assert records[-1]["column"] == 26


def test_quantum_mesh_gate_projection_drives_all_three_planes() -> None:
    weights = torch.zeros((3, 729, 8))
    biases = torch.zeros((3, 729))
    weights[0, :, 0] = 1.0
    weights[1, :, 1] = 2.0
    weights[2, :, 2] = 3.0
    adapter = QuantumMeshGateProjection(weights, biases, model_digest="test")
    latent = torch.zeros((3, 8))
    latent[0, 0] = 0.1
    latent[1, 1] = 0.1
    latent[2, 2] = 0.1

    drive = adapter.project(latent)

    assert drive.shape == (3, 27, 27)
    assert torch.allclose(drive[0], torch.tanh(torch.tensor(0.1)))
    assert torch.allclose(drive[1], torch.tanh(torch.tensor(0.2)))
    assert torch.allclose(drive[2], torch.tanh(torch.tensor(0.3)))
    assert adapter.manifest()["authoritative_full_inference"] is False


def test_gate_specs_match_quantum_mesh_index_convention() -> None:
    assert [spec.weight_key for spec in DEFAULT_GATE_SPECS] == [
        "instance.0.variant.0.layer.0.gate.weight",
        "instance.0.variant.1.layer.2.gate.weight",
        "instance.0.variant.2.layer.4.gate.weight",
    ]