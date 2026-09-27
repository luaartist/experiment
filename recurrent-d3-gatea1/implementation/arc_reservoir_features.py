"""Fixed task/candidate reservoir features for ARC program ranking."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import numpy as np

from arc_operators import _objects
from arc_task_schema import ArcTask, Grid, Program, validate_grid


@dataclass(frozen=True)
class ReservoirConfig:
    reservoir_size: int = 256
    spectral_scale: float = 0.9
    leak: float = 0.35
    input_scale: float = 0.60
    trace_window: int = 32
    observation_lag: int = 0
    normalization: str = "rms"
    seed: int = 1234

    def validate(self) -> None:
        if self.reservoir_size < 1:
            raise ValueError("reservoir_size must be positive")
        if not 0.0 < self.leak <= 1.0:
            raise ValueError("leak must be in (0, 1]")
        if self.trace_window < 1:
            raise ValueError("trace_window must be positive")
        if self.observation_lag < 0:
            raise ValueError("observation_lag must be non-negative")
        if self.normalization not in {"rms", "standard", "none"}:
            raise ValueError("normalization must be rms, standard, or none")


def encode_grid_features(grid: Grid) -> np.ndarray:
    grid = validate_grid(grid)
    arr = np.asarray(grid, dtype=np.float32)
    h, w = arr.shape
    hist = np.bincount(arr.astype(np.int64).ravel(), minlength=10)[:10].astype(np.float32) / max(1, arr.size)
    row_edges = np.abs(np.diff(arr, axis=0)).mean(axis=1) if h > 1 else np.zeros(1, dtype=np.float32)
    col_edges = np.abs(np.diff(arr, axis=1)).mean(axis=0) if w > 1 else np.zeros(1, dtype=np.float32)
    def bins(x: np.ndarray) -> np.ndarray:
        if len(x) == 0:
            return np.zeros(4, dtype=np.float32)
        cuts = np.array_split(x, 4)
        return np.asarray([float(c.mean()) if len(c) else 0.0 for c in cuts], dtype=np.float32)
    objs = _objects(grid)
    sizes = np.asarray([len(o.cells) for o in objs.objects], dtype=np.float32)
    object_features = np.asarray([
        len(objs.objects) / 10.0,
        float(sizes.max(initial=0.0)) / max(1, arr.size),
        float(sizes.sum()) / max(1, arr.size),
        len(sizes) / max(1, h * w),
        float(h) / 30.0,
        float(w) / 30.0,
    ], dtype=np.float32)
    return np.concatenate([
        hist,
        np.asarray([arr.mean() / 10.0, arr.std() / 10.0, h / 30.0, w / 30.0], dtype=np.float32),
        bins(row_edges), bins(col_edges), object_features,
    ]).astype(np.float32)


def initialize_reservoir(config: ReservoirConfig, input_dim: int) -> tuple[np.ndarray, np.ndarray]:
    config.validate()
    rng = np.random.default_rng(config.seed)
    w_in = rng.normal(0.0, 1.0 / np.sqrt(max(1, input_dim)), (config.reservoir_size, input_dim)).astype(np.float32)
    w_res = rng.normal(0.0, 1.0 / np.sqrt(config.reservoir_size), (config.reservoir_size, config.reservoir_size)).astype(np.float32)
    # Scale the recurrent matrix by an estimate of its spectral radius.
    radius = float(np.linalg.norm(w_res, ord=2))
    if radius > 0:
        w_res *= config.spectral_scale / radius
    return w_in, w_res


def update_reservoir(state: np.ndarray, features: np.ndarray, w_in: np.ndarray, w_res: np.ndarray, config: ReservoirConfig) -> np.ndarray:
    drive = config.input_scale * (w_in @ features) + w_res @ state
    state = (1.0 - config.leak) * state + config.leak * np.tanh(drive)
    if config.normalization == "rms":
        state = state * (1.0 / (np.sqrt(np.mean(state * state)) + 1e-8))
    elif config.normalization == "standard":
        state = (state - state.mean()) / (state.std() + 1e-8)
    return state.astype(np.float32)


def _prefix_features(program: Program) -> np.ndarray:
    known = ("objects", "largest", "filter_color", "materialize", "crop", "translate", "rotate90", "rotate180", "rotate270", "reflect_vertical", "reflect_horizontal", "recolor")
    out = np.zeros(len(known) + 3, dtype=np.float32)
    for i, step in enumerate(program.steps[: len(known)]):
        if step.operator in known:
            out[known.index(step.operator)] += 1.0
    out[-3] = len(program.steps) / 10.0
    out[-2] = float(any(s.operator == "filter_color" for s in program.steps))
    out[-1] = float(any(s.operator == "recolor" for s in program.steps))
    return out


def build_reservoir_trace(task: ArcTask, candidate: Program, config: ReservoirConfig) -> dict[str, np.ndarray]:
    config.validate()
    grid_features = np.stack([encode_grid_features(ex.input_grid) for ex in task.train_examples])
    output_features = np.stack([encode_grid_features(ex.output_grid) for ex in task.train_examples])
    residual = np.abs(output_features - grid_features)
    prefix = _prefix_features(candidate)
    sequence = np.stack([
        np.concatenate([grid_features[i], output_features[i], residual[i], prefix]) for i in range(len(task.train_examples))
    ])
    w_in, w_res = initialize_reservoir(config, sequence.shape[1])
    state = np.zeros(config.reservoir_size, dtype=np.float32)
    states = [state.copy()]
    features = []
    for row in sequence:
        features.append(row.copy())
        state = update_reservoir(state, row, w_in, w_res, config)
        states.append(state.copy())
    return {"features": np.stack(features), "states": np.stack(states), "config": np.asarray([config.reservoir_size, config.trace_window, config.observation_lag], dtype=np.float32)}


def extract_lagged_states(trace: dict[str, np.ndarray], observation_lag: int | None = None) -> np.ndarray:
    if observation_lag is None:
        observation_lag = int(trace["config"][2])
    states = trace["states"]
    return np.stack([states[max(0, i - observation_lag)] for i in range(len(states))])
