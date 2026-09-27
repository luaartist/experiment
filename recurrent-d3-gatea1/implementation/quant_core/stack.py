"""Assembled prototype pipeline — angle encode -> tesseract/BLAKE syndrome -> 5D.

The chain follows the external research mail
``ALL_AGENTS_MORPHED_BLAKE_QUANTUM_HANDOFF_20250609_013000.md`` (quoted in the
project notes): angle encoding, BLAKE2b syndromes through the tesseract, then
hash-derived 5D coordinates. This wrapper owns the sequencing; the vendored
modules own the primitives. No network, numpy/stdlib only.
"""
from __future__ import annotations

import hashlib
from typing import Any

import numpy as np

from .vendor.quant_prototypes import SecureErrorCorrectionPrototype, calculate_5d_coordinates_static


def _normalize(values: np.ndarray) -> np.ndarray:
    """Same normalization the bridge applies internally ([-1, 1])."""
    low, high = float(values.min()), float(values.max())
    if high > low:
        return 2.0 * (values - low) / (high - low) - 1.0
    return np.zeros_like(values)


class QuantPipeline:
    """One node's prototype stack (the app-level object; host-agnostic)."""

    def __init__(self, node_id: str, dimensions: int = 5, seed: int = 1234, secret_key: str | None = None) -> None:
        self.node_id = str(node_id)
        self.dimensions = int(dimensions)
        self.seed = int(seed)
        self._qec = SecureErrorCorrectionPrototype(node_id=self.node_id, secret_key=secret_key, dimensions=self.dimensions)

    # -- lifecycle -----------------------------------------------------------
    def initialize(self) -> bool:
        return bool(self._qec.initialize())

    def verify(self) -> dict[str, Any]:
        return {
            "initialized": bool(self._qec.initialized),
            "bridge": bool(self._qec.quantum_bridge.verify_integrity()),
            "tesseract": bool(self._qec.tesseract.verify_integrity()),
            "syndrome_table": len(self._qec.syndrome_table),
        }

    @property
    def bridge(self):
        return self._qec.quantum_bridge

    @property
    def tesseract(self):
        return self._qec.tesseract

    # -- one point through the stack ----------------------------------------
    def process_point(self, vector: np.ndarray, index: int = 0) -> dict[str, Any]:
        vec = np.asarray(vector, dtype=np.float64).ravel()
        if vec.size == 0:
            raise ValueError("empty point")
        # The 5D coordinate helper draws one "quantum randomness" value per call.
        # Seed per point so the run is reproducible; recorded in the report.
        np.random.seed(self.seed + int(index))
        quantum = self.bridge.classical_to_quantum(vec)
        normalized = self.bridge.quantum_to_classical(quantum)
        round_trip_error = float(np.max(np.abs(normalized - _normalize(vec))))
        mapped = np.asarray(self.tesseract.map_to_tesseract(np.asarray(np.real(quantum), dtype=np.float64)), dtype=np.float64)
        coords = calculate_5d_coordinates_static(tuple(float(v) for v in vec))
        x, y, z, gravity, spatial, vertex = (float(coords[0]), float(coords[1]), float(coords[2]), float(coords[3]), float(coords[4]), int(coords[5]))
        syndrome = str(self._qec._compute_simple_syndrome(vertex))
        quantum_bytes = quantum.tobytes()
        return {
            "index": int(index),
            "input_bytes": int(vec.nbytes),
            "input_digest": hashlib.sha256(vec.tobytes()).hexdigest(),
            "quantum_bytes": len(quantum_bytes),
            "quantum_digest": hashlib.sha256(quantum_bytes).hexdigest(),
            "mapped_bytes": int(mapped.nbytes),
            "tesseract16": mapped,
            "round_trip_error": round_trip_error,
            "vertex": vertex,
            "syndrome": syndrome,
            "coords5d": {"x": x, "y": y, "z": z, "gravity": gravity, "spatial": spatial},
        }
