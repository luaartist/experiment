"""Modal adapter for the byte monitor — INFRASTRUCTURE ONLY.

The measurement math lives in ``quant_core.byte_monitor`` (offline-safe). This
file mounts the volumes and dispatches two functions:

    modal run adapters/modal_byte_monitor.py::run_byte_tests
    modal run adapters/modal_byte_monitor.py::run_byte_monitor --build-baseline --execute
    modal run adapters/modal_byte_monitor.py::run_byte_monitor --execute

Volumes (five mounts — the merger's set plus the baseline record):

    /eeg    eeg-corpus   (existing PKLs; kept mounted for future joins)
    /mesh   Quantum_Mesh (gate tensors for the drive/route steps)
    /out    Quantum_PT   (byte_monitor ledger + reports; holds the baseline registry)
    /tph    TPH_1667     (the model library — READ ONLY in every code path)
    /base   tph-baseline (a second, separate record of the library)

The baseline registry lives in ``/out`` by default; ``/base`` is mounted so the
alternative (registry stored apart from the outputs) needs no code change — pass
``baseline_dir=/base`` if you prefer the registry to sit in its own volume. Either
way the library itself is never written to.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import modal

APP_NAME = "quant-byte-monitor"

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
def run_byte_tests(execute: bool = True) -> dict:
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
def run_byte_monitor(
    execute: bool = False,
    build_baseline: bool = False,
    force_baseline: bool = False,
    max_files: int = 0,
    move_files: int = 2,
    cluster_clones: int = 8,
    max_games: int = 3,
    episodes_per_game: int = 1,
    max_actions: int = 40,
    max_events: int = 2000,
    checkpoint_name: str = "",
    seed: int = 1234,
) -> dict:
    """Run the four measurements: byte mover, baseline, joins, faded memory.

    Dry run by default: it checks the library is readable and prints the plan
    without touching a byte. ``--execute`` runs everything; add
    ``--build-baseline`` on the first run to write the write-once registry.
    """
    sys.path.insert(0, "/sandbox")
    from quant_core.byte_monitor import MonitorConfig, run_byte_monitor as _run
    from quant_core.arc3_trainer import discover_games

    library = sorted(Path("/tph/PTH_Models").glob("*.pth"))
    games = discover_games(Path("/sandbox/environment_files"))
    plan = {
        "execute": bool(execute),
        "build_baseline": bool(build_baseline),
        "force_baseline": bool(force_baseline),
        "tph_dir": "/tph/PTH_Models",
        "library_files": len(library),
        "max_files": int(max_files),
        "move_files": int(move_files),
        "cluster_clones": int(cluster_clones),
        "games_available": len(games),
        "games_discovered": games[: int(max_games)],
        "out_dir": "/out/byte_monitor",
        "volumes_mounted": sorted(_VOLUMES),
    }
    if not execute:
        plan["status"] = "dry_run"
        plan["note"] = "nothing read or written; pass --execute"
        print(json.dumps(plan, indent=2, sort_keys=True))
        return plan
    if not library:
        plan["status"] = "failed"
        plan["note"] = "no .pth files at /tph/PTH_Models — TPH_1667 is not bound"
        print(json.dumps(plan, indent=2, sort_keys=True))
        return plan

    report = _run(
        MonitorConfig(
            tph_dir=Path("/tph/PTH_Models"),
            out_dir=Path("/out/byte_monitor"),
            mesh_dir=Path("/mesh"),
            environments_dir=Path("/sandbox/environment_files"),
            checkpoint_name=checkpoint_name,
            max_files=int(max_files),
            build_baseline=bool(build_baseline),
            force_baseline=bool(force_baseline),
            move_files=int(move_files),
            cluster_clones=int(cluster_clones),
            max_games=int(max_games),
            episodes_per_game=int(episodes_per_game),
            max_actions=int(max_actions),
            max_events=int(max_events),
            seed=int(seed),
        ).resolve()
    )
    try:
        for volume in _VOLUMES.values():
            volume.commit()
    except Exception as exc:  # a commit failure must be visible, not silent
        report.setdefault("volume_commit_error", f"{type(exc).__name__}: {exc}")
    print(json.dumps(report, indent=2, sort_keys=True, default=str))
    return report

