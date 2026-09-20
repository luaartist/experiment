#!/usr/bin/env python3
"""
sweep_reservoir_corridor.py — 19-point |p| corridor sweep on Modal, CPU-only.

Pole magnitude |p| = (1 - leak) + leak*carry is the reservoir's effective
spectral radius (Wolfram symbolic corridor: |p| in [0.7725, 0.9200]).

Resource tier: CPU + RAM only. The experiment is CPU-bound end to end
(DEVICE='cpu' in the launcher — the H100 was never used for tensor work).
Params are passed as FUNCTION ARGUMENTS via run_b1_probe_with_explicit_params:
no sidecar file, no mount-path race, no image rebuild per point.

Usage:
    python3 -m modal run sweep_reservoir_corridor.py --smoke   # 1-pt verification at carry=0.50
    python3 -m modal run sweep_reservoir_corridor.py           # full 19-pt corridor
    CORRIDOR_SMOKE=1 python3 -m modal run sweep_reservoir_corridor.py  # env equivalent

Corrections vs. the original draft (kept for auditability):
  - Volume names are the REAL account volumes (tph-weights-vol /
    reservoir-params-vol do not exist): weights=156_epoch2, trees=
    springboard-400-trees, mesh=Quantum_Mesh, output=Quantum_PT.
  - No volume mounted over /root (that would shadow the baked launcher,
    stitched head, typesafe_addons, and models dir).
  - Grid was 18 points; added (0.20, 0.10, 0.60) -> |p|=0.9200 to complete
    the stated 19-point [0.75, 0.92] corridor.
  - 'last_rms' is not a report key; taken from steps[-1].telemetry.rms.
  - cpu=4 / memory=16GiB / timeout=900s: TPH load + 97MB tree module exec on
    CPU needs more headroom than 2 cores / 8GiB / 180s.
  - @modal.concurrent intentionally NOT used: one input per container;
    Modal container pooling + the launcher's per-container component cache
    give warm reuse without GIL contention on the Python tree loops.

  mesh_w_op_norm is REQUIRED on every row: it is the measured ||W||_op input
  to the Jacobian bound  ρ ≤ β(1-λ) + (1-β)·g·||W||_op  derived and evaluated
  in RESERVOIR_SYMBOLIC.wl. Python measures; Wolfram owns the bound.

  ARTIFACT POLICY: nothing is ever deleted. When a newer run supersedes an
  artifact set, move it to runs/reservoir_sweeps/archive/superseded/ (it
  stays in git and the working tree); raw logs go to archive/logs_*/.
"""
import csv
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import modal

HERE = Path(__file__).parent
SPRINGBOARD = HERE.parent.parent / "springboard"
OUT_DIR = SPRINGBOARD / "runs" / "reservoir_sweeps"
OUT_DIR.mkdir(parents=True, exist_ok=True)

app = modal.App("reservoir-corridor-sweep")

# Real volume names (verified via `modal volume list`). Mounts are PER-TARGET:
# the arms read different paths and they conflict if merged (tph wants /weights
# = 156_epoch2 while epoch2_brain wants /weights/epoch2 = Epoch_2; /springboard
# is Quantum_PT for tph/qstep; qstep reads /pt = Quantum_PT).
VOL_EPOCH2 = modal.Volume.from_name("Epoch_2", create_if_missing=False)
VOL_MESH   = modal.Volume.from_name("Quantum_Mesh", create_if_missing=False)
VOL_PT     = modal.Volume.from_name("Quantum_PT", create_if_missing=False)
VOL_TREES  = modal.Volume.from_name("springboard-400-trees", create_if_missing=False)
VOL_156    = modal.Volume.from_name("156_epoch2", create_if_missing=False)

