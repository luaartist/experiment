#!/usr/bin/env python3
"""
sweep_aggregate.py — merge Phase 1, Heavy, and Ultra CSVs into one stability map.
Adds a 'stable' column: True = GATE_A1_NUMERICAL_STABILITY_PASS AND finite.
Output: sweep_combined.csv + printed boundary summary.

Usage: python3 sweep_aggregate.py
"""
import csv
from pathlib import Path

SPRINGBOARD = Path(__file__).parent.parent.parent / "springboard"
BASE = SPRINGBOARD / "runs" / "recurrent_d3"
SOURCES = [
    BASE / "sweep_p1"       / "sweep_p1_results.csv",
    BASE / "sweep_heavy"     / "sweep_heavy_results.csv",
    BASE / "sweep_ultra"     / "sweep_ultra_results.csv",
    BASE / "sweep_deadzone"  / "sweep_deadzone_results.csv",
]
OUT_CSV = BASE / "sweep_combined.csv"

def _safe_float(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None

rows = []
for src in SOURCES:
    if not src.exists():
        print(f"  (missing: {src.name})")
        continue
    with open(src) as f:
        for row in csv.DictReader(f):
            row["_source"] = src.stem
            row["stable"] = (
                row.get("gate_a1_status","") == "GATE_A1_NUMERICAL_STABILITY_PASS"
                and str(row.get("any_nonfinite","")) != "True"
            )
            rows.append(row)

if not rows:
    print("No sweep data found yet. Run Phase 1 first.")
    raise SystemExit(0)

# Write combined
all_keys = list(dict.fromkeys(k for r in rows for k in r))
with open(OUT_CSV, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=all_keys, extrasaction="ignore")
    w.writeheader()
    w.writerows(rows)

print(f"Combined: {len(rows)} rows -> {OUT_CSV}\n")

# Boundary summary: for each axis, find the transition points
for axis in ("CARRY_BETA", "INPUT_GAIN", "LEAK_LAMBDA", "NORM_MODE"):
    axis_rows = [r for r in rows if r.get("axis") == axis]
    if not axis_rows:
        continue
    axis_rows.sort(key=lambda r: (_safe_float(r.get("axis_val")) is None,
                                  _safe_float(r.get("axis_val")) if _safe_float(r.get("axis_val")) is not None else 0))
    print(f"\n-- {axis} stability boundary --")
    for r in axis_rows:
        mark = "+" if str(r.get("stable")) == "True" else "x"
        sep  = r.get("final_separation","?")
        rms  = r.get("max_rms","?")
        print(f"  {mark} {axis}={r.get('axis_val','?'):<8}  "
              f"gate={r.get('gate_a1_status','?'):<38}  sep={sep}  max_rms={rms}")

# Dead-zone summary: every extreme-magnitude row (|val| >= 1000), sorted by axis/magnitude
def _mag(r):
    v = _safe_float(r.get("axis_val"))
    return abs(v) if v is not None else None

dz = [r for r in rows if _mag(r) is not None and _mag(r) >= 1000]
dz += [r for r in rows if r.get("axis_val") in ("unnorm_gain2", "unnorm_gain1000")]
if dz:
    print("\n-- dead-zone (>=1k magnitude) confirmation --")
    dz.sort(key=lambda r: (str(r.get("axis")), -(_mag(r) or 0), str(r.get("NORM_MODE"))))
    for r in dz:
        print(f"  {r.get('axis')}={r.get('axis_val'):<8} norm={r.get('NORM_MODE',''):<14} "
              f"gate={r.get('gate_a1_status',''):<38} nonfinite={r.get('any_nonfinite')} "
              f"max_rms={r.get('max_rms','')} lag1={r.get('lag1_cosine_mean','')} "
              f"sep={r.get('final_separation','')}")

