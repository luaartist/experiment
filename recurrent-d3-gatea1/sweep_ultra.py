#!/usr/bin/env python3
"""
sweep_ultra.py  —  Ultra-heavy spectrum sweep: full +/-2 across all three axes.
This is the "dead zone" finder — runs every combination that could produce
collapse, explosion, or oscillatory instability, plus 1000-scale probes.

Usage:  python3 sweep_ultra.py [--dry-run] [--concurrency N] [--timeout S]

Dead-zone points embedded by default (CARRY=+/-1000, GAIN=1000, LEAK=1000,
and unnormalized+GAIN=1000 / unnormalized+GAIN=2).  These will either produce
any_nonfinite=True, or the rms_only norm will clamp RMS back to 2.35 and the
gate will paradoxically PASS — that outcome is itself valuable: it tells you
exactly how much the norm mode is masking explosive dynamics.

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
RESULTS_DIR  = SPRINGBOARD / "runs" / "recurrent_d3" / "sweep_ultra"
CSV_PATH     = RESULTS_DIR / "sweep_ultra_results.csv"
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

# Ultra grid: all 3 axes swept independently across the full +/-2 range.
CARRY_ULTRA = [-2.0, -1.5, -1.0, -0.5, -0.1, 0.0, 0.05, 0.35, 0.50, 0.75,
               1.0,  1.5,  2.0]
GAIN_ULTRA  = [-2.0, -1.5, -1.0, -0.5, 0.0, 0.1, 0.60, 1.0, 1.5, 2.0]
LEAK_ULTRA  = [-2.0, -1.5, -1.0, -0.5, 0.0, 0.05, 0.35, 0.60, 0.95, 1.5, 2.0]
NORM_ULTRA  = ["rms_only", "standard_norm", "unnormalized"]

BASELINE = dict(CARRY_BETA=0.35, INPUT_GAIN=0.60, LEAK_LAMBDA=0.35,
                NORM_MODE="rms_only", INJECTION_POINT="mesh_direct")

GRID = []
for c in CARRY_ULTRA:
    GRID.append({**BASELINE, "CARRY_BETA":  c, "_axis":"CARRY_BETA", "_val":c})
for g in GAIN_ULTRA:
    GRID.append({**BASELINE, "INPUT_GAIN":  g, "_axis":"INPUT_GAIN", "_val":g})
for l in LEAK_ULTRA:
    GRID.append({**BASELINE, "LEAK_LAMBDA": l, "_axis":"LEAK_LAMBDA","_val":l})
for n in NORM_ULTRA:
    GRID.append({**BASELINE, "NORM_MODE":   n, "_axis":"NORM_MODE",  "_val":n})

# Deduplicate
_seen, _deduped = set(), []
for pt in GRID:
    key = (pt["CARRY_BETA"],pt["INPUT_GAIN"],pt["LEAK_LAMBDA"],pt["NORM_MODE"])
    if key not in _seen:
        _seen.add(key); _deduped.append(pt)
GRID = _deduped

# Append dead-zone extremes (1000-scale confirmation points)
DEAD_ZONE = [
    dict(CARRY_BETA=1000,  INPUT_GAIN=0.60, LEAK_LAMBDA=0.35,
         NORM_MODE="rms_only", INJECTION_POINT="mesh_direct",
         _axis="CARRY_BETA", _val=1000),
    dict(CARRY_BETA=-1000, INPUT_GAIN=0.60, LEAK_LAMBDA=0.35,
         NORM_MODE="rms_only", INJECTION_POINT="mesh_direct",
         _axis="CARRY_BETA", _val=-1000),
    dict(CARRY_BETA=0.35, INPUT_GAIN=1000, LEAK_LAMBDA=0.35,
         NORM_MODE="rms_only", INJECTION_POINT="mesh_direct",
         _axis="INPUT_GAIN", _val=1000),
    dict(CARRY_BETA=0.35, INPUT_GAIN=0.60, LEAK_LAMBDA=1000,
         NORM_MODE="rms_only", INJECTION_POINT="mesh_direct",
         _axis="LEAK_LAMBDA", _val=1000),
    # unnormalized + extreme gain is the most likely hard failure
    dict(CARRY_BETA=0.35, INPUT_GAIN=2.0, LEAK_LAMBDA=0.35,
         NORM_MODE="unnormalized", INJECTION_POINT="mesh_direct",
         _axis="NORM_MODE+GAIN", _val="unnorm_gain2"),
    dict(CARRY_BETA=0.35, INPUT_GAIN=1000, LEAK_LAMBDA=0.35,
         NORM_MODE="unnormalized", INJECTION_POINT="mesh_direct",
         _axis="NORM_MODE+GAIN", _val="unnorm_gain1000"),
]
GRID.extend(DEAD_ZONE)

CSV_FIELDS = ["run_id","axis","axis_val","CARRY_BETA","INPUT_GAIN","LEAK_LAMBDA",
              "NORM_MODE","gate_a1_status","final_separation","mean_separation",
              "lag1_cosine_mean","mesh_w_op_norm","max_rms","max_entropy","any_nonfinite",
              "elapsed_s","error"]

def _init_csv():
    if not CSV_PATH.exists():
        with open(CSV_PATH, "w", newline="") as f:
            csv.DictWriter(f, fieldnames=CSV_FIELDS).writeheader()

def _append_row(row):
    with open(CSV_PATH, "a", newline="") as f:
        csv.DictWriter(f,fieldnames=CSV_FIELDS,extrasaction="ignore").writerow(row)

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
        print(f"  x {str(axis)+'='+str(val):<24} TIMEOUT after {timeout}s")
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
    print(f"  {str(axis)+'='+str(val):<24} gate={row.get('gate_a1_status','?'):<38} "
          f"finite={not row.get('any_nonfinite',False)}")
    return row

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--concurrency", type=int, default=1)
    ap.add_argument("--timeout", type=int, default=600)
    args = ap.parse_args()
    print(f"Ultra grid: {len(GRID)} points  (concurrency={args.concurrency}, timeout={args.timeout}s)")
    if args.dry_run:
        for i, pt in enumerate(GRID):
            print(f"  [{i+1:02d}] {pt['_axis']}={pt['_val']}")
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

