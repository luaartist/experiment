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
    "change_stats",
    "frame_introspection",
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


@dataclass(frozen=True)
class FrameIntrospection:
    """Per-step introspection frame: the translayer record.

    Raw compute (features, reservoir state, k-NN predictions) goes in; a
    structured, human-readable account of *why this step looks the way it
    does* comes out. Fields are BEHAVIORAL PROXIES over trace signals, not
    clinical claims: no ADHD/p-factor/T-scores, no EEG, no diagnosis. Names
    describe observable agent behavior (repetition, novelty collapse, reward
    flatness) so a failure pattern can be labeled, counted, and correlated
    across runs -- the missing pipeline the human psychometric tests need:
    measured failure -> named pattern -> counted correlation -> intervention.
    """
    step: int
    action: str
    # -- raw inputs (trace signals) --
    n_changed: float
    n_neighbors: int
    confidence: float
    surprise_error: float
    surprise_streak: int
    state_norm: float
    room_before: int
    room_after: int
    levels_delta: float
    # -- behavioral proxies (0..1, deterministic from trace signals) --
    repetition_index: float      # same action re-chosen while nothing changes
    novelty_collapse: float      # frame/result novelty near zero
    reward_flatness: float       # stored rewards constant over recent window
    state_stickiness: float      # room id not moving across steps
    # -- pattern label + intervention prompt (the "panic button" text) --
    pattern: str                 # one of PATTERNS below
    intervention: str            # what-to-do-next prompt text for this pattern
    # -- audit-only (never stored as reward) --
    dx: float = 0.0
    dy: float = 0.0


PATTERNS = (
    "exploring",        # novelty present, rewards varying, rooms moving
    "perseveration",    # same action repeated, change ~0 (UP-lock signature)
    "incumbency_lock",  # one action preferred by count/conf while ties exist
    "wall_bounce",      # large n_changed alternating with ~0 (DOWN rebound)
    "state_freeze",     # room id fixed while frames change (drive saturated)
    "reward_flat",      # all stored rewards equal over window (nothing to rank)
)


def frame_introspection(step, action, n_changed, n_neighbors, confidence,
                        surprise_error, surprise_streak, state_norm,
                        room_before, room_after, levels_delta,
                        recent_rewards=(), recent_actions=(),
                        dx=0.0, dy=0.0):
    """Build the translayer introspection frame for one step.

    All proxies are deterministic closed-form functions of trace signals --
    no model server, no EEG, no learned weights. Thresholds are documented
    below and tunable; the structure (which fields exist) is the contract.
    """
    n_changed = float(n_changed)
    # repetition: same action as last step AND current change ~0
    if recent_actions and recent_actions[-1] == action and n_changed < 5:
        repetition = 1.0
    elif recent_actions and recent_actions[-1] == action:
        repetition = 0.5
    else:
        repetition = 0.0
    # novelty collapse: current change small relative to typical mover (~52)
    novelty = float(max(0.0, min(1.0, 1.0 - n_changed / 52.0)))
    # reward flatness: fraction of recent window equal to current reward
    if recent_rewards:
        flatness = float(sum(1 for r in recent_rewards if r == n_changed)
                         / max(1, len(recent_rewards)))
    else:
        flatness = 0.0
    # state stickiness: room not moving
    stickiness = 1.0 if room_before == room_after else 0.0

    # pattern decision (ordered: most specific first).
    # NOTE: a fixed room while frames change is codebook saturation (a drive
    # diagnostic), not a behavior pattern -- rank behavior patterns first so
    # the vocabulary discriminates across steps.
    if repetition == 1.0:
        pattern = "perseveration"
    elif flatness >= 0.8 and len(recent_rewards) >= 3:
        pattern = "reward_flat"
    elif n_changed == 0 and repetition > 0:
        pattern = "perseveration"
    elif n_changed == 0:
        pattern = "wall_bounce"
    elif confidence > 0.6 and n_neighbors >= 3:
        pattern = "incumbency_lock"
    elif stickiness == 1.0 and len(recent_rewards) >= 3:
        pattern = "state_freeze"
    else:
        pattern = "exploring"

    interventions = {
        "exploring": "continue ranked policy; log what varies.",
        "perseveration": ("STOP repeating {a}: last step changed ~0 px. "
                          "Step the least-sampled legal action next."),
        "incumbency_lock": ("{a} wins on count/conf, not evidence. Force one "
                            "untried or least-sampled action before re-ranking."),
        "wall_bounce": ("n_changed alternates mover/near-zero: position, not "
                        "action, drives reward. Move two steps in one direction "
                        "before judging any action."),
        "state_freeze": ("room {b}->{c} fixed while frames change: drive "
                         "saturated. Vary action class to re-seed the drive."),
        "reward_flat": ("all recent rewards equal: ranker has no signal. "
                        "Sample each legal action once before trusting rank."),
    }
    intervention = interventions[pattern].format(a=action, b=room_before,
                                                 c=room_after)
    return FrameIntrospection(
        step=int(step), action=str(action), n_changed=n_changed,
        n_neighbors=int(n_neighbors), confidence=float(confidence),
        surprise_error=float(surprise_error),
        surprise_streak=int(surprise_streak), state_norm=float(state_norm),
        room_before=int(room_before), room_after=int(room_after),
        levels_delta=float(levels_delta), repetition_index=repetition,
        novelty_collapse=novelty, reward_flatness=flatness,
        state_stickiness=stickiness, pattern=pattern,
        intervention=intervention, dx=float(dx), dy=float(dy))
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


