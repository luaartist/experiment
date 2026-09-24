#!/usr/bin/env python3
"""Canonical ARC-AGI-3 v11 sweep on Modal — the pinned reference measurement.

Why this exists
---------------
The local sweep (sweep_v11.py) is fast and convenient but ran against whatever
the laptop had installed: numpy 1.26.4. The official competition wheelhouse in
kaggle_arc_agi3/arc_agi_3_wheels pins numpy 2.4.4, arc_agi 0.9.8 and
arcengine 0.9.3. A number produced in a different environment than the one you
are scored in is not a reference number, so this app rebuilds the identical
sweep inside a container whose dependency set is pinned to the competition's
own wheels (`pip --no-index --find-links`), and reports the official-parity RHAE
score alongside raw level counts.

Everything is baked into the image (games are only 4.2 MB, agent closure 360 KB),
so a run depends on no mounted volume: the image plus this file fully determine
the result. The agent is deterministic (RUN_SEED = 0).

Usage
-----
    modal run modal_v11_sweep.py                    # canonical config
    modal run modal_v11_sweep.py --fraction 2.0     # no V1_BUTCE lift
    modal run modal_v11_sweep.py --games sp80,cd82  # subset smoke test
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import modal

# --- paths resolved on the client, baked into the image -----------------------
PROJECT_DIR = Path(__file__).resolve().parent
GATEA1 = PROJECT_DIR.parent
ENV_LOCAL = Path("/home/ai-conceptions/workspace/kaggle_arc_agi3/environment_files")
WHEELS_DIR = Path("/home/ai-conceptions/workspace/kaggle_arc_agi3/arc_agi_3_wheels")

# The 25 public ARC-AGI-3 games. Hardcoded deliberately: `modal run` executes
# the local entrypoint in a context where the client filesystem view differs, so
# client-side directory discovery silently returned 0 games. A fixed list makes
# the sweep deterministic and impossible to run empty. Validated against the
# local directory below, but never allowed to empty the list.
GAMES = [
    "ar25", "bp35", "cd82", "cn04", "dc22", "ft09", "g50t", "ka59", "lf52",
    "lp85", "ls20", "m0r0", "r11l", "re86", "s5i5", "sb26", "sc25", "sk48",
    "sp80", "su15", "tn36", "tr87", "tu93", "vc33", "wa30",
]
GAMES_DIR = GAMES
if ENV_LOCAL.is_dir():
    _on_disk = sorted(d.name for d in ENV_LOCAL.iterdir() if d.is_dir())
    if _on_disk and _on_disk != GAMES:
        print(f"WARNING: disk game set differs from GAMES constant.\n"
              f"  only on disk: {sorted(set(_on_disk) - set(GAMES))}\n"
              f"  only in list: {sorted(set(GAMES) - set(_on_disk))}")

app = modal.App("arc-v11-sweep")

# CPU-only: the v11 agent is rule-based + numpy. No GPU, no LLM, no network.
# Dependency set is pinned to the competition wheelhouse rather than PyPI, so the
# container is the notebook's environment, not a lookalike.
image = (
    modal.Image.debian_slim(python_version="3.12")
    .add_local_dir(str(WHEELS_DIR), "/tmp/wheels", copy=True)
    .run_commands(
        "pip install --no-index --find-links /tmp/wheels "
        "arc-agi arcengine numpy"
    )
    .env({"ARC_ENV_DIR": "/root/games", "MPLBACKEND": "agg", "PYTHONHASHSEED": "0"})
)
# add_local_* must come after build steps.
image = image.add_local_dir(str(PROJECT_DIR), "/root/v11play")
image = image.add_local_dir(str(ENV_LOCAL), "/root/games")
image = image.add_local_file(str(GATEA1 / "arc_rhae.py"), "/root/arc_rhae.py")



@app.function(image=image, timeout=3600, cpu=2.0, memory=4096, max_containers=10)
def run_game(game: str, fraction: float, v1_butce: int) -> dict:
    """Play one game with the v11 agent and return a flat, serializable row."""
    import traceback

    row = {
        "game": game, "budget": 0, "levels_completed": 0, "win_levels": 0,
        "actions_taken": 0, "final_state": "n/a", "elapsed_sec": 0.0,
        "rhae_score": 0.0, "rhae_max_possible": 0.0, "error": "",
    }
    t0 = time.time()
    try:
        sys.path.insert(0, "/root")
        sys.path.insert(0, "/root/v11play")
        from arc_agi import Arcade, OperationMode
        from my_agent import MyAgent, HibritAjan
        import arc_rhae

        # Lift the internal self-termination wall (default 1200 -> ~1254 actions)
        # so the granted budget is actually reachable. Config-only.
        if v1_butce:
            HibritAjan.V1_BUTCE = int(v1_butce)

        budget = max(int(arc_rhae.load_game_meta(game).total_baseline * fraction), 1)
        row["budget"] = budget

        class OfflineV11(MyAgent):
            MAX_ACTIONS = budget

        arc = Arcade(operation_mode=OperationMode.OFFLINE, environments_dir="/root/games")
        env = arc.make(game)
        if env is None:
            row["error"] = "arc.make returned None"
            return row
        env.reset()
        agent = OfflineV11(card_id="modal", game_id=game, agent_name="myagent",
                           ROOT_URL="", record=False, arc_env=env)
        agent.main()

        levels = int(agent.levels_completed)
        # Actions per completed level: the frame index at which each level
        # increments is that level's completion time; differences are the spend.
        completions: list[int] = []
        last_lv = 0
        for i, f in enumerate(agent.frames):
            lv = int(getattr(f, "levels_completed", 0) or 0)
            while last_lv < lv:
                completions.append(i)
                last_lv += 1
        per_level = ([completions[0]] +
                     [b - a for a, b in zip(completions, completions[1:])]
                     ) if completions else []

        rhae = arc_rhae.game_score(arc_rhae.load_game_meta(game), per_level, levels)
        row.update(
            levels_completed=levels,
            win_levels=int(rhae["n_levels"]),
            actions_taken=int(agent.action_counter),
            final_state=str(agent.state),
            rhae_score=float(rhae["score"]),
            rhae_max_possible=float(rhae["max_possible"]),
            actions_per_level=per_level,
        )
    except Exception as exc:  # noqa: BLE001
        row["error"] = f"{type(exc).__name__}: {exc}"
        row["traceback"] = traceback.format_exc(limit=6)
    row["elapsed_sec"] = round(time.time() - t0, 1)
    return row



@app.local_entrypoint()
def main() -> int:
    # Read config from env vars rather than CLI flags: `modal run` parses
    # unknown --flags itself and swallows them, so flag passthrough is
    # version-dependent. Env vars are unambiguous and self-documenting in the
    # run log. Precedence: CLI flag > env var > default.
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", default=os.environ.get("V11_GAMES", "all"))
    ap.add_argument("--fraction", type=float,
                    default=float(os.environ.get("V11_FRACTION", "4.0")))
    ap.add_argument("--v1-butce", type=int,
                    default=int(os.environ.get("V11_BUTCE", "6000")))
    ap.add_argument("--out", default=os.environ.get(
        "V11_OUT", str(PROJECT_DIR / "modal_v11_sweep")))
    args, _unknown = ap.parse_known_args()

    games = GAMES_DIR if args.games == "all" else [
        g.strip() for g in args.games.split(",") if g.strip()
    ]
    if not games:
        print("no games found; check ENV_LOCAL")
        return 1

    print("=== CANONICAL MODAL V11 SWEEP ===")
    print(f"games={len(games)}  fraction={args.fraction}x human baseline  "
          f"V1_BUTCE={args.v1_butce or 'default 1200'}")
    print("engine pinned to competition wheels (arc_agi 0.9.8 / arcengine 0.9.3)")

    t0 = time.time()
    rows = list(run_game.map(games, [args.fraction] * len(games),
                             [args.v1_butce] * len(games)))
    elapsed = time.time() - t0

    total_levels = sum(int(r["levels_completed"]) for r in rows)
    total_win = sum(int(r["win_levels"]) for r in rows)
    solved = sum(1 for r in rows if r["levels_completed"] > 0)
    errors = [r for r in rows if r["error"]]
    rhae = sum(float(r["rhae_score"]) for r in rows)
    rhae_max = sum(float(r["rhae_max_possible"]) for r in rows)

    print(f"\n{'game':<6}{'lv':>4}{'n':>4}{'act':>7}{'budget':>8}{'rhae':>9}  state")
    for r in sorted(rows, key=lambda x: -int(x["levels_completed"])):
        print(f"{r['game']:<6}{r['levels_completed']:>4}{r['win_levels']:>4}"
              f"{r['actions_taken']:>7}{r['budget']:>8}{r['rhae_score']:>9.3f}"
              f"  {r['final_state']}" + (f"  ERR={r['error']}" if r["error"] else ""))

    print("\n=== CANONICAL RESULT (Modal) ===")
    print(f"levels_completed      = {total_levels}/{total_win}")
    if total_win:
        print(f"success_proxy         = {total_levels / total_win:.4f}")
    print(f"games_with_any_level  = {solved}/{len(rows)}")
    if rhae_max:
        print(f"RHAE score (official) = {rhae:.3f} / {rhae_max:.3f} "
              f"({100 * rhae / rhae_max:.2f}% of attainable)")
    print(f"errors                = {len(errors)}")
    print(f"wall_clock            = {elapsed:.1f}s")

    outdir = Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)
    payload = {
        "config": {
            "games": games, "fraction": args.fraction, "v1_butce": args.v1_butce,
            "engine": "competition wheels: arc_agi 0.9.8 / arcengine 0.9.3",
            "agent": "KASIF HIBRIT v11 (MIT-0)",
        },
        "summary": {
            "levels_completed": total_levels, "win_levels_total": total_win,
            "games_with_any_level": solved, "n_games": len(rows),
            "rhae_total": round(rhae, 4), "rhae_max_total": round(rhae_max, 4),
            "errors": len(errors), "wall_clock_sec": round(elapsed, 1),
        },
        "rows": rows,
    }
    (outdir / "modal_sweep.json").write_text(json.dumps(payload, indent=2))
    print(f"\nartifact: {outdir / 'modal_sweep.json'}")
    return 0


if __name__ == "__main__":
    # Bare call (not sys.exit(main())): Modal's local-entrypoint detection
    # looks for a direct call to a top-level function in this block. Wrapping it
    # in sys.exit makes `main` invisible to `modal run file.py::main`.
    main()
