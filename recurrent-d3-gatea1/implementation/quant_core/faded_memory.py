"""Faded memory, side by side: what each fade method keeps and what it gains.

The user's request: "if its probably that the code methods to hope to faded
memory can be put up side by side to examine the differences and if any the
gains and methods and comparisons".

Three fade methods are run over the *same* per-board time series, and each one is
scored the same way — no method gets a kinder metric:

    1. ``raw``                no fade at all: the current board vector
    2. ``reservoir``          the existing ARC reservoir update
                              (``arc_reservoir_features.update_reservoir``)
    3. ``exponential_lane``   the probe's lane vector with an exponential fade
                              (configurable half-life)

For each method, for each fade coefficient where it applies, the report gives:

    * retention: how much of the previous state survives one step (the fade's own
      definition, stated numerically);
    * half_life: steps until half the old signal is gone (or None for raw);
    * self_correlation: autocorrelation of the faded state at lag 1 — how stable
      the memory is across a step;
    * progress_gain: balanced accuracy of a ridge probe predicting the game's
      progress label from the faded state, minus the same probe on ``raw``;
    * is_gain_positive: whether the fade actually helped *on this run*.

Honesty constraints, stated because they matter:
  * one split, small n, per-game episodes → the numbers are *observed on this
    run*, not a benchmark, and the report says so;
  * a negative or zero gain is a real, reportable result — "faded memory helps"
    is a hypothesis this module tests, not an assumption it encodes;
  * balanced accuracy is used (not plain accuracy) because progress labels are
    rare under random play.

Modal-only execution via ``adapters/modal_byte_monitor.py``.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

import numpy as np

from .arc3_features import CHANNEL_DIM
from .ledger import sha256_bytes

FADE_METHODS = ("raw", "reservoir", "exponential_lane")
DEFAULT_FADE_COEFFICIENTS = (0.1, 0.35, 0.6, 0.85)


@dataclass(frozen=True)
class FadeConfig:
    """Host-agnostic fade-comparison settings."""

    coefficients: tuple[float, ...] = DEFAULT_FADE_COEFFICIENTS
    reservoir_size: int = 64
    ridge_alpha: float = 1.0
    val_fraction: float = 0.3
    seed: int = 1234
    out_dir: Path = Path("/out/byte_monitor")
    report_name: str = "fade_report.json"

    def resolve(self) -> "FadeConfig":
        return FadeConfig(
            coefficients=tuple(float(c) for c in self.coefficients),
            reservoir_size=int(self.reservoir_size),
            ridge_alpha=float(self.ridge_alpha),
            val_fraction=float(self.val_fraction),
            seed=int(self.seed),
            out_dir=Path(self.out_dir),
            report_name=str(self.report_name),
        )

    def validate(self) -> None:
        for coefficient in self.coefficients:
            if not 0.0 < coefficient <= 1.0:
                raise ValueError(f"fade coefficient must be in (0, 1], got {coefficient}")
        if not 0.0 < self.val_fraction < 1.0:
            raise ValueError("val_fraction must be in (0, 1)")


@dataclass
class FadeSeries:
    """One method's state trajectory plus the labels it is scored against."""

    method: str
    coefficient: float | None
    states: np.ndarray
    labels: np.ndarray
    retention: float
    half_life: float | None
    extras: dict[str, Any] = field(default_factory=dict)


def _half_life(coefficient: float) -> float:
    """Steps until half the old signal survives: retention**n = 0.5."""
    if coefficient >= 1.0:
        return float("inf")
    return float(np.log(0.5) / np.log(coefficient))


def build_series(
    method: str,
    vectors: np.ndarray,
    lanes: np.ndarray,
    labels: np.ndarray,
    *,
    coefficient: float | None = None,
    reservoir_size: int = 64,
    seed: int = 1234,
) -> FadeSeries:
    """Build one faded state trajectory for the requested method.

    ``vectors`` are the 64-value board channel vectors, ``lanes`` the five board
    lanes from the TPH probe, ``labels`` the progress labels. All three are
    aligned by board event.
    """
    vectors = np.asarray(vectors, dtype=np.float64)
    lanes = np.asarray(lanes, dtype=np.float64)
    labels = np.asarray(labels, dtype=np.int64)
    if vectors.shape[0] != labels.shape[0] or lanes.shape[0] != labels.shape[0]:
        raise ValueError("vectors, lanes and labels must be aligned by event")

    if method == "raw":
        return FadeSeries(
            method=method,
            coefficient=None,
            states=vectors.copy(),
            labels=labels,
            retention=1.0,
            half_life=None,
            extras={"columns": int(vectors.shape[1])},
        )

    if method == "exponential_lane":
        if coefficient is None:
            raise ValueError("exponential_lane requires a coefficient")
        states = np.zeros_like(lanes)
        memory = np.zeros(lanes.shape[1], dtype=np.float64)
        for index in range(lanes.shape[0]):
            memory = coefficient * memory + (1.0 - coefficient) * lanes[index]
            states[index] = memory
        return FadeSeries(
            method=method,
            coefficient=float(coefficient),
            states=states,
            labels=labels,
            retention=float(coefficient),
            half_life=_half_life(float(coefficient)),
            extras={"columns": int(lanes.shape[1])},
        )

    if method == "reservoir":
        from arc_reservoir_features import (
            ReservoirConfig,
            initialize_reservoir,
            update_reservoir,
        )

        # The reservoir needs a leak value; the coefficient selects it, and the
        # reservoir's own input/spectral scaling is left exactly as the ARC code
        # defines it (no re-tuning here).
        leak = float(coefficient) if coefficient is not None else 0.35
        reservoir_config = ReservoirConfig(
            reservoir_size=int(reservoir_size), leak=leak, seed=int(seed)
        )
        w_in, w_res = initialize_reservoir(reservoir_config, vectors.shape[1])
        state = np.zeros(int(reservoir_size), dtype=np.float64)
        states = np.zeros((vectors.shape[0], int(reservoir_size)), dtype=np.float64)
        for index in range(vectors.shape[0]):
            state = update_reservoir(state, vectors[index], w_in, w_res, reservoir_config)
            states[index] = state
        return FadeSeries(
            method=method,
            coefficient=leak,
            states=states,
            labels=labels,
            retention=1.0 - leak,
            half_life=_half_life(max(1e-6, 1.0 - leak)),
            extras={"columns": int(reservoir_size), "leak": leak},
        )

    raise ValueError(f"unknown fade method {method!r}; expected one of {FADE_METHODS}")


