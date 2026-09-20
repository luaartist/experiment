#!/usr/bin/env python3
"""
sweep_heavy.py  —  Heavy 2-D cross-sections in +/-1 / +/-1.5 territory.
Runs CARRY_BETA x INPUT_GAIN cross at extended values, leak held at baseline.
48 points.  Run AFTER Phase 1 so you know where the interesting boundaries are.

Usage:  python3 sweep_heavy.py [--dry-run] [--concurrency N] [--timeout S]

CONCURRENCY NOTE — keep --concurrency 1: parallel points race on the shared
sidecar (baked into the Modal image at build time) and run_experiment is
deployed with max_containers=1.

Reference pattern for new work (checklist 6.3): sweep_reservoir_corridor.py
passes params as function args on CPU containers — no sidecar, no bake race.
This script is retained for the sidecar-driven D3 harness path only.
"""
import argparse, csv, json, re, subprocess, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HERE         = Path(__file__).parent
MODAL_SCRIPT = HERE / "modal_d3_recurrent_loop.py"
SIDECAR_PATH = HERE / "active_reservoir_params.json"
SPRINGBOARD  = HERE.parent.parent / "springboard"
RESULTS_DIR  = SPRINGBOARD / "runs" / "recurrent_d3" / "sweep_heavy"
CSV_PATH     = RESULTS_DIR / "sweep_heavy_results.csv"
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

BASELINE = dict(CARRY_BETA=0.35, INPUT_GAIN=0.60, LEAK_LAMBDA=0.35,
                NORM_MODE="rms_only", INJECTION_POINT="mesh_direct")

# 2-D cross: carry x gain, leak held at baseline — 6x8 = 48
CARRY_VALS = [-1.5, -1.0, -0.5, 0.35, 1.0, 1.5]
GAIN_VALS  = [-1.5, -1.0, -0.5, 0.10, 0.60, 1.00, 1.50, 2.00]

GRID = []
for c in CARRY_VALS:
    for g in GAIN_VALS:
        GRID.append({**BASELINE, "CARRY_BETA": c, "INPUT_GAIN": g,
                     "_label": f"carry={c}_gain={g}"})

CSV_FIELDS = ["run_id","CARRY_BETA","INPUT_GAIN","LEAK_LAMBDA","NORM_MODE",
              "gate_a1_status","final_separation","mean_separation",
              "lag1_cosine_mean","mesh_w_op_norm","max_rms","max_entropy","any_nonfinite",
              "elapsed_s","error"]

def _init_csv():
    if not CSV_PATH.exists():
        with open(CSV_PATH, "w", newline="") as f:
            csv.DictWriter(f, fieldnames=CSV_FIELDS).writeheader()

def _append_row(row):
    with open(CSV_PATH, "a", newline="") as f:
        csv.DictWriter(f, fieldnames=CSV_FIELDS, extrasaction="ignore").writerow(row)

_DURABLE_RE = re.compile(r"DURABLE_RUN_DIRECTORY=(\S+)")

def _locate_report(stdout: str):
    m = _DURABLE_RE.search(stdout or "")
    if m:
        p = Path(m.group(1)) / "report.json"
        if p.exists():
            return p
    dirs = sorted((SPRINGBOARD/"runs"/"recurrent_d3").glob("20*T*/report.json"),
                  key=lambda p: p.stat().st_mtime)
    return dirs[-1] if dirs else None

def _parse(report_path, params):
    d = json.loads(report_path.read_text())
    steps = d.get("steps", [])
    tels  = [s.get("telemetry") or {} for s in steps]
    # filter None (non-finite steps) before max() — else TypeError on blow-up rows
    rms_v = [t["rms"]     for t in tels if isinstance(t.get("rms"),     (int, float))]
    ent_v = [t["entropy"] for t in tels if isinstance(t.get("entropy"), (int, float))]
    fin_v = [t.get("finite", True) for t in tels]
    fmd   = d.get("fading_memory_diagnostics", {})
    b1    = d.get("b1", {})
    return {
        "run_id":           d.get("run_id",""),
        **{k: params[k] for k in ["CARRY_BETA","INPUT_GAIN","LEAK_LAMBDA","NORM_MODE"]},
        "gate_a1_status":   d.get("gate_a1_status","MISSING"),
        "final_separation": b1.get("final_separation",""),
        "mean_separation":  b1.get("mean_separation",""),
        "lag1_cosine_mean": fmd.get("lag1_cosine_mean",""),
        "mesh_w_op_norm":   d.get("mesh_w_op_norm",""),
        "max_rms":          max(rms_v) if rms_v else "",
        "max_entropy":      max(ent_v) if ent_v else "",
        "any_nonfinite":    not all(fin_v),
        "elapsed_s":        d.get("elapsed_s",""), "error": "",
    }

def run_point(pt, timeout: int):
    pt = dict(pt)
    label = pt.pop("_label")
    sidecar = {k: v for k, v in pt.items()}
    SIDECAR_PATH.write_text(json.dumps(sidecar, indent=2))
    t0 = time.monotonic()
    try:
        res = subprocess.run(["modal","run",str(MODAL_SCRIPT)], cwd=HERE,
                             capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        row = {**sidecar,"gate_a1_status":"TIMEOUT","elapsed_s":timeout,
               "error":f"modal_timeout_{timeout}s"}
        _append_row(row)
        print(f"  x {label:<26} TIMEOUT after {timeout}s")
        return row
    wall = time.monotonic() - t0
    report_path = _locate_report(res.stdout)
    if report_path is None:
        row = {**sidecar,"gate_a1_status":"NO_REPORT","elapsed_s":round(wall,2),
               "error":(res.stderr or "")[-300:]}
    else:
        row = _parse(report_path, sidecar)
        row["elapsed_s"] = round(wall, 2)
        if res.returncode != 0:
            row["error"] = (res.stderr or "")[-300:]
    _append_row(row)
    print(f"  {label:<26} gate={row.get('gate_a1_status','?'):<38} "
          f"sep={row.get('final_separation','?')}")
    return row

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--concurrency", type=int, default=1)
    ap.add_argument("--timeout", type=int, default=600)
    args = ap.parse_args()
    print(f"Heavy grid: {len(GRID)} points  (concurrency={args.concurrency}, timeout={args.timeout}s)")
    if args.dry_run:
        for i, pt in enumerate(GRID):
            print(f"  [{i+1:02d}] {pt['_label']}")
        print("--dry-run: exiting without running Modal.")
        return
    _init_csv()
    print(f"Results -> {CSV_PATH}\n")
    with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
        futs = {pool.submit(run_point, dict(pt), args.timeout): pt for pt in GRID}
        for fut in as_completed(futs):
            try:
                fut.result()
            except Exception as e:
                print(f"  ! point failed: {e}")
    print(f"\nDone. CSV at {CSV_PATH}")

if __name__ == "__main__":
    main()

