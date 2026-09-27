#!/usr/bin/env python3
"""Neighbor-profile feature map -- shared interface for Arm B and Arm A.

Arm B (`arc_batch_runner --agent reservoir_profile`) feeds this into the
reservoir's frozen profile channel; Arm A will later wrap phi() in an
equivariant correction (phi_prime).  Every numeric constant is read from
profile_feature_coefficients_v1.json (B3: fitted values live in a versioned
file whose measured residual rides along, never hardcoded here).

Index convention (recorded in the coefficient file, not assumed):
  * ARC cell value v maps to library id = v + 1; Phi evaluates at id, or
    at id - id_min when the frozen file says phi_frame = "id_minus_min"
    (the frame is chosen by the fit in s1_build_coefficients, not by hand).
  * Phi is closed-form and evaluable at any real index (Step 0).
  * The variable quantum/interaction fields exist only on the library's
    integer ids: field lookup floors id and clips to [id_min, id_max].
  * Coordinates 0 and 1 are evaluated (exact literals) but NOT exposed as
    features -- F3: exact single sinusoids, linearly redundant in any
    Fourier basis of the index.  Active features = coords 2,3,4 + z-scored
    variable fields (dimensional_coordinates excluded, duplicates deduped).

Layout: neighborhood_features -> (8, k), Moore order, out-of-bounds = 0.
       frame_profile_vector   -> (2k,) mean+max pooled over every cell.
"""
from __future__ import annotations

import glob
import json
import os

import numpy as np

_HERE = os.path.dirname(os.path.abspath(__file__))
COEFF_PATH = os.path.join(_HERE, "profile_feature_coefficients_v1.json")

with open(COEFF_PATH) as _fh:
    _C = json.load(_fh)

COEFF_VERSION = int(_C["version"])
COEFF_FRAME = _C["index_convention"]["phi_frame"]
_ID_MIN = int(_C["index_convention"]["id_min"])
PHI = _C["phi"]
_SPECS = _C["fields"]["specs"]
K = 3 + len(_SPECS)
PROFILE_DIM = 2 * K
assert K == int(_C["feature_layout"]["k_per_neighbor"]), "k mismatch vs coefficient file"
assert PROFILE_DIM == int(_C["feature_layout"]["profile_dim"]), "dim mismatch vs coefficient file"

_OFFSETS = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]

_FIELD_IDS: np.ndarray | None = None
_FIELD_MAT: np.ndarray | None = None
_FEAT_CACHE: dict[tuple, np.ndarray] = {}


def _terms_sum(spec: dict, d: float) -> float:
    acc = float(spec["intercept"])
    for t in spec["terms"]:
        w = float(t["omega"])
        acc += float(t["a_cos"]) * np.cos(w * d) + float(t["b_sin"]) * np.sin(w * d)
    return acc


def phi(d: float) -> np.ndarray:
    """Closed-form profile map Phi(d) in R^5 -- exact at any real index."""
    d = float(d)
    out = np.empty(5, dtype=np.float64)
    for k in range(5):
        spec = PHI[str(k)]
        if spec["form"] == "literal":
            w, amp = float(spec["omega"]), float(spec["amplitude"])
            out[k] = amp * (np.sin(w * d) if spec["trig"] == "sin" else np.cos(w * d))
        else:
            out[k] = _terms_sum(spec, d)
    return out


def active_phi(d: float) -> np.ndarray:
    """Coords 2,3,4 only (F3: 0/1 are dropped as linearly redundant)."""
    return phi(d)[[2, 3, 4]]


