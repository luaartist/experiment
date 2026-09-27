"""Load the stored evolution sample points (the trajectory used before).

Source artifact (quoted verbatim, external project):
``MuonAnomalyStudy/729_FLAVOR_MATHEMATICAL_PROFILES/complete_evolution/evolution_data.json``
— frames=1000, substeps=5, total_points=5000, 22 consciousness markers
``(frame, g_value, stability, structure)`` plus ranges and a dominant period.

The original capture script (``5D_COMPLETE_EVOLUTION_CAPTURE.py``) sampled
``sample_points = 100`` rows with ``np.linspace`` for the visualisation. This
loader reproduces that sampling from the stored markers deterministically
(no RNG), and exposes the raw markers for provenance.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

STRUCTURE_CODES = {"collapsed": 0, "transitioning": 1, "double_helix": 2, "triple_helix": 3}


def load_markers(path: Path) -> tuple[list[dict], dict]:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    markers = raw.get("consciousness_markers")
    if not isinstance(markers, list) or not markers:
        raise ValueError(f"{path} has no consciousness_markers")
    meta = {
        "timestamp": raw.get("timestamp"),
        "frames": raw.get("frames"),
        "substeps": raw.get("substeps"),
        "total_points": raw.get("total_points"),
        "dominant_period": raw.get("dominant_period"),
        "structure_distribution": raw.get("structure_distribution"),
    }
    return markers, meta


def markers_to_matrix(markers: list[dict]) -> np.ndarray:
    rows = []
    for marker in sorted(markers, key=lambda m: float(m["frame"])):
        rows.append(
            [
                float(marker["frame"]),
                float(marker["g_value"]),
                float(marker["stability"]),
                float(STRUCTURE_CODES.get(str(marker.get("structure")), -1)),
            ]
        )
    return np.asarray(rows, dtype=np.float64)


def sample_points(path: Path, n: int = 100) -> np.ndarray:
    """Reproduce the original linspace sampling of the stored trajectory."""
    markers, _meta = load_markers(path)
    matrix = markers_to_matrix(markers)
    if n <= 0 or n > len(matrix):
        return matrix
    positions = np.linspace(0.0, len(matrix) - 1.0, n)
    sampled = np.stack([np.interp(positions, np.arange(len(matrix), dtype=np.float64), matrix[:, col]) for col in range(matrix.shape[1])], axis=1)
    return sampled


def load_points(path: Path, n: int = 100) -> dict:
    markers, meta = load_markers(path)
    return {
        "markers": markers,
        "matrix": markers_to_matrix(markers),
        "sampled": sample_points(path, n),
        "meta": meta,
        "structure_codes": dict(STRUCTURE_CODES),
    }
