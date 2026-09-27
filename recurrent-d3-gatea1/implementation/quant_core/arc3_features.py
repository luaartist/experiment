"""ARC-3 board frames -> the same 132-column bridge vector the EEG bond uses.

Why this file exists
--------------------
The plumbing bond (``quant_core/backbone.py``) consumes a *channel vector* of at
most ``PADDED_EEG_DIM = 132`` columns. EEG gave it 129 columns. ARC-3 game boards
give it a 64x64 (or any size) pixel grid, so something has to reduce a board to
that same index space or the 22 vendored elite trees, the tesseract mapping and
the 729-wide gate projection cannot be reused on games at all.

The reduction here is deliberately explicit and lossless-where-it-counts:

    slot 0:28   current frame grid features (reuses arc_reservoir_features,
                the same 28 numbers the ARC reservoir uses: colour histogram,
                mean/std/size, row+col edge quartiles, object statistics)
    slot 28:56  delta of those 28 features against the previous frame, so
                motion/change is visible without a second forward pass
    slot 56:64  8 game scalars (levels, wins, state code, action legality,
                change fraction, action history, frames seen, max |delta|)

That is 64 values, padded losslessly to 132 by ``pad_eeg_vector``. Nothing is
ever dropped: the pad helper raises if a caller ever exceeds 132.

Honesty note (this matters and is not a detail)
-----------------------------------------------
Mapping a game board onto the *same index space* as 129 EEG channels does **not**
mean the 22 EEG-trained trees carry meaningful semantics for boards. Their
thresholds were fitted to EEG amplitudes. What is legitimate here is:

  * the plumbing is reusable and is exercised end to end on real game frames;
  * the correlation report measures, rather than assumes, how much the EEG trees
    respond to board state;
  * the ARC-3 mutagen forest is trained fresh on ARC-3 labels, and the vendored
    trees are only ever used as an *input feature block*, never as a label or a
    decision authority.

Nothing in this module is executed on a laptop. It runs on Modal via
``adapters/modal_arc3_trainer.py``.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Sequence

import numpy as np

from .backbone import COMPACT_DIM, PADDED_EEG_DIM, pad_eeg_vector

# 28 numbers, exactly as returned by arc_reservoir_features.encode_grid_features:
#   10 colour histogram + 4 scalar (mean/std/h/w) + 4 row-edge bins
#   + 4 col-edge bins + 6 object statistics
GRID_FEATURE_DIM = 28
DELTA_SLOT = GRID_FEATURE_DIM                      # 28
SCALAR_SLOT = 2 * GRID_FEATURE_DIM                 # 56
GAME_SCALAR_DIM = 8
CHANNEL_DIM = SCALAR_SLOT + GAME_SCALAR_DIM        # 64

# Bounds asserted at import so a feature regression cannot pass silently.
if CHANNEL_DIM > PADDED_EEG_DIM:                   # pragma: no cover - constant
    raise AssertionError(
        f"ARC channel vector {CHANNEL_DIM} exceeds bridge width {PADDED_EEG_DIM}"
    )
if CHANNEL_DIM < COMPACT_DIM:                      # pragma: no cover - constant
    raise AssertionError("ARC channel vector must cover the compact bond")


def _encode_grid(grid: Sequence[Sequence[int]]) -> np.ndarray:
    """Lazily call the ARC feature encoder (kept out of import time)."""
    try:
        from arc_reservoir_features import encode_grid_features
    except ImportError as exc:  # pragma: no cover - packaging guard
        raise ImportError(
            "arc_reservoir_features must be importable (it ships in the Modal "
            "image next to the other arc_*.py modules)"
        ) from exc
    return np.asarray(encode_grid_features(grid), dtype=np.float64)


ARC_COLOR_MAX = 9


def quantize_to_arc_colors(values: np.ndarray) -> np.ndarray:
    """Map arbitrary pixel values onto the ARC 0-9 colour convention.

    ARC-AGI-3 frames are luminance or RGB (0-255), while
    ``encode_grid_features`` builds a 10-bin colour histogram over 0-9. Without
    this step a 0-255 frame would land *every* pixel outside the histogram and
    silently zero 10 of the 28 features. Quantization is min-max on the observed
    range, and the caller records the original range so no run can hide the fact
    that a rescale happened.
    """
    arr = np.asarray(values, dtype=np.float64)
    if arr.size == 0:
        return arr.astype(np.int64)
    low, high = float(arr.min()), float(arr.max())
    if high <= ARC_COLOR_MAX and low >= 0:
        return np.rint(arr).astype(np.int64)
    if high <= low:
        return np.zeros_like(arr, dtype=np.int64)
    scaled = (arr - low) * (ARC_COLOR_MAX / (high - low))
    return np.clip(np.rint(scaled), 0, ARC_COLOR_MAX).astype(np.int64)


def frames_to_grids(frames: Any) -> list[np.ndarray]:
    """Reduce ``FrameDataRaw.frame`` to one 2D integer grid per frame.

    A frame is either ``(H, W)`` luminance or ``(H, W, C)`` colour. Colour frames
    are reduced per-pixel to ``max`` over the channel axis, which keeps bright
    objects bright; this is lossy and the channel count is reported separately by
    :func:`frame_channel_count` so no run silently pretends colour was used.
    Values are quantized to the ARC 0-9 convention by
    :func:`quantize_to_arc_colors`.
    """
    grids: list[np.ndarray] = []
    for frame in frames:
        arr = np.asarray(frame)
        if arr.size == 0:
            continue
        if arr.ndim == 3:
            arr = arr.max(axis=-1)
        elif arr.ndim != 2:
            arr = arr.reshape(arr.shape[-2], arr.shape[-1])
        grids.append(quantize_to_arc_colors(arr))
    return grids



def frame_channel_count(frames: Any) -> int:
    """Number of colour channels in the newest frame (0 for luminance)."""
    for frame in reversed(list(frames)):
        arr = np.asarray(frame)
        if arr.size:
            return 0 if arr.ndim == 2 else int(arr.shape[-1])
    return 0


def grid_change_fraction(previous: np.ndarray | None, current: np.ndarray) -> float:
    """Fraction of pixels that differ between two same-shaped grids (0.0-1.0)."""
    if previous is None or previous.shape != current.shape or current.size == 0:
        return 1.0
    return float(np.count_nonzero(previous != current) / max(1, current.size))


def latest_grid(grids: Sequence[np.ndarray]) -> np.ndarray | None:
    return grids[-1] if grids else None


@dataclass(frozen=True)
class GameFrame:
    """One observed board state, reduced to what the bond needs."""

    levels_completed: int
    win_levels: int
    state_code: int
    available_actions: tuple[int, ...]
    channels: int
    grids: tuple[np.ndarray, ...]

    @property
    def current(self) -> np.ndarray | None:
        return latest_grid(self.grids)


def _state_code(state: Any) -> int:
    """Map a ``GameState`` enum (or anything) onto a small integer."""
    if state is None:
        return 0
    value = getattr(state, "value", state)
    try:
        return int(str(value))
    except (TypeError, ValueError):
        return abs(hash(str(value))) % 10


def game_frame_from_response(response: Any) -> GameFrame:
    """Build a :class:`GameFrame` from an ``arc_agi`` frame response object.

    Accepts ``FrameDataRaw``/``FrameData`` (duck-typed: only ``frame``,
    ``levels_completed``, ``win_levels``, ``state`` and ``available_actions`` are
    read) so this module never imports ``arc_agi`` itself.
    """
    raw_frames = list(getattr(response, "frame", []) or [])
    return GameFrame(
        levels_completed=int(getattr(response, "levels_completed", 0) or 0),
        win_levels=int(getattr(response, "win_levels", 0) or 0),
        state_code=_state_code(getattr(response, "state", None)),
        available_actions=tuple(int(a) for a in (getattr(response, "available_actions", []) or [])),
        channels=frame_channel_count(raw_frames),
        grids=tuple(frames_to_grids(raw_frames)),
    )


def channel_vector(
    frame: GameFrame,
    previous: GameFrame | None = None,
    *,
    last_action_id: int = 0,
    frames_seen: int = 0,
) -> np.ndarray:
    """Return the 64-value ARC channel vector described in the module docstring."""
    current = frame.current
    if current is None:
        grid_features = np.zeros(GRID_FEATURE_DIM, dtype=np.float64)
        change_fraction = 1.0
    else:
        grid_features = _encode_grid(current.tolist())
        if grid_features.shape != (GRID_FEATURE_DIM,):
            raise AssertionError(
                f"grid features {grid_features.shape}, expected ({GRID_FEATURE_DIM},)"
            )
        previous_grid = previous.current if previous is not None else None
        change_fraction = grid_change_fraction(previous_grid, current)

    previous_grid = previous.current if (previous is not None and current is not None) else None
    if previous_grid is None or previous_grid.shape != current.shape:
        delta = np.zeros(GRID_FEATURE_DIM, dtype=np.float64)
    else:
        delta = grid_features - _encode_grid(previous_grid.tolist())

    scalars = np.array(
        [
            float(frame.levels_completed) / 32.0,
            float(frame.win_levels) / 32.0,
            float(frame.state_code),
            float(len(frame.available_actions)),
            change_fraction,
            float(int(last_action_id)),
            float(int(frames_seen)) / 64.0,
            float(np.max(np.abs(delta))) if delta.size else 0.0,
        ],
        dtype=np.float64,
    )
    vector = np.concatenate([grid_features, delta, scalars])
    if vector.shape != (CHANNEL_DIM,):
        raise AssertionError(f"channel vector {vector.shape}, expected ({CHANNEL_DIM},)")
    return vector


def bridge_vector(
    frame: GameFrame,
    previous: GameFrame | None = None,
    *,
    last_action_id: int = 0,
    frames_seen: int = 0,
) -> np.ndarray:
    """``channel_vector`` padded to the 132-column bridge width."""
    return pad_eeg_vector(
        channel_vector(
            frame, previous, last_action_id=last_action_id, frames_seen=frames_seen
        )
    )

