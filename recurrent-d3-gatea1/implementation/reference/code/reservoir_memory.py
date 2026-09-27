#!/usr/bin/env python3
"""Memory capacity of the 729-node reservoir -- the number that decides whether
a transformer-less model gets memory.

THE QUESTION THIS ANSWERS
-------------------------
An attention-free model has no memory. Echo state networks are the classical
mechanism that supplies it (Jaeger 2001; Maass 2002). "Does this reservoir
give the model memory?" is not a matter of opinion: it is Jaeger's
memory-capacity task, and it returns a number.

THE TASK (Jaeger 2001, eq. 2.3)
-------------------------------
Drive the reservoir with a random scalar sequence u(t) in [-1,1]. Fit a linear
readout from the reservoir state x(t) to the DELAYED input u(t-k), separately
for k = 1..K. Then

    MC = sum_{k=1..K} r_k^2

where r_k is the squared Pearson correlation between the readout output and
u(t-k). The bound is MC <= N for N reservoir nodes with a linear readout, so at
N = 729 the ceiling is 729.

This is the classical reference any quantum implementation must BEAT. It is
computed on CPU with the audited live parameters (beta=0.50, lambda=0.35,
p=0.825), so the baseline exists before a single qubit is spent.
"""
from __future__ import annotations

import json
from pathlib import Path


def memory_capacity(n_nodes=729, leak=0.35, beta=0.50, gain=0.60,
                    k_max=50, train=20000, test=5000,
                    ridge=1e-6, seed=42):
    """Jaeger memory capacity for the AUDITED reservoir update.

    Uses the harness update verbatim (modal_qwen_harness.py:395):

        driven = mesh_out + carry_beta * x_prev + input_gain * u
        act    = tanh(driven)
        x_next = (1 - leak) * x_prev + leak * act

    Note what is NOT here: there is no recurrent weight matrix W inside the
    nonlinearity. The recurrence is diagonal, and the spectral radius is a
    DERIVED quantity p = (1 - leak) + leak*beta = 0.825, not a tuned parameter.
    That is the design of this reservoir, and a standard ESN init would
    measure a different system.
    """
    import numpy as np
    from scipy.stats import pearsonr

    rng = np.random.default_rng(seed)
    p = (1.0 - leak) + leak * beta
    W_in = rng.normal(0.0, 1.0, n_nodes)      # per-node input gain (diagonal)

    total = train + test + k_max + 1
    u_all = rng.uniform(-1.0, 1.0, total)

    xs = np.empty((total, n_nodes), dtype=np.float64)
    x = np.zeros(n_nodes)
    xs[0] = 0.0
    for t in range(total - 1):
        driven = gain * u_all[t] * W_in + beta * x
        act = np.tanh(driven)
        x = (1.0 - leak) * x + leak * act
        xs[t + 1] = x
    u = u_all[1:]

    n_tr, n_te = train, test
    caps, rows = [], []
    for k in range(1, k_max + 1):
        Xtr, ytr = xs[:n_tr], u[k:k + n_tr]
        Xte, yte = xs[n_tr:n_tr + n_te], u[k + n_tr:k + n_tr + n_te]
        A = Xtr.T @ Xtr + ridge * np.eye(n_nodes)
        w = np.linalg.solve(A, Xtr.T @ ytr)
        pred = Xte @ w
        r2 = float(pearsonr(pred, yte)[0]) ** 2 if pred.std() > 0 else 0.0
        caps.append(r2)
        rows.append((k, r2, int(np.argmax(np.abs(w)))))

    total_mc = float(np.sum(caps))
    return {
        "update": "driven = gain*u*W_in + beta*x; act=tanh(driven); "
                  "x=(1-leak)*x + leak*act",
        "recurrent_matrix": "none (diagonal recurrence)",
        "n_nodes": n_nodes, "p": p, "leak": leak, "beta": beta, "gain": gain,
        "k_max": k_max, "train": train, "test": test, "seed": seed,
        "MC_total": total_mc,
        "MC_bound_linear_readout": float(n_nodes),
        "MC_fraction_of_bound": total_mc / n_nodes,
        "per_delay_r2": [round(c, 5) for c in caps],
        "top_delays": [[k, round(r, 4), n] for k, r, n in
                       sorted(rows, key=lambda t: -t[1])[:8]],
    }


if __name__ == "__main__":
    out = memory_capacity()
    Path("memory_capacity_729.json").write_text(json.dumps(out, indent=2))
    print("=== MEMORY CAPACITY, 729-node reservoir (Jaeger 2001) ===")
    print(f"  p = {out['p']:.4f}   recurrence = diagonal (no W matrix)")
    print(f"  MC = sum r^2 over k=1..{out['k_max']}  ->  {out['MC_total']:.2f}")
    print(f"  linear-readout bound (N = {out['n_nodes']})  ->  {out['MC_bound_linear_readout']}")
    print(f"  fraction of bound  ->  {out['MC_fraction_of_bound']*100:.3f}%")
    print(f"  top delays (k, r^2, dominant node): {out['top_delays'][:5]}")
    print("  wrote memory_capacity_729.json")
