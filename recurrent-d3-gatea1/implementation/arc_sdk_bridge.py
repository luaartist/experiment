"""ARC-AGI-3 to ReservoirSDK bridge.

Reuses Duck's ARC3 harness components verbatim instead of reinventing them:
- ``inference.agent.action_names``: ENGINE_TO_MODEL_ACTION / MODEL_TO_ENGINE_ACTION
  plus to_engine_action / to_model_action / to_model_actions.
- ``inference.utils.segmentation.segment_layer`` + ``inference.utils.grid_utils``:
  4-connected components, color palette, translation-invariant hashes.
- ``inference.agent.runtime_state`` patterns: Frame / HistoryEntry records.

Official ``arc_agi`` observation contract (validated on ls20-9607627b):
- ``obs.frame`` is a ``(1, 64, 64) int8`` tensor (single layer).
- ``obs.available_actions`` lists engine action ints, e.g. ``[1, 2, 3, 4]``.
- ``obs.levels_completed`` / ``obs.win_levels`` / ``obs.state`` track progress.

This bridge owns only the ARC<->reservoir translation layer and composes
``ReservoirSDK`` (no duplicated k-NN / escalation logic).
"""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Sequence

import numpy as np

DUCK_PATH = Path("/home/ai-conceptions/workspace/duck-harness/ARC3-Inference")
if str(DUCK_PATH) not in sys.path:
    sys.path.insert(0, str(DUCK_PATH))

from inference.agent.action_names import (
    ENGINE_TO_MODEL_ACTION,
    MODEL_TO_ENGINE_ACTION,
    to_engine_action,
    to_model_action,
    to_model_actions,
)
from inference.utils.grid_utils import ARC_COLOR_CHARS
from inference.utils.segmentation import segment_layer

from arc_reservoir_features import ReservoirConfig
from reservoir_sdk import Prediction, ReservoirSDK

__all__ = [
    "ArcBridgeConfig",
    "ArcReservoirBridge",
    "encode_arc_frame_features",
    "extract_single_layer",
    "quantize_room",
    "segment_hashes",
    "ENGINE_TO_MODEL_ACTION",
    "MODEL_TO_ENGINE_ACTION",
    "to_engine_action",
    "to_model_action",
    "to_model_actions",
]


@dataclass(frozen=True)
class ArcBridgeConfig:
    reservoir_size: int = 256
    spectral_scale: float = 0.9
    leak: float = 0.35
    input_scale: float = 0.60
    k_neighbors: int = 8
    n_quant_rooms: int = 64
    surprise_streak_limit: int = 3
    seed: int = 1234


def extract_single_layer(frame):
    arr = np.asarray(frame)
    if arr.ndim == 3:
        arr = arr[0]
    if arr.ndim != 2:
        raise ValueError("expected (64,64) frame")
    return arr.astype(np.int32)

def encode_arc_frame_features(grid):
    arr = extract_single_layer(grid)
    h, w = arr.shape
    clipped = np.clip(arr, 0, 15)
    hist = np.bincount(clipped.ravel(), minlength=16)[:16].astype(np.float32)
    hist = hist / max(1, arr.size)
    re_ = float(np.abs(np.diff(arr, axis=0)).mean()) if h > 1 else 0.0
    ce = float(np.abs(np.diff(arr, axis=1)).mean()) if w > 1 else 0.0
    try:
        seg = segment_layer(arr.tolist(), ARC_COLOR_CHARS)
        nodes = seg.get("nodes", [])
        adj = seg.get("adjacency_list", [])
        no = len(nodes)
        na = len(adj)
        if nodes:
            sz = [int(n.get("pixels", 0)) for n in nodes]
            mx = max(sz)
            mn = sum(sz) / len(sz)
            ch = sum(1 for n in nodes if len(n.get("children", [])) > 0)
        else:
            mx = 0
            mn = 0.0
            ch = 0
    except Exception:
        no = 0
        na = 0
        mx = 0
        mn = 0.0
        ch = 0
    segf = np.asarray([no / 50.0, na / 100.0, mx / max(1, arr.size),
        mn / max(1, arr.size), ch / 10.0, re_ / 16.0,
        ce / 16.0, h / 64.0, w / 64.0], dtype=np.float32)
    return np.concatenate([hist, segf]).astype(np.float32)


