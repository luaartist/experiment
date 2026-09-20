#!/usr/bin/env python3
"""
sweep_broad_p1.py  —  Phase 1: 1-D marginal stability sweep
Holds two params at baseline, sweeps the third across the full +/-2 range.
Each run is a separate modal invocation; results land per-run in springboard.

Usage:
    python3 sweep_broad_p1.py [--dry-run] [--concurrency N] [--timeout S]

    --dry-run       print grid and exit without firing Modal
    --concurrency N max parallel modal subprocesses (default 1 — see note)
    --timeout S     per-point modal wall-clock timeout (default 600s)

CONCURRENCY NOTE — two things gate parallel points:
  1. The shared sidecar (active_reservoir_params.json) is baked into the Modal
     image at build time (add_local_file copy=True). Parallel writers race on it.
  2. run_experiment is deployed with max_containers=1.
  Keep --concurrency 1 until the launcher accepts per-call params.

  Reference pattern for new work (checklist 6.3): sweep_reservoir_corridor.py
  passes params as function args on CPU containers — no sidecar, no bake race.
  This script is retained for the sidecar-driven D3 harness path only.
"""
import argparse, csv, json, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

# ── paths ────────────────────────────────────────────────────────────────────
HERE          = Path(__file__).parent
MODAL_SCRIPT  = HERE / "modal_d3_recurrent_loop.py"
SIDECAR_PATH  = HERE / "active_reservoir_params.json"
SPRINGBOARD   = HERE.parent.parent / "springboard"
RESULTS_DIR   = SPRINGBOARD / "runs" / "recurrent_d3" / "sweep_p1"
CSV_PATH      = RESULTS_DIR / "sweep_p1_results.csv"

RESULTS_DIR.mkdir(parents=True, exist_ok=True)

# ── baseline ─────────────────────────────────────────────────────────────────
BASELINE = dict(
    CARRY_BETA      = 0.35,
    INPUT_GAIN      = 0.60,
    LEAK_LAMBDA     = 0.35,
    NORM_MODE       = "rms_only",
    INJECTION_POINT = "mesh_direct",
)

# ── 1-D sweep axes ────────────────────────────────────────────────────────────
# Includes: sub-zero, fractional, baseline, above-1, near-2
CARRY_AXIS = [-1.5, -1.0, -0.5, -0.1, 0.05, 0.15, 0.35, 0.50, 0.65, 0.80, 0.95, 1.20, 1.50, 2.00]
GAIN_AXIS  = [-1.5, -1.0, -0.5,  0.1,  0.3,  0.60, 0.90, 1.20, 1.50, 2.00]
LEAK_AXIS  = [-1.5, -1.0, -0.5,  0.05, 0.20, 0.35, 0.60, 0.80, 0.95, 1.50, 2.00]
NORM_AXIS  = ["rms_only", "standard_norm", "unnormalized"]

# Build grid: each axis varied independently, others held at baseline
GRID = []
for b in CARRY_AXIS:
    GRID.append({**BASELINE, "CARRY_BETA": b,  "_axis": "CARRY_BETA",  "_val": b})
for g in GAIN_AXIS:
    GRID.append({**BASELINE, "INPUT_GAIN": g, "_axis": "INPUT_GAIN",  "_val": g})
for l in LEAK_AXIS:
    GRID.append({**BASELINE, "LEAK_LAMBDA": l,"_axis": "LEAK_LAMBDA", "_val": l})
for n in NORM_AXIS:
    GRID.append({**BASELINE, "NORM_MODE": n,  "_axis": "NORM_MODE",   "_val": n})

# Deduplicate exact-baseline entries that appear in multiple axes
_seen, _deduped = set(), []
for pt in GRID:
    key = (pt["CARRY_BETA"], pt["INPUT_GAIN"], pt["LEAK_LAMBDA"], pt["NORM_MODE"])
    if key not in _seen:
        _seen.add(key)
        _deduped.append(pt)
GRID = _deduped

# ── CSV schema ────────────────────────────────────────────────────────────────
CSV_FIELDS = [
    "run_id", "axis", "axis_val",
    "CARRY_BETA", "INPUT_GAIN", "LEAK_LAMBDA", "NORM_MODE",
    "gate_a1_status",
    "final_separation", "mean_separation",
    "lag1_cosine_mean",
    "mc_lag1", "mc_lag2", "mc_lag3", "mc_lag4",
    "mesh_w_op_norm",
    "max_rms", "max_entropy", "any_nonfinite",
    "elapsed_s", "error",
]

def _init_csv():
    if not CSV_PATH.exists():
        with open(CSV_PATH, "w", newline="") as f:
            csv.DictWriter(f, fieldnames=CSV_FIELDS).writeheader()

def _append_row(row: dict):
    with open(CSV_PATH, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CSV_FIELDS, extrasaction="ignore")
        w.writerow(row)

# ── locate this point's report precisely ─────────────────────────────────────
# The launcher prints 'DURABLE_RUN_DIRECTORY=<dir>' before the remote call.
# Parsing it ties the row to the exact run; mtime fallback only if absent.
_DURABLE_RE = re.compile(r"DURABLE_RUN_DIRECTORY=(\S+)")

def _locate_report(stdout: str):
    m = _DURABLE_RE.search(stdout or "")
    if m:
        p = Path(m.group(1)) / "report.json"
        if p.exists():
            return p
    dirs = sorted((SPRINGBOARD / "runs" / "recurrent_d3").glob("20*T*/report.json"),
                  key=lambda p: p.stat().st_mtime)
    return dirs[-1] if dirs else None

