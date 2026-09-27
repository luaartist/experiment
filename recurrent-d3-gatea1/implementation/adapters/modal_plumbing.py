"""Modal adapter for the plumbing bond — INFRASTRUCTURE ONLY.

The app is ``quant_core``; this file only mounts volumes, runs the bonded
pipeline, and returns reports. Nothing here is required on Kaggle, and nothing
should be executed on a laptop.

Run FROM the ``implementation/`` directory on Modal:

    modal run adapters/modal_plumbing.py::run_tests                  # unit tests in-container
    modal run adapters/modal_plumbing.py::run_plumbing               # dry run (prints the plan)
    modal run adapters/modal_plumbing.py::run_plumbing --execute     # real bonded run
    modal run adapters/modal_plumbing.py::run_plumbing --execute --max-pkl-files 295
    modal run adapters/modal_plumbing.py::run_plumbing --execute --use-synthetic-gates

Volume names are hardcoded constants above (Modal re-imports this module inside
the container where env vars are absent, so env-conditioned object creation is
forbidden — this cost one failed Modal run on 2026-09-25):

    QUANT_VOL_EEG   e.g. the volume holding EEG_PKL_FILES/processed/*.pkl
    QUANT_VOL_MESH  e.g. Quantum_Mesh (Model_4 safetensors gates + index)
    QUANT_VOL_OUT   e.g. Quantum_PT (ledger + reports + mesh state)

Claim status of everything produced here: implemented_unvalidated. It becomes
verified only when a Modal run of this file reports status=completed with
bond_all_ok=true.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import modal

APP_NAME = "quant-plumbing"

# Volume names are hardcoded constants. Modal re-imports this module inside the
# container where CLI env vars are absent, so env-conditioned object creation
# breaks dependency hydration (discovered on Modal 2026-09-25: "Function has 1
# dependencies but container got 4 object ids"). All three volumes exist.
VOL_EEG_NAME = "eeg-corpus"      # EEG_PKL_FILES/processed/*.pkl (295 files)
VOL_MESH_NAME = "Quantum_Mesh"   # Model_4 gate index + 4 safetensors shards
VOL_OUT_NAME = "Quantum_PT"      # ledger + reports + mesh_state_last.npz

app = modal.App(APP_NAME)

_VOLUMES: dict[str, modal.Volume] = {
    "/eeg": modal.Volume.from_name(VOL_EEG_NAME, create_if_missing=False),
    "/mesh": modal.Volume.from_name(VOL_MESH_NAME, create_if_missing=False),
    "/out": modal.Volume.from_name(VOL_OUT_NAME, create_if_missing=False),
}


def _image() -> modal.Image:
    image = modal.Image.debian_slim(python_version="3.12").pip_install(
        "numpy", "safetensors", "torch"
    )
    # Ship the app package, tests and adapters, plus every ARC root module the
    # test suite imports (arc_baselines, arc_ranker, ...), and one doc file so
    # /sandbox exists in the image even if all dir mounts are lazy.
    for local_dir in ("quant_core", "tests", "adapters"):
        image = image.add_local_dir(local_dir, f"/sandbox/{local_dir}")
    for py_file in sorted(Path(".").glob("arc_*.py")):
        image = image.add_local_file(str(py_file), f"/sandbox/{py_file.name}")
    image = image.add_local_file("PLUMBING_BOND.md", "/sandbox/PLUMBING_BOND.md")
    return image


@app.function(image=_image(), timeout=1800, cpu=2, volumes=_VOLUMES)
def run_tests(execute: bool = True) -> dict:
    """Run the full unit-test suite inside the Modal container (sanctioned execution)."""
    if not execute:
        dry = {"status": "dry_run", "note": "tests not run; pass --execute"}
        print(json.dumps(dry, indent=2))
        return dry
    proc = subprocess.run(
        [sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py", "-v"],
        cwd="/sandbox",
        capture_output=True,
        text=True,
        env={**os.environ, "PYTHONPATH": "/sandbox", "PYTHONUNBUFFERED": "1"},
    )
    result = {
        "passed": proc.returncode == 0,
        "returncode": proc.returncode,
        "stdout_tail": proc.stdout[-6000:],
        "stderr_tail": proc.stderr[-6000:],
    }
    print(json.dumps(result, indent=2))
    return result


@app.function(image=_image(), timeout=7200, cpu=4, volumes=_VOLUMES)
def run_plumbing(
    execute: bool = False,
    eeg_dir: str = "/eeg",
    mesh_dir: str = "/mesh",
    out_dir: str = "/out/plumbing_bond",
    max_pkl_files: int = 8,
    mesh_steps: int = 5,
    use_synthetic_gates: bool = False,
) -> dict:
    """Bond the full chain: pkl -> trees22 -> tesseract/5D -> gates -> mesh.

    Writes an append-only ledger (parent-chained events, compact features
    persisted verbatim) plus a mesh-state checkpoint to the output volume, so
    memory survives between runs and nothing can be silently dropped.
    """
    config = {
        "execute": bool(execute),
        "eeg_dir": eeg_dir,
        "mesh_dir": mesh_dir,
        "out_dir": out_dir,
        "max_pkl_files": int(max_pkl_files),
        "mesh_steps": int(mesh_steps),
        "use_synthetic_gates": bool(use_synthetic_gates),
        "volumes_mounted": sorted(_VOLUMES),
    }
    if not execute:
        dry = {
            "status": "dry_run",
            "config": config,
            "note": "nothing ran; pass --execute to run the bonded pipeline on Modal",
        }
        print(json.dumps(dry, indent=2))
        return dry

    sys.path.insert(0, "/sandbox")
    import numpy as np
    import pickle
    import torch

    from quant_core.backbone import (
        COMPACT_DIM,
        MESH_CELLS,
        array_digest,
        drive_bond,
        feature_chain,
        gate_project_numpy,
        latents_from_compact,
        load_gate_tensors,
        synthetic_gate_tensors,
    )
    from quant_core.ledger import Ledger, sha256_bytes, sha256_file
    from quant_core.stack import QuantPipeline
    from quant_core.vendor.plank_mesh.plank_mesh_core import (
        PlankMeshConfig,
        cell_metric_records,
        initialize_state,
        step_plank_mesh,
    )
    from quant_core.vendor.plank_mesh.plank_mesh_models import QuantumMeshGateProjection

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    ledger = Ledger(out / "plumbing_ledger.jsonl")

    all_pkl = sorted(Path(eeg_dir).rglob("*.pkl"))
    if not all_pkl:
        raise FileNotFoundError(f"no .pkl files under {eeg_dir} (mount QUANT_VOL_EEG)")
    pkl_files = all_pkl[: int(max_pkl_files)]

    gates = synthetic_gate_tensors() if use_synthetic_gates else load_gate_tensors(mesh_dir)
    adapter = QuantumMeshGateProjection(
        torch.from_numpy(gates["weights"]),
        torch.from_numpy(gates["biases"]),
        model_digest=gates["model_digest"],
        tensor_keys=gates["tensor_keys"],
    )

    pipeline = QuantPipeline(node_id="eeg-mesh-bond")
    if not pipeline.initialize():
        raise RuntimeError("prototype pipeline failed to initialize")
    verification = pipeline.verify()

    mesh_cfg = PlankMeshConfig()
    mesh_state = initialize_state(mesh_cfg)
    ledger.append("run_start", {
        "gates": {k: gates[k] for k in ("latent_size", "model_digest", "synthetic", "tensor_keys")},
        "pipeline_verification": verification,
        "compact_dim": COMPACT_DIM,
        "mesh_cells": MESH_CELLS,
        "pkl_total_available": len(all_pkl),
        "pkl_selected": len(pkl_files),
        "mesh_steps": int(mesh_steps),
    })


    bonds_ok: list[bool] = []
    for file_index, pkl_path in enumerate(pkl_files):
        raw = pkl_path.read_bytes()
        payload = pickle.loads(raw)
        data = np.asarray(payload.get("data"), dtype=np.float64)
        if data.ndim != 2:
            raise ValueError(f"{pkl_path.name}: expected 2-D data array, got {data.shape}")
        vector = data.mean(axis=1)  # documented summary: mean over time -> 129 channels

        chain = feature_chain(vector, pipeline, index=file_index)
        latents = latents_from_compact(chain["compact"], gates["latent_size"])
        np_drive = gate_project_numpy(latents, gates["weights"], gates["biases"])
        torch_drive = adapter.project(torch.from_numpy(latents))
        bond = drive_bond(np_drive, torch_drive)
        bonds_ok.append(bool(bond["bond_ok"]))

        step_records = []
        for _ in range(int(mesh_steps)):
            step_result = step_plank_mesh(mesh_state, mesh_cfg, model_drive=torch_drive)
            mesh_state = step_result.state
            cells = cell_metric_records(step_result)
            if len(cells) != MESH_CELLS:
                raise AssertionError(f"cell records {len(cells)} != {MESH_CELLS}")
            step_records.append({
                "step": int(mesh_state.step),
                "state_checksum": step_result.metrics["state_checksum"],
                "triggered": int(step_result.metrics["triggered_count"]),
                "recovered": int(step_result.metrics["recovered_count"]),
                "cells_digest": sha256_bytes(json.dumps(cells, sort_keys=True).encode()),
            })

        ledger.append("pkl_bond_chain", {
            "source_file": pkl_path.name,
            "source_bytes": len(raw),
            "source_sha256": sha256_bytes(raw),
            "padded132_digest": chain["digests"]["padded132"],
            "trees22": chain["trees"].tolist(),
            "tesseract16": chain["tesseract16"].tolist(),
            "coords6": chain["coords6"].tolist(),
            "compact44": chain["compact"].tolist(),
            "digests": chain["digests"],
            "syndrome": chain["stage"]["syndrome"],
            "vertex": int(chain["stage"]["vertex"]),
            "drive_digest": array_digest(np_drive),
            "bond": bond,
            "mesh_steps": step_records,
        })
        if not bond["bond_ok"]:
            raise RuntimeError(f"bond F failed for {pkl_path.name}: {bond}")

    state_path = out / "mesh_state_last.npz"
    np.savez(
        state_path,
        flux=mesh_state.flux.detach().cpu().numpy(),
        phase=mesh_state.phase.detach().cpu().numpy(),
        regulator_active=mesh_state.regulator_active.detach().cpu().numpy(),
        safe_periods=mesh_state.safe_periods.detach().cpu().numpy(),
        step=np.int64(mesh_state.step),
    )
    state_sha = sha256_file(state_path)
    ledger.append("mesh_state_persisted", {"path": str(state_path), "sha256": state_sha, "step": int(mesh_state.step)})

    report = {
        "status": "completed",
        "config": config,
        "claim": "implemented_unvalidated; verified only when a Modal run reports status=completed with bond_all_ok=true",
        "gates": {k: gates[k] for k in ("latent_size", "model_digest", "synthetic")},
        "pipeline_verification": verification,
        "files_processed": len(pkl_files),
        "bond_all_ok": all(bonds_ok),
        "bond_count": len(bonds_ok),
        "mesh_state": {"path": str(state_path), "sha256": state_sha, "step": int(mesh_state.step)},
        "ledger": {"path": str(out / "plumbing_ledger.jsonl"), "events": ledger.count},
    }
    report_path = out / "plumbing_report.json"
    report_path.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    ledger.append("run_end", {"report": str(report_path), "bond_all_ok": report["bond_all_ok"]})
    report["ledger"]["events"] = ledger.count
    print(json.dumps(report, indent=2, sort_keys=True))
    return report
