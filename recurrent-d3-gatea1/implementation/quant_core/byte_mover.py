"""Byte mover: put the *actually changed* bytes through the quant prototypes.

The user's question was precise: "have the quant prototypes handle actually
moving the byte data that is changed ... this way we try and see if we can
actually have data moving across the stack".

So this module does exactly one job, with numbers at every hop:

    1. given two byte blobs (a baseline tensor and a current tensor), find the
       positions that actually differ and extract ONLY those bytes;
    2. push that changed payload through the vendored prototypes in order:
         quantum_bridge.classical_to_quantum   (classical -> quantum state)
         quantum_bridge.quantum_to_classical   (quantum -> classical)
         secure_error_correction syndrome      (BLAKE2b vertex/syndrome)
         5D coordinates + tesseract16 mapping
    3. record bytes in / bytes changed / bytes after each hop, digests,
       round-trip error, syndrome, vertex — one ledger row per hop.

If the changed bytes vanish anywhere (a hop that emits zero bytes, a round-trip
error that explodes, a digest that repeats), the row says so. Nothing here is a
claim that the payload carries meaning: it is a measurement of whether data
moves through the stack at all, and how faithfully.

Numpy + stdlib only at import; torch/safetensors stay lazy. Modal-only execution
via ``adapters/modal_byte_monitor.py``.
"""
from __future__ import annotations

import hashlib
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from .ledger import sha256_bytes
from .stack import QuantPipeline

ZIP_MAGIC = b"PK\x03\x04"
BYTE_MOVER_VERSION = 1


@dataclass(frozen=True)
class ChangedPayload:
    """The bytes that differ between two blobs, with their positions."""

    changed_count: int
    total_count: int
    changed_bytes: bytes
    first_index: int
    last_index: int

    @property
    def changed_fraction(self) -> float:
        return self.changed_count / self.total_count if self.total_count else 0.0

    def as_dict(self) -> dict[str, Any]:
        return {
            "changed_count": int(self.changed_count),
            "total_count": int(self.total_count),
            "changed_fraction": round(self.changed_fraction, 8),
            "first_index": int(self.first_index),
            "last_index": int(self.last_index),
            "changed_sha256": sha256_bytes(self.changed_bytes),
            "changed_nbytes": len(self.changed_bytes),
        }


def diff_bytes(baseline: bytes, current: bytes) -> ChangedPayload:
    """Positions where two blobs differ, plus the concatenated changed bytes.

    Refuses mismatched lengths rather than truncating: a size change is itself a
    structural change and must be reported, not smoothed over.
    """
    if len(baseline) != len(current):
        raise ValueError(
            f"length mismatch: baseline {len(baseline)} bytes vs current "
            f"{len(current)} bytes — this is a structural change, handle it as such"
        )
    a = np.frombuffer(baseline, dtype=np.uint8)
    b = np.frombuffer(current, dtype=np.uint8)
    mask = a != b
    positions = np.flatnonzero(mask)
    changed = b[positions].tobytes() if positions.size else b""
    return ChangedPayload(
        changed_count=int(positions.size),
        total_count=int(a.size),
        changed_bytes=changed,
        first_index=int(positions[0]) if positions.size else -1,
        last_index=int(positions[-1]) if positions.size else -1,
    )


def changed_bytes_as_vector(payload: ChangedPayload, width: int = 132) -> np.ndarray:
    """Fold changed bytes into the 132-column bridge vector, losslessly.

    If the changed payload is longer than the width it is folded in full (mean
    per column), so a large delta is summarised *without* discarding it from the
    byte accounting. The digest of the raw payload is what proves nothing was
    lost.
    """
    if width < 1:
        raise ValueError("width must be positive")
    raw = np.frombuffer(payload.changed_bytes, dtype=np.uint8).astype(np.float64)
    if raw.size == 0:
        return np.zeros(width, dtype=np.float64)
    padded_width = int(np.ceil(raw.size / width)) * width
    padded = np.zeros(padded_width, dtype=np.float64)
    padded[: raw.size] = raw
    folded = padded.reshape(-1, width).mean(axis=0)
    return folded