def _field_table():
    """(ids, z-scored field matrix) built once from the profile library."""
    global _FIELD_IDS, _FIELD_MAT
    if _FIELD_MAT is not None:
        return _FIELD_IDS, _FIELD_MAT
    lib = _C["provenance"]["library"]
    fids, rows = [], []
    for dr in sorted(glob.glob(os.path.join(lib, "FLAVOR_*_PROFILES"))):
        fd = {}
        for fname in ("mathematical_properties.json", "quantum_numbers.json",
                      "interaction_coefficients.json"):
            p = os.path.join(dr, fname)
            if not os.path.exists(p):
                continue
            try:
                obj = json.load(open(p))
            except Exception:
                continue
            # same flatten as s1_build_coefficients (kept deliberately local)
            stack = [(fname[:-5], obj)]
            while stack:
                stem, o = stack.pop()
                if isinstance(o, dict):
                    stack.extend((stem + "/" + str(kk), vv) for kk, vv in o.items())
                elif isinstance(o, (list, tuple)):
                    stack.extend(("%s[%d]" % (stem, i), vv)
                                 for i, vv in enumerate(o))
                elif isinstance(o, bool):
                    fd[stem] = float(o)
                elif isinstance(o, (int, float)):
                    fd[stem] = float(o)
        if "mathematical_properties/flavor_id" not in fd:
            continue
        fids.append(int(fd["mathematical_properties/flavor_id"]))
        rows.append([((fd[s["path"]] - s["mean"]) / s["std"]) for s in _SPECS])
    order = np.argsort(fids)
    _FIELD_IDS = np.asarray(fids, np.int64)[order]
    _FIELD_MAT = np.asarray(rows, np.float32)[order]
    return _FIELD_IDS, _FIELD_MAT


def _feat(v: int, flavor_fields: bool = True) -> np.ndarray:
    """Feature row for one integer cell value (cached; frames repeat values)."""
    key = (int(v), bool(flavor_fields))
    hit = _FEAT_CACHE.get(key)
    if hit is not None:
        return hit
    fid = float(v) + 1.0                 # library index of this cell value
    d = fid - _ID_MIN if COEFF_FRAME == "id_minus_min" else fid
    p = phi(d)
    row = [p[2], p[3], p[4]]
    if flavor_fields:
        ids, mat = _field_table()
        # fields live on the library's integer ids regardless of Phi's frame
        pos = int(np.searchsorted(ids, int(np.floor(fid)), side="left"))
        pos = int(min(max(pos, 0), len(ids) - 1))
        row.extend(mat[pos].tolist())
    out = np.asarray(row, dtype=np.float32)
    _FEAT_CACHE[key] = out
    return out


def neighborhood_features(grid, row: int, col: int,
                          flavor_fields: bool = True) -> np.ndarray:
    """(8, k) Moore-neighborhood profile features; out-of-bounds value = 0."""
    g = np.asarray(grid)
    h, w = g.shape[:2]
    rows = []
    for dr, dc in _OFFSETS:
        r, c = row + dr, col + dc
        v = int(g[r, c]) if 0 <= r < h and 0 <= c < w else 0
        rows.append(_feat(v, flavor_fields))
    return np.stack(rows)


def frame_profile_vector(frame) -> np.ndarray:
    """(2k,) mean+max pooled profile features for a raw multi-layer frame.

    Raw cell values (max over layers, NO normalization): flavor identity is a
    function of the value itself, which normalization would destroy.
    """
    if not frame:
        return np.zeros(PROFILE_DIM, dtype=np.float32)
    img = np.asarray(frame[0]).astype(np.int64)
    for layer in frame[1:]:
        img = np.maximum(img, np.asarray(layer).astype(np.int64))
    h, w = img.shape
    padded = np.zeros((h + 2, w + 2), dtype=np.int64)
    padded[1:-1, 1:-1] = img
    views = [padded[1 + dr:1 + dr + h, 1 + dc:1 + dc + w]
             for dr, dc in _OFFSETS]
    uniq = np.unique(np.concatenate([img.ravel()] + [v_.ravel() for v_ in views]))
    table = np.stack([_feat(int(u)) for u in uniq])       # (U, k)
    idx = np.searchsorted(uniq, np.stack(views))          # (8, h, w)
    feats = table[idx]                                    # (8, h, w, k)
    pooled = np.concatenate([feats.mean(axis=(0, 1, 2)),
                             feats.max(axis=(0, 1, 2))]).astype(np.float32)
    assert pooled.shape[0] == PROFILE_DIM, "pool produced wrong dim"
    return pooled

