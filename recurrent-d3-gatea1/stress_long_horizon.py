#!/usr/bin/env python3
"""
stress_long_horizon.py — checklist 11.5: long-horizon stress test on the
PRIMARY arms (epoch2_brain, tph).

Runs NUM_STEPS in {100, 1000} (corridor ran 20/10) at two cells —
  edge:     (carry=0.20, leak=0.10, gain=0.60)  |p|=0.920  (operating cell)
  baseline: (carry=0.35, leak=0.35, gain=0.60)  |p|=0.7725
— twice per (target, cell, horizon): once unperturbed, once with an A.2-style
perturbation (randn * 0.15*rms) injected into stream A at mid-run.

Measures per run:
  - Gate A.1 over the FULL horizon (all-finite, rms band 0.5-3.0,
    entropy/log(729) < 0.90) + first-breach step if any (gate drift)
  - min/max/mean rms + max entropy ratio across all steps
  - final/mean separation, mc_lag1
Recovery (perturbed runs, computed against the unperturbed twin):
  - initial deviation d1 = |sep_p[k+1] - sep_u[k+1]| (k = perturb step)
  - recovery steps = first i > k with |sep_p[i]-sep_u[i]| <= 0.25*d1
    (deviation decayed to <=25% of its initial size)
  - separation recovered: |final_sep_p - final_sep_u| <= 0.25*d1

All runs seeded (bridge seed 42). Artifact policy: nothing deleted; outputs
timestamped + versioned to springboard/runs/reservoir_sweeps/.

Usage:  python3 -m modal run stress_long_horizon.py
"""
import csv
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import modal

HERE = Path(__file__).parent
SPRINGBOARD = HERE.parent.parent / "springboard"
OUT_DIR = SPRINGBOARD / "runs" / "reservoir_sweeps"
OUT_DIR.mkdir(parents=True, exist_ok=True)

app = modal.App("reservoir-long-horizon-stress")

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

TARGETS = ["epoch2_brain", "tph"]
CELLS = {"edge": (0.20, 0.10, 0.60), "baseline": (0.35, 0.35, 0.60)}
HORIZONS = [100, 1000]
PERTURB_STREAM = "A"


def _sf(v):
    if isinstance(v, float) and (v != v or v in (float("inf"), float("-inf"))):
        return None
    return v


def _drift_stats(steps):
    """Gate drift over the full horizon from per-step telemetry."""
    import math
    rms_vals, ent_ratios, first_breach = [], [], None
    for i, s in enumerate(steps):
        t = (s.get("telemetry") or {}) if isinstance(s, dict) else {}
        fin = t.get("finite")
        if fin is not True:
            first_breach = first_breach if first_breach is not None else i
            continue
        r = t.get("rms")
        e = t.get("entropy")
        if isinstance(r, (int, float)):
            rms_vals.append(float(r))
            if not (0.5 <= r <= 3.0):
                first_breach = first_breach if first_breach is not None else i
        if isinstance(e, (int, float)):
            er = e / math.log(729)
            ent_ratios.append(er)
            if er >= 0.90:
                first_breach = first_breach if first_breach is not None else i
    return {
        "n_steps": len(steps),
        "min_rms": min(rms_vals) if rms_vals else None,
        "max_rms": max(rms_vals) if rms_vals else None,
        "mean_rms": (sum(rms_vals) / len(rms_vals)) if rms_vals else None,
        "max_ent_ratio": max(ent_ratios) if ent_ratios else None,
        "first_breach_step": first_breach,
    }


@app.function(
    image=image, cpu=4.0, memory=16384, timeout=3600, max_containers=8, retries=0,
    volumes={
        "/weights/epoch2": VOL_EPOCH2,
        "/weights/mesh": VOL_MESH,
        "/weights/trees": VOL_TREES,
        "/springboard": VOL_PT,
    },
)
def run_stress_epoch2(cfg: dict) -> dict:
    return _stress_body(cfg)


@app.function(
    image=image, cpu=4.0, memory=16384, timeout=3600, max_containers=8, retries=0,
    volumes={
        "/weights": VOL_156,
        "/mesh": VOL_MESH,
        "/springboard": VOL_PT,
    },
)
def run_stress_tph(cfg: dict) -> dict:
    return _stress_body(cfg)