# ── extract metrics from report.json ─────────────────────────────────────────
def _parse_report(report_path: Path, axis: str, axis_val, params: dict) -> dict:
    try:
        d = json.loads(report_path.read_text())
    except Exception as e:
        return {"error": f"parse_fail:{e}"}

    steps = d.get("steps", [])
    tels = [s.get("telemetry") or {} for s in steps]
    # Non-finite steps carry rms=None/entropy=None; max() on mixed None raises
    # TypeError — filter to numeric values first (crash-on-blowup bug).
    rms_vals     = [t["rms"]      for t in tels if isinstance(t.get("rms"),     (int, float))]
    entropy_vals = [t["entropy"]  for t in tels if isinstance(t.get("entropy"), (int, float))]
    finite_vals  = [t.get("finite", True) for t in tels]

    fmd = d.get("fading_memory_diagnostics", {})
    b1  = d.get("b1", {})

    return {
        "run_id":           d.get("run_id", ""),
        "axis":             axis,
        "axis_val":         axis_val,
        "CARRY_BETA":       params["CARRY_BETA"],
        "INPUT_GAIN":       params["INPUT_GAIN"],
        "LEAK_LAMBDA":      params["LEAK_LAMBDA"],
        "NORM_MODE":        params["NORM_MODE"],
        "gate_a1_status":   d.get("gate_a1_status", "MISSING"),
        "final_separation": b1.get("final_separation", ""),
        "mean_separation":  b1.get("mean_separation", ""),
        "lag1_cosine_mean": fmd.get("lag1_cosine_mean", ""),
        "mc_lag1":          fmd.get("memory_capacity_lag_1", ""),
        "mc_lag2":          fmd.get("memory_capacity_lag_2", ""),
        "mc_lag3":          fmd.get("memory_capacity_lag_3", ""),
        "mc_lag4":          fmd.get("memory_capacity_lag_4", ""),
        "mesh_w_op_norm":   d.get("mesh_w_op_norm", ""),
        "max_rms":          max(rms_vals)     if rms_vals     else "",
        "max_entropy":      max(entropy_vals) if entropy_vals else "",
        "any_nonfinite":    not all(finite_vals),
        "elapsed_s":        d.get("elapsed_s", ""),
        "error":            "",
    }

# ── run one modal point ───────────────────────────────────────────────────────
def run_point(pt: dict, timeout: int) -> dict:
    pt = dict(pt)  # don't mutate the grid
    axis, val = pt.pop("_axis"), pt.pop("_val")
    sidecar = {k: v for k, v in pt.items()}

    # Write sidecar for this point
    SIDECAR_PATH.write_text(json.dumps(sidecar, indent=2))

    t0 = time.monotonic()
    try:
        result = subprocess.run(
            ["modal", "run", str(MODAL_SCRIPT)],
            cwd=HERE,
            capture_output=True, text=True, timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        row = {**sidecar, "axis": axis, "axis_val": val,
               "gate_a1_status": "TIMEOUT", "error": f"modal_timeout_{timeout}s",
               "elapsed_s": timeout}
        _append_row(row)
        print(f"  x {axis}={val:<6} TIMEOUT after {timeout}s")
        return row

    wall = time.monotonic() - t0

    report_path = _locate_report(result.stdout)
    if report_path is None:
        row = {**sidecar, "axis": axis, "axis_val": val,
               "gate_a1_status": "NO_REPORT", "error": (result.stderr or "")[-500:],
               "elapsed_s": round(wall, 2)}
        _append_row(row)
        print(f"  x {axis}={val:<6} NO_REPORT rc={result.returncode}")
        return row

    row = _parse_report(report_path, axis, val, sidecar)
    if result.returncode != 0:
        row["error"] = (result.stderr or "")[-300:]
    row.setdefault("elapsed_s", round(wall, 2))
    _append_row(row)
    print(f"  + {axis}={val:<6}  gate={row.get('gate_a1_status','?'):<38}  "
          f"sep={row.get('final_separation','?')}")
    return row

# ── main ──────────────────────────────────────────────────────────────────────
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run",     action="store_true")
    ap.add_argument("--concurrency", type=int, default=1)
    ap.add_argument("--timeout",     type=int, default=600)
    args = ap.parse_args()

    print(f"Phase 1 grid: {len(GRID)} points  (concurrency={args.concurrency}, timeout={args.timeout}s)")
    for i, pt in enumerate(GRID):
        print(f"  [{i+1:02d}] {pt['_axis']}={pt['_val']}  "
              f"carry={pt['CARRY_BETA']}  gain={pt['INPUT_GAIN']}  "
              f"leak={pt['LEAK_LAMBDA']}  norm={pt['NORM_MODE']}")

    if args.dry_run:
        print("--dry-run: exiting without running Modal.")
        return

    _init_csv()
    print(f"\nResults -> {CSV_PATH}\n")

    # NOTE: concurrency=1 unless BOTH the sidecar bake race and max_containers=1
    # are resolved (see module docstring).
    with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
        futures = {pool.submit(run_point, dict(pt), args.timeout): pt for pt in GRID}
        for fut in as_completed(futures):
            try:
                fut.result()
            except Exception as e:
                print(f"  ! point failed: {e}")

    print(f"\nDone. CSV at {CSV_PATH}")

if __name__ == "__main__":
    main()


