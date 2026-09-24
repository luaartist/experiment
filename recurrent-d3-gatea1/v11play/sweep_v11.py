#!/usr/bin/env python3
"""Batch-sweep the v11 (KASIF HIBRIT) agent over ARC-AGI-3 games offline.

Why: single-game play_offline.py answers "does it run", not "what does it score".
This sweeps many games at 2x each game's own human baseline and reports
levels_completed per game, which is the metric ARC Prize's Paper Track uses for
the rubric's Accuracy category.

Budget semantics match the C1-v2 preregistration: 2x human baseline, so the
number is anchored to the same convention already used in this repo.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))  # agents shim + my_agent.py

ENV = "/home/ai-conceptions/workspace/kaggle_arc_agi3/environment_files"
ALL_GAMES = sorted(
    d.name for d in Path(ENV).iterdir() if d.is_dir()
) if Path(ENV).is_dir() else []


def human_baseline(game: str) -> int:
    """Sum of metadata.json baseline_actions for this game (0 if absent)."""
    gdir = Path(ENV) / game
    total = 0
    for meta in gdir.glob("*/metadata.json"):
        try:
            total += int(sum(json.loads(meta.read_text()).get("baseline_actions", [])))
        except Exception:
            pass
    return total


def run_one(game: str, budget: int, v1_butce: int | None = None) -> dict:
    from arc_agi import Arcade, OperationMode
    from my_agent import MyAgent

    class OfflineV11(MyAgent):
        MAX_ACTIONS = budget

    if v1_butce is not None:
        # The agent self-terminates at V1_BUTCE (default 1200 -> ~1254 actions)
        # regardless of the budget we grant. Lift the internal wall so the
        # outer budget is actually reachable. Config-only; no logic changed.
        from my_agent import ErkenHibrit, HibritAjan
        HibritAjan.V1_BUTCE = v1_butce

    row = {
        "game": game,
        "budget": budget,
        "levels_completed": 0,
        "win_levels": 0,
        "actions_taken": 0,
        "final_state": "n/a",
        "elapsed_sec": 0.0,
        "error": "",
    }
    t0 = time.time()
    try:
        arc = Arcade(operation_mode=OperationMode.OFFLINE, environments_dir=ENV)
        env = arc.make(game)
        if env is None:
            row["error"] = "arc.make returned None"
            return row
        env.reset()
        agent = OfflineV11(
            card_id="local", game_id=game, agent_name="myagent",
            ROOT_URL="", record=False, arc_env=env,
        )
        agent.main()
        row.update(
            levels_completed=int(agent.levels_completed),
            win_levels=int(getattr(agent.frames[-1], "win_levels", 0) or 0),
            actions_taken=int(agent.action_counter),
            final_state=str(agent.state),
        )
    except Exception as exc:  # noqa: BLE001
        row["error"] = f"{type(exc).__name__}: {exc}"
        row["traceback"] = traceback.format_exc(limit=4)
    row["elapsed_sec"] = round(time.time() - t0, 1)
    return row


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", default="all")
    ap.add_argument("--fraction", type=float, default=2.0,
                    help="multiple of each game's own human baseline")
    ap.add_argument("--steps", type=int, default=0, help="floor on budget")
    ap.add_argument("--out", default=str(HERE / "v11_sweep"))
    ap.add_argument("--v1-butce", type=int, default=0,
                    help="override HibritAjan.V1_BUTCE (0 = leave default 1200)")
    args = ap.parse_args()

    games = ALL_GAMES if args.games == "all" else [
        g.strip() for g in args.games.split(",") if g.strip()
    ]
    if not games:
        print(f"no games found under {ENV}")
        return 1

    outdir = Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)
    rows = []
    total_levels = 0
    for i, g in enumerate(games, 1):
        budget = max(int(human_baseline(g) * args.fraction), args.steps, 1)
        row = run_one(g, budget, v1_butce=args.v1_butce or None)
        rows.append(row)
        total_levels += row["levels_completed"]
        print(
            f"[{i}/{len(games)}] {g:<6} lv={row['levels_completed']}/"
            f"{row['win_levels']} act={row['actions_taken']} "
            f"state={row['final_state']} {row['elapsed_sec']}s"
            + (f"  ERR={row['error']}" if row["error"] else ""),
            flush=True,
        )
        (outdir / "sweep.json").write_text(json.dumps(rows, indent=2))

    n_solved = sum(1 for r in rows if r["levels_completed"] > 0)
    print("\n=== SUMMARY ===")
    print(f"games={len(rows)}  solved_any_level={n_solved}  "
          f"total_levels_completed={total_levels}")
    print(f"budget rule: {args.fraction}x human baseline, floor {args.steps}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
