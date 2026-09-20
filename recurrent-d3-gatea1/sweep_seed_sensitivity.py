#!/usr/bin/env python3
"""
sweep_seed_sensitivity.py — checklist 11.8(b).

Bridge-seed sensitivity of the PRIMARY arm (epoch2_brain) at its chosen
operating cell (carry=0.20, leak=0.10, gain=0.60, |p|=0.92). The 11.8(a)
analysis found mc_lag1 (~0.984) EXCEEDS the linear ceiling p^2=0.846, i.e.
the transformer backbone contributes memory beyond the leaky state. If that
contribution is bridge-seed sensitive, recorded mc_lag1 values are less
stable than the (seed-42-only) determinism checks suggest.

Runs seeds {0, 1, 2, 3, 42} on Modal CPU (epoch2 per-arm mounts), writes
seed_sensitivity_epoch2_brain_*.csv + .json to springboard/runs/reservoir_sweeps/.

Artifact policy: nothing is deleted; outputs are timestamped and versioned.

Usage:  python3 -m modal run sweep_seed_sensitivity.py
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

app = modal.App("reservoir-seed-sensitivity")

VOL_EPOCH2 = modal.Volume.from_name("Epoch_2", create_if_missing=False)
VOL_MESH = modal.Volume.from_name("Quantum_Mesh", create_if_missing=False)
VOL_PT = modal.Volume.from_name("Quantum_PT", create_if_missing=False)
VOL_TREES = modal.Volume.from_name("springboard-400-trees", create_if_missing=False)

image = (modal.Image.debian_slim(python_version="3.11")
         .pip_install("torch==2.4.1", "numpy==1.26.4", "safetensors==0.4.5",
                      "transformers==4.44.2", "requests==2.32.0")
         .add_local_file("modal_epoch2_brain_forward.py",
                         "/root/modal_epoch2_brain_forward.py", copy=True))

SEEDS = [0, 1, 2, 3, 42]
CELL = {"carry_beta": 0.20, "leak_lambda": 0.10, "input_gain": 0.60}  # |p|=0.92


def _sf(v):
    if isinstance(v, float) and (v != v or v in (float("inf"), float("-inf"))):
        return None
    return v


@app.function(
    image=image, cpu=4.0, memory=16384, timeout=900, max_containers=5, retries=0,
    volumes={
        "/weights/epoch2": VOL_EPOCH2,
        "/weights/mesh": VOL_MESH,
        "/weights/trees": VOL_TREES,
        "/springboard": VOL_PT,
    },
)
def run_seed_point(seed: int) -> dict:
    import sys
    sys.path.insert(0, "/root")
    base = {"seed": seed, **CELL}
    try:
        import modal_epoch2_brain_forward as poc
        result = poc.run_b1_probe_with_explicit_params(
            carry_beta=CELL["carry_beta"],
            input_gain=CELL["input_gain"],
            leak_lambda=CELL["leak_lambda"],
            norm_mode="rms_only",
            bridge_seed=seed,
        )
        steps = result.get("steps", [])
        last_tel = (steps[-1].get("telemetry") or {}) if steps and isinstance(steps[-1], dict) else {}
        fmd = result.get("fading_memory_diagnostics", {})
        b1 = result.get("b1", {})
        w_op = result.get("mesh_w_op_norm", 1.0)
        if not isinstance(w_op, (int, float)):
            w_op = 1.0
        return {**base,
                "run_id": result.get("run_id"),
                "gate_a1": result.get("gate_a1_status"),
                "final_separation": _sf(b1.get("final_separation")),
                "mean_separation": _sf(b1.get("mean_separation")),
                "lag1_cosine_mean": _sf(fmd.get("lag1_cosine_mean")),
                "mc_lag1": _sf(fmd.get("memory_capacity_lag_1")),
                "mc_lag2": _sf(fmd.get("memory_capacity_lag_2")),
                "last_rms": _sf(last_tel.get("rms")),
                "mesh_w_op_norm": _sf(w_op),
                "elapsed_s": _sf(result.get("elapsed_s")),
                "error": ""}
    except Exception:
        import traceback
        return {**base, "run_id": "", "gate_a1": "ERROR",
                "final_separation": None, "mean_separation": None,
                "lag1_cosine_mean": None, "mc_lag1": None, "mc_lag2": None,
                "last_rms": None, "mesh_w_op_norm": None, "elapsed_s": None,
                "error": traceback.format_exc()[-1200:]}


@app.local_entrypoint()
def main():
    print(f"Seed sensitivity on epoch2_brain at cell {CELL}: seeds {SEEDS}")
    results = list(run_seed_point.map(SEEDS))
    results.sort(key=lambda r: r["seed"])

    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_csv = OUT_DIR / f"seed_sensitivity_epoch2_brain_{ts}.csv"
    out_json = OUT_DIR / f"seed_sensitivity_epoch2_brain_{ts}.json"
    fields = ["seed", "carry_beta", "leak_lambda", "input_gain", "run_id", "gate_a1",
              "final_separation", "mean_separation", "lag1_cosine_mean",
              "mc_lag1", "mc_lag2", "last_rms", "mesh_w_op_norm", "elapsed_s", "error"]
    with open(out_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(results)
    with open(out_json, "w") as f:
        json.dump({"sweep": "seed_sensitivity_epoch2_brain",
                   "generated_at": datetime.now(timezone.utc).isoformat(),
                   "cell": CELL, "seeds": SEEDS, "results": results}, f, indent=2)

    mc_vals = [r["mc_lag1"] for r in results if isinstance(r.get("mc_lag1"), (int, float))]
    print(f"\nResults -> {out_csv}")
    print(f"{'seed':>5} | {'gate_a1':<38} | {'mc_lag1':>8} | {'sep':>10} | {'lag1':>8}")
    print("-" * 78)
    for r in results:
        mc, sep, l1 = r.get("mc_lag1"), r.get("final_separation"), r.get("lag1_cosine_mean")
        mc_s = f"{float(mc):.4f}" if isinstance(mc, (int, float)) else str(mc)
        sep_s = f"{float(sep):.5f}" if isinstance(sep, (int, float)) else str(sep)
        l1_s = f"{float(l1):.4f}" if isinstance(l1, (int, float)) else str(l1)
        print(f"{r['seed']:>5} | {str(r.get('gate_a1')):<38} | {mc_s:>8} | {sep_s:>10} | {l1_s:>8}")
    if mc_vals:
        spread = max(mc_vals) - min(mc_vals)
        print(f"\nmc_lag1 spread across seeds: {spread:.4f} "
              f"(min {min(mc_vals):.4f}, max {max(mc_vals):.4f})")
        print("11.8(b) read: small spread -> the >p^2 memory excess is "
              "architectural (backbone), not bridge-seed luck.")


if __name__ == "__main__":
    main()


