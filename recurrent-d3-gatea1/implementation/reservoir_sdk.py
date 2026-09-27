"""Typed Reservoir SDK: the fast controller and state substrate for closed-loop agents.

Architecture (per review, 2026-09-27):

    ARC frame + legal actions
            |
    Reservoir SDK  (THIS FILE - fast inner controller)
      update state / rank legal actions / predict transitions
      report uncertainty + surprise / commit + rollback options
            |
    high confidence -> act immediately
    low confidence / contradiction / stall -> ESCALATE to supervisor seat
            |
    Supervisor (Qwen orchestrator seat - deterministic stub locally)
      calls SDK tools, selects or revises a reservoir option
            |
    SDK validates and submits the action

Ledger rule (enforced): retrieved reservoir state counts as USED only when the
record shows it fed the next decision. Every SDK call is logged with
`fed_decision` true/false.

The hidden-regime game this SDK is exercised on requires MEMORY of an action's
consequence across a hidden regime flip. Memory mechanism: k-NN over reservoir
states (fading-memory state = compressed history), reusing the same
ReservoirConfig/substrate as arc_sieve.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from arc_reservoir_features import ReservoirConfig, initialize_reservoir, update_reservoir


@dataclass(frozen=True)
class SdkCall:
    call: str
    args: dict
    result_summary: dict
    fed_decision: bool


@dataclass(frozen=True)
class Prediction:
    action: str
    predicted_reward: float
    predicted_next_room: int
    n_neighbors: int
    uncertainty: float
    confidence: float


@dataclass
class Experience:
    state: np.ndarray          # reservoir state AT the decision (before update)
    action: str
    next_room: int
    reward: float


class ReservoirSDK:
    """State substrate + fast action prior. No LLM inside. Hidden regime NEVER enters features."""

    def __init__(self, config: ReservoirConfig, n_rooms: int, actions: tuple,
                 k_neighbors: int = 8) -> None:
        self.config = config
        self.actions = tuple(actions)
        self.n_rooms = int(n_rooms)
        self.k = int(k_neighbors)
        self.input_dim = self.n_rooms + len(self.actions) + 2  # room, action, reward, next_room
        self.w_in, self.w_res = initialize_reservoir(config, self.input_dim)
        self.state = np.zeros(config.reservoir_size, dtype=np.float32)
        self.memory: list[Experience] = []
        self.last_prediction: dict[str, Prediction] = {}
        self.last_prediction_error: float | None = None
        self.surprise_streak = 0
        self.calls: list[SdkCall] = []
        self._checkpoints: dict[str, dict] = {}
        self._ckpt_counter = 0

    def _features(self, room: int, action: str, reward: float, next_room: int) -> np.ndarray:
        room_oh = np.zeros(self.n_rooms, dtype=np.float32); room_oh[room] = 1.0
        act_oh = np.zeros(len(self.actions), dtype=np.float32); act_oh[self.actions.index(action)] = 1.0
        return np.concatenate([room_oh, act_oh, np.asarray([reward, next_room], dtype=np.float32)])

    def update(self, room: int, action: str, next_room: int, reward: float) -> dict:
        """Drive the reservoir with the observed transition. Once per env step."""
        self.state = update_reservoir(self.state, self._features(room, action, reward, next_room),
                                      self.w_in, self.w_res, self.config)
        self.calls.append(SdkCall("update", {"room": room, "action": action},
                                  {"reward": reward, "pred_err": self.last_prediction_error},
                                  fed_decision=False))
        return {"state_norm": float(np.linalg.norm(self.state))}

    def remember(self, room: int, action: str, next_room: int, reward: float) -> None:
        """Store (state-at-decision, action, consequence) for retrieval."""
        self.memory.append(Experience(self.state.copy(), action, next_room, reward))

    def predict(self, action: str) -> Prediction:
        """k-NN over reservoir states: the remembered consequence of `action`
        in states similar to now. This is the memory read."""
        same = [m for m in self.memory if m.action == action]
        if not same:
            p = Prediction(action, 0.0, 0, 0, float("inf"), 0.0)
        else:
            states = np.stack([m.state for m in same])
            sims = self._similarity(self.state, states)
            top = np.argsort(-sims)[: self.k]
            # Convert cosine similarities in [-1, 1] to non-negative weights in [0, 1]
            raw_w = np.maximum(0.0, (sims[top] + 1.0) / 2.0)
            w_sum = raw_w.sum()
            if w_sum <= 1e-12 or not np.isfinite(w_sum):
                w = np.ones_like(raw_w) / max(1, len(raw_w))
            else:
                w = raw_w / w_sum
            rewards = np.asarray([same[i].reward for i in top], dtype=np.float64)
            rooms = np.asarray([same[i].next_room for i in top])
            pred_r = float((w * rewards).sum())
            pred_room = int(np.bincount(rooms, weights=w).argmax())
            spread = float(np.sqrt(max(0.0, (w * (rewards - pred_r) ** 2).sum())))
            n = int(len(same))
            conf = n / (n + 2.0) * (1.0 / (1.0 + spread))
            p = Prediction(action, pred_r, pred_room, n, spread / (1.0 + np.log1p(n)), float(conf))
        self.last_prediction[action] = p
        self.calls.append(SdkCall("predict", {"action": action},
                                  {"pred_reward": p.predicted_reward, "conf": p.confidence},
                                  fed_decision=False))
        return p

    def rank_actions(self, legal: tuple) -> list:
        """Ranked legal actions by remembered consequence. FED TO DECISIONS."""
        ranked = sorted((self.predict(a) for a in legal),
                        key=lambda p: (-p.predicted_reward, -p.confidence, p.action))
        for p in ranked:
            self.calls.append(SdkCall("rank_actions", {"action": p.action},
                                      {"rank_fed": True}, fed_decision=True))
        return ranked

    def observe_error(self, action: str, observed_reward: float) -> float:
        """Surprise: |observed - predicted| for the action just taken."""
        pred = self.last_prediction.get(action)
        err = abs(observed_reward - pred.predicted_reward) if pred is not None else 0.0
        self.last_prediction_error = float(err)
        if err > 1.0:
            self.surprise_streak += 1
        else:
            self.surprise_streak = 0
        return float(err)

    def needs_escalation(self, legal: tuple, streak_limit: int = 3, **_ignored) -> dict:
        """Supervisor-seat trigger. Fires ONLY on:
        - contradiction: surprise streak >= limit (remembered consequence
          contradicted by observation repeatedly), or
        - untried: the top-ranked action has no remembered consequence in any
          similar state (n_neighbors == 0).
        Otherwise the fast controller acts on its own ranking — the
        supervisor must NOT be in the loop for routine actions."""
        ranked = self.rank_actions(legal)
        reason = None
        if ranked and ranked[0].n_neighbors == 0:
            reason = "untried_top_action"
        elif self.surprise_streak >= streak_limit:
            reason = "contradiction_streak"
        out = {"escalate": reason is not None, "reason": reason,
               "top": [asdict(p) for p in ranked[:3]],
               "surprise_streak": self.surprise_streak}
        self.calls.append(SdkCall("needs_escalation", {"legal": list(legal)},
                                  {"escalate": out["escalate"], "reason": reason},
                                  fed_decision=True))
        return out

    def commit(self, option_name: str, hold_steps: int) -> str:
        """Checkpoint state+memory and hold an option (initiation/policy/termination).
        Captures all decision-relevant state for decision-complete rollback."""
        self._ckpt_counter += 1
        cid = f"ckpt-{self._ckpt_counter}"
        self._checkpoints[cid] = {
            "state": self.state.copy(),
            "memory": list(self.memory),
            "option": option_name,
            "hold_steps": int(hold_steps),
            "surprise_streak": self.surprise_streak,
            "last_prediction": dict(self.last_prediction),
            "last_prediction_error": self.last_prediction_error,
        }
        self.calls.append(SdkCall("commit", {"option": option_name, "hold": hold_steps},
                                  {"checkpoint_id": cid}, fed_decision=True))
        return cid

    def rollback(self, checkpoint_id: str) -> dict:
        """Decision-complete rollback: restores state, experience memory, surprise streak,
        last_prediction dict, and last_prediction_error so subsequent decisions and error
        calculations do not leak information from steps after the checkpoint."""
        ck = self._checkpoints.get(checkpoint_id)
        if ck is None:
            raise KeyError(f"unknown checkpoint {checkpoint_id}")
        self.state = ck["state"].copy()
        self.memory = list(ck["memory"])
        self.surprise_streak = ck["surprise_streak"]
        self.last_prediction = dict(ck.get("last_prediction", {}))
        self.last_prediction_error = ck.get("last_prediction_error", None)
        self.calls.append(SdkCall("rollback", {"checkpoint_id": checkpoint_id},
                                  {"restored": True}, fed_decision=True))
        return {"restored": checkpoint_id, "option": ck["option"], "hold_steps": ck["hold_steps"]}

    def diagnostics(self) -> dict:
        return {"state_norm": float(np.linalg.norm(self.state)),
                "memory_size": len(self.memory),
                "surprise_streak": self.surprise_streak,
                "last_prediction_error": self.last_prediction_error,
                "calls_total": len(self.calls),
                "calls_fed_decision": sum(1 for c in self.calls if c.fed_decision)}

    def _similarity(self, query: np.ndarray, states: np.ndarray) -> np.ndarray:
        q = query.astype(np.float64)
        q = q / (np.linalg.norm(q) + 1e-9)
        s = states.astype(np.float64)
        s = s / (np.linalg.norm(s, axis=1, keepdims=True) + 1e-9)
        return s @ q

    def write_ledger(self, path) -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        rows = [{"call": c.call, "args": c.args, "result": c.result_summary,
                 "fed_decision": c.fed_decision} for c in self.calls]
        Path(path).write_text(json.dumps(rows, indent=2, default=str), encoding="utf-8")