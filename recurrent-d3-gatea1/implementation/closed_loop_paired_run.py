"""Closed-loop paired experiment: does reservoir memory help an agent remember
an action's consequence and choose a better next action across a HIDDEN
REGIME FLIP — without losing the clean control of the sieve experiment?

Design (clean-control rules carried over from arc_sieve):
  * Deterministic env, same seed for both arms; same action budget (60 steps);
    same warmup schedule (first 9 steps rotate A,B,C); same tie-breaking.
  * CONTROL arm: flat memory — per-action global average (state-independent).
  * TREATMENT arm: ReservoirSDK — k-NN over reservoir states (memory).
  * SUPERVISOR SEAT: deterministic ExplorationSupervisor occupies Qwen's chair
    (typed interface; the modal_qwen_harness adapter can implement it later).
    Escalation only when SDK diagnostics say so; every escalation is logged
    with the diagnostics that caused it and the action it produced.

Environment: 4 rooms, actions A/B/C. Entering room 3 toggles a hidden regime.
Transitions are regime-independent; ONLY rewards flip: regime 0 -> A optimal,
regime 1 -> B optimal; C is always -1. Oracle gets +1 every step. A memoryless
policy cannot track the flip; a reservoir-state memory can.

Local synthetic evidence ONLY — NOT competition evidence.
"""
from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path

import numpy as np

from arc_reservoir_features import ReservoirConfig
from reservoir_sdk import ReservoirSDK

ACTIONS = ("A", "B", "C")
TRANSITIONS = {0: {"A": 1, "B": 2, "C": 0},
               1: {"A": 2, "B": 0, "C": 1},
               2: {"A": 0, "B": 3, "C": 2},
               3: {"A": 0, "B": 0, "C": 3}}


class ConsequenceGame:
    """Deterministic hidden-regime game. Regime toggles on a hidden fixed
    schedule (every flip_period steps) — INDEPENDENT of the agent's path, so
    the flip always happens and memory is the only way to track it."""

    def __init__(self, start_regime: int = 0, flip_period: int = 20) -> None:
        self.start_regime = start_regime
        self.flip_period = flip_period
        self.reset()

    def reset(self) -> "ConsequenceGame":
        self.room = 0
        self.regime = self.start_regime   # HIDDEN from agents; logged for analysis only
        self.flips = 0
        self.steps = 0
        return self

    def legal_actions(self) -> tuple:
        return ACTIONS

    def optimal_action(self) -> str:
        return "A" if self.regime == 0 else "B"

    def maybe_flip(self, t: int) -> bool:
        """Deterministic hidden toggle at the start of step t (t>0)."""
        if t > 0 and t % self.flip_period == 0:
            self.regime = 1 - self.regime
            self.flips += 1
            return True
        return False

    def step(self, action: str) -> tuple:
        nxt = TRANSITIONS[self.room][action]
        if action == "A":
            reward = 1 if self.regime == 0 else -1
        elif action == "B":
            reward = 1 if self.regime == 1 else -1
        else:
            reward = -1
        self.room = nxt
        self.steps += 1
        return nxt, reward


class FlatMemory:
    """CONTROL arm: state-independent per-action averages. Same call surface."""

    def __init__(self) -> None:
        self.totals = {a: 0.0 for a in ACTIONS}
        self.counts = {a: 0 for a in ACTIONS}

    def predict(self, action: str):
        n = self.counts[action]
        avg = self.totals[action] / n if n else 0.0
        conf = n / (n + 2.0)
        return {"action": action, "predicted_reward": avg, "confidence": conf, "n": n}

    def rank_actions(self, legal):
        return sorted((self.predict(a) for a in legal),
                      key=lambda p: (-p["predicted_reward"], -p["confidence"], p["action"]))

    def remember(self, action: str, reward: float) -> None:
        self.totals[action] += reward
        self.counts[action] += 1


class ExplorationSupervisor:
    """Qwen's chair (deterministic stub). Implements the typed seat interface:
    decide(sdk, escalation_view, legal) -> (action, reason).
    The real Qwen orchestrator adapter must implement the same interface and
    may call sdk.predict / sdk.rollback / sdk.diagnostics before deciding."""

    def __init__(self, hold_steps: int = 3) -> None:
        self.hold_steps = hold_steps
        self.escalations = 0
        self.last_option = None

    def decide(self, sdk, escalation_view, legal):
        """Explore the least-sampled action; commit it as a held option."""
        self.escalations += 1
        if isinstance(sdk, ReservoirSDK):
            counts = {a: 0 for a in legal}
            for m in sdk.memory:
                counts[m.action] += 1
        else:
            counts = {a: sdk.counts[a] for a in legal}
        action = min(legal, key=lambda a: (counts[a], a))
        reason = f"explore_least_sampled:{escalation_view['reason']}"
        if isinstance(sdk, ReservoirSDK):
            cid = sdk.commit(f"explore-{action}", self.hold_steps)
            self.last_option = {"checkpoint_id": cid, "action": action, "hold": self.hold_steps}
        return action, reason


