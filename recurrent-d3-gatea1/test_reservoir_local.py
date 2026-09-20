#!/usr/bin/env python3
"""
Standalone local test of the reservoir equations (no Modal, no weights).
Mirrors the core dynamics from modal_d3_recurrent_loop.py for fast iteration.

Run:
  python3 experiment/recurrent-d3-gatea1/test_reservoir_local.py
"""
import torch
import numpy as np
import json

def reservoir_update(x_prev, mesh_out, input_vec=None,
                     carry_beta=0.35, input_gain=0.60, leak_lambda=0.35):
    driven = mesh_out + carry_beta * x_prev
    if input_vec is not None:
        driven = driven + input_gain * input_vec
    x_next = (1.0 - leak_lambda) * x_prev + leak_lambda * driven
    return x_next

def apply_reservoir_norm(x, mode="rms_only", target_rms=2.35):
    if mode == "unnormalized":
        return x
    elif mode == "rms_only":
        current_rms = torch.sqrt(torch.mean(x ** 2, dim=-1, keepdim=True) + 1e-8)
        return x * (target_rms / (current_rms + 1e-8))
    else:
        mean = x.mean(dim=-1, keepdim=True)
        std = x.std(dim=-1, keepdim=True) + 1e-8
        return (x - mean) / std

def compute_fading_memory_diagnostics(trajectory_history, input_history):
    diagnostics = {}
    n = len(trajectory_history)
    if n < 2:
        return diagnostics
    lag1 = []
    for t in range(1, n):
        c = torch.cosine_similarity(trajectory_history[t], trajectory_history[t-1], dim=-1).mean().item()
        lag1.append(c)
    diagnostics["lag1_cosine_mean"] = float(np.mean(lag1)) if lag1 else 0.0
    for lag in [1, 2, 3, 4]:
        if n > lag and len(input_history) >= n:
            scores = []
            for t in range(lag, n):
                scores.append(abs(torch.cosine_similarity(trajectory_history[t], input_history[t-lag], dim=-1).mean().item()))
            diagnostics[f"memory_capacity_lag_{lag}"] = float(np.mean(scores)) if scores else 0.0
    return diagnostics

def run_synthetic(steps=20, carry=0.35, gain=0.60, leak=0.35, norm="rms_only", seed=7):
    torch.manual_seed(seed)
    B, D = 4, 729
    x = torch.randn(B, D)
    traj = [x.clone()]
    u_hist = []
    for t in range(steps):
        u = torch.randn(B, D) * 0.1
        u_hist.append(u.clone())
        m = torch.randn(B, D) * 0.8   # synthetic mesh_out
        x = reservoir_update(x, m, input_vec=u, carry_beta=carry, input_gain=gain, leak_lambda=leak)
        x = apply_reservoir_norm(x, mode=norm)
        traj.append(x.clone())
    diag = compute_fading_memory_diagnostics(traj, u_hist)
    finite = all(torch.isfinite(t).all() for t in traj)
    rms_ok = all(0.5 <= float(t.square().mean().sqrt()) <= 3.0 for t in traj[1:])
    return {"diag": diag, "finite": finite, "rms_ok": rms_ok, "last_rms": float(traj[-1].square().mean().sqrt())}

if __name__ == "__main__":
    print("=== Safe baseline (0.35 / 0.60 / 0.35 / rms_only) ===")
    r = run_synthetic(carry=0.35, gain=0.60, leak=0.35, norm="rms_only")
    print(json.dumps(r, indent=2))

    print("\n=== Old overdamped (0.06 / 0.15 / 0.10 / standard_norm) for comparison ===")
    r_old = run_synthetic(carry=0.06, gain=0.15, leak=0.10, norm="standard_norm")
    print(json.dumps(r_old, indent=2))

    print("\nLocal math test complete. High lag1 + finite + rms_ok is the target before Modal runs.")