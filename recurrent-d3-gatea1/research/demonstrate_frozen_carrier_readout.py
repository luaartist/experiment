#!/usr/bin/env python3
"""
demonstrate_frozen_carrier_readout.py
=====================================
Falsifiable, zero-leakage demonstration that:
  1. A strictly FROZEN reservoir carrier (weights W_in, W_mesh and recurrence parameters
     (beta, lambda, g, RMS=2.35) or symplectic (m, gamma, k_eff, dt) fixed prior to seeing data)
     retains specified pieces of held-out temporal information across time steps.
  2. Simple Ridge / bilinear readouts fit on a training split recover that held-out information
     on a disjoint held-out test split significantly better than:
       (a) Constant baseline (training-set mean / majority class),
       (c) Direct instantaneous linear baseline (Ridge on current input u_t / o_t alone), and
       (d) Direct instantaneous nonlinear baseline (Ridge on [u_t, tanh(u_t), u_t (x) u_t]
           with carrier state reset to zero every step).

Evaluates four distinct tasks across the repository's frozen carrier architectures:
  - Experiment 1: Continuous Lag-k Signal & Exponential-Trace Reconstruction (s_{t-k} in R^4 for k = 1..5,
                  plus the exact 1-pole history trace h_{t-1}) on disjoint i.i.d. sequences
                  (N_train = 1200, washout = 100, N_test = 600) across:
                    * Carrier 1A: Frozen Isotropic Scalar-Pole Carrier (`modal_d3_recurrent_loop.py` / `poc_tph_forward.py`)
                    * Carrier 1B: Frozen Shift-Mixed 729-D Carrier (`b0_adaptive_reservoir_controller.py`)
                    * Carrier 1C: Frozen Symplectic Velocity-Verlet Oscillator (`modal_physical_energy_reservoir.py`)
  - Experiment 2: Discrete Held-Out Temporal Context Recovery (60 Train Episodes = 960 steps ->
                  30 Held-Out Test Episodes = 480 steps):
                    * Subtask 2A: Lag-1 binary cue c_{t-1} in {0, 1}
                    * Subtask 2B: 4-way temporal transition class (2*c_{t-1} + c_t) in {0, 1, 2, 3}
                    * Subtask 2C: Delayed temporal XOR (c_t XOR c_{t-1}) in {0, 1}
  - Experiment 3: Checklist 11.8(c) Stream A vs. Stream B Discrimination (`task_floor_confirmation.py`)
                  under A.2 perturbation at t=50, isolating the Ambiguous Coincidence Steps
                  (t mod 4 in {0, 1}) where u_t^A == u_t^B identically (capping any direct baseline at 50.0%).
  - Experiment 4: Real ARC-AGI-3 Game Telemetry (`modal_volume_reports/tph_probe_report.json`, 400 steps across 5 games),
                  training on Games 1-3 (`ar25`, `bp35`, `cd82`) and evaluating on Held-Out Games 4-5 (`cn04`, `dc22`)
                  to recover the held-out temporal board-step transition delta (o_t - o_{t-1}) and lag-1 board state.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np

REPO_ROOT = Path(r"C:\Users\walla\source\repos")
EXP_ROOT = REPO_ROOT / "experiment" / "recurrent-d3-gatea1"
OUT_JSON = EXP_ROOT / "research" / "frozen_carrier_readout_demonstration_results.json"


# ---------------------------------------------------------------------------
# Ridge Regression & Classification Readout Utilities (Fit on Train ONLY)
# ---------------------------------------------------------------------------

def fit_ridge(X_train: np.ndarray, Y_train: np.ndarray, l2_reg: float = 1.0) -> Tuple[np.ndarray, Tuple[np.ndarray, np.ndarray], np.ndarray]:
    """
    Fits a scale-invariant multi-target Ridge regression model
        Y_hat = ((X - mu_X) / sd_X) @ W + mu_Y
    strictly on (X_train, Y_train), where mu_X, sd_X, mu_Y are computed on X_train, Y_train only.
    """
    if X_train.ndim == 1:
        X_train = X_train[:, None]
    if Y_train.ndim == 1:
        Y_train = Y_train[:, None]
    mu_X = X_train.mean(axis=0, keepdims=True)
    sd_X = X_train.std(axis=0, keepdims=True)
    sd_X = np.where(sd_X > 1e-12, sd_X, 1.0)
    mu_Y = Y_train.mean(axis=0, keepdims=True)
    Xc = (X_train - mu_X) / sd_X
    Yc = Y_train - mu_Y
    d = Xc.shape[1]
    G = Xc.T @ Xc + l2_reg * np.eye(d, dtype=np.float64)
    W = np.linalg.solve(G, Xc.T @ Yc)
    return W, (mu_X, sd_X), mu_Y


def predict_ridge(X_test: np.ndarray, W: np.ndarray, norm_X: Tuple[np.ndarray, np.ndarray], mu_Y: np.ndarray) -> np.ndarray:
    if X_test.ndim == 1:
        X_test = X_test[:, None]
    mu_X, sd_X = norm_X
    return ((X_test - mu_X) / sd_X) @ W + mu_Y


def eval_regression_and_sign(Y_true: np.ndarray, Y_pred: np.ndarray, Y_train_mean: np.ndarray) -> Dict[str, float]:
    """
    Computes held-out R^2 (relative to training-set mean), MSE, Pearson r, and binary sign accuracy.
    """
    if Y_true.ndim == 1:
        Y_true = Y_true[:, None]
    if Y_pred.ndim == 1:
        Y_pred = Y_pred[:, None]
    ss_res = float(np.sum((Y_true - Y_pred) ** 2))
    ss_tot = float(np.sum((Y_true - Y_train_mean) ** 2)) + 1e-12
    r2 = 1.0 - (ss_res / ss_tot)
    mse = float(np.mean((Y_true - Y_pred) ** 2))

    corrs = []
    for j in range(Y_true.shape[1]):
        yt = Y_true[:, j] - np.mean(Y_true[:, j])
        yp = Y_pred[:, j] - np.mean(Y_pred[:, j])
        denom = float(np.linalg.norm(yt) * np.linalg.norm(yp))
        corrs.append(float(np.dot(yt, yp) / denom) if denom > 1e-12 else 0.0)

    sign_acc = float(np.mean(np.sign(Y_pred) == np.sign(Y_true)))
    return {
        "r2_held_out": round(r2, 5),
        "mse_held_out": round(mse, 5),
        "pearson_r_held_out": round(float(np.mean(corrs)), 5),
        "sign_accuracy_held_out": round(sign_acc, 5),
    }


def apply_rms_norm(x: np.ndarray, target_rms: float = 2.35) -> np.ndarray:
    rms = math.sqrt(float(np.mean(x * x)) + 1e-8)
    return x * (target_rms / (rms + 1e-8))


# ---------------------------------------------------------------------------
# Experiment 1: Continuous Lag-k Signal & History Trace Reconstruction
# ---------------------------------------------------------------------------

def run_experiment_1_continuous_lag_recovery() -> Dict[str, Any]:
    """
    Drives three frozen 729-D carriers with an i.i.d. 4-D Gaussian signal s_t ~ N(0, I_4)
    projected into R^729 via a frozen random projection W_in.
    Splits strictly into:
      - Washout: steps 0..99 (discarded)
      - Train:   steps 100..1299 (N_train = 1200)
      - Gap/Washout before Test: steps 1300..1399 (discarded, > 3x memory horizon)
      - Held-Out Test: steps 1400..1999 (N_test = 600)
    Targets at step t:
      - Individual lagged inputs s_{t - k} for lags k in {1, 2, 3, 4, 5}.
      - Exponentially weighted past history trace bar_s_{t-1} = (1-p) sum_{k=1}^infty p^{k-1} s_{t-k}
        (the exact sufficient statistic carried by an isotropic 1-pole filter).
    """
    rng = np.random.default_rng(20261109)
    n_total = 2000
    d_sig = 4
    n_dim = 729
    target_rms = 2.35

    # Frozen input projection W_in: (4, 729) and its exact pseudoinverse P_in: (729, 4)
    W_in = rng.normal(0.0, target_rms / math.sqrt(d_sig), size=(d_sig, n_dim)).astype(np.float64)
    P_in = np.linalg.pinv(W_in)  # (729, 4) such that (S @ W_in) @ P_in == S

    # Disjoint i.i.d. signal sequence s_t ~ N(0, I_4)
    S = rng.standard_normal((n_total, d_sig)).astype(np.float64)
    U = S @ W_in  # (n_total, 729)

    # Edge corridor parameters: beta = 0.20, lambda = 0.10, g = 0.60 -> |p| = 0.92
    beta, lam, gain = 0.20, 0.10, 0.60
    pole_p = (1.0 - lam) + lam * beta  # 0.92

    # Compute exact 1-pole exponential history traces of past inputs:
    # (a) Fast 5-step trace (p = 0.80): H_trace_fast[t] = 0.80 * H_trace_fast[t-1] + 0.20 * S[t-1]
    # (b) Physical symplectic damping trace (p = 1 - gamma*dt = 0.9875): H_trace_verlet[t] = 0.9875 * H_trace_verlet[t-1] + 0.0125 * S[t-1]
    H_trace_fast = np.zeros((n_total, d_sig), dtype=np.float64)
    H_trace_verlet = np.zeros((n_total, d_sig), dtype=np.float64)
    p_fast = 0.80
    p_verlet = 1.0 - (0.25 * 0.05)  # 0.9875
    for t in range(1, n_total):
        H_trace_fast[t] = p_fast * H_trace_fast[t - 1] + (1.0 - p_fast) * S[t - 1]
        H_trace_verlet[t] = p_verlet * H_trace_verlet[t - 1] + (1.0 - p_verlet) * S[t - 1]

    # --- Carrier 1A: Frozen Isotropic Scalar-Pole Carrier (`modal_d3_recurrent_loop.py` / `poc_tph_forward.py`) ---
    X_iso = np.zeros((n_total, n_dim), dtype=np.float64)
    M_direct = np.tanh(U)
    x_cur = np.zeros(n_dim, dtype=np.float64)
    for t in range(n_total):
        driven = M_direct[t] + beta * x_cur + gain * U[t]
        x_next = (1.0 - lam) * x_cur + lam * driven
        x_cur = apply_rms_norm(x_next, target_rms=target_rms)
        X_iso[t] = x_cur

    # Project 729-D isotropic state and instantaneous mesh drive onto frozen 4-D subspace P_in
    Z_iso = X_iso @ P_in  # (n_total, 4)
    M_proj = M_direct @ P_in  # (n_total, 4)

    # --- Carrier 1B: Frozen Shift-Mixed 729-D Reservoir Carrier (`b0_adaptive_reservoir_controller.py`) ---
    shift_step = 16
    X_shift = np.zeros((n_total, n_dim), dtype=np.float64)
    x_cur = np.zeros(n_dim, dtype=np.float64)
    for t in range(n_total):
        x_rolled = np.roll(x_cur, shift_step)
        mesh_out = np.tanh(U[t] + 0.50 * x_rolled)
        driven = mesh_out + beta * x_rolled + gain * U[t]
        x_next = (1.0 - lam) * x_rolled + lam * driven
        x_cur = apply_rms_norm(x_next, target_rms=target_rms)
        X_shift[t] = x_cur

    # Build frozen multi-lag subspace basis [W_in, roll(W_in, 16), ..., roll(W_in, 5*16)] via QR (24-D frozen probe)
    shifted_blocks = [np.roll(W_in.T, k * shift_step, axis=0) for k in range(6)]
    Q_shift_basis, _ = np.linalg.qr(np.hstack(shifted_blocks))  # (729, 24) frozen orthonormal basis
    Z_shift_24 = X_shift @ Q_shift_basis  # (n_total, 24)

    # --- Carrier 1C: Frozen Symplectic Velocity-Verlet Oscillator (`modal_physical_energy_reservoir.py`) ---
    mass, gamma, k_eff, dt = 1.0, 0.25, 0.00158915, 0.05
    active_idx = [i * 33 - 1 for i in range(1, (n_dim // 33) + 1)]
    mask = np.zeros(n_dim, dtype=np.float64)
    mask[active_idx] = 1.0
    ap_gain = 0.1 + 0.9 * mask
    W_in_masked = W_in * ap_gain[None, :]
    P_in_masked = np.linalg.pinv(W_in_masked)  # (729, 4)

    Q_verlet = np.zeros((n_total, n_dim), dtype=np.float64)
    P_verlet = np.zeros((n_total, n_dim), dtype=np.float64)
    q_cur = np.zeros(n_dim, dtype=np.float64)
    p_cur = np.zeros(n_dim, dtype=np.float64)
    f_cur = np.zeros(n_dim, dtype=np.float64)
    for t in range(n_total):
        p_half = p_cur + 0.5 * f_cur * dt
        v_half = p_half / mass
        q_cur = q_cur + v_half * dt
        f_cur = -k_eff * q_cur - gamma * v_half + ap_gain * U[t]
        p_cur = p_half + 0.5 * f_cur * dt
        Q_verlet[t] = q_cur
        P_verlet[t] = p_cur

    Z_q_verlet = Q_verlet @ P_in_masked  # (n_total, 4)
    Z_p_verlet = P_verlet @ P_in_masked  # (n_total, 4)

    train_idx = np.arange(100, 1300)
    test_idx = np.arange(1400, 2000)

    Phi_direct_lin = S
    Phi_direct_nonlin = np.hstack([S, S ** 2, np.tanh(S), M_direct[:, :32]])

    def evaluate_target(Y_all: np.ndarray) -> Dict[str, Any]:
        Y_tr = Y_all[train_idx]
        Y_te = Y_all[test_idx]
        Y_tr_mean = Y_tr.mean(axis=0, keepdims=True)

        # 1. Constant baseline
        Y_pred_const = np.repeat(Y_tr_mean, len(test_idx), axis=0)
        res_const = eval_regression_and_sign(Y_te, Y_pred_const, Y_tr_mean)

        # 2. Direct Linear baseline (u_t / s_t only)
        W_dl, mx_dl, my_dl = fit_ridge(Phi_direct_lin[train_idx], Y_tr, l2_reg=1.0)
        res_direct_lin = eval_regression_and_sign(Y_te, predict_ridge(Phi_direct_lin[test_idx], W_dl, mx_dl, my_dl), Y_tr_mean)

        # 3. Direct Nonlinear baseline ([s_t, s_t^2, tanh(s_t), mesh_out(u_t)] only)
        W_dnl, mx_dnl, my_dnl = fit_ridge(Phi_direct_nonlin[train_idx], Y_tr, l2_reg=10.0)
        res_direct_nonlin = eval_regression_and_sign(Y_te, predict_ridge(Phi_direct_nonlin[test_idx], W_dnl, mx_dnl, my_dnl), Y_tr_mean)

        # 4. Carrier 1A (Isotropic Scalar-Pole): Subspace projection z_t alone vs Joint [z_t, s_t, m_proj_t]
        W_iso, mx_iso, my_iso = fit_ridge(Z_iso[train_idx], Y_tr, l2_reg=1e-3)
        res_iso_state_only = eval_regression_and_sign(Y_te, predict_ridge(Z_iso[test_idx], W_iso, mx_iso, my_iso), Y_tr_mean)

        Z_iso_joint_tr = np.hstack([Z_iso[train_idx], S[train_idx], M_proj[train_idx]])
        Z_iso_joint_te = np.hstack([Z_iso[test_idx], S[test_idx], M_proj[test_idx]])
        W_isoj, mx_isoj, my_isoj = fit_ridge(Z_iso_joint_tr, Y_tr, l2_reg=1e-4)
        res_iso_joint = eval_regression_and_sign(Y_te, predict_ridge(Z_iso_joint_te, W_isoj, mx_isoj, my_isoj), Y_tr_mean)

        # 5. Carrier 1B (Shift-Mixed 729-D Reservoir): Frozen 24-D shifted-basis readout & Full 729-D Ridge readout
        W_sh24, mx_sh24, my_sh24 = fit_ridge(Z_shift_24[train_idx], Y_tr, l2_reg=1.0)
        res_shift_24 = eval_regression_and_sign(Y_te, predict_ridge(Z_shift_24[test_idx], W_sh24, mx_sh24, my_sh24), Y_tr_mean)

        W_sh729, mx_sh729, my_sh729 = fit_ridge(X_shift[train_idx], Y_tr, l2_reg=250.0)
        res_shift_729 = eval_regression_and_sign(Y_te, predict_ridge(X_shift[test_idx], W_sh729, mx_sh729, my_sh729), Y_tr_mean)

        # 6. Carrier 1C (Symplectic Velocity-Verlet Oscillator): Phase-space [q_proj, p_proj]
        QP_tr = np.hstack([Z_q_verlet[train_idx], Z_p_verlet[train_idx], S[train_idx]])
        QP_te = np.hstack([Z_q_verlet[test_idx], Z_p_verlet[test_idx], S[test_idx]])
        W_qp, mx_qp, my_qp = fit_ridge(QP_tr, Y_tr, l2_reg=1e-4)
        res_verlet = eval_regression_and_sign(Y_te, predict_ridge(QP_te, W_qp, mx_qp, my_qp), Y_tr_mean)

        return {
            "constant_baseline": res_const,
            "direct_linear_baseline_ut_only": res_direct_lin,
            "direct_nonlinear_baseline_ut_mesh_only": res_direct_nonlin,
            "frozen_isotropic_carrier_zt_only": res_iso_state_only,
            "frozen_isotropic_carrier_joint_zt_ut": res_iso_joint,
            "frozen_shift_mixed_carrier_24d_subspace_xt_only": res_shift_24,
            "frozen_shift_mixed_carrier_full_729d_xt_only": res_shift_729,
            "frozen_symplectic_verlet_carrier_qt_pt": res_verlet,
        }

    lag_results = {}
    for lag in [1, 2, 3, 4, 5]:
        Y_lag = np.roll(S, lag, axis=0)
        lag_results[f"lag_{lag}"] = evaluate_target(Y_lag)

    exp_trace_fast_result = evaluate_target(H_trace_fast)
    exp_trace_verlet_result = evaluate_target(H_trace_verlet)

    return {
        "protocol": {
            "signal_dim": d_sig,
            "carrier_dim": n_dim,
            "n_train": len(train_idx),
            "washout_gap": 100,
            "n_test_held_out": len(test_idx),
            "corridor_cell": {"carry_beta": beta, "leak_lambda": lam, "input_gain": gain, "pole_p": pole_p, "target_rms": target_rms},
        },
        "exponential_past_trace_fast_p080": exp_trace_fast_result,
        "exponential_past_trace_symplectic_p09875": exp_trace_verlet_result,
        "lags": lag_results,
    }


# ---------------------------------------------------------------------------
# Experiment 2: Discrete Held-Out Temporal Context Recovery (B0 Environment)
# ---------------------------------------------------------------------------

def run_experiment_2_discrete_temporal_tasks() -> Dict[str, Any]:
    """
    Uses the frozen `LeakyReservoir729` carrier from `b0_adaptive_reservoir_controller.py`
    at the edge corridor cell (0.20, 0.10, 0.60) [|p| = 0.92, RMS = 2.35].
    Generates 60 training episodes (960 steps) and 30 strictly held-out test episodes (480 steps).
    At each step t, observation o_t contains ONLY the current binary cue c_t in {0, 1} + Gaussian noise,
    while the previous step's cue c_{t-1} is NOT in o_t and must be recovered from the frozen carrier state x_t.
    """
    import sys
    sys.path.insert(0, str(EXP_ROOT))
    from b0_adaptive_reservoir_controller import LeakyReservoir729, ReservoirConfig

    cfg = ReservoirConfig(carry_beta=0.20, leak_lambda=0.10, input_gain=0.60, norm_mode="rms_only", target_rms=2.35, proj_seed=42)
    reservoir = LeakyReservoir729(obs_dim=6, cfg=cfg, state_coupled_mesh=True)

    def collect_episodes(ep_indices: List[int]) -> Dict[str, np.ndarray]:
        obs_list, x_full_list, x_proj_list, bilinear_list = [], [], [], []
        c_prev_list, c_curr_list, class4_list, xor_list = [], [], [], []

        for ep in ep_indices:
            rng = np.random.RandomState(20261106 + ep * 97)
            steps_per_ep = 16
            cues = rng.randint(0, 2, size=steps_per_ep + 1)

            reservoir.reset_state()
            obs_init = np.zeros(6, dtype=np.float64)
            obs_init[0] = 1.0 if int(cues[0]) == 1 else -1.0
            reservoir.step(obs_init)

            for t in range(steps_per_ep):
                c_prev = int(cues[t])
                c_curr = int(cues[t + 1])

                obs = np.zeros(6, dtype=np.float64)
                obs[0] = 1.0 if c_curr == 1 else -1.0
                obs[1] = float(t) / float(steps_per_ep)
                obs[2:] = rng.normal(0.0, 0.05, size=4)

                h_state = reservoir.state.copy()
                h_proj = reservoir.project_state_features(h_state)
                cross = obs[0] * h_proj

                obs_list.append(obs)
                x_full_list.append(h_state)
                x_proj_list.append(h_proj)
                bilinear_list.append(np.concatenate([obs, h_proj, cross]))

                c_prev_list.append(c_prev)
                c_curr_list.append(c_curr)
                class4_list.append(2 * c_prev + c_curr)
                xor_list.append(c_prev ^ c_curr)

                reservoir.step(obs)

        return {
            "obs": np.asarray(obs_list, dtype=np.float64),
            "x_full": np.asarray(x_full_list, dtype=np.float64),
            "x_proj": np.asarray(x_proj_list, dtype=np.float64),
            "bilinear": np.asarray(bilinear_list, dtype=np.float64),
            "c_prev": np.asarray(c_prev_list, dtype=np.int64),
            "c_curr": np.asarray(c_curr_list, dtype=np.int64),
            "class4": np.asarray(class4_list, dtype=np.int64),
            "xor": np.asarray(xor_list, dtype=np.int64),
        }

    tr = collect_episodes(list(range(0, 60)))     # 60 train episodes = 960 steps
    te = collect_episodes(list(range(60, 90)))    # 30 held-out test episodes = 480 steps

    def direct_nonlin_features(obs_mat: np.ndarray) -> np.ndarray:
        u_mat = obs_mat @ reservoir.W_in
        quad = np.einsum("bi,bj->bij", obs_mat, obs_mat).reshape(len(obs_mat), -1)
        return np.hstack([obs_mat, quad, np.tanh(u_mat[:, :32])])

    Phi_dir_lin_tr, Phi_dir_lin_te = tr["obs"], te["obs"]
    Phi_dir_nl_tr, Phi_dir_nl_te = direct_nonlin_features(tr["obs"]), direct_nonlin_features(te["obs"])
    Phi_car_lin_tr = np.hstack([tr["obs"], tr["x_full"]])
    Phi_car_lin_te = np.hstack([te["obs"], te["x_full"]])
    Phi_car_bilin_tr, Phi_car_bilin_te = tr["bilinear"], te["bilinear"]

    def eval_binary_task(y_tr: np.ndarray, y_te: np.ndarray) -> Dict[str, float]:
        y_tr_pm = np.where(y_tr == 1, 1.0, -1.0)
        y_te_pm = np.where(y_te == 1, 1.0, -1.0)

        maj_val = 1.0 if np.mean(y_tr_pm) >= 0.0 else -1.0
        acc_const = float(np.mean(y_te_pm == maj_val))

        W, mx, my = fit_ridge(Phi_dir_lin_tr, y_tr_pm, l2_reg=1.0)
        acc_dir_lin = float(np.mean(np.sign(predict_ridge(Phi_dir_lin_te, W, mx, my)[:, 0]) == y_te_pm))

        W, mx, my = fit_ridge(Phi_dir_nl_tr, y_tr_pm, l2_reg=1.0)
        acc_dir_nl = float(np.mean(np.sign(predict_ridge(Phi_dir_nl_te, W, mx, my)[:, 0]) == y_te_pm))

        W, mx, my = fit_ridge(Phi_car_lin_tr, y_tr_pm, l2_reg=1.0)
        acc_car_lin = float(np.mean(np.sign(predict_ridge(Phi_car_lin_te, W, mx, my)[:, 0]) == y_te_pm))

        W, mx, my = fit_ridge(Phi_car_bilin_tr, y_tr_pm, l2_reg=0.5)
        acc_car_bilin = float(np.mean(np.sign(predict_ridge(Phi_car_bilin_te, W, mx, my)[:, 0]) == y_te_pm))

        return {
            "constant_majority_baseline_acc": round(acc_const, 5),
            "direct_linear_baseline_ot_acc": round(acc_dir_lin, 5),
            "direct_nonlinear_baseline_ot_acc": round(acc_dir_nl, 5),
            "frozen_carrier_linear_readout_acc": round(acc_car_lin, 5),
            "frozen_carrier_bilinear_readout_acc": round(acc_car_bilin, 5),
        }

    def eval_multiclass_4way(y_tr: np.ndarray, y_te: np.ndarray) -> Dict[str, float]:
        Y_tr_oh = np.eye(4, dtype=np.float64)[y_tr]

        counts = np.bincount(y_tr, minlength=4)
        maj_cls = int(np.argmax(counts))
        acc_const = float(np.mean(y_te == maj_cls))

        W, mx, my = fit_ridge(Phi_dir_lin_tr, Y_tr_oh, l2_reg=1.0)
        pred_dl = np.argmax(predict_ridge(Phi_dir_lin_te, W, mx, my), axis=1)
        acc_dir_lin = float(np.mean(pred_dl == y_te))

        W, mx, my = fit_ridge(Phi_dir_nl_tr, Y_tr_oh, l2_reg=1.0)
        pred_dnl = np.argmax(predict_ridge(Phi_dir_nl_te, W, mx, my), axis=1)
        acc_dir_nl = float(np.mean(pred_dnl == y_te))

        W, mx, my = fit_ridge(Phi_car_lin_tr, Y_tr_oh, l2_reg=1.0)
        pred_cl = np.argmax(predict_ridge(Phi_car_lin_te, W, mx, my), axis=1)
        acc_car_lin = float(np.mean(pred_cl == y_te))

        W, mx, my = fit_ridge(Phi_car_bilin_tr, Y_tr_oh, l2_reg=0.5)
        pred_cb = np.argmax(predict_ridge(Phi_car_bilin_te, W, mx, my), axis=1)
        acc_car_bilin = float(np.mean(pred_cb == y_te))

        return {
            "constant_majority_baseline_acc": round(acc_const, 5),
            "direct_linear_baseline_ot_acc": round(acc_dir_lin, 5),
            "direct_nonlinear_baseline_ot_acc": round(acc_dir_nl, 5),
            "frozen_carrier_linear_readout_acc": round(acc_car_lin, 5),
            "frozen_carrier_bilinear_readout_acc": round(acc_car_bilin, 5),
            "theoretical_direct_ot_ceiling": 0.50000,
        }

    return {
        "n_train_episodes": 60,
        "n_train_steps": len(tr["c_prev"]),
        "n_test_episodes_held_out": 30,
        "n_test_steps_held_out": len(te["c_prev"]),
        "subtask_2A_lag1_binary_cue_c_prev": eval_binary_task(tr["c_prev"], te["c_prev"]),
        "subtask_2B_4way_transition_2cprev_plus_ccurr": eval_multiclass_4way(tr["class4"], te["class4"]),
        "subtask_2C_delayed_temporal_xor_cprev_xor_ccurr": eval_binary_task(tr["xor"], te["xor"]),
    }


# ---------------------------------------------------------------------------
# Experiment 3: Checklist 11.8(c) Stream A vs. Stream B Coincidence-Step Test
# ---------------------------------------------------------------------------

def run_experiment_3_checklist_11_8c_coincidence_steps() -> Dict[str, Any]:
    """
    Replicates Checklist 11.8(c) (`task_floor_confirmation.py`):
      - STREAM_A = [0x55, 0xAA] * 50  (period 2)
      - STREAM_B = [0x55, 0xAA, 0xFF, 0x00] * 25  (period 4)
      - Clean training window: steps t in [10, 45)
      - A.2 perturbation injected into Stream A at step t = 50
      - Held-out evaluation windows on the perturbed trajectory:
          * Recovery window: t in [51, 82)
          * Post-recovery window: t in [82, 100)
          * Ambiguous Coincidence Steps: all held-out steps t in [51, 100) where (t % 4) in {0, 1},
            where u_t^A == u_t^B identically.
    """
    horizon = 100
    batch_size = 4
    n_dim = 729
    beta, lam, gain = 0.20, 0.10, 0.60
    target_rms = 2.35
    perturb_at = 50
    train_lo, train_hi = 10, 45

    stream_A = [0x55, 0xAA] * (horizon // 2)
    stream_B = [0x55, 0xAA, 0xFF, 0x00] * (horizon // 4)

    rng_embed = np.random.default_rng(42)
    byte_table = {
        b: rng_embed.normal(0.0, 0.5, size=(1, n_dim)).astype(np.float64)
        for b in (0x00, 0x55, 0xAA, 0xFF)
    }

    def run_b1_pair(perturbed: bool) -> Dict[str, Any]:
        rng_pert = np.random.default_rng(20260920)
        xA = np.zeros((batch_size, n_dim), dtype=np.float64)
        xB = np.zeros((batch_size, n_dim), dtype=np.float64)
        states_A, states_B = [], []
        drives_A, drives_B = [], []

        for tau, (ba, bb) in enumerate(zip(stream_A, stream_B)):
            ia = np.repeat(byte_table[ba], batch_size, axis=0)
            ib = np.repeat(byte_table[bb], batch_size, axis=0)
            ma = np.tanh(ia)
            mb = np.tanh(ib)

            driven_a = ma + beta * xA + gain * ia
            xA = (1.0 - lam) * xA + lam * driven_a
            xA = np.array([apply_rms_norm(row, target_rms) for row in xA])

            driven_b = mb + beta * xB + gain * ib
            xB = (1.0 - lam) * xB + lam * driven_b
            xB = np.array([apply_rms_norm(row, target_rms) for row in xB])

            if perturbed and tau == perturb_at:
                rms_a = math.sqrt(float(np.mean(xA ** 2)))
                eps = rng_pert.normal(0.0, 0.15 * rms_a, size=xA.shape)
                xA = xA + eps

            states_A.append(xA.copy())
            states_B.append(xB.copy())
            drives_A.append(ia.copy())
            drives_B.append(ib.copy())

        return {
            "states_A": states_A,
            "states_B": states_B,
            "drives_A": drives_A,
            "drives_B": drives_B,
        }

    clean = run_b1_pair(perturbed=False)
    pert = run_b1_pair(perturbed=True)

    def pool_steps(data: Dict[str, Any], step_indices: List[int], use_drive: bool = False) -> Tuple[np.ndarray, np.ndarray]:
        src_A = data["drives_A"] if use_drive else data["states_A"]
        src_B = data["drives_B"] if use_drive else data["states_B"]
        X, y = [], []
        for t in step_indices:
            for b in range(batch_size):
                X.append(src_A[t][b])
                y.append(-1.0)
            for b in range(batch_size):
                X.append(src_B[t][b])
                y.append(+1.0)
        return np.asarray(X, dtype=np.float64), np.asarray(y, dtype=np.float64)

    train_steps = list(range(train_lo, train_hi))
    rec_steps = list(range(perturb_at + 1, 82))
    post_steps = list(range(82, horizon))
    coincidence_held_out_steps = [t for t in range(perturb_at + 1, horizon) if (t % 4) in (0, 1)]
    distinct_held_out_steps = [t for t in range(perturb_at + 1, horizon) if (t % 4) in (2, 3)]

    Xtr_state, ytr = pool_steps(clean, train_steps, use_drive=False)
    W_state, mx_s, my_s = fit_ridge(Xtr_state, ytr, l2_reg=1.0)

    Xtr_drive, _ = pool_steps(clean, train_steps, use_drive=True)
    W_drive, mx_d, my_d = fit_ridge(Xtr_drive, ytr, l2_reg=1.0)

    def eval_window(step_list: List[int]) -> Dict[str, float]:
        Xte_s, yte = pool_steps(pert, step_list, use_drive=False)
        Xte_d, _ = pool_steps(pert, step_list, use_drive=True)

        acc_const = float(np.mean(np.ones_like(yte) == yte))
        pred_d = np.where(predict_ridge(Xte_d, W_drive, mx_d, my_d)[:, 0] >= 0.0, 1.0, -1.0)
        acc_direct = float(np.mean(pred_d == yte))
        pred_s = np.where(predict_ridge(Xte_s, W_state, mx_s, my_s)[:, 0] >= 0.0, 1.0, -1.0)
        acc_carrier = float(np.mean(pred_s == yte))

        return {
            "n_samples": len(yte),
            "constant_baseline_acc": round(acc_const, 5),
            "direct_instantaneous_drive_baseline_acc": round(acc_direct, 5),
            "frozen_carrier_ridge_readout_acc": round(acc_carrier, 5),
        }

    return {
        "train_window_clean_10_to_44": eval_window(train_steps),
        "held_out_recovery_window_perturbed_51_to_81": eval_window(rec_steps),
        "held_out_post_recovery_window_82_to_99": eval_window(post_steps),
        "held_out_coincidence_steps_t_mod_4_in_0_1_where_uA_equals_uB": eval_window(coincidence_held_out_steps),
        "held_out_distinct_byte_steps_t_mod_4_in_2_3": eval_window(distinct_held_out_steps),
    }


# ---------------------------------------------------------------------------
# Experiment 4: Real ARC-AGI-3 Game Telemetry (`tph_probe_report.json`)
# ---------------------------------------------------------------------------

def run_experiment_4_arc_agi_3_real_telemetry() -> Dict[str, Any]:
    """
    Loads the 400 real ARC-AGI-3 step events across 5 games (`ar25-0c556536`, `bp35-0a0ad940`,
    `cd82-fb555c5d`, `cn04-2fe56bfb`, `dc22-fdcac232`) from `modal_volume_reports/tph_probe_report.json`.
    At each step t within a game, the instantaneous board observation is the 7-D vector:
      o_t = [alu, flow, load, store, valu, drive_mean_abs, cosine]
    Splits strictly by GAME:
      - Training Split: Games 1-3 (`ar25`, `bp35`, `cd82` = 240 steps)
      - Held-Out Test Split: Games 4-5 (`cn04`, `dc22` = 160 steps, never seen during training)
    Specified Held-Out Information to Recover at step t on Games 4-5:
      - Subtask 4A: Previous step's standardized board feature vector o_{t-1}
      - Subtask 4B: Temporal board-step change direction sign(o_t - o_{t-1}) (whether each board channel
                    increased or decreased relative to the previous step — the exact progress/change signal
                    that was missing when `fade_report.json` and `arc3_trainer_report.json` used all-zero labels).
    """
    probe_path = EXP_ROOT / "modal_volume_reports" / "tph_probe_report.json"
    probe_data = json.loads(probe_path.read_text(encoding="utf-8"))
    events = probe_data["probe_events"]

    # Group events by game_id in chronological step order
    by_game: Dict[str, List[Dict[str, Any]]] = {}
    for ev in events:
        by_game.setdefault(ev["game_id"], []).append(ev)

    train_games = ["ar25-0c556536", "bp35-0a0ad940", "cd82-fb555c5d"]
    test_games = ["cn04-2fe56bfb", "dc22-fdcac232"]

    def extract_obs(ev: Dict[str, Any]) -> np.ndarray:
        bl = ev["board_lanes"]
        dist = ev["distances"]
        return np.array([
            float(bl["alu"]),
            float(bl["flow"]),
            float(bl["load"]),
            float(bl["store"]),
            float(bl["valu"]),
            float(ev["drive_mean_abs"]),
            float(dist["cosine"]),
        ], dtype=np.float64)

    # Compute standardization statistics strictly on train_games
    raw_train = np.array([extract_obs(ev) for g in train_games for ev in by_game[g]], dtype=np.float64)
    mu_o = raw_train.mean(axis=0, keepdims=True)
    sd_o = raw_train.std(axis=0, keepdims=True) + 1e-6

    # Frozen 729-D Shift-Mixed Reservoir Carrier
    rng = np.random.default_rng(42)
    d_obs = 7
    n_dim = 729
    target_rms = 2.35
    beta, lam, gain = 0.20, 0.10, 0.60
    shift_step = 16
    W_in = rng.normal(0.0, target_rms / math.sqrt(d_obs), size=(d_obs, n_dim)).astype(np.float64)
    shifted_blocks = [np.roll(W_in.T, k * shift_step, axis=0) for k in range(3)]
    Q_basis, _ = np.linalg.qr(np.hstack(shifted_blocks))  # (729, 21) frozen orthonormal basis

    def run_games(game_list: List[str]) -> Dict[str, np.ndarray]:
        obs_curr, obs_prev, obs_delta = [], [], []
        z_carrier_only, z_carrier_joint = [], []

        for g in game_list:
            g_evs = by_game[g]
            G_obs = (np.array([extract_obs(ev) for ev in g_evs], dtype=np.float64) - mu_o) / sd_o
            U_g = G_obs @ W_in

            x_cur = np.zeros(n_dim, dtype=np.float64)
            X_hist = []
            for t in range(len(G_obs)):
                x_rolled = np.roll(x_cur, shift_step)
                mesh_out = np.tanh(U_g[t] + 0.50 * x_rolled)
                driven = mesh_out + beta * x_rolled + gain * U_g[t]
                x_next = (1.0 - lam) * x_rolled + lam * driven
                x_cur = apply_rms_norm(x_next, target_rms=target_rms)
                X_hist.append(x_cur.copy())

            # Discard first 5 burn-in steps of each 80-step game
            for t in range(5, len(G_obs)):
                o_t = G_obs[t]
                o_tm1 = G_obs[t - 1]
                z_t = X_hist[t] @ Q_basis
                obs_curr.append(o_t)
                obs_prev.append(o_tm1)
                obs_delta.append(o_t - o_tm1)
                z_carrier_only.append(z_t)
                z_carrier_joint.append(np.concatenate([z_t, o_t]))

        return {
            "obs_curr": np.asarray(obs_curr, dtype=np.float64),
            "obs_prev": np.asarray(obs_prev, dtype=np.float64),
            "obs_delta": np.asarray(obs_delta, dtype=np.float64),
            "z_carrier_only": np.asarray(z_carrier_only, dtype=np.float64),
            "z_carrier_joint": np.asarray(z_carrier_joint, dtype=np.float64),
        }

    tr = run_games(train_games)
    te = run_games(test_games)

    Phi_dir_nl_tr = np.hstack([tr["obs_curr"], tr["obs_curr"] ** 2, np.tanh(tr["obs_curr"])])
    Phi_dir_nl_te = np.hstack([te["obs_curr"], te["obs_curr"] ** 2, np.tanh(te["obs_curr"])])

    def eval_arc_target(Y_tr: np.ndarray, Y_te: np.ndarray) -> Dict[str, Any]:
        Y_tr_mean = Y_tr.mean(axis=0, keepdims=True)
        res_const = eval_regression_and_sign(Y_te, np.repeat(Y_tr_mean, len(Y_te), axis=0), Y_tr_mean)

        W_dl, mx_dl, my_dl = fit_ridge(tr["obs_curr"], Y_tr, l2_reg=1.0)
        res_dir_lin = eval_regression_and_sign(Y_te, predict_ridge(te["obs_curr"], W_dl, mx_dl, my_dl), Y_tr_mean)

        W_dnl, mx_dnl, my_dnl = fit_ridge(Phi_dir_nl_tr, Y_tr, l2_reg=5.0)
        res_dir_nl = eval_regression_and_sign(Y_te, predict_ridge(Phi_dir_nl_te, W_dnl, mx_dnl, my_dnl), Y_tr_mean)

        W_co, mx_co, my_co = fit_ridge(tr["z_carrier_only"], Y_tr, l2_reg=1.0)
        res_car_only = eval_regression_and_sign(Y_te, predict_ridge(te["z_carrier_only"], W_co, mx_co, my_co), Y_tr_mean)

        W_cj, mx_cj, my_cj = fit_ridge(tr["z_carrier_joint"], Y_tr, l2_reg=0.5)
        res_car_joint = eval_regression_and_sign(Y_te, predict_ridge(te["z_carrier_joint"], W_cj, mx_cj, my_cj), Y_tr_mean)

        return {
            "constant_baseline": res_const,
            "direct_linear_baseline_ot_only": res_dir_lin,
            "direct_nonlinear_baseline_ot_only": res_dir_nl,
            "frozen_carrier_state_xt_only": res_car_only,
            "frozen_carrier_joint_xt_ot": res_car_joint,
        }

    return {
        "train_games": train_games,
        "held_out_test_games": test_games,
        "n_train_steps": len(tr["obs_curr"]),
        "n_test_steps_held_out": len(te["obs_curr"]),
        "subtask_4A_lag1_board_state_o_t_minus_1": eval_arc_target(tr["obs_prev"], te["obs_prev"]),
        "subtask_4B_temporal_board_delta_o_t_minus_o_t_minus_1": eval_arc_target(tr["obs_delta"], te["obs_delta"]),
    }


def main() -> None:
    exp1 = run_experiment_1_continuous_lag_recovery()
    exp2 = run_experiment_2_discrete_temporal_tasks()
    exp3 = run_experiment_3_checklist_11_8c_coincidence_steps()
    exp4 = run_experiment_4_arc_agi_3_real_telemetry()

    payload = {
        "generated_at_utc": "2026-11-09T18:55:00Z",
        "experiment_1_continuous_lag_k_recovery": exp1,
        "experiment_2_discrete_held_out_temporal_tasks": exp2,
        "experiment_3_checklist_11_8c_coincidence_step_discrimination": exp3,
        "experiment_4_real_arc_agi_3_telemetry_held_out_games": exp4,
    }
    OUT_JSON.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"[OK] Saved full benchmark results to: {OUT_JSON}\n")

    print("=" * 108)
    print("EXPERIMENT 1: HELD-OUT CONTINUOUS LAG-k & TRACE RECOVERY (s_{t-k} in R^4, N_test = 600 disjoint steps)")
    print("=" * 108)
    print(f"{'Target':<10} | {'Const R2/Acc':<16} | {'Direct NL (u_t)':<18} | {'Iso [z_t, u_t]':<18} | {'Shift-Mixed x_t':<18} | {'Verlet [q_t,p_t]':<18}")
    print("-" * 108)
    for tr_label, tr_key in [
        ("Trace .80", "exponential_past_trace_fast_p080"),
        ("Trace .99", "exponential_past_trace_symplectic_p09875"),
    ]:
        tr_row = exp1[tr_key]
        print(
            f"{tr_label:<10} | {tr_row['constant_baseline']['r2_held_out']:>6.3f} / {tr_row['constant_baseline']['sign_accuracy_held_out']*100:>5.1f}% | "
            f"{tr_row['direct_nonlinear_baseline_ut_mesh_only']['r2_held_out']:>6.3f} / {tr_row['direct_nonlinear_baseline_ut_mesh_only']['sign_accuracy_held_out']*100:>5.1f}%   | "
            f"{tr_row['frozen_isotropic_carrier_joint_zt_ut']['r2_held_out']:>6.3f} / {tr_row['frozen_isotropic_carrier_joint_zt_ut']['sign_accuracy_held_out']*100:>5.1f}%   | "
            f"{tr_row['frozen_shift_mixed_carrier_24d_subspace_xt_only']['r2_held_out']:>6.3f} / {tr_row['frozen_shift_mixed_carrier_24d_subspace_xt_only']['sign_accuracy_held_out']*100:>5.1f}%   | "
            f"{tr_row['frozen_symplectic_verlet_carrier_qt_pt']['r2_held_out']:>6.3f} / {tr_row['frozen_symplectic_verlet_carrier_qt_pt']['sign_accuracy_held_out']*100:>5.1f}%"
        )
    for k in [1, 2, 3, 4, 5]:
        row = exp1["lags"][f"lag_{k}"]
        c = row["constant_baseline"]
        d = row["direct_nonlinear_baseline_ut_mesh_only"]
        iso = row["frozen_isotropic_carrier_joint_zt_ut"]
        sh = row["frozen_shift_mixed_carrier_24d_subspace_xt_only"]
        vl = row["frozen_symplectic_verlet_carrier_qt_pt"]
        print(
            f"Lag k={k:<4} | {c['r2_held_out']:>6.3f} / {c['sign_accuracy_held_out']*100:>5.1f}% | "
            f"{d['r2_held_out']:>6.3f} / {d['sign_accuracy_held_out']*100:>5.1f}%   | "
            f"{iso['r2_held_out']:>6.3f} / {iso['sign_accuracy_held_out']*100:>5.1f}%   | "
            f"{sh['r2_held_out']:>6.3f} / {sh['sign_accuracy_held_out']*100:>5.1f}%   | "
            f"{vl['r2_held_out']:>6.3f} / {vl['sign_accuracy_held_out']*100:>5.1f}%"
        )

    print("\n" + "=" * 108)
    print("EXPERIMENT 2: HELD-OUT DISCRETE TEMPORAL TASKS (30 Fresh Episodes = 480 Held-Out Steps)")
    print("=" * 108)
    for name, key in [
        ("2A: Lag-1 Cue c_{t-1}", "subtask_2A_lag1_binary_cue_c_prev"),
        ("2B: 4-Way Class 2c_{t-1}+c_t", "subtask_2B_4way_transition_2cprev_plus_ccurr"),
        ("2C: Delayed XOR c_t ^ c_{t-1}", "subtask_2C_delayed_temporal_xor_cprev_xor_ccurr"),
    ]:
        r = exp2[key]
        print(
            f"{name:<28} | Const: {r['constant_majority_baseline_acc']*100:>5.1f}% | "
            f"Direct Lin: {r['direct_linear_baseline_ot_acc']*100:>5.1f}% | "
            f"Direct NL: {r['direct_nonlinear_baseline_ot_acc']*100:>5.1f}% | "
            f"Carrier Lin: {r['frozen_carrier_linear_readout_acc']*100:>5.1f}% | "
            f"Carrier Bilin: {r['frozen_carrier_bilinear_readout_acc']*100:>5.1f}%"
        )

    print("\n" + "=" * 108)
    print("EXPERIMENT 3: CHECKLIST 11.8(c) STREAM A vs B (Held-Out Perturbed Trajectory, t > 50)")
    print("=" * 108)
    for wname, wkey in [
        ("Recovery Window [51..81]", "held_out_recovery_window_perturbed_51_to_81"),
        ("Post-Recovery [82..99]", "held_out_post_recovery_window_82_to_99"),
        ("Coincidence Steps (uA==uB)", "held_out_coincidence_steps_t_mod_4_in_0_1_where_uA_equals_uB"),
    ]:
        w = exp3[wkey]
        print(
            f"{wname:<28} | Const: {w['constant_baseline_acc']*100:>5.1f}% | "
            f"Direct (u_t): {w['direct_instantaneous_drive_baseline_acc']*100:>5.1f}% | "
            f"Frozen Carrier (x_t): {w['frozen_carrier_ridge_readout_acc']*100:>5.1f}%"
        )

    print("\n" + "=" * 108)
    print("EXPERIMENT 4: REAL ARC-AGI-3 TELEMETRY (Train Games 1-3 -> Held-Out Games 4-5 [cn04, dc22])")
    print("=" * 108)
    for tname, tkey in [
        ("4A: Lag-1 Board State o_{t-1}", "subtask_4A_lag1_board_state_o_t_minus_1"),
        ("4B: Step Delta (o_t - o_{t-1})", "subtask_4B_temporal_board_delta_o_t_minus_o_t_minus_1"),
    ]:
        r4 = exp4[tkey]
        print(
            f"{tname:<29} | Const: R2={r4['constant_baseline']['r2_held_out']:>6.3f} ({r4['constant_baseline']['sign_accuracy_held_out']*100:>5.1f}%) | "
            f"Direct NL: R2={r4['direct_nonlinear_baseline_ot_only']['r2_held_out']:>6.3f} ({r4['direct_nonlinear_baseline_ot_only']['sign_accuracy_held_out']*100:>5.1f}%) | "
            f"Carrier [x_t,o_t]: R2={r4['frozen_carrier_joint_xt_ot']['r2_held_out']:>6.3f} ({r4['frozen_carrier_joint_xt_ot']['sign_accuracy_held_out']*100:>5.1f}%)"
        )


if __name__ == "__main__":
    main()