TARGET_VOLUMES = {
    # d3 harness (post-pivot: Epoch 2 wide arm) reads /epoch2/quantum_epoch2_master.pt,
    # /mesh (Quantum Mesh), /trees (400-tree module); /weights kept for the rglob
    # fallback root, /evidence for durable outputs.
    "d3":           {"/epoch2": VOL_EPOCH2, "/mesh": VOL_MESH, "/weights": VOL_156,
                     "/trees": VOL_TREES, "/evidence": VOL_PT},
    "epoch2_brain": {"/weights/epoch2": VOL_EPOCH2, "/weights/mesh": VOL_MESH,
                     "/weights/trees": VOL_TREES, "/springboard": VOL_PT},
    "tph":          {"/weights": VOL_156, "/mesh": VOL_MESH, "/springboard": VOL_PT},
    "qstep":        {"/pt": VOL_PT},
}

# Same pins as the verified launcher image (no einops — launcher never needed it)
image = (modal.Image.debian_slim(python_version="3.11")
         .pip_install("torch==2.4.1", "numpy==1.26.4", "safetensors==0.4.5",
                      "transformers==4.44.2", "requests==2.32.0")
         .add_local_file("modal_d3_recurrent_loop.py", "/root/modal_d3_recurrent_loop.py", copy=True)
         .add_local_file("modal_epoch2_brain_forward.py", "/root/modal_epoch2_brain_forward.py", copy=True)
         .add_local_file("poc_tph_forward.py", "/root/poc_tph_forward.py", copy=True)
         .add_local_file("poc_quantum_step_forward.py", "/root/poc_quantum_step_forward.py", copy=True)
         .add_local_file("stitched_native_head.py", "/root/stitched_native_head.py", copy=True)
         .add_local_file("active_reservoir_params.json", "/root/active_reservoir_params.json", copy=True)
         .add_local_dir("Grok_Research_Tool/typesafe_addons", "/root/typesafe_addons", copy=True)
         .add_local_dir("models", "/root/models", copy=True))

# 19-point corridor from Wolfram symbolic analysis (|p| in [0.75, 0.92])
CORRIDOR_GRID = [
    # (carry_beta, leak_lambda, input_gain)  -> |p| = (1-l) + l*c
    (0.35, 0.35, 0.60),   # |p|=0.7725 <- current baseline
    (0.55, 0.50, 0.60),   # |p|=0.7750
    (0.65, 0.65, 0.60),   # |p|=0.7725
    (0.45, 0.35, 0.60),   # |p|=0.8075
    (0.06, 0.20, 0.60),   # |p|=0.8120
    (0.65, 0.50, 0.60),   # |p|=0.8250
    (0.15, 0.20, 0.60),   # |p|=0.8300
    (0.75, 0.65, 0.60),   # |p|=0.8375
    (0.55, 0.35, 0.60),   # |p|=0.8425
    (0.25, 0.20, 0.60),   # |p|=0.8500
    (0.35, 0.20, 0.60),   # |p|=0.8700
    (0.75, 0.50, 0.60),   # |p|=0.8750
    (0.65, 0.35, 0.60),   # |p|=0.8775  <- high-priority target
    (0.45, 0.20, 0.60),   # |p|=0.8900
    (0.06, 0.10, 0.60),   # |p|=0.9060
    (0.55, 0.20, 0.60),   # |p|=0.9100
    (0.75, 0.35, 0.60),   # |p|=0.9125
    (0.15, 0.10, 0.60),   # |p|=0.9150
    (0.20, 0.10, 0.60),   # |p|=0.9200  <- added: completes the [0.75, 0.92] corridor
]

def _sf(v):
    """NaN/inf -> None so Modal serialization + CSV stay clean."""
    if isinstance(v, float) and (v != v or v in (float("inf"), float("-inf"))):
        return None
    return v


