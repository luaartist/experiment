"""Modal adapter for the TPH probe — INFRASTRUCTURE ONLY.

The probe math lives in ``quant_core.tph_probe`` (offline-safe). This file
mounts *four* volumes and dispatches two functions onto Modal:

    modal run adapters/modal_tph_probe.py::run_tph_probe_tests
    modal run adapters/modal_tph_probe.py::run_tph_probe
    modal run adapters/modal_tph_probe.py::run_tph_probe --execute \\
        --max-games 3 --episodes-per-game 1 --max-actions 40

Volumes (the merger's four mounts — NOT the plumbing's three):

    /eeg    eeg-corpus   (existing training-set PKLs; kept mounted so the
                          time-series ledger can grow alongside)
    /mesh   Quantum_Mesh (Model_4 safetensors gates + index; falls back to
                          synthetic gates with an explicit flag if unmounted)
    /out    Quantum_PT   (tph_probe ledger + report + outputs)
    /tph    TPH_1667     (the 1,667-file .pth library; the probe reads ONE head.
                          This is the user-confirmed upgrade over the old source
                          set — the volume holds the full library.)

Claim status of everything produced here: implemented_unvalidated. It becomes
verified only when a Modal run reports status=completed.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import modal

APP_NAME = "quant-tph-probe"

VOL_EEG_NAME = "eeg-corpus"
VOL_MESH_NAME = "Quantum_Mesh"
VOL_OUT_NAME = "Quantum_PT"
VOL_TPH_NAME = "TPH_1667"

_HOST_ASSETS = Path("/home/ai-conceptions/workspace/kaggle_arc_agi3")
_CONTAINER_ASSETS = Path("/sandbox")
_ARC_ASSETS = _HOST_ASSETS if _HOST_ASSETS.exists() else _CONTAINER_ASSETS

app = modal.App(APP_NAME)

_VOLUMES: dict[str, modal.Volume] = {
    "/eeg": modal.Volume.from_name(VOL_EEG_NAME, create_if_missing=False),
    "/mesh": modal.Volume.from_name(VOL_MESH_NAME, create_if_missing=False),
    "/out": modal.Volume.from_name(VOL_OUT_NAME, create_if_missing=False),
    "/tph": modal.Volume.from_name(VOL_TPH_NAME, create_if_missing=False),
}


def _image() -> modal.Image:
    # Build steps (pip_install, etc.) must all come BEFORE any add_local_* calls.
    image = (
        modal.Image.debian_slim(python_version="3.12")
        .pip_install("numpy", "safetensors", "torch", "scikit-learn")
        .add_local_dir(_ARC_ASSETS / "arc_agi_3_wheels", "/sandbox/wheels", copy=True)
        .pip_install(
            "arc-agi",
            "python-dotenv",
            find_links="/sandbox/wheels",
            extra_options="--no-index",
        )
    )
    for local_dir in ("quant_core", "tests", "adapters"):
        image = image.add_local_dir(local_dir, f"/sandbox/{local_dir}")
    for py_file in sorted(Path(".").glob("arc_*.py")):
        image = image.add_local_file(str(py_file), f"/sandbox/{py_file.name}")
    image = image.add_local_file("PLUMBING_BOND.md", "/sandbox/PLUMBING_BOND.md")
    return image.add_local_dir(
        _ARC_ASSETS / "environment_files", "/sandbox/environment_files"
    )


@app.function(image=_image(), timeout=3600, cpu=4, volumes=_VOLUMES)
def run_tph_probe_tests(execute: bool = True) -> dict:
    """Run the whole unit-test suite inside the Modal container (sanctioned)."""
    if not execute:
        dry = {"status": "dry_run", "note": "tests not run; pass --execute"}
        print(json.dumps(dry, indent=2))
        return dry
    proc = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
        cwd="/sandbox",
        capture_output=True,
        text=True,
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": "/sandbox"},
    )
    output = (proc.stdout or "") + (proc.stderr or "")
    passed = proc.returncode == 0 and "OK" in output
    report = {
        "status": "completed" if passed else "failed",
        "passed": bool(passed),
        "returncode": int(proc.returncode),
        "tests_reported": _test_count(output),
        "stdout_tail": output[-4000:],
    }
    print(json.dumps(report, indent=2))
    return report


def _test_count(output: str) -> int:
    """Pull the test count out of unittest output (it writes to stderr)."""
    for line in output.splitlines():
        if line.startswith("Ran ") and " test" in line:
            try:
                return int(line.split()[1])
            except (IndexError, ValueError):
                continue
    return 0


@app.function(image=_image(), timeout=10800, cpu=8, volumes=_VOLUMES)
def run_tph_probe(
    execute: bool = False,
    checkpoint_name: str = "",
    max_games: int = 3,
    episodes_per_game: int = 1,
    max_actions: int = 40,
    max_events: int = 2000,
    seed: int = 1234,
) -> dict:
    """Probe one 1667 checkpoint's 5D lanes against real offline ARC-3 boards.

    Dry run by default: verifies the TPH head is readable and the games are
    discoverable, then prints the plan without playing anything. Pass
    ``--execute`` to play and probe.
    """
    sys.path.insert(0, "/sandbox")
    from quant_core.tph_probe import ProbeConfig, load_checkpoint_head
    from quant_core.arc3_trainer import discover_games

    try:
        head = load_checkpoint_head(Path("/tph/PTH_Models"), checkpoint_name)
        head_preview = {
            k: head[k]
            for k in ("name", "file_bytes", "file_sha256", "mapping_key", "embedding_shape")
        }
    except (FileNotFoundError, RuntimeError) as exc:
        head_preview = {"error": str(exc)}

    games = discover_games(Path("/sandbox/environment_files"))
    config = {
        "execute": bool(execute),
        "checkpoint": head_preview,
        "tph_dir": "/tph/PTH_Models",
        "environments_dir": "/sandbox/environment_files",
        "out_dir": "/out/tph_probe",
        "mesh_dir": "/mesh",
        "max_games": int(max_games),
        "episodes_per_game": int(episodes_per_game),
        "max_actions": int(max_actions),
        "max_events": int(max_events),
        "seed": int(seed),
        "games_available": len(games),
        "games_discovered": games[: int(max_games)],
        "volumes_mounted": sorted(_VOLUMES),
    }
    if not execute or "error" in head_preview:
        config["status"] = "dry_run"
        config["note"] = (
            "no game played, nothing probed; pass --execute"
            if "error" not in head_preview
            else "TPH head unreadable; refusing to invent weights"
        )
        print(json.dumps(config, indent=2, sort_keys=True))
        return config

    from quant_core.tph_probe import run_tph_probe as _run

    report = _run(
        ProbeConfig(
            checkpoint_name=checkpoint_name,
            max_events=int(max_events),
            out_dir=Path("/out/tph_probe"),
            environments_dir=Path("/sandbox/environment_files"),
            tph_dir=Path("/tph/PTH_Models"),
            mesh_dir=Path("/mesh"),
            max_games=int(max_games),
            episodes_per_game=int(episodes_per_game),
            max_actions=int(max_actions),
            seed=int(seed),
        ).resolve()
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    return report


