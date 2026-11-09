#!/usr/bin/env python3
"""
b0_adaptive_reservoir_controller.py — Stage B0: Minimal Testable Nonlinguistic Adaptive Controller

Implements the B0 acceptance specification before multi-arm assembly:
1. Observed context o_t and 729-d reservoir state h_t (tested at both the
   task_floor_confirmation.py edge cell (0.20, 0.10, 0.60), scalar pole 0.92,
   and interior cell (0.20, 0.70, 0.10), scalar pole 0.44).
2. Explicit legal action candidates A_t (with structured parameters).
3. Independent reward estimator per action (damped Recursive Least Squares /
   contextual bandit linear-UCB). Strictly updates ONLY the chosen action's
   estimator using observed scalar reward r_t (zero manufactured rewards for
   unchosen actions).
4. Logged action selection, reward prediction error, and dead-action escape rate.
5. Explicit experimental controls:
   - adaptive_prng: full adaptive controller with seeded PRNG exploration + action-history guard
   - adaptive_rule30: full adaptive controller with Rule 30 center-column proposal dither + action-history guard
   - frozen_after_phase1: learns Phase 1, then freezes updates at the Phase 2 feedback switch
   - frozen_from_start: updates disabled throughout
   - reset_memory: online updates enabled, but reservoir state h_t reset to 0 every step
   - frozen_rule30_no_guard: demonstrates that a shifting Rule 30 stream z_t alone does NOT
     guarantee escaping a dead action when a policy maps stream variation to the same action
     without explicit exploration / action-history controls.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np


# ---------------------------------------------------------------------------
# 1. Exact Rule 30 Center-Column Stream (Experimental Proposal Variation Source)
# ---------------------------------------------------------------------------

class Rule30CenterStream:
    """
    Deterministic Rule 30 center-column bit generator from a single black cell at (t=0, x=0).
    Rule 30 local update: left XOR (center OR right).
    Used strictly as an experimental proposal-variation source (not a learning mechanism).
    """

    def __init__(self) -> None:
        self._row: np.ndarray = np.array([1], dtype=np.uint8)
        self._step: int = 0

    def next_bit(self) -> int:
        center_idx = len(self._row) // 2
        bit = int(self._row[center_idx])
        # Pad with two 0s on each side so the light cone grows by 1 cell left and right
        padded = np.pad(self._row, (2, 2), mode="constant", constant_values=0)
        left = padded[:-2]
        center = padded[1:-1]
        right = padded[2:]
        self._row = np.bitwise_xor(left, np.bitwise_or(center, right)).astype(np.uint8)
        self._step += 1
        return bit

    def next_window(self, width: int = 6) -> Tuple[int, ...]:
        return tuple(self.next_bit() for _ in range(width))


# ---------------------------------------------------------------------------
# 2. Reservoir Core (729-d D3 / task_floor_confirmation Equation)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ReservoirConfig:
    dim: int = 729
    carry_beta: float = 0.20
    leak_lambda: float = 0.10
    input_gain: float = 0.60
    norm_mode: str = "rms_only"
    target_rms: float = 2.35
    proj_seed: int = 42

    @property
    def scalar_carry_pole(self) -> float:
        """Scalar linear carry pole (1 - lambda) + lambda * beta."""
        return (1.0 - self.leak_lambda) + self.leak_lambda * self.carry_beta


class LeakyReservoir729:
    """
    729-d reservoir matching poc_tph_forward.py / task_floor_confirmation.py:
        driven = mesh_out(u_t) + carry_beta * h_t + input_gain * u_t
        h_{t+1} = norm((1 - leak_lambda) * h_t + leak_lambda * driven)
    Also supports state-dependent mesh_out(h_t, u_t) to measure empirical Jacobian
    contraction vs scalar carry pole.
    """

    def __init__(self, obs_dim: int, cfg: ReservoirConfig, state_coupled_mesh: bool = True) -> None:
        self.obs_dim = obs_dim
        self.cfg = cfg
        self.state_coupled_mesh = state_coupled_mesh
        rng = np.random.RandomState(cfg.proj_seed)
        # Scale input projection so RMS(u_t) matches target_rms
        in_scale = cfg.target_rms / math.sqrt(max(obs_dim, 1))
        self.W_in = rng.normal(0.0, in_scale, size=(obs_dim, cfg.dim)).astype(np.float64)
        # Cyclic coordinate shift in 729-d mesh so lag-1, lag-2, ... occupy orthogonal
        # coordinates in R^729 instead of colliding on the same 1-D ray at pole=0.92
        self._shift = obs_dim * 2
        # Build orthonormal readout basis spanning [W_in, shift(W_in)] in R^729
        w0 = self.W_in[:4].T  # (729, 4)
        w1 = np.roll(w0, self._shift, axis=0)
        basis_raw = np.concatenate([w0, w1], axis=1)  # (729, 8)
        Q, _ = np.linalg.qr(basis_raw)
        self.W_probe = Q[:, :4].astype(np.float64)  # lag-1 subspace in R^729
        self.state = np.zeros(cfg.dim, dtype=np.float64)

    def reset_state(self) -> None:
        self.state.fill(0.0)

    def _apply_norm(self, x: np.ndarray) -> np.ndarray:
        if self.cfg.norm_mode == "unnormalized":
            return x
        if self.cfg.norm_mode == "rms_only":
            rms = math.sqrt(float(np.mean(x * x)) + 1e-8)
            return x * (self.cfg.target_rms / (rms + 1e-8))
        std = float(np.std(x)) + 1e-8
        return (x - float(np.mean(x))) / std

    def step(self, obs_vec: np.ndarray, reset_before_step: bool = False) -> np.ndarray:
        if reset_before_step:
            self.state.fill(0.0)
        u_t = obs_vec @ self.W_in
        shifted_state = np.roll(self.state, self._shift) if self.state_coupled_mesh else self.state
        mesh_out = np.tanh(u_t + 0.50 * shifted_state) if self.state_coupled_mesh else np.tanh(u_t)
        cb = self.cfg.carry_beta
        ig = self.cfg.input_gain
        ll = self.cfg.leak_lambda
        driven = mesh_out + cb * shifted_state + ig * u_t
        h_next = (1.0 - ll) * shifted_state + ll * driven
        self.state = self._apply_norm(h_next)
        return self.state.copy()

    def project_state_features(self, h: Optional[np.ndarray] = None) -> np.ndarray:
        vec = self.state if h is None else h
        raw = vec @ self.W_probe
        norm = float(np.linalg.norm(raw))
        if norm < 1e-8:
            return np.zeros_like(raw)
        return raw / norm

    def measure_empirical_contraction(self, obs_seq: Sequence[np.ndarray], seed: int = 123) -> float:
        """
        Measures empirical state-perturbation contraction ratio ||h'_t - h_t|| / ||h'_{t-1} - h_{t-1}||
        under identical input drive obs_seq.
        """
        rng = np.random.RandomState(seed)
        saved = self.state.copy()
        self.reset_state()
        for obs in obs_seq[:5]:
            self.step(obs)
        h_clean = self.state.copy()
        delta0 = rng.normal(0.0, 0.1, size=self.cfg.dim)
        h_pert = h_clean + delta0
        ratios: List[float] = []
        for obs in obs_seq[5:]:
            self.state = h_clean
            h_clean = self.step(obs)
            self.state = h_pert
            h_pert = self.step(obs)
            d_prev = float(np.linalg.norm(delta0))
            delta_now = h_pert - h_clean
            d_now = float(np.linalg.norm(delta_now))
            if d_prev > 1e-9:
                ratios.append(d_now / d_prev)
            delta0 = delta_now
        self.state = saved
        return float(np.mean(ratios)) if ratios else 1.0


# ---------------------------------------------------------------------------
# 3. Structured Action Candidate & Per-Action Contextual Bandit Estimator
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ActionCandidate:
    action_id: int
    label: str
    coords: Optional[Tuple[int, int]] = None


@dataclass
class ActionSelectionLog:
    step: int
    episode: int
    regime: int
    legal_action_ids: List[int]
    predicted_rewards: Dict[int, float]
    uncertainty_bonuses: Dict[int, float]
    chosen_action_id: int
    chosen_coords: Optional[Tuple[int, int]]
    observed_reward: float
    optimal_action_id: int
    is_optimal: bool
    state_changed: bool
    exploration_triggered: bool
    history_penalty_applied: bool


class ContextualBanditReadout:
    """
    Maintains one independent damped Recursive Least Squares (RLS) linear estimator
    per discrete action a in {0..num_actions-1}:
        r_hat(x, a) = theta_a^T x
    Update rule:
        Updates ONLY theta_{a_chosen} and P_{a_chosen} using observed scalar reward r_t.
        Unchosen actions receive ZERO updates and ZERO manufactured counterfactual rewards.
    """

    def __init__(
        self,
        num_actions: int,
        feature_dim: int,
        ridge_lambda: float = 1.0,
        forgetting_gamma: float = 0.96,
        ucb_alpha: float = 0.25,
    ) -> None:
        self.num_actions = num_actions
        self.feature_dim = feature_dim + 1  # +1 for intercept bias term
        self.ridge_lambda = ridge_lambda
        self.forgetting_gamma = forgetting_gamma
        self.ucb_alpha = ucb_alpha

        self.theta = np.zeros((num_actions, self.feature_dim), dtype=np.float64)
        self.P = np.array(
            [np.eye(self.feature_dim, dtype=np.float64) / ridge_lambda for _ in range(num_actions)]
        )
        self.action_counts = np.zeros(num_actions, dtype=np.int64)

    def _augment(self, features: np.ndarray) -> np.ndarray:
        return np.concatenate([features.astype(np.float64), np.array([1.0], dtype=np.float64)])

    def predict(self, features: np.ndarray, legal_actions: Sequence[ActionCandidate]) -> Tuple[Dict[int, float], Dict[int, float]]:
        x = self._augment(features)
        preds: Dict[int, float] = {}
        bonuses: Dict[int, float] = {}
        for cand in legal_actions:
            a = cand.action_id
            preds[a] = float(self.theta[a] @ x)
            var = float(x @ self.P[a] @ x)
            bonuses[a] = self.ucb_alpha * math.sqrt(max(var, 0.0))
        return preds, bonuses

    def update_chosen_action_only(
        self,
        features: np.ndarray,
        chosen_action_id: int,
        observed_reward: float,
    ) -> float:
        """
        Updates strictly the chosen action's parameters (theta[a], P[a]) from observed_reward.
        Returns the prediction error (observed_reward - predicted_reward).
        """
        a = int(chosen_action_id)
        x = self._augment(features)
        pred = float(self.theta[a] @ x)
        err = float(observed_reward) - pred

        # Damped RLS covariance update for non-stationary adaptation
        P_prior = self.P[a] / self.forgetting_gamma
        Px = P_prior @ x
        denom = 1.0 + float(x @ Px)
        gain = Px / denom
        self.theta[a] = self.theta[a] + gain * err
        self.P[a] = P_prior - np.outer(gain, Px)
        self.action_counts[a] += 1
        return err


# ---------------------------------------------------------------------------
# 4. Non-Stationary Temporal Contextual Environment (Stage B0 Testbed)
# ---------------------------------------------------------------------------

class TemporalSwitchingEnvironment:
    """
    Controlled temporal contextual bandit / MDP environment where:
    - Observation o_t is a 6-d context vector encoding current cue c_t in {0, 1}
      plus continuous context coordinates (u, v) and step phase.
    - The true optimal action a*_t in A_t depends on BOTH the current cue c_t (in o_t)
      AND the previous step's cue c_{t-1} (which is NOT in o_t and must be carried in
      reservoir memory h_t):
          history_class = 2 * c_{t-1} + c_t  in {0, 1, 2, 3}
    - Regime 1 (Phase 1): optimal action is a* = history_class
    - Regime 2 (Phase 2 & Phase 3 after feedback switch): optimal action is
          a* = (history_class + 2) % 4  (complete inversion of optimal action mapping!)
    - If the agent selects an action that fails (a != a*), the environment marks
      `state_changed = False` (simulating a dead/no-op move in ARC) and returns negative reward.
    """

    def __init__(self, obs_dim: int = 6, num_actions: int = 4) -> None:
        self.obs_dim = obs_dim
        self.num_actions = num_actions

    def generate_episode(
        self,
        episode_idx: int,
        steps_per_episode: int,
        regime: int,
        seed: int,
    ) -> Tuple[np.ndarray, List[Tuple[np.ndarray, int, List[ActionCandidate]]]]:
        rng = np.random.RandomState(seed + episode_idx * 97)
        cues = rng.randint(0, 2, size=steps_per_episode + 1)
        trajectory: List[Tuple[np.ndarray, int, List[ActionCandidate]]] = []

        obs_init = np.zeros(self.obs_dim, dtype=np.float64)
        obs_init[0] = 1.0 if int(cues[0]) == 1 else -1.0

        for t in range(steps_per_episode):
            c_prev = int(cues[t])
            c_curr = int(cues[t + 1])
            hist_class = 2 * c_prev + c_curr

            if regime == 1:
                opt_action = hist_class
            else:
                opt_action = (hist_class + 2) % self.num_actions

            # Observation o_t contains ONLY current cue c_curr (NOT c_prev!) plus noise/coords
            obs = np.zeros(self.obs_dim, dtype=np.float64)
            obs[0] = 1.0 if c_curr == 1 else -1.0
            obs[1] = float(t) / float(max(steps_per_episode, 1))
            obs[2:] = rng.normal(0.0, 0.05, size=self.obs_dim - 2)

            # Explicit legal action candidates with coordinates
            # Every 5th step, restrict legal actions to a 3-action subset (always keeping opt_action legal)
            all_ids = list(range(self.num_actions))
            if t % 5 == 4:
                blocked = (opt_action + 1) % self.num_actions
                legal_ids = [a for a in all_ids if a != blocked]
            else:
                legal_ids = all_ids

            candidates = [
                ActionCandidate(
                    action_id=a,
                    label=f"ACTION_{a + 1}",
                    coords=((a * 8 + c_curr * 4) % 64, (a * 12 + t) % 64),
                )
                for a in legal_ids
            ]
            trajectory.append((obs, opt_action, candidates))
        return obs_init, trajectory

    @staticmethod
    def evaluate_action(
        chosen_action_id: int,
        optimal_action_id: int,
        repeated_dead_action: bool,
    ) -> Tuple[float, bool]:
        if chosen_action_id == optimal_action_id:
            return 1.0, True
        if repeated_dead_action:
            return -1.0, False
        return -0.25, False


# ---------------------------------------------------------------------------
# 5. Controller Runner with Explicit Experimental Controls
# ---------------------------------------------------------------------------

@dataclass
class ControllerMode:
    name: str
    enable_updates: bool = True
    freeze_at_phase2: bool = False
    reset_reservoir_each_step: bool = False
    exploration_source: str = "prng"  # "prng" | "rule30" | "none"
    enable_dead_action_guard: bool = True
    epsilon: float = 0.05
    ucb_alpha: float = 0.12


def run_b0_experiment(
    mode: ControllerMode,
    reservoir_cfg: ReservoirConfig,
    phase1_episodes: int = 35,
    phase2_episodes: int = 35,
    phase3_eval_episodes: int = 20,
    steps_per_episode: int = 16,
    base_seed: int = 20261106,
) -> Dict[str, object]:
    env = TemporalSwitchingEnvironment(obs_dim=6, num_actions=4)
    reservoir = LeakyReservoir729(obs_dim=6, cfg=reservoir_cfg)
    feature_dim = 6 + 4 + 4  # 6-d current obs + 4-d reservoir lag-1 subspace + 4-d bilinear (obs * res_state)
    bandit = ContextualBanditReadout(
        num_actions=4,
        feature_dim=feature_dim,
        ridge_lambda=0.5,
        forgetting_gamma=0.985,
        ucb_alpha=mode.ucb_alpha if mode.exploration_source != "none" else 0.0,
    )
    rng = np.random.RandomState(base_seed)
    r30 = Rule30CenterStream()

    # If testing frozen_rule30_no_guard, initialize theta[0] with a positive bias so action 0
    # dominates even as Rule 30 stream dither fluctuates slightly
    if mode.name == "frozen_rule30_no_guard":
        bandit.theta[0, -1] = 1.5

    total_episodes = phase1_episodes + phase2_episodes + phase3_eval_episodes
    first_attempt_logs: List[ActionSelectionLog] = []
    retry_dead_repeats = 0
    retry_opportunities = 0
    global_step = 0

    for ep in range(total_episodes):
        if ep < phase1_episodes:
            regime = 1
            is_eval_phase3 = False
        elif ep < phase1_episodes + phase2_episodes:
            regime = 2
            is_eval_phase3 = False
        else:
            regime = 2
            is_eval_phase3 = True

        # Reset reservoir at episode boundary and seed with initial cue observation
        reservoir.reset_state()
        obs_init, traj = env.generate_episode(ep, steps_per_episode, regime=regime, seed=base_seed)
        if not mode.reset_reservoir_each_step:
            reservoir.step(obs_init, reset_before_step=False)

        for t, (obs, opt_action, candidates) in enumerate(traj):
            # Read reservoir memory h_{t-1} (which holds lagged cue history)
            if mode.reset_reservoir_each_step:
                reservoir.reset_state()
                res_feat = np.zeros(4, dtype=np.float64)
            else:
                res_feat = reservoir.project_state_features(reservoir.state)

            cross_feat = obs[0] * res_feat
            phi_t = np.concatenate([obs, res_feat, cross_feat])

            legal_ids = [c.action_id for c in candidates]
            cand_map = {c.action_id: c for c in candidates}

            # Within-state dead-action set (cleared once state advances to t+1)
            dead_in_current_state: set[int] = set()

            for attempt in range(2):
                preds, bonuses = bandit.predict(phi_t, candidates)
                scores: Dict[int, float] = {}
                history_penalty_applied = False
                for a in legal_ids:
                    bonus = 0.0 if is_eval_phase3 else bonuses[a]
                    if mode.name == "frozen_rule30_no_guard":
                        z_bits = r30.next_window(4)
                        dither = 0.05 * (sum(z_bits) / 4.0 - 0.5)
                    else:
                        dither = 0.0
                    penalty = 0.0
                    if mode.enable_dead_action_guard and a in dead_in_current_state:
                        penalty = -2.0
                        history_penalty_applied = True
                    scores[a] = preds[a] + bonus + dither + penalty

                exploration_triggered = False
                eps_now = 0.0 if is_eval_phase3 else mode.epsilon
                if eps_now > 0.0 and mode.exploration_source in ("prng", "rule30"):
                    if mode.exploration_source == "prng":
                        trigger = rng.rand() < eps_now
                    else:
                        w4 = r30.next_window(4)
                        trigger = (w4 == (1, 0, 1, 1))
                    if trigger:
                        exploration_triggered = True
                        non_dead = [a for a in legal_ids if a not in dead_in_current_state] or legal_ids
                        if mode.exploration_source == "prng":
                            chosen_id = int(non_dead[rng.randint(0, len(non_dead))])
                        else:
                            w6 = r30.next_window(6)
                            idx = sum(bit << i for i, bit in enumerate(w6)) % len(non_dead)
                            chosen_id = int(non_dead[idx])
                    else:
                        chosen_id = max(legal_ids, key=lambda a: scores[a])
                else:
                    chosen_id = max(legal_ids, key=lambda a: scores[a])

                repeated_dead = chosen_id in dead_in_current_state
                reward, state_changed = env.evaluate_action(chosen_id, opt_action, repeated_dead)

                if attempt == 1:
                    retry_opportunities += 1
                    if repeated_dead:
                        retry_dead_repeats += 1

                can_update = mode.enable_updates and not (mode.freeze_at_phase2 and ep >= phase1_episodes)
                if can_update and not is_eval_phase3:
                    bandit.update_chosen_action_only(phi_t, chosen_id, reward)

                if attempt == 0:
                    first_attempt_logs.append(
                        ActionSelectionLog(
                            step=global_step,
                            episode=ep,
                            regime=regime,
                            legal_action_ids=legal_ids,
                            predicted_rewards={k: round(v, 4) for k, v in preds.items()},
                            uncertainty_bonuses={k: round(v, 4) for k, v in bonuses.items()},
                            chosen_action_id=chosen_id,
                            chosen_coords=cand_map[chosen_id].coords,
                            observed_reward=reward,
                            optimal_action_id=opt_action,
                            is_optimal=(chosen_id == opt_action),
                            state_changed=state_changed,
                            exploration_triggered=exploration_triggered,
                            history_penalty_applied=history_penalty_applied,
                        )
                    )
                global_step += 1
                if state_changed:
                    break
                dead_in_current_state.add(chosen_id)

            # Advance reservoir with current step's observation o_t
            reservoir.step(obs, reset_before_step=mode.reset_reservoir_each_step)

    def summarize_slice(ep_lo: int, ep_hi: int) -> Dict[str, float]:
        sub = [rec for rec in first_attempt_logs if ep_lo <= rec.episode < ep_hi]
        if not sub:
            return {"accuracy": 0.0, "mean_reward": 0.0, "dead_repeat_rate": 0.0}
        acc = sum(1 for r in sub if r.is_optimal) / len(sub)
        mean_r = sum(r.observed_reward for r in sub) / len(sub)
        dead_rep = retry_dead_repeats / max(retry_opportunities, 1)
        return {
            "accuracy": round(acc, 4),
            "mean_reward": round(mean_r, 4),
            "dead_repeat_rate": round(dead_rep, 4),
        }

    p1_late = summarize_slice(max(0, phase1_episodes - 15), phase1_episodes)
    p2_early = summarize_slice(phase1_episodes, phase1_episodes + 10)
    p2_late = summarize_slice(phase1_episodes + phase2_episodes - 15, phase1_episodes + phase2_episodes)
    p3_fresh = summarize_slice(phase1_episodes + phase2_episodes, total_episodes)

    # Measure empirical contraction on one episode trajectory
    _, sample_traj = env.generate_episode(0, 20, regime=1, seed=base_seed)
    sample_obs = [x[0] for x in sample_traj]
    emp_contraction = reservoir.measure_empirical_contraction(sample_obs)

    return {
        "mode": mode.name,
        "reservoir_cell": (reservoir_cfg.carry_beta, reservoir_cfg.leak_lambda, reservoir_cfg.input_gain),
        "scalar_carry_pole": round(reservoir_cfg.scalar_carry_pole, 4),
        "empirical_perturbation_ratio": round(emp_contraction, 4),
        "phase1_late_15ep": p1_late,
        "phase2_transition_10ep": p2_early,
        "phase2_recovered_15ep": p2_late,
        "phase3_fresh_episodes": p3_fresh,
        "action_counts": bandit.action_counts.tolist(),
    }


def verify_unchosen_action_invariance() -> bool:
    """
    Unit test verifying that updating the chosen action's estimator leaves all
    unchosen actions' weights and covariance matrices bitwise identical.
    """
    bandit = ContextualBanditReadout(num_actions=4, feature_dim=10)
    x = np.linspace(-0.5, 0.5, 10)
    theta_before = bandit.theta.copy()
    P_before = bandit.P.copy()

    bandit.update_chosen_action_only(x, chosen_action_id=2, observed_reward=0.85)

    unchosen_unchanged = all(
        np.array_equal(bandit.theta[a], theta_before[a]) and np.array_equal(bandit.P[a], P_before[a])
        for a in (0, 1, 3)
    )
    chosen_changed = not np.array_equal(bandit.theta[2], theta_before[2])
    return bool(unchosen_unchanged and chosen_changed)


def main() -> None:
    assert verify_unchosen_action_invariance(), "Counterfactual update invariance check failed!"

    edge_cfg = ReservoirConfig(carry_beta=0.20, leak_lambda=0.10, input_gain=0.60)      # |p| = 0.92
    interior_cfg = ReservoirConfig(carry_beta=0.20, leak_lambda=0.70, input_gain=0.10)  # |p| = 0.44

    modes = [
        ControllerMode(name="adaptive_prng", enable_updates=True, exploration_source="prng"),
        ControllerMode(name="adaptive_rule30", enable_updates=True, exploration_source="rule30"),
        ControllerMode(name="frozen_after_phase1", enable_updates=True, freeze_at_phase2=True, exploration_source="prng"),
        ControllerMode(name="reset_memory", enable_updates=True, reset_reservoir_each_step=True, exploration_source="prng"),
        ControllerMode(name="frozen_from_start", enable_updates=False, exploration_source="prng"),
        ControllerMode(
            name="frozen_rule30_no_guard",
            enable_updates=False,
            exploration_source="none",
            enable_dead_action_guard=False,
        ),
    ]

    results_edge = [run_b0_experiment(m, edge_cfg) for m in modes]
    results_interior = [
        run_b0_experiment(modes[0], interior_cfg),
        run_b0_experiment(modes[1], interior_cfg),
        run_b0_experiment(modes[3], interior_cfg),
    ]

    by_name = {r["mode"]: r for r in results_edge}
    acc_adaptive_p3 = by_name["adaptive_prng"]["phase3_fresh_episodes"]["accuracy"]
    acc_r30_p3 = by_name["adaptive_rule30"]["phase3_fresh_episodes"]["accuracy"]
    acc_frozen_p3 = by_name["frozen_after_phase1"]["phase3_fresh_episodes"]["accuracy"]
    acc_memoryless_p3 = by_name["reset_memory"]["phase3_fresh_episodes"]["accuracy"]
    dead_no_guard = by_name["frozen_rule30_no_guard"]["phase3_fresh_episodes"]["dead_repeat_rate"]

    acceptance = {
        "unchosen_action_invariance_verified": True,
        "adapts_after_feedback_switch": by_name["adaptive_prng"]["phase2_recovered_15ep"]["accuracy"] >= 0.85,
        "outperforms_frozen_after_phase1_on_fresh_episodes": (acc_adaptive_p3 - acc_frozen_p3) >= 0.50,
        "outperforms_reset_memory_on_fresh_episodes": (acc_adaptive_p3 - acc_memoryless_p3) >= 0.30,
        "rule30_without_guard_repeats_dead_actions": dead_no_guard >= 0.50,
    }
    acceptance["B0_ALL_PASS"] = all(acceptance.values())

    out_dir = Path(__file__).parent / "runs"
    out_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_path = out_dir / f"b0_acceptance_{ts}.json"
    payload = {
        "stage": "B0_minimal_adaptive_controller",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "acceptance_checks": acceptance,
        "edge_cell_092_results": results_edge,
        "interior_cell_044_results": results_interior,
    }
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    print("=" * 98)
    print("STAGE B0 ACCEPTANCE TEST — Edge Cell (0.20, 0.10, 0.60) [scalar pole = 0.92]")
    print("=" * 98)
    print(
        f"{'Mode':<24} | {'P1 Late Acc':>11} | {'P2 Trans':>8} | {'P2 Recov':>8} | "
        f"{'P3 Fresh Acc':>12} | {'P3 Mean R':>9} | {'DeadRep%':>8}"
    )
    print("-" * 98)
    for r in results_edge:
        p1 = r["phase1_late_15ep"]["accuracy"]
        p2t = r["phase2_transition_10ep"]["accuracy"]
        p2r = r["phase2_recovered_15ep"]["accuracy"]
        p3 = r["phase3_fresh_episodes"]["accuracy"]
        p3m = r["phase3_fresh_episodes"]["mean_reward"]
        dr = r["phase3_fresh_episodes"]["dead_repeat_rate"]
        print(f"{r['mode']:<24} | {p1:>11.4f} | {p2t:>8.4f} | {p2r:>8.4f} | {p3:>12.4f} | {p3m:>9.4f} | {dr:>8.4f}")

    print("\n" + "=" * 98)
    print("INTERIOR CELL COMPARISON — (0.20, 0.70, 0.10) [scalar pole = 0.44]")
    print("=" * 98)
    for r in results_interior:
        p1 = r["phase1_late_15ep"]["accuracy"]
        p2r = r["phase2_recovered_15ep"]["accuracy"]
        p3 = r["phase3_fresh_episodes"]["accuracy"]
        p3m = r["phase3_fresh_episodes"]["mean_reward"]
        print(
            f"{r['mode']:<24} | pole={r['scalar_carry_pole']:<6} | emp_ratio={r['empirical_perturbation_ratio']:<6} | "
            f"P1={p1:.4f} | P2_rec={p2r:.4f} | P3_fresh={p3:.4f} (R={p3m:.4f})"
        )

    print("\nAcceptance Checks:", json.dumps(acceptance, indent=2))
    print(f"Saved report -> {out_path}")
    if not acceptance["B0_ALL_PASS"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