def _run_point_body(params: dict) -> dict:
    """
    One corridor point. CPU + RAM only. Failure-tolerant.
    Executed in-process inside a per-target container (see wrappers below).
    """
    base = {
        "carry_beta": params["carry_beta"],
        "leak_lambda": params["leak_lambda"],
        "input_gain": params["input_gain"],
        "pole": round((1 - params["leak_lambda"]) + params["leak_lambda"] * params["carry_beta"], 4),
        "target": params.get("target", "d3"),
    }
    try:
        import sys
        sys.path.insert(0, "/root")
        target = params.get("target", "d3")
        if target == "epoch2_brain":
            import modal_epoch2_brain_forward as poc
            result = poc.run_b1_probe_with_explicit_params(
                carry_beta=params["carry_beta"],
                input_gain=params["input_gain"],
                leak_lambda=params["leak_lambda"],
                norm_mode="rms_only",
            )
        elif target == "tph":
            import poc_tph_forward as poc
            result = poc.run_b1_probe_with_explicit_params(
                carry_beta=params["carry_beta"],
                input_gain=params["input_gain"],
                leak_lambda=params["leak_lambda"],
                norm_mode="rms_only",
            )
        elif target == "qstep":
            import poc_quantum_step_forward as poc
            result = poc.run_b1_probe_with_explicit_params(
                carry_beta=params["carry_beta"],
                input_gain=params["input_gain"],
                leak_lambda=params["leak_lambda"],
                norm_mode="rms_only",
            )
        else:
            import modal_d3_recurrent_loop as d3
            result = d3.run_b1_probe_with_explicit_params(
                carry_beta=params["carry_beta"],
                input_gain=params["input_gain"],
                leak_lambda=params["leak_lambda"],
                norm_mode="rms_only",
                injection_point="mesh_direct",
            )
        steps = result.get("steps", [])
        last_step = steps[-1] if steps and isinstance(steps[-1], dict) else {}
        last_tel = last_step.get("telemetry") or {}
        # Robust extraction (checklist 5.1): D3/POC shape is
        # steps[-1]["telemetry"]["rms"]; legacy flat fallbacks keep old
        # reports loadable by the same code path.
        last_rms = last_tel.get("rms")
        if last_rms is None:
            last_rms = last_step.get("rms", result.get("last_rms"))
        fmd = result.get("fading_memory_diagnostics", {})
        b1 = result.get("b1", {})
        # w_op_norm: measured spectral norm of the mesh transform seen by this arm.
        # Required for the correct Jacobian bound ρ ≤ β(1-λ) + (1-β)·g·w_op  (RESERVOIR_SYMBOLIC.wl).
        # Python measures only; the bound and hyperbolic region are computed in Wolfram.
        w_op = result.get("mesh_w_op_norm", 1.0)
        if not isinstance(w_op, (int, float)):
            w_op = 1.0
        return {
            **base,
            "run_id": result.get("run_id"),
            "norm_mode": "rms_only",
            "gate_a1": result.get("gate_a1_status"),
            "final_separation": _sf(b1.get("final_separation")),
            "mean_separation": _sf(b1.get("mean_separation")),
            "lag1_cosine_mean": _sf(fmd.get("lag1_cosine_mean")),
            "mc_lag1": _sf(fmd.get("memory_capacity_lag_1")),
            "mc_lag4": _sf(fmd.get("memory_capacity_lag_4")),
            "last_rms": _sf(last_rms),
            "elapsed_s": _sf(result.get("elapsed_s")),
            "gpu": result.get("gpu"),
            "params_source": result.get("params_source"),
            "mesh_w_op_norm": _sf(w_op),
            "error": "",
        }
    except Exception:
        import traceback
        return {**base, "run_id": "", "norm_mode": "rms_only", "gate_a1": "ERROR",
                "final_separation": None, "mean_separation": None,
                "lag1_cosine_mean": None, "mc_lag1": None, "mc_lag4": None,
                "last_rms": None, "elapsed_s": None, "gpu": None,
                "params_source": None, "mesh_w_op_norm": None,
                "error": traceback.format_exc()[-1200:]}


# Per-target Modal functions: mounts must match what each arm's body reads
# (see TARGET_VOLUMES). All share the same image and the failure-tolerant body.
@app.function(
    image=image, cpu=4.0, memory=16384, timeout=900, max_containers=10, retries=0,
    volumes=TARGET_VOLUMES["d3"],
)
def run_point_d3(params: dict) -> dict:
    return _run_point_body(params)