def _stress_body(cfg: dict) -> dict:
    import sys
    sys.path.insert(0, "/root")
    target = cfg["target"]
    carry, leak, gain = cfg["cell_vals"]
    base = {"target": target, "cell": cfg["cell"], "carry_beta": carry,
            "leak_lambda": leak, "input_gain": gain, "horizon": cfg["horizon"],
            "perturbed": cfg["perturbed"]}
    try:
        perturb_at = (cfg["horizon"] // 2) if cfg["perturbed"] else None
        if target == "epoch2_brain":
            import modal_epoch2_brain_forward as poc
            result = poc.run_probe_stress(
                carry_beta=carry, input_gain=gain, leak_lambda=leak,
                norm_mode="rms_only", num_steps=cfg["horizon"],
                perturb_at=perturb_at, perturb_stream=PERTURB_STREAM,
                bridge_seed=42)
        else:
            import poc_tph_forward as poc
            result = poc.run_probe_stress(
                carry_beta=carry, input_gain=gain, leak_lambda=leak,
                norm_mode="rms_only", num_steps=cfg["horizon"],
                perturb_at=perturb_at, perturb_stream=PERTURB_STREAM)
        steps = result.get("steps", [])
        drift = _drift_stats(steps)
        b1 = result.get("b1", {})
        fmd = result.get("fading_memory_diagnostics", {})
        return {**base,
                "run_id": result.get("run_id"),
                "gate_a1": result.get("gate_a1_status"),
                "reservoir_num_steps": result.get("reservoir_config", {}).get("NUM_STEPS"),
                "final_separation": _sf(b1.get("final_separation")),
                "mean_separation": _sf(b1.get("mean_separation")),
                "mc_lag1": _sf(fmd.get("memory_capacity_lag_1")),
                "separation_by_step": b1.get("separation_by_step", []),
                "perturb_at": perturb_at,
                "elapsed_s": _sf(result.get("elapsed_s")),
                **drift,
                "error": ""}
    except Exception:
        import traceback
        return {**base, "run_id": "", "gate_a1": "ERROR",
                "final_separation": None, "mean_separation": None,
                "mc_lag1": None, "separation_by_step": [], "perturb_at": None,
                "elapsed_s": None, "n_steps": 0, "min_rms": None, "max_rms": None,
                "mean_rms": None, "max_ent_ratio": None, "first_breach_step": None,
                "error": traceback.format_exc()[-1200:]}


@app.local_entrypoint()
def main():
    grid = []
    for target in TARGETS:
        for cell_name, cell_vals in CELLS.items():
            for horizon in HORIZONS:
                for perturbed in (False, True):
                    grid.append({"target": target, "cell": cell_name,
                                 "cell_vals": list(cell_vals), "horizon": horizon,
                                 "perturbed": perturbed})
    print(f"11.5 long-horizon stress: {len(grid)} runs "
          f"({TARGETS} x {list(CELLS)} x {HORIZONS} x [plain, perturbed])")
    e2_cfgs = [g for g in grid if g["target"] == "epoch2_brain"]
    tp_cfgs = [g for g in grid if g["target"] == "tph"]
    results = list(run_stress_epoch2.map(e2_cfgs)) + list(run_stress_tph.map(tp_cfgs))

    # Recovery: pair each perturbed run with its unperturbed twin.
    by_key = {}
    for r in results:
        by_key[(r["target"], r["cell"], r["horizon"], r["perturbed"])] = r
    for r in results:
        if not r["perturbed"]:
            r["initial_deviation"] = None
            r["recovery_steps"] = None
            r["separation_recovered"] = None
            continue
        twin = by_key.get((r["target"], r["cell"], r["horizon"], False))
        if not twin or not r.get("separation_by_step") or not twin.get("separation_by_step"):
            r["initial_deviation"] = None
            r["recovery_steps"] = None
            r["separation_recovered"] = None
            continue
        k = r.get("perturb_at")
        sp, su = r["separation_by_step"], twin["separation_by_step"]
        d = [abs(float(sp[i]) - float(su[i])) for i in range(len(sp))]
        d1 = d[k + 1] if k is not None and k + 1 < len(d) else (d[0] if d else None)
        rec_steps = None
        if d1 is not None and d1 > 0:
            for i in range((k or 0) + 1, len(d)):
                if d[i] <= 0.25 * d1:
                    rec_steps = i - (k or 0)
                    break
        r["initial_deviation"] = d1
        r["recovery_steps"] = rec_steps
        fp, fu = r.get("final_separation"), twin.get("final_separation")
        r["separation_recovered"] = (
            isinstance(fp, float) and isinstance(fu, float)
            and d1 is not None and abs(fp - fu) <= max(0.25 * d1, 1e-6))

    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_json = OUT_DIR / f"stress_long_horizon_{ts}.json"
    out_csv = OUT_DIR / f"stress_long_horizon_{ts}.csv"
    with open(out_json, "w") as f:
        json.dump({"sweep": "stress_long_horizon_11_5", "generated_at":
                   datetime.now(timezone.utc).isoformat(),
                   "targets": TARGETS, "cells": {k: list(v) for k, v in CELLS.items()},
                   "horizons": HORIZONS, "results": results}, f, indent=2)
    fields = ["target", "cell", "horizon", "perturbed", "carry_beta", "leak_lambda",
              "input_gain", "run_id", "gate_a1", "reservoir_num_steps", "n_steps",
              "first_breach_step", "min_rms", "max_rms", "mean_rms", "max_ent_ratio",
              "final_separation", "mean_separation", "mc_lag1", "perturb_at",
              "initial_deviation", "recovery_steps", "separation_recovered",
              "elapsed_s", "error"]
    with open(out_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(results)

    print(f"\nResults -> {out_csv}\n")
    print(f"{'target':<14} {'cell':<9} {'hor':>5} {'pert':>5} | {'gate':<6} "
          f"{'breach':>6} {'maxEntR':>8} {'sep_final':>10} {'recSteps':>8} {'elapsed':>8}")
    print("-" * 96)
    for r in sorted(results, key=lambda x: (x["target"], x["cell"], x["horizon"], x["perturbed"])):
        sep = r.get("final_separation")
        sep_s = f"{float(sep):.5f}" if isinstance(sep, float) else str(sep)
        rec = r.get("recovery_steps")
        rec_s = str(rec) if r["perturbed"] else "-"
        el = r.get("elapsed_s")
        el_s = f"{float(el):.0f}s" if isinstance(el, (int, float)) else "?"
        gate = "PASS" if r.get("gate_a1", "").endswith("PASS") else str(r.get("gate_a1"))
        br = str(r.get("first_breach_step") if r.get("first_breach_step") is not None else "none")
        mer = r.get("max_ent_ratio")
        mer_s = f"{float(mer):.4f}" if isinstance(mer, float) else "?"
        print(f"{r['target']:<14} {r['cell']:<9} {r['horizon']:>5} {str(r['perturbed']):>5} | "
              f"{gate:<6} {br:>6} {mer_s:>8} {sep_s:>10} {rec_s:>8} {el_s:>8}")


if __name__ == "__main__":
    main()


