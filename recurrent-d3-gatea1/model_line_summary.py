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
  - per-cell lambda_boundary + is_contractive, applying the boundary
    formula DERIVED IN WOLFRAM (λ_boundary = 1 - (1-β)·g·w_op/β, for the
    contraction condition λ > λ_boundary). Python only applies the
    Wolfram-produced formula to measured numbers — no derivation here.
  - per-cell state_map_contractive (|p| < 1), the EXACT state-map
    contraction from R.3b: the mesh is drive-driven in every arm, so
    J = ((1-λ)+λβ)·I and ρ(J) = |p| — independent of ||W||_op.
    is_contractive (above) evaluates the CONSERVATIVE drive-inclusive
    bound; state_map_contractive evaluates the actual recursion. See
    RESERVOIR_SYMBOLIC.wl R.3/R.3b and R3B_WOLFRAM_DERIVATION_20260920.txt.

w_op fallback policy per row: row's own mesh_w_op_norm -> target mean ->
conservative documented default 1.0. The applied value is recorded per row
in "w_op_applied" and "w_op_source" so downstream Wolfram re-evaluation can
distinguish measured from defaulted rows.

Usage:  python3 model_line_summary.py

ARTIFACT POLICY: this script never deletes or overwrites inputs. It reads
every corridor_*.csv at the top of runs/reservoir_sweeps/ (superseded sets
live in archive/superseded/, excluded from this glob by design) and rewrites
only its own model_line_summary.json output.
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

# Boundary formula produced by RESERVOIR_SYMBOLIC.wl (Wolfram-owned derivation).
# Python applies it to measured numbers only:
#   contraction condition: lambda > lambda_boundary(beta, g, w_op)
#   lambda_boundary = 1 - (1 - beta) * g * w_op / beta   (beta > 0)
W_OP_DEFAULT = 1.0  # conservative documented default when no measurement exists


def lambda_boundary(beta, gain, w_op):
    """Apply the Wolfram-produced boundary formula. None when beta <= 0."""
    if beta is None or gain is None or w_op is None or beta <= 0:
        return None
    return 1.0 - ((1.0 - beta) * gain * w_op) / beta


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
        target_mean_wop = sum(wops) / len(wops) if wops else None
        passes = sum(1 for r in rs if r.get("gate_a1") == PASS)

        # Per-row contractive evaluation (Wolfram-produced formula applied
        # to measured numbers). w_op fallback: row -> target mean -> 1.0.
        cell_rows = []
        n_contractive = 0
        for r in rs:
            row_wop = _f(r.get("mesh_w_op_norm"))
            if row_wop is not None:
                w_applied, w_src = row_wop, "row"
            elif target_mean_wop is not None:
                w_applied, w_src = target_mean_wop, "target_mean"
            else:
                w_applied, w_src = W_OP_DEFAULT, "default_1.0"
            beta = _f(r.get("carry_beta"))
            lam = _f(r.get("leak_lambda"))
            gain = _f(r.get("input_gain"))
            lb = lambda_boundary(beta, gain, w_applied)
            contractive = (lam > lb) if lb is not None else None
            if contractive:
                n_contractive += 1
            pole = _f(r.get("pole"))
            state_map_contractive = (abs(pole) < 1.0) if pole is not None else None
            cell_rows.append({
                "beta": r.get("carry_beta"),
                "lambda": r.get("leak_lambda"),
                "gain": r.get("input_gain"),
                "pole": r.get("pole"),
                "gate_a1": r.get("gate_a1"),
                "w_op": r.get("mesh_w_op_norm"),
                "w_op_applied": w_applied,
                "w_op_source": w_src,
                "lambda_boundary": lb,
                "is_contractive": contractive,
                "state_map_contractive": state_map_contractive,
                "mc_lag1": r.get("mc_lag1"),
                "final_separation": r.get("final_separation"),
                "source": r.get("_source"),
            })

        scored = [r for r in rs if _f(r.get("mc_lag1")) is not None]
        best = max(scored, key=lambda r: _f(r.get("mc_lag1"))) if scored else None
        contractive_scored = [
            c for c in cell_rows
            if c["is_contractive"] and _f(c.get("mc_lag1")) is not None
        ]
        best_contractive = max(contractive_scored, key=lambda c: _f(c["mc_lag1"])) if contractive_scored else None

        summary["targets"][target] = {
            "n_points": len(rs),
            "gate_a1_pass": passes,
            "gate_a1_fail": len(rs) - passes,
            "n_contractive": n_contractive,
            "n_non_contractive": sum(1 for c in cell_rows if c["is_contractive"] is False),
            "n_boundary_unknown": sum(1 for c in cell_rows if c["is_contractive"] is None),
            "mesh_w_op_norm": {
                "min": min(wops) if wops else None,
                "mean": target_mean_wop,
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
                "is_contractive": next((c["is_contractive"] for c in cell_rows
                                       if c["beta"] == best.get("carry_beta")
                                       and c["lambda"] == best.get("leak_lambda")
                                       and c["gain"] == best.get("input_gain")), None),
            } if best else None,
            "best_contractive_cell_by_mc_lag1": best_contractive,
            "wolfram_inputs": cell_rows,
        }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w") as f:
        json.dump(summary, f, indent=2)

    print(f"Wrote {OUT}\n")
    print(f"{'target':<14} {'pts':>4} {'pass':>5} {'contr':>6} {'w_op(mean)':>11} {'best mc_lag1':>13}  best cell")
    print("-" * 92)
    for target, s in summary["targets"].items():
        wm = s["mesh_w_op_norm"]["mean"]
        wm_s = f"{wm:.4f}" if wm is not None else "n/a"
        bc = s["best_cell_by_mc_lag1"]
        best_s = (f"(b={bc['carry_beta']}, l={bc['leak_lambda']}, g={bc['input_gain']})"
                  if bc else "n/a")
        if bc and bc.get("is_contractive") is False:
            best_s += " [NON-CONTRACTIVE]"
        elif bc and bc.get("is_contractive") is True:
            best_s += " [contractive]"
        mc = bc["mc_lag1"] if bc else None
        mc_s = f"{float(mc):.4f}" if mc not in (None, "") else "n/a"
        print(f"{target:<14} {s['n_points']:>4} {s['gate_a1_pass']:>5} {s['n_contractive']:>6} {wm_s:>11} {mc_s:>13}  {best_s}")
        bcon = s.get("best_contractive_cell_by_mc_lag1")
        if s["n_contractive"]:
            if bcon:
                print(f"{'  best CONTRACTIVE cell':<14} {'':>4} {'':>5} {'':>6} {'':>11} "
                      f"{float(bcon['mc_lag1']):>13}  (b={bcon['beta']}, l={bcon['lambda']}, g={bcon['gain']})")
        else:
            print(f"  -> NO contractive cells at applied w_op: every corridor point fails "
                  f"the Wolfram boundary (tanh-saturation regime, not true contraction).")


if __name__ == "__main__":
    main()
