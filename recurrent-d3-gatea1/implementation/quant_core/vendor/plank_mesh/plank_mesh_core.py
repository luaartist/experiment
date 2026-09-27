"""Vectorized DynamicFlux state transitions for the Vessel plank mesh.

The computational mesh is three 27 x 27 planes. Model adapters provide a
drive tensor; this module owns only deterministic dynamics and safety state.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import math
from typing import Any

import torch
from torch import Tensor


@dataclass(frozen=True)
class PlankMeshConfig:
    planes: int = 3
    rows: int = 27
    columns: int = 27
    time_step: float = 0.05
    source: float = 0.05
    alpha: tuple[float, ...] = (0.10, 0.10, 0.10)
    delta_mass: float = 0.0
    external_input: float = 0.0
    in_plane_coupling: float = 0.05
    cross_plane_coupling: float = 0.02
    regulator_strength: float = 0.25
    flux_threshold: float = 0.85
    entropy_threshold: float = 0.90
    recovery_flux_threshold: float = 0.65
    recovery_entropy_threshold: float = 0.75
    recovery_periods: int = 3
    state_limit: float = 5.0

    def __post_init__(self) -> None:
        if min(self.planes, self.rows, self.columns) <= 0:
            raise ValueError("Mesh dimensions must be positive")
        if len(self.alpha) != self.planes:
            raise ValueError("alpha must contain one value per plane")
        if self.time_step <= 0:
            raise ValueError("time_step must be positive")
        if self.recovery_periods <= 0:
            raise ValueError("recovery_periods must be positive")
        if self.recovery_flux_threshold >= self.flux_threshold:
            raise ValueError("recovery_flux_threshold must be below flux_threshold")
        if self.recovery_entropy_threshold >= self.entropy_threshold:
            raise ValueError("recovery_entropy_threshold must be below entropy_threshold")

    @property
    def shape(self) -> tuple[int, int, int]:
        return self.planes, self.rows, self.columns

    @property
    def cell_count(self) -> int:
        return self.planes * self.rows * self.columns


@dataclass
class PlankMeshState:
    flux: Tensor
    phase: Tensor
    regulator_active: Tensor
    safe_periods: Tensor
    step: int = 0


@dataclass
class PlankMeshStep:
    state: PlankMeshState
    metrics: dict[str, Any]
    triggered: Tensor
    recovered: Tensor


def initialize_state(
    config: PlankMeshConfig,
    *,
    device: str | torch.device = "cpu",
    dtype: torch.dtype = torch.float32,
    initial_flux: float = 0.0,
) -> PlankMeshState:
    flux = torch.full(config.shape, initial_flux, dtype=dtype, device=device)
    return PlankMeshState(
        flux=flux,
        phase=torch.zeros_like(flux),
        regulator_active=torch.zeros(config.shape, dtype=torch.bool, device=device),
        safe_periods=torch.zeros(config.shape, dtype=torch.int32, device=device),
    )


def _field(value: float | Tensor, state: PlankMeshState, name: str) -> Tensor:
    tensor = torch.as_tensor(value, dtype=state.flux.dtype, device=state.flux.device)
    try:
        return torch.broadcast_to(tensor, state.flux.shape)
    except RuntimeError as error:
        raise ValueError(f"{name} cannot broadcast to {tuple(state.flux.shape)}") from error


def _validate_state(state: PlankMeshState, config: PlankMeshConfig) -> None:
    if tuple(state.flux.shape) != config.shape:
        raise ValueError(f"flux shape must be {config.shape}")
    for name in ("phase", "regulator_active", "safe_periods"):
        if tuple(getattr(state, name).shape) != config.shape:
            raise ValueError(f"{name} shape must be {config.shape}")


def state_checksum(state: PlankMeshState) -> str:
    digest = hashlib.sha256()
    for tensor in (state.flux, state.phase, state.regulator_active, state.safe_periods):
        digest.update(tensor.detach().contiguous().cpu().numpy().tobytes())
    digest.update(str(state.step).encode("ascii"))
    return digest.hexdigest()


def step_plank_mesh(
    state: PlankMeshState,
    config: PlankMeshConfig,
    *,
    model_drive: float | Tensor = 0.0,
    entropy: float | Tensor = 0.0,
    external_drive: float | Tensor = 0.0,
) -> PlankMeshStep:
    """Advance all logical cells in one tensor operation.

    Planes use periodic boundaries. Four in-plane neighbors and two adjacent
    planes contribute Laplacian coupling. Safety uses hysteresis: a regulator
    remains active until both flux and entropy stay below recovery thresholds
    for ``recovery_periods`` consecutive updates.
    """

    _validate_state(state, config)
    model = _field(model_drive, state, "model_drive")
    entropy_field = _field(entropy, state, "entropy")
    external = _field(external_drive, state, "external_drive")

    in_plane_mean = (
        torch.roll(state.flux, 1, dims=1)
        + torch.roll(state.flux, -1, dims=1)
        + torch.roll(state.flux, 1, dims=2)
        + torch.roll(state.flux, -1, dims=2)
    ) * 0.25
    cross_plane_mean = (
        torch.roll(state.flux, 1, dims=0)
        + torch.roll(state.flux, -1, dims=0)
    ) * 0.5

    alpha = torch.tensor(
        config.alpha,
        dtype=state.flux.dtype,
        device=state.flux.device,
    ).view(config.planes, 1, 1)
    regulator = state.regulator_active.to(state.flux.dtype)

    derivative = (
        config.source
        - alpha * state.flux
        + config.delta_mass
        + config.external_input
        + model
        + external
        + config.in_plane_coupling * (in_plane_mean - state.flux)
        + config.cross_plane_coupling * (cross_plane_mean - state.flux)
        - config.regulator_strength * regulator
    )
    proposed_flux = state.flux + config.time_step * derivative
    finite = torch.isfinite(proposed_flux) & torch.isfinite(entropy_field)
    triggered = (
        ~finite
        | (torch.abs(proposed_flux) >= config.flux_threshold)
        | (entropy_field >= config.entropy_threshold)
    )

    active_before_recovery = state.regulator_active | triggered
    safe_now = (
        active_before_recovery
        & finite
        & (torch.abs(proposed_flux) < config.recovery_flux_threshold)
        & (entropy_field < config.recovery_entropy_threshold)
    )
    safe_periods = torch.where(
        safe_now,
        state.safe_periods + 1,
        torch.zeros_like(state.safe_periods),
    )
    recovered = active_before_recovery & (safe_periods >= config.recovery_periods)
    regulator_active = active_before_recovery & ~recovered
    safe_periods = torch.where(recovered, torch.zeros_like(safe_periods), safe_periods)

    next_flux = torch.where(finite, proposed_flux, state.flux)
    next_flux = torch.clamp(next_flux, -config.state_limit, config.state_limit)
    phase_velocity = model + config.cross_plane_coupling * (cross_plane_mean - state.flux)
    next_phase = torch.remainder(
        state.phase + config.time_step * phase_velocity + math.pi,
        2 * math.pi,
    ) - math.pi

    next_state = PlankMeshState(
        flux=next_flux,
        phase=next_phase,
        regulator_active=regulator_active,
        safe_periods=safe_periods,
        step=state.step + 1,
    )
    metrics = {
        "step": next_state.step,
        "cell_count": config.cell_count,
        "mean_flux": float(next_flux.mean().item()),
        "max_abs_flux": float(next_flux.abs().max().item()),
        "mean_entropy": float(entropy_field.mean().item()),
        "triggered_count": int(triggered.sum().item()),
        "recovered_count": int(recovered.sum().item()),
        "active_regulator_count": int(regulator_active.sum().item()),
        "state_checksum": state_checksum(next_state),
    }
    return PlankMeshStep(next_state, metrics, triggered, recovered)


def cell_metric_records(result: PlankMeshStep) -> list[dict[str, Any]]:
    """Create Supabase-ready per-cell telemetry for one checkpoint."""

    state = result.state
    records: list[dict[str, Any]] = []
    flux = state.flux.detach().cpu()
    phase = state.phase.detach().cpu()
    active = state.regulator_active.detach().cpu()
    safe_periods = state.safe_periods.detach().cpu()
    triggered = result.triggered.detach().cpu()
    recovered = result.recovered.detach().cpu()
    for plane in range(flux.shape[0]):
        for row in range(flux.shape[1]):
            for column in range(flux.shape[2]):
                records.append(
                    {
                        "step": state.step,
                        "plane": plane,
                        "row": row,
                        "column": column,
                        "cell_index": plane * flux.shape[1] * flux.shape[2]
                        + row * flux.shape[2]
                        + column,
                        "flux": float(flux[plane, row, column].item()),
                        "phase": float(phase[plane, row, column].item()),
                        "regulator_active": bool(active[plane, row, column].item()),
                        "safe_periods": int(safe_periods[plane, row, column].item()),
                        "triggered": bool(triggered[plane, row, column].item()),
                        "recovered": bool(recovered[plane, row, column].item()),
                    }
                )
    return records