_CODEBOOKS = {}


def _codebook(n_rooms, dim=25, seed=1234):
    """Fixed seeded codebook so room assignment is deterministic and locality-preserving.

    Nearest-centroid (Voronoi) assignment: nearby 25-dim descriptors fall in the
    same cell, so the reservoir drive varies smoothly across similar frames and
    cosine k-NN over driven states can actually retrieve. The old sum-hash sent
    adjacent frames to arbitrary rooms, making every memory unretrievable.
    """
    key = (int(n_rooms), int(dim), int(seed))
    if key not in _CODEBOOKS:
        rng = np.random.default_rng([seed, n_rooms, dim])
        _CODEBOOKS[key] = rng.normal(0.0, 1.0, size=(n_rooms, dim)).astype(np.float64)
    return _CODEBOOKS[key]


def segment_hashes(grid, top_k=8):
    """Duck segment hashes for the trace: translation-invariant, repeat across steps."""
    try:
        arr = extract_single_layer(grid)
        seg = segment_layer(arr.tolist(), ARC_COLOR_CHARS)
        hashes = sorted(str(n.get("hash", "")) for n in seg.get("nodes", []))
        return {"n_nodes": len(hashes), "top_hashes": hashes[:top_k],
                "n_unique": len(set(hashes))}
    except Exception as exc:
        return {"n_nodes": 0, "top_hashes": [], "n_unique": 0, "error": str(exc)}


def quantize_room(features, n_rooms, seed=1234):
    feat = np.asarray(features, dtype=np.float64)
    codebook = _codebook(n_rooms, dim=feat.shape[0], seed=seed)
    dists = ((codebook - feat) ** 2).sum(axis=1)
    return int(np.argmin(dists))


