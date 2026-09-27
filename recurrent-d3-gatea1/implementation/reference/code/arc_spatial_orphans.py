"""ARC-specific spatial orphan detection sidecar.

The cloned VLIW ``detect_orphans.py`` scans source/module reachability. This
module applies the same orphan idea to real 64x64 ARC-AGI-3 observations:
find spatial regions with temporal variance but weak correlation to the recent
729-d reservoir trajectory.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import numpy as np

GRID = 64
MAX_HISTORY = 30


@dataclass(frozen=True)
class OrphanTarget:
    x: int
    y: int
    score: float
    variance: float
    correlation: float
    entropy_proxy: float

    def as_dict(self) -> dict[str, float | int]:
        return {
            "x": int(self.x),
            "y": int(self.y),
            "score": float(self.score),
            "variance": float(self.variance),
            "correlation": float(self.correlation),
            "entropy_proxy": float(self.entropy_proxy),
        }


def frame_to_image(frame) -> np.ndarray:
    """Collapse FrameDataRaw layers to one normalized 64x64 image."""
    if not frame:
        return np.zeros((GRID, GRID), dtype=np.float32)
    image = frame[0].astype(np.float32)
    for layer in frame[1:]:
        image = np.maximum(image, layer.astype(np.float32))
    maximum = float(image.max()) if image.size else 0.0
    if maximum > 0.0:
        image = image / maximum
    return image.reshape(GRID, GRID).astype(np.float32)


# Heading constants for the egocentric 360-degree retina.
UP, DOWN, LEFT, RIGHT = 1, 2, 3, 4


def extract_360_peripherals(
    grid: np.ndarray,
    char_pos: tuple[int, int],
    heading_dir: int = UP,
    radius: int = 4,
) -> dict[str, np.ndarray]:
    """Egocentric receptive field: Front / Rear / Left / Right around a character.

    Pads the grid with edge replication so boundary cells do not clip. The local
    ``(2*radius + 1)`` patch is split into quadrants and re-oriented by heading so
    ``front_cue`` is always ahead of movement, ``rear_cue`` is what was just
    vacated, and the lateral cues are the flanks.
    """
    x, y = int(char_pos[0]), int(char_pos[1])
    h, w = grid.shape[:2]
    x = max(0, min(x, w - 1))
    y = max(0, min(y, h - 1))

    padded = np.pad(grid, radius, mode="edge")
    px, py = x + radius, y + radius
    patch = padded[py - radius: py + radius + 1, px - radius: px + radius + 1]

    c = radius
    north = patch[:c, :]
    south = patch[c + 1:, :]
    west = patch[:, :c]
    east = patch[:, c + 1:]

    # Re-orient the quadrants relative to the movement heading.
    if heading_dir == UP:
        front, back, left, right = north, south, west, east
    elif heading_dir == DOWN:
        front, back, left, right = south, north, east, west
    elif heading_dir == LEFT:
        front, back, left, right = west, east, south, north
    else:  # RIGHT
        front, back, left, right = east, west, north, south

    return {
        "front_cue": front,
        "rear_cue": back,
        "left_cue": left,
        "right_cue": right,
        "local_patch": patch,
    }


def peripheral_energy(cues: dict[str, np.ndarray]) -> dict[str, float]:
    """Mean activation of each egocentric cue (compact drive scalar)."""
    return {
        name: float(np.mean(cues[name]))
        for name in ("front_cue", "rear_cue", "left_cue", "right_cue")
        if name in cues
    }



def find_spatial_orphans(
    frame_history: Sequence[np.ndarray],
    state_history: Sequence[np.ndarray],
    *,
    window: int = MAX_HISTORY,
    max_state_components: int = 16,
) -> OrphanTarget | None:
    """Return the highest-scoring spatial orphan, or ``None`` if insufficient data.

    Score = normalized temporal variance * (1 - maximum absolute correlation)
    against the most variable reservoir coordinates. The variance is an
    entropy-like activity proxy; the correlation penalty identifies activity not
    represented by the current attractor.
    """
    frames = [np.asarray(f, dtype=np.float32).reshape(-1) for f in frame_history[-window:]]
    states = [np.asarray(s, dtype=np.float32).reshape(-1) for s in state_history[-window:]]
    n = min(len(frames), len(states))
    if n < 3 or any(f.size != GRID * GRID for f in frames[-n:]):
        return None
    frame_matrix = np.stack(frames[-n:])
    state_matrix = np.stack(states[-n:])
    if state_matrix.shape[1] == 0:
        return None

    frame_centered = frame_matrix - frame_matrix.mean(axis=0, keepdims=True)
    variance = np.mean(frame_centered * frame_centered, axis=0)
    scale = float(np.max(variance))
    if scale <= 1e-12:
        return None
    variance_norm = np.clip(variance / scale, 0.0, 1.0)

    # Use the most variable state coordinates to keep the per-step detector cheap.
    state_var = np.var(state_matrix, axis=0)
    count = min(max_state_components, state_matrix.shape[1])
    components = np.argsort(state_var)[-count:]
    state_selected = state_matrix[:, components]
    state_centered = state_selected - state_selected.mean(axis=0, keepdims=True)
    frame_norm = np.sqrt(np.sum(frame_centered * frame_centered, axis=0))
    state_norm = np.sqrt(np.sum(state_centered * state_centered, axis=0))
    numerator = frame_centered.T @ state_centered
    denominator = frame_norm[:, None] * state_norm[None, :]
    correlation_matrix = np.divide(
        np.abs(numerator), denominator, out=np.zeros_like(numerator), where=denominator > 1e-12
    )
    max_correlation = np.clip(np.max(correlation_matrix, axis=1), 0.0, 1.0)
    orphan_score = variance_norm * (1.0 - max_correlation)
    index = int(np.argmax(orphan_score))
    score = float(orphan_score[index])
    if score <= 1e-8:
        return None
    return OrphanTarget(
        x=index % GRID,
        y=index // GRID,
        score=score,
        variance=float(variance_norm[index]),
        correlation=float(max_correlation[index]),
        entropy_proxy=float(variance_norm[index]),
    )
