"""Modal adapter — INFRASTRUCTURE ONLY.

The app is ``quant_core``; this file only maps Modal volumes to plain paths and
calls ``quant_core.run.run_smoke``. It is the only file in the repository
allowed to import ``modal``. Nothing here is required on Kaggle.

Usage (from the implementation directory):

    modal run adapters/modal_app.py                    # dry run, prints the plan
    modal run adapters/modal_app.py --execute          # after volumes are configured

Configure the three constants below with existing Modal resource names. Volume
names are quoted verbatim per NAMING_POLICY.md (deploy compatibility).
"""
from __future__ import annotations

import json
from pathlib import Path

import modal

APP_NAME = "quant-smoke-adapter"   # infrastructure label, not the app
VOL_DATA_NAME = None               # points + outputs, e.g. "Quantum_PT"
VOL_MODEL_NAME = None              # single model volume, e.g. "156_epoch2"
GPU = None                         # e.g. "RTX-PRO-6000"; None keeps the cheap CPU tier

app = modal.App(APP_NAME)

_VOLUMES: dict[str, modal.Volume] = {}
if VOL_DATA_NAME:
    _VOLUMES["/data"] = modal.Volume.from_name(VOL_DATA_NAME)
if VOL_MODEL_NAME:
    _VOLUMES["/models"] = modal.Volume.from_name(VOL_MODEL_NAME)


def _image() -> modal.Image:
    image = modal.Image.debian_slim(python_version="3.12").pip_install("numpy")
    try:
        image = image.add_local_python_source("quant_core")
    except Exception as exc:  # configuration problem, reported not hidden
        print(f"WARN: add_local_python_source('quant_core') failed: {exc}")
    return image


@app.function(image=_image(), timeout=1800, gpu=GPU, volumes=_VOLUMES)
def run_smoke_remote(
    node_id: str,
    points_path: str,
    out_dir: str,
    model_path: str | None = None,
    max_points: int = 100,
    seed: int = 1234,
    execute: bool = False,
) -> dict:
    if not execute:
        return {
            "status": "dry_run",
            "note": "set execute=True (--execute) after configuring volumes",
            "node_id": node_id,
            "points_path": points_path,
            "out_dir": out_dir,
        }
    from quant_core.config import SmokeConfig
    from quant_core.run import run_smoke

    return run_smoke(
        SmokeConfig(
            node_id=node_id,
            points_path=Path(points_path),
            out_dir=Path(out_dir),
            model_path=Path(model_path) if model_path else None,
            max_points=max_points,
            seed=seed,
        )
    )


@app.local_entrypoint()
def main(
    node_id: str = "model-001",
    points_path: str = "/data/evolution_data.json",
    out_dir: str = "/data/quant_smoke",
    model_path: str = "",
    max_points: int = 100,
    seed: int = 1234,
    execute: bool = False,
) -> None:
    print(
        json.dumps(
            {
                "infrastructure": APP_NAME,
                "app": "quant_core (host-agnostic)",
                "volumes": sorted(_VOLUMES),
                "gpu": GPU,
                "execute": execute,
            },
            indent=2,
            sort_keys=True,
        )
    )
    if execute:
        result = run_smoke_remote.remote(
            node_id=node_id,
            points_path=points_path,
            out_dir=out_dir,
            model_path=model_path or None,
            max_points=max_points,
            seed=seed,
            execute=True,
        )
        print(json.dumps(result.get("aggregates", result), indent=2, sort_keys=True))
    else:
        print("dry run only; pass --execute once volumes are configured")
