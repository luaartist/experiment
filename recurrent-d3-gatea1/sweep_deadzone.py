#!/usr/bin/env python3
"""
sweep_deadzone.py  —  Dead-zone magnitude ladder: 1k -> 7k, both signs.
Confirms whether extreme parameter magnitudes stay broken (dead zone) or
"bounce" back through the norm guard. Ladder:

    coarse: 1000, 2000, 3000, 4000, 5000, 6000                     (1k steps to 6k)
    fine:   6100, 6200, 6300, 6400, 6500, 6600, 6700, 6800, 6900, 7000  (+100 to 7k)
    signs:  every magnitude run positive AND negative

Applied to CARRY_BETA, INPUT_GAIN, and LEAK_LAMBDA (other params at baseline).
Default NORM_MODE is rms_only (the norm-clamp paradox case); run a second pass
with --norm unnormalized for the unguarded blow-up case:

    python3 sweep_deadzone.py --dry-run
    python3 sweep_deadzone.py                       # 96 pts, rms_only
    python3 sweep_deadzone.py --norm unnormalized   # 96 pts, unguarded
    python3 sweep_deadzone.py --axes CARRY_BETA     # 32 pts, single-axis trim

Expected outcomes (what to look for):
    rms_only:      RMS is renormalized to 2.35 every step, so huge carry/gain
                   saturate DIRECTION (lag1 -> 1, separation -> 0) rather than
                   magnitude — the gate may paradoxically PASS. A flat PASS wall
                   across the entire ladder = the dead zone is norm-masked.
    unnormalized:  magnitude grows ~carry*x each step; float32 (~3.4e38 max)
                   overflows to inf after ~9-11 steps at 1k-7k scale ->
                   any_nonfinite=True rows = the dead zone is real and hard.

CONCURRENCY NOTE — keep --concurrency 1 (shared-sidecar bake race +
max_containers=1; see sweep_broad_p1.py docstring).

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
RESULTS_DIR  = SPRINGBOARD / "runs" / "recurrent_d3" / "sweep_deadzone"
CSV_PATH     = RESULTS_DIR / "sweep_deadzone_results.csv"
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

BASELINE = dict(CARRY_BETA=0.35, INPUT_GAIN=0.60, LEAK_LAMBDA=0.35,
                NORM_MODE="rms_only", INJECTION_POINT="mesh_direct")

# 1k steps to 6k, then +100 increments 6.1k -> 7k
MAGNITUDES = [1000, 2000, 3000, 4000, 5000, 6000,
              6100, 6200, 6300, 6400, 6500, 6600, 6700, 6800, 6900, 7000]
SIGNS = [+1, -1]
ALL_AXES = ["CARRY_BETA", "INPUT_GAIN", "LEAK_LAMBDA"]

CSV_FIELDS = ["run_id","axis","axis_val","CARRY_BETA","INPUT_GAIN","LEAK_LAMBDA",
              "NORM_MODE","gate_a1_status","final_separation","mean_separation",
              "lag1_cosine_mean","mesh_w_op_norm","max_rms","max_entropy","any_nonfinite",
              "elapsed_s","error"]

def build_grid(axes, sign_filter, norm_mode):
    grid = []
    for axis in axes:
        for sign in SIGNS:
            if sign_filter == "pos" and sign < 0:
                continue
            if sign_filter == "neg" and sign > 0:
                continue
            for m in MAGNITUDES:
                v = sign * m
                cfg = dict(BASELINE)
                cfg[axis] = v
                cfg["NORM_MODE"] = norm_mode
                grid.append({**cfg, "_axis": axis, "_val": v})
    return grid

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

def _parse(report_path, axis, val, params):
    d = json.loads(report_path.read_text())
    steps = d.get("steps", [])
    tels  = [s.get("telemetry") or {} for s in steps]
    # filter None (non-finite steps) before max() — else TypeError on blow-up rows
    rms_v = [t["rms"]     for t in tels if isinstance(t.get("rms"),     (int, float))]
    ent_v = [t["entropy"] for t in tels if isinstance(t.get("entropy"), (int, float))]
    fin_v = [t.get("finite", True) for t in tels]
    fmd   = d.get("fading_memory_diagnostics", {})
    b1    = d.get("b1", {})
    return {"run_id":d.get("run_id",""),"axis":axis,"axis_val":val,
            **{k:params[k] for k in ["CARRY_BETA","INPUT_GAIN","LEAK_LAMBDA","NORM_MODE"]},
            "gate_a1_status":d.get("gate_a1_status","MISSING"),
            "final_separation":b1.get("final_separation",""),
            "mean_separation":b1.get("mean_separation",""),
            "lag1_cosine_mean":fmd.get("lag1_cosine_mean",""),
            "mesh_w_op_norm":d.get("mesh_w_op_norm",""),
            "max_rms":max(rms_v) if rms_v else "","max_entropy":max(ent_v) if ent_v else "",
            "any_nonfinite": not all(fin_v),
            "elapsed_s":d.get("elapsed_s",""),"error":""}

def run_point(pt, timeout: int):
    pt = dict(pt)
    axis, val = pt.pop("_axis"), pt.pop("_val")
    sidecar = {k: v for k, v in pt.items()}
    SIDECAR_PATH.write_text(json.dumps(sidecar, indent=2))
    t0 = time.monotonic()
    try:
        res = subprocess.run(["modal","run",str(MODAL_SCRIPT)],cwd=HERE,
                             capture_output=True,text=True,timeout=timeout)
    except subprocess.TimeoutExpired:
        row={**sidecar,"axis":axis,"axis_val":val,
             "gate_a1_status":"TIMEOUT","elapsed_s":timeout,"error":f"modal_timeout_{timeout}s"}
        _append_row(row)
        print(f"  x {axis}={val:<8} TIMEOUT after {timeout}s")
        return row
    wall = time.monotonic() - t0
    report_path = _locate_report(res.stdout)
    if report_path is None:
        row={**sidecar,"axis":axis,"axis_val":val,
             "gate_a1_status":"NO_REPORT","elapsed_s":round(wall,2),"error":(res.stderr or "")[-300:]}
    else:
        row = _parse(report_path, axis, val, sidecar)
        row["elapsed_s"] = round(wall, 2)
        if res.returncode != 0:
            row["error"] = (res.stderr or "")[-300:]
    _append_row(row)
    print(f"  {axis}={val:<8} gate={row.get('gate_a1_status','?'):<38} "
          f"finite={not row.get('any_nonfinite',False)} lag1={row.get('lag1_cosine_mean','')}")
    return row

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--concurrency", type=int, default=1)
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--axes", default=",".join(ALL_AXES),
                    help="comma list: CARRY_BETA,INPUT_GAIN,LEAK_LAMBDA")
    ap.add_argument("--sign", default="both", choices=["both","pos","neg"])
    ap.add_argument("--norm", default="rms_only",
                    choices=["rms_only","standard_norm","unnormalized"])
    args = ap.parse_args()

    axes = [a.strip() for a in args.axes.split(",") if a.strip() in ALL_AXES]
    if not axes:
        print(f"--axes must include at least one of {ALL_AXES}")
        return
    GRID = build_grid(axes, args.sign, args.norm)

    print(f"Dead-zone ladder: {len(GRID)} points  axes={axes} sign={args.sign} "
          f"norm={args.norm}  (concurrency={args.concurrency}, timeout={args.timeout}s)")
    if args.dry_run:
        for i, pt in enumerate(GRID):
            print(f"  [{i+1:02d}] {pt['_axis']}={pt['_val']}  norm={pt['NORM_MODE']}")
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