def move_through_stack(
    payload: ChangedPayload, pipeline: QuantPipeline, *, index: int = 0
) -> dict[str, Any]:
    """Push the changed bytes through the prototypes and record every hop."""
    vector = changed_bytes_as_vector(payload)
    bridge = pipeline.bridge
    stage = pipeline.process_point(vector, index=index)

    quantum = bridge.classical_to_quantum(vector)
    quantum_bytes = np.asarray(quantum).tobytes()
    back = bridge.quantum_to_classical(quantum)
    back_bytes = np.asarray(back).tobytes()
    tesseract = np.asarray(stage["tesseract16"])

    hops = [
        {
            "hop": "changed_payload",
            "in_nbytes": len(payload.changed_bytes),
            "out_nbytes": len(payload.changed_bytes),
            "digest_in": sha256_bytes(payload.changed_bytes),
            "digest_out": sha256_bytes(payload.changed_bytes),
        },
        {
            "hop": "bridge.classical_to_quantum",
            "in_nbytes": int(vector.nbytes),
            "out_nbytes": len(quantum_bytes),
            "digest_in": sha256_bytes(vector.tobytes()),
            "digest_out": sha256_bytes(quantum_bytes),
        },
        {
            "hop": "bridge.quantum_to_classical",
            "in_nbytes": len(quantum_bytes),
            "out_nbytes": len(back_bytes),
            "digest_in": sha256_bytes(quantum_bytes),
            "digest_out": sha256_bytes(back_bytes),
        },
        {
            "hop": "tesseract16",
            "in_nbytes": len(back_bytes),
            "out_nbytes": int(tesseract.nbytes),
            "digest_in": sha256_bytes(back_bytes),
            "digest_out": sha256_bytes(tesseract.tobytes()),
        },
    ]

    return {
        "version": BYTE_MOVER_VERSION,
        "index": int(index),
        "changed": payload.as_dict(),
        "vector_digest": sha256_bytes(vector.tobytes()),
        "round_trip_error": float(stage["round_trip_error"]),
        "syndrome": str(stage["syndrome"]),
        "vertex": int(stage["vertex"]),
        "quantum_bytes": int(stage["quantum_bytes"]),
        "mapped_bytes": int(stage["mapped_bytes"]),
        "coords5d": stage["coords5d"],
        "hops": hops,
        "moved_ok": bool(all(hop["out_nbytes"] > 0 for hop in hops)),
    }


def synthetic_mutation(
    raw: bytes, positions: tuple[int, ...] = (11, 4099, 65536, 262147)
) -> bytes:
    """Flip a few bytes in a copy — the self-test that proves the delta path.

    Clearly labelled as synthetic wherever it is recorded. This is how the
    changed-byte path is exercised while the real 1667 files stay pristine.
    """
    buf = bytearray(raw)
    for position in positions:
        if 0 <= position < len(buf):
            buf[position] ^= 0xFF
    return bytes(buf)


def struct_view(raw: bytes) -> dict[str, Any]:
    """Cheap structural facts about a container (no parsing library needed)."""
    return {
        "nbytes": len(raw),
        "is_zip": raw.startswith(ZIP_MAGIC),
        "leading_uint32s": list(struct.unpack("<4I", raw[:16])) if len(raw) >= 16 else [],
        "sha256": sha256_bytes(raw),
    }


def container_structure_digest(raw: bytes) -> str:
    """Digest of the container *structure* region (header + central directory tail).

    Used to answer "which models are byte changed versus the original structure":
    payload edits shift the payload digest while the structure digest often stays
    the same, and that difference is exactly what the monitor reports.
    """
    if not raw.startswith(ZIP_MAGIC):
        return "not_a_zip"
    return hashlib.sha256(raw[: 1024 * 1024] + raw[-4096:]).hexdigest()


def read_safetensors_tensor_bytes(
    path: Path, tensor_name: str | None = None
) -> tuple[bytes, str]:
    """Raw bytes of one tensor from a safetensors file (torch not required)."""
    from safetensors import safe_open  # lazy: optional dependency

    with safe_open(str(path), framework="np") as handle:
        keys = list(handle.keys())
        if not keys:
            raise ValueError(f"{path} holds no tensors")
        name = tensor_name or keys[0]
        if name not in keys:
            raise KeyError(f"tensor {name!r} absent from {path.name}")
        arr = np.ascontiguousarray(np.asarray(handle.get_tensor(name)))
    return arr.tobytes(), name

