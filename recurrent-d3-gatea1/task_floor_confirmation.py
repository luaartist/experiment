#!/usr/bin/env python3
"""
task_floor_confirmation.py — checklist 11.8(c): does separation >= 0.158
(the tph edge perturbation trough) carry enough signal for class
DISCRIMINATION during the worst-case recovery window?

Protocol v1 (research/TASK_FLOOR_CONFIRMATION_PROTOCOL_20260920.md):
- Classes: B.1 streams A vs B. Arms: tph edge + epoch2_brain edge
  (0.20, 0.10, 0.60), horizon 100, seeded 42.
- Readout: ridge linear probe (lambda=1) on 729-d states, trained on CLEAN
  pre-window states (steps 10-45), labels A/B, pooled over batch.
- Eval on the PERTURBED trajectory (perturb step 50, stream A):
  accuracy in pre-window [10,49], recovery window [51, 50+rec], post.
- Decision: tph recovery-window accuracy >= 0.90 -> floor CONFIRMED.
  epoch2_brain reported (not gated) for the scale-asymmetry contrast.

Usage:  python3 -m modal run task_floor_confirmation.py
"""
import csv
import json
from datetime import datetime, timezone
from pathlib import Path

import modal

HERE = Path(__file__).parent
SPRINGBOARD = HERE.parent.parent / "springboard"
OUT_DIR = SPRINGBOARD / "runs" / "reservoir_sweeps"
OUT_DIR.mkdir(parents=True, exist_ok=True)

app = modal.App("reservoir-task-floor-confirmation")

VOL_EPOCH2 = modal.Volume.from_name("Epoch_2", create_if_missing=False)
VOL_MESH = modal.Volume.from_name("Quantum_Mesh", create_if_missing=False)
VOL_PT = modal.Volume.from_name("Quantum_PT", create_if_missing=False)
VOL_TREES = modal.Volume.from_name("springboard-400-trees", create_if_missing=False)
VOL_156 = modal.Volume.from_name("156_epoch2", create_if_missing=False)

image = (modal.Image.debian_slim(python_version="3.11")
         .pip_install("torch==2.4.1", "numpy==1.26.4", "safetensors==0.4.5",
                      "transformers==4.44.2", "requests==2.32.0")
         .add_local_file("modal_epoch2_brain_forward.py",
                         "/root/modal_epoch2_brain_forward.py", copy=True)
         .add_local_file("poc_tph_forward.py", "/root/poc_tph_forward.py", copy=True))

TARGETS = ["tph", "epoch2_brain"]
CELL = (0.20, 0.10, 0.60)          # edge cell, |p| = 0.92
HORIZON = 100
PERTURB_AT = 50
TRAIN_LO, TRAIN_HI = 10, 45        # clean training window (burn-in excluded)
RIDGE = 1.0
PASS_BAR = 0.90


@app.function(
    image=image, cpu=4.0, memory=16384, timeout=1800, max_containers=4, retries=0,
    volumes={
        "/weights/epoch2": VOL_EPOCH2,
        "/weights/mesh": VOL_MESH,
        "/weights/trees": VOL_TREES,
        "/springboard": VOL_PT,
    },
)
def run_floor_epoch2(cfg: dict) -> dict:
    return _floor_body(cfg, "epoch2_brain")


@app.function(
    image=image, cpu=4.0, memory=16384, timeout=1800, max_containers=4, retries=0,
    volumes={
        "/weights": VOL_156,
        "/mesh": VOL_MESH,
        "/springboard": VOL_PT,
    },
)
def run_floor_tph(cfg: dict) -> dict:
    return _floor_body(cfg, "tph")