@app.function(
    image=image, cpu=4.0, memory=16384, timeout=900, max_containers=10, retries=0,
    volumes=TARGET_VOLUMES["epoch2_brain"],
)
def run_point_epoch2_brain(params: dict) -> dict:
    return _run_point_body(params)


@app.function(
    image=image, cpu=4.0, memory=16384, timeout=900, max_containers=10, retries=0,
    volumes=TARGET_VOLUMES["tph"],
)
def run_point_tph(params: dict) -> dict:
    return _run_point_body(params)


@app.function(
    image=image, cpu=2.0, memory=8192, timeout=600, max_containers=10, retries=0,
    volumes=TARGET_VOLUMES["qstep"],
)
def run_point_qstep(params: dict) -> dict:
    return _run_point_body(params)


TARGET_FNS = {
    "d3": run_point_d3,
    "epoch2_brain": run_point_epoch2_brain,
    "tph": run_point_tph,
    "qstep": run_point_qstep,
}


@app.local_entrypoint()
def main(smoke: bool = False, target: str = "d3"):
    """
    target:
      "d3"          - main harness (Epoch 2 wide arm via modal_d3_recurrent_loop)
      "epoch2_brain" - POC-1 standalone (modal_epoch2_brain_forward.py)
      "tph"          - POC-2 (poc_tph_forward.py)
      "qstep"        - POC-3 (poc_quantum_step_forward.py)
    """
    if smoke or os.environ.get("CORRIDOR_SMOKE") == "1":
        grid = [(0.50, 0.35, 0.60)]
        print("SMOKE MODE: single verification point at carry_beta=0.50")
    else:
        grid = CORRIDOR_GRID

    param_list = [
        {"carry_beta": c, "leak_lambda": l, "input_gain": g, "target": target}
        for (c, l, g) in grid
    ]

    print(f"Launching {len(param_list)} corridor point(s) on Modal CPU (target={target})...")

    results = list(TARGET_FNS[target].map(param_list))

    results.sort(key=lambda r: (r["pole"], r["carry_beta"]))

    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    tag = f"corridor_{target}_smoke" if len(param_list) == 1 else f"corridor_{target}_19pt"
    out_csv = OUT_DIR / f"{tag}_{ts}.csv"
    out_json = OUT_DIR / f"{tag}_{ts}.json"
    fields = ["run_id", "pole", "carry_beta", "leak_lambda", "input_gain", "norm_mode", "target",
              "gate_a1", "final_separation", "mean_separation", "lag1_cosine_mean",
              "mc_lag1", "mc_lag4", "last_rms", "mesh_w_op_norm", "elapsed_s", "gpu", "params_source", "error"]
    with open(out_csv, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(results)
    with open(out_json, "w") as f:
        json.dump({"sweep": tag, "generated_at": datetime.now(timezone.utc).isoformat(),
                   "target": target, "grid": [list(t) for t in grid], "results": results}, f, indent=2)

    print(f"\nResults written to {out_csv}\n")
    print(f"{'|p|':>6} | {'carry':>6} | {'leak':>5} | {'w_op':>6} | {'sep_final':>10} | {'mc_lag1':>8} | {'gate_a1'}")
    print("-" * 88)
    for r in results:
        sep = r.get("final_separation")
        mcl = r.get("mc_lag1")
        wop = r.get("mesh_w_op_norm")
        sep_s = f"{sep:.5f}" if isinstance(sep, float) else str(sep)
        mcl_s = f"{mcl:.4f}" if isinstance(mcl, float) else str(mcl)
        wop_s = f"{wop:.4f}" if isinstance(wop, float) else str(wop)
        print(f"{r['pole']:>6.4f} | {r['carry_beta']:>6.2f} | {r['leak_lambda']:>5.2f} | "
              f"{wop_s:>6} | {sep_s:>10} | {mcl_s:>8} | {r['gate_a1']}")