class ArcReservoirBridge:
    def __init__(self, actions, config=None):
        """Accept engine ints/strs (1..7, 'ACTION1') or model labels ('UP').

        Engine ints pass through to the SDK unchanged for env.step(); model
        labels are kept alongside for ranking/display via Duck's mapping.
        """
        self.config = config or ArcBridgeConfig()
        engine_ids: list[int] = []
        model_names: list[str] = []
        for a in actions:
            if isinstance(a, int):
                engine_ids.append(int(a))
                model_names.append(to_model_action("ACTION" + str(a)))
            elif isinstance(a, str) and a.strip().upper().startswith("ACTION"):
                engine_ids.append(int(a.strip().upper().replace("ACTION", "")))
                model_names.append(to_model_action(a))
            else:
                model_names.append(to_model_action(a))
                eng = to_engine_action(a)
                if eng is not None and eng.startswith("ACTION"):
                    engine_ids.append(int(eng.replace("ACTION", "")))
        seen = set()
        uniq_model = []
        for m in model_names:
            if m not in seen:
                seen.add(m)
                uniq_model.append(m)
        self.actions = tuple(uniq_model)
        self.engine_ids = tuple(engine_ids)
        res_cfg = ReservoirConfig(
            reservoir_size=self.config.reservoir_size,
            spectral_scale=self.config.spectral_scale,
            leak=self.config.leak,
            input_scale=self.config.input_scale,
            seed=self.config.seed)
        self.sdk = ReservoirSDK(
            config=res_cfg,
            n_rooms=self.config.n_quant_rooms,
            actions=self.actions,
            k_neighbors=self.config.k_neighbors)
        self.current_step = 0
        self.current_level = 1
        self.last_frame_features = None
        self.last_room = 0
        self._transitions = []

    @property
    def state(self):
        return self.sdk.state

    @property
    def memory(self):
        return self.sdk.memory

    def observe_frame(self, grid):
        feat = encode_arc_frame_features(grid)
        self.last_frame_features = feat
        self.last_room = quantize_room(feat, self.config.n_quant_rooms,
                                       seed=self.config.seed)
        return feat

    def _norm_legal(self, legal):
        """Normalize legal actions to the SDK's model-label space.

        Accepts engine ints (1..7), 'ACTIONn' strings, or model labels.
        Unknown ints pass through as ACTIONn so the SDK never silently drops
        a legal move the env offered.
        """
        out = []
        for a in legal:
            if isinstance(a, int):
                out.append(to_model_action("ACTION" + str(a)))
            elif isinstance(a, str) and a.strip().upper().startswith("ACTION"):
                out.append(to_model_action(a))
            elif isinstance(a, str) and a.strip().lstrip("-").isdigit():
                out.append(to_model_action("ACTION" + a.strip()))
            else:
                out.append(to_model_action(a))
        return tuple(out)

    def engine_id_for(self, model_action: str):
        """Map a ranked model label back to the engine int for env.step()."""
        eng = to_engine_action(model_action)
        if eng is not None and eng.startswith("ACTION"):
            try:
                return int(eng.replace("ACTION", ""))
            except ValueError:
                pass
        return None

    def predict(self, action):
        return self.sdk.predict(to_model_action(action))

    def rank_actions(self, legal):
        return self.sdk.rank_actions(self._norm_legal(legal))

    def step_transition(self, action, next_grid, reward, level, done):
        """Record one official transition.

        Stores levels-completed delta (official field) as the SDK reward so the
        memory consequence is a real observation (usually 0.0) rather than a
        placeholder constant. ``level`` here is levels_completed AFTER the step;
        the delta is computed against the bridge's pre-step level.
        """
        model_act = to_model_action(action)
        pre_room = self.last_room
        levels_before = self.current_level
        self.observe_frame(next_grid)
        next_room = self.last_room
        levels_after = int(level)
        levels_delta = float(levels_after - levels_before)
        self.current_step += 1
        self.current_level = levels_after
        err = self.sdk.observe_error(model_act, levels_delta)
        self.sdk.remember(pre_room, model_act, next_room, levels_delta)
        upd = self.sdk.update(pre_room, model_act, next_room, levels_delta)
        self._transitions.append({"action": model_act, "before": pre_room,
            "after": next_room, "reward": levels_delta, "level": levels_after,
            "levels_before": levels_before, "raw_reward": float(reward)})
        return {"step": self.current_step, "level": levels_after, "reward": levels_delta,
            "surprise_error": float(err), "surprise_streak": self.sdk.surprise_streak,
            "state_norm": float(upd.get("state_norm", 0.0)),
            "before_room": pre_room, "after_room": next_room,
            "levels_before": levels_before, "levels_after": levels_after,
            "levels_delta": levels_delta, "raw_reward": float(reward)}

    def needs_escalation(self, legal):
        normed = self._norm_legal(legal)
        out = self.sdk.needs_escalation(normed, streak_limit=self.config.surprise_streak_limit)
        top = []
        for p in out.get("top", [])[:3]:
            top.append({"action": p["action"], "engine_action": to_engine_action(p["action"]),
                "pred_reward": p["predicted_reward"], "confidence": p["confidence"],
                "n_neighbors": p["n_neighbors"]})
        out["top"] = top
        return out

    def commit(self, option_name, hold_steps):
        cid = self.sdk.commit(option_name, hold_steps)
        self.sdk._checkpoints[cid]["bridge_step"] = self.current_step
        self.sdk._checkpoints[cid]["bridge_level"] = self.current_level
        return cid

    def rollback(self, checkpoint_id):
        out = self.sdk.rollback(checkpoint_id)
        ck = self.sdk._checkpoints.get(checkpoint_id, {})
        self.current_step = int(ck.get("bridge_step", self.current_step))
        self.current_level = int(ck.get("bridge_level", self.current_level))
        out["step"] = self.current_step
        out["level"] = self.current_level
        return out

    def diagnostics(self):
        return self.sdk.diagnostics()

    def write_ledger(self, path):
        self.sdk.write_ledger(path)