def run_arm(arm: str, seed: int, steps: int = 60, warmup: int = 9,
            conf_threshold: float = 0.5, streak_limit: int = 3) -> dict:
    """Run one arm through the hidden-regime game. Deterministic given (arm, seed)."""
    game = ConsequenceGame(start_regime=0)
    supervisor = ExplorationSupervisor()
    reservoir_cfg = ReservoirConfig(reservoir_size=64, seed=seed, leak=0.35, spectral_scale=0.9)
    sdk = ReservoirSDK(reservoir_cfg, n_rooms=4, actions=ACTIONS) if arm == "treatment" else FlatMemory()

    total_reward = 0.0
    oracle_reward = 0.0
    optimal_post_flip = 0
    post_flip_steps = 0
    adaptation_latency = None   # steps after first flip until 3 consecutive optimal choices
    consecutive_optimal = 0
    flip_step = None
    escalations = 0
    trace = []

    for t in range(steps):
        legal = game.legal_actions()
        if t < warmup:  # identical warmup for both arms: rotate A,B,C
            action = ACTIONS[t % 3]
            source = "warmup"
        elif isinstance(sdk, ReservoirSDK):
            esc = sdk.needs_escalation(legal, streak_limit)
            if esc["escalate"]:
                action, reason = supervisor.decide(sdk, esc, legal)
                source = f"supervisor:{reason}"
                escalations += 1
            else:
                action = esc["top"][0]["action"]  # SDK ranking FED the decision
                source = "reservoir_rank"
        else:
            ranked = sdk.rank_actions(legal)
            if ranked[0]["n"] == 0:              # control escalation rule: untried only
                action, reason = supervisor.decide(sdk, ranked, legal)
                source = f"supervisor:{reason}"
                escalations += 1
            else:
                action = ranked[0]["action"]
                source = "flat_rank"

        prev_room = game.room
        prev_regime = game.regime
        flipped = game.maybe_flip(t)          # deterministic hidden toggle
        if flipped and flip_step is None:
            flip_step = t
        if isinstance(sdk, ReservoirSDK):
            sdk.predict(action)  # memory read at decision time (for surprise)
        nxt, reward = game.step(action)

        if isinstance(sdk, ReservoirSDK):
            sdk.remember(prev_room, action, nxt, reward)
            sdk.observe_error(action, reward)
            sdk.update(prev_room, action, nxt, reward)
        else:
            sdk.remember(action, reward)

        total_reward += reward
        oracle_reward += 1  # oracle always +1 (optimal action exists every step)
        if flip_step is not None and not flipped:
            post_flip_steps += 1
            if action == game.optimal_action():
                optimal_post_flip += 1
                consecutive_optimal += 1
            else:
                consecutive_optimal = 0
            if adaptation_latency is None and consecutive_optimal >= 3:
                adaptation_latency = t - flip_step
        trace.append({"t": t, "room": prev_room, "action": action, "next_room": nxt,
                      "reward": reward, "regime": prev_regime, "flipped": flipped,
                      "source": source})

    diag = sdk.diagnostics() if isinstance(sdk, ReservoirSDK) else {"memory_size": sum(sdk.counts.values())}
    return {
        "arm": arm, "seed": seed, "steps": steps,
        "total_reward": total_reward, "oracle_reward": oracle_reward,
        "regret_vs_oracle": oracle_reward - total_reward,
        "optimal_post_flip": optimal_post_flip, "post_flip_steps": post_flip_steps,
        "optimal_rate_post_flip": optimal_post_flip / max(1, post_flip_steps),
        "adaptation_latency": adaptation_latency,
        "first_flip_step": flip_step, "escalations": escalations,
        "diagnostics": diag, "trace": trace,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--steps", type=int, default=60)
    parser.add_argument("--seeds", type=int, default=5)
    parser.add_argument("--out", default="closed_loop_results")
    args = parser.parse_args()

    seeds = list(range(7, 7 + args.seeds))
    results = {}
    rows = []
    for seed in seeds:
        ctrl = run_arm("control", seed, args.steps)
        treat = run_arm("treatment", seed, args.steps)
        results[seed] = {"control": ctrl, "treatment": treat}
        rows.append({"seed": seed,
                     "control": {k: v for k, v in ctrl.items() if k != "trace"},
                     "treatment": {k: v for k, v in treat.items() if k != "trace"}})

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "summary.json").write_text(
        json.dumps({"schema": "closed_loop_paired_v1", "steps": args.steps,
                    "seeds": seeds, "rows": rows}, indent=2, default=str),
        encoding="utf-8")
    for seed in seeds:
        for arm in ("control", "treatment"):
            (out_dir / f"trace_{arm}_seed{seed}.json").write_text(
                json.dumps(results[seed][arm], indent=2, default=str), encoding="utf-8")

    def agg(arm, key):
        vals = [r[arm][key] for r in rows if r[arm][key] is not None]
        return (round(float(np.mean(vals)), 3), round(float(np.std(vals)), 3), len(vals)) if vals else (None, None, 0)

    print(f"{'metric':28} {'control (mean±sd)':>20} {'treatment (mean±sd)':>20}")
    for key in ("total_reward", "optimal_rate_post_flip", "adaptation_latency", "escalations"):
        c, t = agg("control", key), agg("treatment", key)
        print(f"{key:28} {f'{c[0]}±{c[1]} (n={c[2]})':>20} {f'{t[0]}±{t[1]} (n={t[2]})':>20}")
    print("wrote:", out_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())