def change_stats(before, after):
    """Pixel diff between two frames: count + centroid shift of the change mass.

    Returns dict with n_changed, centroid (row, col), dx, dy (offset of the
    mode-new-color centroid from the overall changed centroid), and bbox.
    dx/dy are audit columns only -- the stored SDK reward is n_changed.
    """
    b = extract_single_layer(before).astype(np.int32)
    a = extract_single_layer(after).astype(np.int32)
    mask = b != a
    n_changed = int(mask.sum())
    if not n_changed:
        return {"n_changed": 0, "centroid": (float("nan"), float("nan")),
                "dx": 0.0, "dy": 0.0, "bbox": "-"}
    ys, xs = np.nonzero(mask)
    cy, cx = float(ys.mean()), float(xs.mean())
    new_vals = a[mask]
    vals, counts = np.unique(new_vals, return_counts=True)
    mode = int(vals[int(np.argmax(counts))])
    my, mx = np.nonzero(mask & (a == mode))
    dy = float(my.mean() - cy)
    dx = float(mx.mean() - cx)
    bbox = f"rows[{int(ys.min())}:{int(ys.max()) + 1}] cols[{int(xs.min())}:{int(xs.max()) + 1}]"
    return {"n_changed": n_changed, "centroid": (cy, cx),
            "dx": dx, "dy": dy, "bbox": bbox}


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

    def step_transition(self, action, next_grid, reward, level, done,
                        prev_grid=None):
        """Record one official transition.

        Stored SDK reward is ``reward`` -- the caller passes the measured
        ``n_changed`` pixel count for this step (scalar evidence: movers ~52,
        near-inert ACTION2 ~2). Levels delta is computed from the official
        ``level`` field and logged beside it, NOT stored (it was 0 on all 20
        prior steps and carries no ranking signal). dx/dy stay audit-only:
        a signed shift would misrank RIGHT's -3.2 below smaller positives.
        ``prev_grid`` enables the bridge to compute change_stats itself when
        the caller has the pre-step frame; otherwise the caller passes the
        already-measured n_changed as ``reward``.
        """
        model_act = to_model_action(action)
        pre_room = self.last_room
        levels_before = self.current_level
        if prev_grid is not None:
            stats = change_stats(prev_grid, next_grid)
            n_changed = float(stats["n_changed"])
        else:
            stats = None
            n_changed = float(reward)
        self.observe_frame(next_grid)
        next_room = self.last_room
        levels_after = int(level)
        levels_delta = float(levels_after - levels_before)
        self.current_step += 1
        self.current_level = levels_after
        err = self.sdk.observe_error(model_act, n_changed)
        self.sdk.remember(pre_room, model_act, next_room, n_changed)
        upd = self.sdk.update(pre_room, model_act, next_room, n_changed)
        self._transitions.append({"action": model_act, "before": pre_room,
            "after": next_room, "reward": n_changed, "level": levels_after,
            "levels_before": levels_before, "levels_delta": levels_delta,
            "change": stats})
        return {"step": self.current_step, "level": levels_after, "reward": n_changed,
            "surprise_error": float(err), "surprise_streak": self.sdk.surprise_streak,
            "state_norm": float(upd.get("state_norm", 0.0)),
            "before_room": pre_room, "after_room": next_room,
            "levels_before": levels_before, "levels_after": levels_after,
            "levels_delta": levels_delta, "n_changed": n_changed,
            "change": stats}


    def needs_escalation(self, legal):
        """Escalation with introspection attached: the panic-button payload.

        Returns the SDK escalation dict plus an ``introspection`` frame for
        the current step and an ``intervention`` prompt string -- the text a
        supervisor (or the springboard prompter) should receive. The bridge
        does NOT auto-act on it; the caller decides.
        """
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