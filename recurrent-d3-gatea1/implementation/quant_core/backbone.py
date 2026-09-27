"""Feature-bond chain: vector -> elite trees -> tesseract/5D -> latent -> drive.

Every boundary records sha256 digests, byte counts and shapes so features cannot
be silently lost while the pipelines are bonded together ("plumbing"):

    A  source bytes            sha256 of the raw input file/vector
    B  padded132               lossless pad of 129 EEG channels to the 132-col bridge
    C  trees22                 22 elite-tree activations (indices <= 126 < 132)
    D  tesseract16 + syndrome + coords6   (QuantPipeline process_point)
    E  compact44 -> latents    (3, latent_size) deterministic tiling; compact persisted
    F  drive (3, 27, 27)       numpy cross-check vs authoritative torch projection
    G  mesh step               state checksum chain + 2187 cell-record digests
    H  mesh state              persisted to the output volume

Numpy only at import time; torch/safetensors are imported lazily. This module
is executed on Modal via ``adapters/modal_plumbing.py`` — not on a laptop.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Sequence

import numpy as np

from .stack import QuantPipeline
from .vendor.elite_forest import ELITE_TREE_NAMES, ELITE_TREES

# Dimension contracts, asserted at every bond.
PADDED_EEG_DIM = 132
TREE_COUNT = 22
TESSERACT_DIM = 16
COORDS_6D_DIM = 6
COMPACT_DIM = TESSERACT_DIM + TREE_COUNT + COORDS_6D_DIM  # 44
MESH_SHAPE = (3, 27, 27)
MESH_CELLS = 3 * 27 * 27  # 2187 cells across all three planes
PLANE_CELLS = MESH_SHAPE[1] * MESH_SHAPE[2]  # 729 = 27x27 gate width per plane (weight rows)
PLANE_PHASE_OFFSETS = (0, 7, 14)  # documented per-plane roll; compact is persisted
# plane -> (variant, layer): the GateTensorSpec index convention
GATE_SPECS = ((0, 0, 0), (1, 1, 2), (2, 2, 4))
INDEX_NAME = "model.safetensors.index.json"


def array_digest(arr: Any) -> str:
    a = np.ascontiguousarray(np.asarray(arr))
    return hashlib.sha256(a.tobytes()).hexdigest()


def pad_eeg_vector(vector: Sequence[float]) -> np.ndarray:
    """Pad to the 132-column bridge convention; refuses to drop any column."""
    vec = np.asarray(vector, dtype=np.float64).ravel()
    if vec.size > PADDED_EEG_DIM:
        raise ValueError(
            f"vector has {vec.size} values; padding to {PADDED_EEG_DIM} would drop features"
        )
    out = np.zeros(PADDED_EEG_DIM, dtype=np.float64)
    out[: vec.size] = vec
    return out


def tree_activations(vector: np.ndarray) -> np.ndarray:
    """Run one input through all 22 elite trees -> 22 leaf values."""
    if len(ELITE_TREES) != TREE_COUNT:
        raise AssertionError(f"expected {TREE_COUNT} elite trees, found {len(ELITE_TREES)}")
    acts = np.array([float(fn(vector)) for fn in ELITE_TREES], dtype=np.float64)
    if not np.all(np.isfinite(acts)):
        raise FloatingPointError("elite tree produced a non-finite activation")
    return acts


def feature_chain(vector: Sequence[float], pipeline: QuantPipeline, index: int = 0) -> dict[str, Any]:
    """Bonded features for one input (EEG channel row or game-derived vector)."""
    padded = pad_eeg_vector(vector)
    trees = tree_activations(padded)
    stage = pipeline.process_point(padded, index)
    tesseract16 = np.asarray(stage["tesseract16"], dtype=np.float64)
    if tesseract16.shape != (TESSERACT_DIM,):
        raise AssertionError(f"tesseract mapping {tesseract16.shape}, expected ({TESSERACT_DIM},)")
    c = stage["coords5d"]
    coords6 = np.array(
        [c["x"], c["y"], c["z"], c["gravity"], c["spatial"], float(stage["vertex"])],
        dtype=np.float64,
    )
    compact = np.concatenate([tesseract16, trees, coords6])
    if compact.shape != (COMPACT_DIM,):
        raise AssertionError(f"compact dim {compact.shape} != ({COMPACT_DIM},)")
    return {
        "padded": padded,
        "trees": trees,
        "tesseract16": tesseract16,
        "coords6": coords6,
        "compact": compact,
        "stage": stage,
        "tree_names": list(ELITE_TREE_NAMES),
        "digests": {
            "padded132": array_digest(padded),
            "trees22": array_digest(trees),
            "tesseract16": array_digest(tesseract16),
            "coords6": array_digest(coords6),
            "compact44": array_digest(compact),
        },
    }


def latents_from_compact(compact: np.ndarray, latent_size: int) -> np.ndarray:
    """Deterministic (3, latent_size) latents. The compact 44 is always persisted."""
    compact = np.asarray(compact, dtype=np.float64)
    if compact.shape != (COMPACT_DIM,):
        raise AssertionError(f"compact must be ({COMPACT_DIM},), got {compact.shape}")
    latent_size = int(latent_size)
    if latent_size < COMPACT_DIM:
        raise ValueError(
            f"latent_size {latent_size} < compact dim {COMPACT_DIM}: features would be lost"
        )
    reps = int(np.ceil(latent_size / COMPACT_DIM))
    tiled = np.tile(compact, reps)[:latent_size]
    return np.stack([np.roll(tiled, offset) for offset in PLANE_PHASE_OFFSETS])


def gate_project_numpy(latents: Any, weights: Any, biases: Any) -> np.ndarray:
    """Mirror of QuantumMeshGateProjection.project: einsum -> +bias -> tanh -> (3,27,27)."""
    lat = np.asarray(latents, dtype=np.float32)
    w = np.asarray(weights, dtype=np.float32)
    b = np.asarray(biases, dtype=np.float32)
    if w.ndim != 3 or tuple(w.shape[:2]) != (3, PLANE_CELLS):
        raise ValueError(f"weights must be [3, {PLANE_CELLS}, latent], got {w.shape}")
    if tuple(b.shape) != (3, PLANE_CELLS):
        raise ValueError(f"biases must be [3, {PLANE_CELLS}], got {b.shape}")
    if tuple(lat.shape) != (3, int(w.shape[2])):
        raise ValueError(f"latents {tuple(lat.shape)} != (3, {int(w.shape[2])})")
    projected = np.einsum("pni,pi->pn", w, lat) + b
    return np.tanh(projected).reshape(MESH_SHAPE)


def gate_key_pairs() -> list[dict[str, Any]]:
    """The GateTensorSpec key convention, plane-ordered."""
    return [
        {
            "plane": plane,
            "variant": variant,
            "layer": layer,
            "weight_key": f"instance.0.variant.{variant}.layer.{layer}.gate.weight",
            "bias_key": f"instance.0.variant.{variant}.layer.{layer}.gate.bias",
        }
        for plane, variant, layer in GATE_SPECS
    ]


def load_gate_tensors(volume_root: str | Path) -> dict[str, Any]:
    """Numpy loader for the three shared gate bases (safetensors, framework='np')."""
    root = Path(volume_root)
    index_path = root / INDEX_NAME
    if not index_path.exists():
        raise FileNotFoundError(
            f"mesh index not found: {index_path} (mount the gate volume, e.g. Quantum_Mesh)"
        )
    index_bytes = index_path.read_bytes()
    weight_map = json.loads(index_bytes).get("weight_map", {})
    from safetensors import safe_open  # lazy: optional dependency

    weights: list[np.ndarray] = []
    biases: list[np.ndarray] = []
    tensor_keys: list[str] = []
    for pair in gate_key_pairs():
        shard_name = weight_map.get(pair["weight_key"])
        if not shard_name:
            raise KeyError(f"Tensor key is absent from mesh index: {pair['weight_key']}")
        with safe_open(str(root / shard_name), framework="np") as shard:
            weights.append(np.asarray(shard.get_tensor(pair["weight_key"])))
            biases.append(np.asarray(shard.get_tensor(pair["bias_key"])))
        tensor_keys.extend([pair["weight_key"], pair["bias_key"]])
    w = np.stack(weights).astype(np.float32)
    b = np.stack(biases).astype(np.float32)
    if tuple(w.shape[:2]) != (3, PLANE_CELLS):
        raise ValueError(f"gate weights must be [3, {PLANE_CELLS}, L], got {w.shape}")
    if tuple(b.shape) != (3, PLANE_CELLS):
        raise ValueError(f"gate biases must be [3, {PLANE_CELLS}], got {b.shape}")
    return {
        "weights": w,
        "biases": b,
        "latent_size": int(w.shape[2]),
        "model_digest": hashlib.sha256(index_bytes).hexdigest(),
        "tensor_keys": tensor_keys,
        "synthetic": False,
    }


def synthetic_gate_tensors(latent_size: int = 512, seed: int = 1234) -> dict[str, Any]:
    """Deterministic stand-in gates, explicitly flagged synthetic in every report."""
    latent_size = int(latent_size)
    if latent_size < COMPACT_DIM:
        raise ValueError(f"latent_size {latent_size} < compact dim {COMPACT_DIM}")
    rng = np.random.default_rng(seed)
    return {
        "weights": rng.normal(0.0, 0.02, (3, PLANE_CELLS, latent_size)).astype(np.float32),
        "biases": np.zeros((3, PLANE_CELLS), dtype=np.float32),
        "latent_size": latent_size,
        "model_digest": f"synthetic:seed={seed}:latent={latent_size}",
        "tensor_keys": [],
        "synthetic": True,
    }


def drive_bond(numpy_drive: Any, torch_drive: Any, tol: float = 1e-5) -> dict[str, Any]:
    """Bond F: the numpy cross-check must match the authoritative torch drive."""
    n = np.asarray(numpy_drive, dtype=np.float32)
    t = torch_drive.detach().cpu().numpy().astype(np.float32)
    same_shape = tuple(n.shape) == tuple(t.shape)
    diff = float(np.max(np.abs(n - t))) if same_shape else float("inf")
    return {
        "shape_numpy": list(n.shape),
        "shape_torch": list(t.shape),
        "max_abs_diff": diff,
        "tolerance": tol,
        "bond_ok": bool(same_shape and diff <= tol),
    }
