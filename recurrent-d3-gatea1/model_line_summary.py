#!/usr/bin/env python3
"""
model_line_summary.py  —  checklist item 10.3.

Aggregates every corridor sweep CSV in springboard/runs/reservoir_sweeps/
into model_line_summary.json, one section per target arm (d3, epoch2_brain,
tph, qstep). For each target it records:

  - run counts and Gate A.1 pass/fail
  - the measured mesh_w_op_norm (min/mean/max across rows; None if absent)
  - the best cell by mc_lag1 (plus its (β, λ, g) inputs)
  - per-cell (β, λ, g, w_op) tuples ready to feed RESERVOIR_SYMBOLIC.wl for
    the true ρ ≤ β(1-λ) + (1-β)·g·||W||_op and the safe-region check.

Python aggregates only; the bound itself is computed in Wolfram.

Usage:  python3 model_line_summary.py
"""
import csv
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).parent
SWEEPS = HERE.parent.parent / "springboard" / "runs" / "reservoir_sweeps"
OUT = SWEEPS / "model_line_summary.json"

PASS = "GATE_A1_NUMERICAL_STABILITY_PASS"


def _f(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def main():
    rows = []
    for path in sorted(SWEEPS.glob("corridor_*.csv")):
        with open(path, newline="") as f:
            for r in csv.DictReader(f):
                r["_source"] = path.name
                rows.append(r)

    if not rows:
        print(f"No corridor CSVs found under {SWEEPS}")
        return

    by_target = defaultdict(list)
    for r in rows:
        by_target[r.get("target") or "d3"].append(r)

    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "bound": "rho <= beta*(1-lambda) + (1-beta)*g*mesh_w_op_norm  (owned by RESERVOIR_SYMBOLIC.wl)",
        "targets": {},
    }

    for target, rs in sorted(by_target.items()):
        wops = [w for w in (_f(r.get("mesh_w_op_norm")) for r in rs) if w is not None]
        passes = sum(1 for r in rs if r.get("gate_a1") == PASS)
        scored = [r for r in rs if _f(r.get("mc_lag1")) is not None]
        best = max(scored, key=lambda r: _f(r.get("mc_lag1"))) if scored else None
        summary["targets"][target] = {
            "n_points": len(rs),
            "gate_a1_pass": passes,
            "gate_a1_fail": len(rs) - passes,
            "mesh_w_op_norm": {
                "min": min(wops) if wops else None,
                "mean": sum(wops) / len(wops) if wops else None,
                "max": max(wops) if wops else None,
                "n_measured": len(wops),
            },
            "best_cell_by_mc_lag1": {
                "carry_beta": best.get("carry_beta"),
                "leak_lambda": best.get("leak_lambda"),
                "input_gain": best.get("input_gain"),
                "pole": best.get("pole"),
                "mc_lag1": best.get("mc_lag1"),
                "final_separation": best.get("final_separation"),
                "gate_a1": best.get("gate_a1"),
            } if best else None,
            "wolfram_inputs": [
                {
                    "beta": r.get("carry_beta"),
                    "lambda": r.get("leak_lambda"),
                    "gain": r.get("input_gain"),
                    "w_op": r.get("mesh_w_op_norm"),
                    "pole": r.get("pole"),
                    "gate_a1": r.get("gate_a1"),
                    "source": r.get("_source"),
                }
                for r in rs
            ],
        }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w") as f:
        json.dump(summary, f, indent=2)

    print(f"Wrote {OUT}\n")
    print(f"{'target':<14} {'pts':>4} {'pass':>5} {'w_op(mean)':>11} {'best mc_lag1':>13}  best cell")
    print("-" * 78)
    for target, s in summary["targets"].items():
        wm = s["mesh_w_op_norm"]["mean"]
        wm_s = f"{wm:.4f}" if wm is not None else "n/a"
        bc = s["best_cell_by_mc_lag1"]
        best_s = (f"(b={bc['carry_beta']}, l={bc['leak_lambda']}, g={bc['input_gain']})"
                  if bc else "n/a")
        mc = bc["mc_lag1"] if bc else None
        mc_s = f"{float(mc):.4f}" if mc not in (None, "") else "n/a"
        print(f"{target:<14} {s['n_points']:>4} {s['gate_a1_pass']:>5} {wm_s:>11} {mc_s:>13}  {best_s}")


if __name__ == "__main__":
    main()
