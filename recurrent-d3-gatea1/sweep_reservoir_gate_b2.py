#!/usr/bin/env python3
"""
Automated Parameter-Sweep Runner for Reservoir Fading Memory (Gate A.4 / B.2).

Writes active_reservoir_params.json then launches the Modal recurrent loop.
Collects results and saves a sweep matrix.

Usage (from workspace root or the experiment dir):
  python3 experiment/recurrent-d3-gatea1/sweep_reservoir_gate_b2.py

The runner expects the modal app to be runnable via:
  python3 -m modal run experiment/recurrent-d3-gatea1/modal_d3_recurrent_loop.py

It reads back from the consolidated result files written by main():
  springboard/runs/recurrent_d3/result_b1_streaming_probe.json
  (and the per-run directory report)

This is intentionally simple and auditable; it does not mutate source except the sidecar json.

Reference pattern for new work (checklist 6.3): sweep_reservoir_corridor.py passes
params as function args on CPU containers — no sidecar, no bake race. This legacy
sidecar-driven script is retained for the D3 harness path only.
"""

import itertools
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

# Grid search configuration (edit to taste; keep modest for first passes)
PARAM_GRID = {
    "INJECTION_POINT": ["mesh_direct"],   # start focused; can add "dual"
    "CARRY_BETA": [0.06, 0.15, 0.35, 0.65],
    "INPUT_GAIN": [0.15, 0.40, 0.80],
    "LEAK_LAMBDA": [0.20, 0.40, 0.70],
    "NORM_MODE": ["rms_only", "standard_norm"]
}

# Paths (relative to this file or workspace root)
HERE = Path(__file__).resolve().parent
ACTIVE_CFG = HERE / "active_reservoir_params.json"

# Where the modal launcher writes consolidated results
# (see modal_d3_recurrent_loop.py main(): consolidated_dir / 'result_b1_streaming_probe.json')
CONSOLIDATED = Path("springboard/runs/recurrent_d3/result_b1_streaming_probe.json")

SWEEP_LOG_DIR = Path("springboard/runs/reservoir_sweeps")
SWEEP_LOG_DIR.mkdir(parents=True, exist_ok=True)


def run_one_config(cfg: dict, idx: int, total: int):
    print(f"\n--- [Config {idx+1}/{total}] ---")
    print(json.dumps(cfg, indent=2))

    # Write sidecar (the loop script will pick it up at import time)
    ACTIVE_CFG.write_text(json.dumps(cfg, indent=2))

    # Launch Modal (non-interactive)
    cmd = [
        sys.executable, "-m", "modal", "run",
        str(HERE / "modal_d3_recurrent_loop.py")
    ]
    print("Running:", " ".join(cmd))
    proc = subprocess.run(cmd, capture_output=True, text=True, cwd=Path.cwd())

    # Best-effort: capture last lines for debugging
    if proc.returncode != 0:
        print("Modal run failed (rc=%s). stderr tail:" % proc.returncode)
        print((proc.stderr or "")[-2000:])
    else:
        print("Modal run completed. stdout tail:")
        print((proc.stdout or "")[-1500:])

    # Read the consolidated B.1 result that the launcher writes
    result = None
    try:
        if CONSOLIDATED.exists():
            result = json.loads(CONSOLIDATED.read_text())
        else:
            # Fallback: look for the most recent per-run report under recurrent_d3
            base = Path("springboard/runs/recurrent_d3")
            candidates = sorted(base.glob("*/report.json"), key=lambda p: p.stat().st_mtime, reverse=True)
            if candidates:
                result = json.loads(candidates[0].read_text())
    except Exception as e:
        print("Failed to read result:", e)

    entry = {
        "config": cfg,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "modal_rc": proc.returncode,
        "result_summary": None
    }

    if result:
        b1 = result.get("b1", {})
        gate = result.get("gate_a1", {})
        fading = result.get("fading_memory_diagnostics", {})
        entry["result_summary"] = {
            "final_separation": b1.get("final_separation"),
            "mean_separation": b1.get("mean_separation"),
            "gate_a1": gate,
            "fading_memory": fading,
            "mesh_w_op_norm": result.get("mesh_w_op_norm", 1.0),
            "last_rms": None
        }
        # Try to pull a last RMS from steps if present
        steps = result.get("steps", [])
        if steps:
            last_tel = steps[-1].get("telemetry", {})
            entry["result_summary"]["last_rms"] = last_tel.get("rms")

        print("-> Result:", json.dumps(entry["result_summary"], indent=2))
    else:
        print("-> No consolidated result found for this run.")

    return entry


def run_sweep():
    keys, values = zip(*PARAM_GRID.items())
    combinations = [dict(zip(keys, v)) for v in itertools.product(*values)]
    print(f"Total configurations to evaluate: {len(combinations)}")

    results = []
    for idx, cfg in enumerate(combinations):
        entry = run_one_config(cfg, idx, len(combinations))
        results.append(entry)

    # Save matrix
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_path = SWEEP_LOG_DIR / f"sweep_matrix_{stamp}.json"
    out_path.write_text(json.dumps({
        "grid": PARAM_GRID,
        "results": results,
        "note": "Each entry used active_reservoir_params.json sidecar. Gate A.1 must remain PASS."
    }, indent=2))
    print(f"\nSweep complete. Matrix written to {out_path}")

    # Also write a compact latest pointer
    latest = SWEEP_LOG_DIR / "sweep_matrix_latest.json"
    latest.write_text(json.dumps({
        "grid": PARAM_GRID,
        "results": results,
        "source": str(out_path)
    }, indent=2))
    print(f"Latest pointer: {latest}")


if __name__ == "__main__":
    run_sweep()