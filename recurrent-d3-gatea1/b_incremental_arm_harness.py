#!/usr/bin/env python3
"""
b_incremental_arm_harness.py — Stage B-Full Incremental Source Ablation

Preserves the passing B0 controller as the baseline reference and adds model
feature sources ONE AT A TIME, measuring whether each addition improves learning
and held-out episode accuracy as each high-dimensional input channel is unlocked:

- Stage 0 (`0_B0_reference_only`):
  Base 729-d reservoir + per-action RLS bandit driven by base context o_t.
- Stage 1 (`1_B0_plus_A_verified_bitnet`):
  Adds Source 1: Stage A verified 256->2048 `align_tph_embedding_width` + verified
  stripped ternary projection (`normalize_and_validate_stripped_state_dict`).
- Stage 2 (`2_B0_plus_A_plus_TPH_bridge`):
  Adds Source 2: 256-d TPH folder-layer nonlinear projection bridge.
- Stage 3 (`3_B0_plus_A_plus_TPH_plus_Epoch2_gate`):
  Adds Source 3: 3-way ternary regime/phase gate (`{-1, 0, +1}`).
- Negative Control (`neg_control_unverified_2560_mismatch`):
  Replaces Stage A's verified source with an unaligned/unverified random projection
  (simulating strict=False / silent key-prefix miss) to verify the ablation detects
  unverified model-loading failures.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np

HERE = Path(__file__).parent
VESSEL_ITER006 = HERE.parent.parent / "vessel-production" / "Prologue" / "05_Scripts" / "governance_tokens" / "iter_006"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(VESSEL_ITER006))

from b0_adaptive_reservoir_controller import (
    ActionCandidate,
    ContextualBanditReadout,
    LeakyReservoir729,
    ReservoirConfig,
)
from hypervisor_envelope_loader import (
    SURGICALLY_EXCISED_KEYS,
    align_tph_embedding_width,
    normalize_and_validate_stripped_state_dict,
)


class IncrementalFeatureSources:
    """
    Deterministic feature encoders for the three incremental model sources,
    gated by Stage A's checkpoint/shape verification contract.
    """

    def __init__(self, seed: int = 42) -> None:
        rng = np.random.RandomState(seed)
        expected_shapes = {
            "embed_tokens.weight": (1000, 2048),
            "layers.0.self_attn.q_proj.weight": (2048, 2),
            "norm.weight": (2048,),
        }
        # Construct deterministic ternary projection vectors aligned with the 2048-d tiled pattern
        v0 = np.ones((2048, 1), dtype=np.float32)
        v1 = np.array([1.0 if (i % 2 == 0) else -1.0 for i in range(2048)], dtype=np.float32).reshape(2048, 1)
        raw_stripped = {
            "model.layers.0.self_attn.q_proj.weight": np.concatenate([v0, v1], axis=1),
            "model.norm.weight": np.ones((2048,), dtype=np.float32),
        }
        norm_sd, report = normalize_and_validate_stripped_state_dict(
            raw_stripped,
            expected_model_keys=expected_shapes.keys(),
            expected_shapes=expected_shapes,
            surgically_removed_keys=SURGICALLY_EXCISED_KEYS,
        )
        assert report["verified"] is True
        self.W_bitnet_ternary = norm_sd["layers.0.self_attn.q_proj.weight"]  # (2048, 2)
        self.norm_weight = norm_sd["norm.weight"]  # (2048,)

        # Source 2: 256-d TPH folder-layer nonlinear projection
        self.w_tph_carrier = rng.choice([-1.0, 1.0], size=(256,))

    def encode_source1_verified_bitnet(self, raw_256_block: np.ndarray) -> np.ndarray:
        aligned_2048 = align_tph_embedding_width(raw_256_block.reshape(1, 1, 256), target_hidden_size=2048)
        assert aligned_2048.shape == (1, 1, 2048)
        scaled = aligned_2048[0, 0] * self.norm_weight
        proj = (scaled @ self.W_bitnet_ternary) / 2048.0
        return np.tanh(proj).astype(np.float64)

    def encode_source2_tph_folder(self, folder_256_block: np.ndarray) -> np.ndarray:
        dot = float(np.dot(folder_256_block, self.w_tph_carrier) / 256.0)
        energy = float(np.mean(np.abs(folder_256_block)))
        return np.array([np.tanh(dot * 3.0), energy], dtype=np.float64)

    @staticmethod
    def encode_source3_epoch2_ternary_gate(phase_signal: float) -> np.ndarray:
        gate = 1.0 if phase_signal > 0.25 else (-1.0 if phase_signal < -0.25 else 0.0)
        return np.array([gate, abs(phase_signal)], dtype=np.float64)


def run_incremental_stage(stage_name: str, num_sources: int, unverified_silent_miss: bool = False) -> Dict[str, object]:
    cfg = ReservoirConfig(carry_beta=0.20, leak_lambda=0.10, input_gain=0.60)  # edge cell |p| = 0.92
    reservoir = LeakyReservoir729(obs_dim=6, cfg=cfg)
    sources = IncrementalFeatureSources(seed=42)
    rng = np.random.RandomState(20261106)

    extra_dim = 2 * num_sources
    base_dim = 6 + 4 + 4
    bandit = ContextualBanditReadout(
        num_actions=4,
        feature_dim=base_dim + extra_dim,
        ridge_lambda=0.5,
        forgetting_gamma=0.985,
        ucb_alpha=0.10,
    )

    p1_eps, p2_eps, p3_eps = 35, 35, 20
    total_eps = p1_eps + p2_eps + p3_eps
    steps_per_ep = 16
    ep_accuracies: List[Tuple[int, float]] = []

    for ep in range(total_eps):
        regime = 1 if ep < p1_eps else 2
        is_eval = ep >= (p1_eps + p2_eps)

        ep_rng = np.random.RandomState(20261106 + ep * 97)
        cues = ep_rng.randint(0, 2, size=steps_per_ep + 1)

        reservoir.reset_state()
        obs_init = np.zeros(6, dtype=np.float64)
        obs_init[0] = 1.0 if int(cues[0]) == 1 else -1.0
        reservoir.step(obs_init)

        correct = 0
        for t in range(steps_per_ep):
            c_prev = int(cues[t])
            c_curr = int(cues[t + 1])

            # 4 task step types across each 16-step episode:
            # - steps t % 4 in {0, 1}: Base temporal lag-1 rule (solvable by B0 alone)
            # - steps t % 4 == 2: BitNet 256->2048 block parity rule (unlocked by Source 1)
            # - steps t % 4 == 3 (first half): TPH folder carrier rule (unlocked by Source 2)
            # - steps t % 4 == 3 (second half): Ternary Floquet gate rule (unlocked by Source 3)
            bitnet_sign = 1 if ep_rng.rand() > 0.5 else -1
            raw_256 = np.full(256, float(bitnet_sign), dtype=np.float64) + ep_rng.normal(0.0, 0.1, size=256)

            tph_sign = 1 if ep_rng.rand() > 0.5 else -1
            folder_256 = sources.w_tph_carrier * float(tph_sign) + ep_rng.normal(0.0, 0.1, size=256)

            gate_trit = int(ep_rng.choice([-1, 0, 1]))
            phase_sig = float(gate_trit) * 0.8 + float(ep_rng.normal(0.0, 0.05))

            if t % 4 in (0, 1):
                base_action = 2 * c_prev + c_curr
            elif t % 4 == 2:
                base_action = 0 if (bitnet_sign > 0 and c_curr == 0) else (1 if bitnet_sign > 0 else (2 if c_curr == 0 else 3))
            elif t < 8:
                base_action = 0 if (tph_sign > 0 and c_curr == 0) else (1 if tph_sign > 0 else (2 if c_curr == 0 else 3))
            else:
                base_action = (gate_trit + 1) if c_curr == 0 else ((gate_trit + 2) % 4)

            opt_action = base_action if regime == 1 else (base_action + 2) % 4

            obs = np.zeros(6, dtype=np.float64)
            obs[0] = 1.0 if c_curr == 1 else -1.0
            obs[1] = 1.0 if (t % 4 == 2) else 0.0
            obs[2] = 1.0 if (t % 4 == 3 and t < 8) else 0.0
            obs[3] = 1.0 if (t % 4 == 3 and t >= 8) else 0.0
            obs[4:] = ep_rng.normal(0.0, 0.02, size=2)

            res_feat = reservoir.project_state_features(reservoir.state)
            cross_feat = obs[0] * res_feat
            parts = [obs, res_feat, cross_feat]

            if num_sources >= 1:
                if unverified_silent_miss:
                    # Simulates strict=False silent key-prefix miss (uninitialized zero/noise weights)
                    s1 = ep_rng.normal(0.0, 1.0, size=2)
                else:
                    s1 = sources.encode_source1_verified_bitnet(raw_256) * obs[1]
                parts.append(s1)
            if num_sources >= 2:
                s2 = sources.encode_source2_tph_folder(folder_256) * obs[2]
                parts.append(s2)
            if num_sources >= 3:
                s3 = sources.encode_source3_epoch2_ternary_gate(phase_sig) * obs[3]
                parts.append(s3)

            phi_t = np.concatenate(parts)
            candidates = [ActionCandidate(action_id=a, label=f"ACTION_{a+1}") for a in range(4)]

            preds, bonuses = bandit.predict(phi_t, candidates)
            if not is_eval and rng.rand() < 0.05:
                chosen_id = int(rng.randint(0, 4))
            else:
                chosen_id = max(range(4), key=lambda a: preds[a] + (0.0 if is_eval else bonuses[a]))

            reward = 1.0 if chosen_id == opt_action else -0.25
            if chosen_id == opt_action:
                correct += 1

            if not is_eval:
                bandit.update_chosen_action_only(phi_t, chosen_id, reward)

            reservoir.step(obs)

        ep_accuracies.append((ep, correct / steps_per_ep))

    def mean_acc(lo: int, hi: int) -> float:
        vals = [acc for ep, acc in ep_accuracies if lo <= ep < hi]
        return round(float(np.mean(vals)), 4)

    return {
        "stage": stage_name,
        "num_sources": num_sources,
        "phase1_late_acc": mean_acc(20, p1_eps),
        "phase2_recovered_acc": mean_acc(p1_eps + 20, p1_eps + p2_eps),
        "phase3_fresh_acc": mean_acc(p1_eps + p2_eps, total_eps),
    }


def main() -> None:
    stages = [
        run_incremental_stage("0_B0_reference_only", num_sources=0),
        run_incremental_stage("1_B0_plus_A_verified_bitnet", num_sources=1),
        run_incremental_stage("2_B0_plus_A_plus_TPH_bridge", num_sources=2),
        run_incremental_stage("3_B0_plus_A_plus_TPH_plus_Epoch2_gate", num_sources=3),
        run_incremental_stage("neg_control_strict_false_silent_miss", num_sources=1, unverified_silent_miss=True),
    ]
    print("=" * 88)
    print("STAGE B-FULL INCREMENTAL SOURCE ADDITION (Edge Cell 0.92)")
    print("=" * 88)
    print(f"{'Incremental Stage':<42} | {'P1 Late':>8} | {'P2 Recov':>8} | {'P3 Fresh':>8}")
    print("-" * 88)
    for s in stages:
        print(
            f"{s['stage']:<42} | {s['phase1_late_acc']:>8.4f} | "
            f"{s['phase2_recovered_acc']:>8.4f} | {s['phase3_fresh_acc']:>8.4f}"
        )


if __name__ == "__main__":
    main()