def _floor_body(cfg: dict, target: str) -> dict:
    import sys
    sys.path.insert(0, "/root")
    import numpy as np
    base = {"target": target, **cfg}
    try:
        if target == "epoch2_brain":
            import modal_epoch2_brain_forward as poc
            run = poc.run_probe_stress
            kw = {"bridge_seed": 42}
        else:
            import poc_tph_forward as poc
            run = poc.run_probe_stress
            kw = {}

        def call(perturbed):
            return run(carry_beta=CELL[0], input_gain=CELL[2], leak_lambda=CELL[1],
                       norm_mode="rms_only", num_steps=HORIZON,
                       perturb_at=(PERTURB_AT if perturbed else None),
                       perturb_stream="A", collect_states=True, **kw)

        clean = call(False)
        pert = call(True)
        b1c, b1p = clean.get("b1", {}), pert.get("b1", {})
        sA_c, sB_c = b1c.get("states_A"), b1c.get("states_B")
        sA_p, sB_p = b1p.get("states_A"), b1p.get("states_B")
        if not (sA_c and sB_c and sA_p and sB_p):
            return {**base, "error": "states not collected", "gate_a1_clean": clean.get("gate_a1_status")}

        # Pool (step, batch) -> sample; label A=-1, B=+1.
        def pool(sA, sB, lo, hi):
            X, y = [], []
            for t in range(lo, min(hi, len(sA))):
                for bi in range(len(sA[t])):
                    X.append(sA[t][bi]); y.append(-1.0)
                for bi in range(len(sB[t])):
                    X.append(sB[t][bi]); y.append(1.0)
            return np.asarray(X, dtype=np.float64), np.asarray(y)

        Xtr, ytr = pool(sA_c, sB_c, TRAIN_LO, TRAIN_HI)
        # Ridge regression: w = (X^T X + lambda I)^-1 X^T y; bias via centering.
        mu = Xtr.mean(axis=0)
        Xc = Xtr - mu
        G = Xc.T @ Xc + RIDGE * np.eye(Xc.shape[1])
        w = np.linalg.solve(G, Xc.T @ ytr)

        def acc(sA, sB, lo, hi):
            Xte, yte = pool(sA, sB, lo, hi)
            pred = np.sign((Xte - mu) @ w)
            return float(((pred == yte).mean()))

        # Recovery steps from the separation trace (deviation to <=25% of initial).
        sp, sc = b1p["separation_by_step"], b1c["separation_by_step"]
        d = [abs(float(sp[i]) - float(sc[i])) for i in range(len(sp))]
        d1 = d[PERTURB_AT + 1] if PERTURB_AT + 1 < len(d) else None
        rec = None
        if d1 is not None and d1 > 0:
            for i in range(PERTURB_AT + 1, len(d)):
                if d[i] <= 0.25 * d1:
                    rec = i - PERTURB_AT
                    break
        win_hi = PERTURB_AT + (rec if rec else 31) + 1

        return {**base,
                "gate_a1_clean": clean.get("gate_a1_status"),
                "gate_a1_perturbed": pert.get("gate_a1_status"),
                "recovery_steps": rec,
                "acc_clean_train_window": acc(sA_c, sB_c, TRAIN_LO, TRAIN_HI),
                "acc_pre_window": acc(sA_p, sB_p, TRAIN_LO, PERTURB_AT),
                "acc_recovery_window": acc(sA_p, sB_p, PERTURB_AT + 1, win_hi),
                "acc_post_recovery": acc(sA_p, sB_p, win_hi, len(sA_p)),
                "sep_trough_window": min(sp[PERTURB_AT:win_hi]) if win_hi <= len(sp) else min(sp[PERTURB_AT:]),
                "final_separation_perturbed": b1p.get("final_separation"),
                "n_train": int(len(ytr)), "error": ""}
    except Exception:
        import traceback
        return {**base, "error": traceback.format_exc()[-1200:]}


@app.local_entrypoint()
def main():
    cfg = {"carry_beta": CELL[0], "leak_lambda": CELL[1], "input_gain": CELL[2],
           "horizon": HORIZON, "perturb_at": PERTURB_AT, "pass_bar": PASS_BAR}
    print(f"11.8(c) task-floor confirmation: tph + epoch2_brain at edge cell "
          f"{CELL}, H={HORIZON}, perturb@{PERTURB_AT}, bar={PASS_BAR}")
    results = [run_floor_tph.remote(cfg), run_floor_epoch2.remote(cfg)]

    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_csv = OUT_DIR / f"task_floor_confirmation_{ts}.csv"
    out_json = OUT_DIR / f"task_floor_confirmation_{ts}.json"
    fields = ["target", "carry_beta", "leak_lambda", "input_gain", "horizon",
              "perturb_at", "gate_a1_clean", "gate_a1_perturbed", "recovery_steps",
              "acc_clean_train_window", "acc_pre_window", "acc_recovery_window",
              "acc_post_recovery", "sep_trough_window", "final_separation_perturbed",
              "n_train", "pass_bar", "floor_confirmed", "error"]
    for r in results:
        r["pass_bar"] = PASS_BAR
        r["floor_confirmed"] = (r.get("target") == "tph"
                                and isinstance(r.get("acc_recovery_window"), float)
                                and r["acc_recovery_window"] >= PASS_BAR
                                and str(r.get("gate_a1_perturbed", "")).endswith("PASS"))
    with open(out_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader(); w.writerows(results)
    with open(out_json, "w") as f:
        json.dump({"sweep": "task_floor_confirmation_11_8c",
                   "generated_at": datetime.now(timezone.utc).isoformat(),
                   "protocol": "research/TASK_FLOOR_CONFIRMATION_PROTOCOL_20260920.md v1",
                   "results": results}, f, indent=2)

    print(f"\nResults -> {out_csv}\n")
    print(f"{'target':<14} | {'recSteps':>8} | {'accTrain':>8} | {'accPre':>7} | "
          f"{'accWINDOW':>9} | {'accPost':>7} | {'sepTrough':>9} | verdict")
    print("-" * 92)
    for r in results:
        def f4(v):
            return f"{float(v):.4f}" if isinstance(v, (int, float)) else str(v)
        print(f"{r.get('target'):<14} | {str(r.get('recovery_steps')):>8} | "
              f"{f4(r.get('acc_clean_train_window')):>8} | {f4(r.get('acc_pre_window')):>7} | "
              f"{f4(r.get('acc_recovery_window')):>9} | {f4(r.get('acc_post_recovery')):>7} | "
              f"{f4(r.get('sep_trough_window')):>9} | "
              + ("FLOOR CONFIRMED (tph >= 0.90)" if r.get("floor_confirmed")
                 else ("not gated (contrast arm)" if r.get("target") == "epoch2_brain"
                       else "FLOOR NOT CONFIRMED")))
    if any(r.get("error") for r in results):
        print("\nErrors:")
        for r in results:
            if r.get("error"):
                print(f"-- {r['target']}: {r['error'][:400]}")


if __name__ == "__main__":
    main()