def _balanced_accuracy(states: np.ndarray, labels: np.ndarray, config: FadeConfig) -> float | None:
    """Balanced accuracy of a ridge probe on the faded state; None if degenerate.

    A single deterministic split, ridge regression thresholded at 0.5. Deliberately
    simple: the point is a like-for-like comparison between fade methods, not a
    well-tuned classifier that would flatter one of them.
    """
    if states.shape[0] < 4 or np.unique(labels).size < 2:
        return None
    rng = np.random.default_rng(config.seed)
    order = rng.permutation(states.shape[0])
    split = max(1, int((1.0 - config.val_fraction) * states.shape[0]))
    split = min(split, states.shape[0] - 1)
    train, val = order[:split], order[split:]
    if np.unique(labels[train]).size < 2 or np.unique(labels[val]).size < 2:
        return None

    from sklearn.linear_model import Ridge  # lazy: heavy import

    model = Ridge(alpha=config.ridge_alpha)
    model.fit(states[train], labels[train].astype(np.float64))
    predictions = (model.predict(states[val]) >= 0.5).astype(np.int64)
    truth = labels[val]
    positives = truth == 1
    negatives = truth == 0
    if not positives.any() or not negatives.any():
        return None
    tpr = float(np.mean(predictions[positives] == 1))
    tnr = float(np.mean(predictions[negatives] == 0))
    return 0.5 * (tpr + tnr)


def _self_correlation(states: np.ndarray) -> float | None:
    """Lag-1 autocorrelation of the state trajectory, averaged over columns."""
    if states.shape[0] < 3:
        return None
    current = states[:-1]
    following = states[1:]
    correlations = []
    for column in range(states.shape[1]):
        a = current[:, column]
        b = following[:, column]
        if float(np.std(a)) == 0.0 or float(np.std(b)) == 0.0:
            continue
        correlations.append(float(np.corrcoef(a, b)[0, 1]))
    if not correlations:
        return None
    return float(np.mean(correlations))


def compare_fades(
    vectors: np.ndarray,
    lanes: np.ndarray,
    labels: np.ndarray,
    config: FadeConfig,
) -> dict[str, Any]:
    """Run every fade method over the same series and report the differences."""
    config = config.resolve()
    config.validate()
    rows: list[dict[str, Any]] = []
    raw_score: float | None = None

    for method in FADE_METHODS:
        coefficients: Sequence[float | None]
        if method == "raw":
            coefficients = (None,)
        else:
            coefficients = config.coefficients
        for coefficient in coefficients:
            series = build_series(
                method,
                vectors,
                lanes,
                labels,
                coefficient=coefficient,
                reservoir_size=config.reservoir_size,
                seed=config.seed,
            )
            score = _balanced_accuracy(series.states, labels, config)
            if method == "raw":
                raw_score = score
            rows.append(
                {
                    "method": method,
                    "coefficient": series.coefficient,
                    "retention": round(series.retention, 6),
                    "half_life_steps": (
                        None
                        if series.half_life is None
                        else round(series.half_life, 4)
                        if np.isfinite(series.half_life)
                        else "infinite"
                    ),
                    "columns": int(series.states.shape[1]),
                    "self_correlation_lag1": (
                        None
                        if _self_correlation(series.states) is None
                        else round(_self_correlation(series.states), 6)
                    ),
                    "state_digest": sha256_bytes(np.ascontiguousarray(series.states).tobytes()),
                    "balanced_accuracy": None if score is None else round(score, 6),
                    "gain_vs_raw": (
                        None
                        if method == "raw"
                        else None
                        if score is None or raw_score is None
                        else round(score - raw_score, 6)
                    ),
                    "is_gain_positive": (
                        None
                        if method == "raw"
                        else None
                        if score is None or raw_score is None
                        else bool(score > raw_score)
                    ),
                }
            )

    positive = [row for row in rows if row.get("is_gain_positive")]
    return {
        "status": "completed",
        "events": int(np.asarray(labels).shape[0]),
        "positive_labels": int(np.count_nonzero(np.asarray(labels) == 1)),
        "raw_balanced_accuracy": None if raw_score is None else round(raw_score, 6),
        "methods": rows,
        "fades_beating_raw": len(positive),
        "best_row": (
            max(positive, key=lambda row: row["gain_vs_raw"]) if positive else None
        ),
        "claim": (
            "one split, single seed, small n: these are observed numbers on this run, "
            "not a benchmark. A zero or negative gain is a valid result and is reported "
            "as such. No fade method is preferred by construction."
        ),
    }


def build_fade_report(
    vectors: np.ndarray,
    lanes: np.ndarray,
    labels: np.ndarray,
    config: FadeConfig,
) -> dict[str, Any]:
    """Compare the fades and write the report."""
    config = config.resolve()
    report = compare_fades(vectors, lanes, labels, config)
    out_path = Path(config.out_dir) / config.report_name
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    return report


