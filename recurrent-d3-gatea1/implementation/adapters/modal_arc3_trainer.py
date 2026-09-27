"""Modal adapter for the ARC-3 mutagen trainer — INFRASTRUCTURE ONLY.

The training math lives in ``quant_core.arc3_trainer`` (offline-safe). This
file mounts the same volumes as ``adapters/modal_plumbing.py`` and dispatches
two functions onto Modal:

    modal run adapters/modal_arc3_trainer.py::run_arc3_tests        # fast unit checks
    modal run adapters/modal_arc3_trainer.py::run_arc3_trainer      # dry run, prints the plan
    modal run adapters/modal_plumbing.py::run_tests                 # existing 24-test suite (unchanged)

    modal run adapters/modal_arc3_trainer.py::run_arc3_trainer \\
        --execute --max-games 3 --episodes-per-game 8 --max-actions 40 \\
        --max-train-events 4000 --max-ensemble-events 500 --top-k 100 --elite-trees 22

Volumes (same three as the plumbing adapter, plus optional EEG corpus):

    /eeg    eeg-corpus   (existing training-set PKLs; optional replay source)
    /mesh   Quantum_Mesh (Model_4 safetensors gates + index)
    /out    Quantum_PT   (ledger + arc3 trainer report + outputs)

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

APP_NAME = "quant-arc3-trainer"

# These constants exist because Modal re-imports this module inside the
# container, where CLI env vars are absent. Env-conditioned object creation
# breaks dependency hydration. All three volumes exist.
VOL_EEG_NAME = "eeg-corpus"
VOL_MESH_NAME = "Quantum_Mesh"
VOL_OUT_NAME = "Quantum_PT"

# The offline ARC-3 games and the competition wheels live outside this package.
# When running on host, they are in workspace/kaggle_arc_agi3.
# Inside the container, this module is mounted at /root/modal_arc3_trainer.py
# where parents[4] doesn't exist, but the assets are already baked into /sandbox!
_HOST_ASSETS = Path("/home/ai-conceptions/workspace/kaggle_arc_agi3")
_CONTAINER_ASSETS = Path("/sandbox")
_ARC_ASSETS = _HOST_ASSETS if _HOST_ASSETS.exists() else _CONTAINER_ASSETS



app = modal.App(APP_NAME)


_VOLUMES: dict[str, modal.Volume] = {
    "/eeg": modal.Volume.from_name(VOL_EEG_NAME, create_if_missing=False),
    "/mesh": modal.Volume.from_name(VOL_MESH_NAME, create_if_missing=False),
    "/out": modal.Volume.from_name(VOL_OUT_NAME, create_if_missing=False),
}


def _image() -> modal.Image:
    # Build steps (pip_install, etc.) must all come BEFORE any add_local_* calls,
    # or the add_local_* calls before build steps must specify copy=True.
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
    # Ship the app package, tests, adapters, and ARC root modules
    for local_dir in ("quant_core", "tests", "adapters"):
        image = image.add_local_dir(local_dir, f"/sandbox/{local_dir}")
    for py_file in sorted(Path(".").glob("arc_*.py")):
        image = image.add_local_file(str(py_file), f"/sandbox/{py_file.name}")
    image = image.add_local_file("PLUMBING_BOND.md", "/sandbox/PLUMBING_BOND.md")
    return image.add_local_dir(
        _ARC_ASSETS / "environment_files", "/sandbox/environment_files"
    )





@app.function(image=_image(), timeout=3600, cpu=4, volumes=_VOLUMES)
def run_arc3_tests(execute: bool = True) -> dict:
    """Run the whole unit-test suite inside the Modal container (sanctioned execution)."""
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
    """Pull the test count out of unittest output (it writes 'Ran N tests' to stderr)."""
    for line in output.splitlines():
        if line.startswith("Ran ") and " test" in line:
            try:
                return int(line.split()[1])
            except (IndexError, ValueError):
                continue
    return 0


@app.function(image=_image(), timeout=10800, cpu=8, volumes=_VOLUMES)
def run_arc3_trainer(
    execute: bool = False,
    max_games: int = 3,
    episodes_per_game: int = 1,
    max_actions: int = 40,
    n_forests: int = 8,
    trees_per_forest: int = 5,
    elite_trees: int = 22,
    seed: int = 1234,
    use_synthetic_gates: bool = False,
) -> dict:
    """Train the ARC-3 mutagen forests on real offline games, then cull to elite.

    Dry run by default: it prints the plan, the discovered games and the volume
    layout without importing ``arc_agi`` or touching a single frame. Pass
    ``--execute`` to actually play the games and train.
    """
    sys.path.insert(0, "/sandbox")
    from quant_core.arc3_trainer import discover_games


    games = discover_games(Path("/sandbox/environment_files"))
    config = {
        "execute": bool(execute),
        "environments_dir": "/sandbox/environment_files",
        "out_dir": "/out/arc3_trainer",
        "mesh_dir": "/mesh",
        "max_games": int(max_games),
        "episodes_per_game": int(episodes_per_game),
        "max_actions": int(max_actions),
        "n_forests": int(n_forests),
        "trees_per_forest": int(trees_per_forest),
        "elite_trees": int(elite_trees),
        "seed": int(seed),
        "use_synthetic_gates": bool(use_synthetic_gates),
        "games_available": len(games),
        "games_discovered": games[: int(max_games)],
        "volumes_mounted": sorted(_VOLUMES),
    }
    if not execute:
        config["status"] = "dry_run"
        config["note"] = "no game played, nothing trained; pass --execute"
        print(json.dumps(config, indent=2, sort_keys=True))
        return config

    from quant_core.arc3_trainer import TrainerConfig, run_arc3_training

    report = run_arc3_training(
        TrainerConfig(
            max_games=int(max_games),
            episodes_per_game=int(episodes_per_game),
            max_actions=int(max_actions),
            n_forests=int(n_forests),
            trees_per_forest=int(trees_per_forest),
            elite_trees=int(elite_trees),
            seed=int(seed),
            use_synthetic_gates=bool(use_synthetic_gates),
        ).resolve()
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    return report


