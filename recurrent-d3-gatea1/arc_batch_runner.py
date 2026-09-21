#!/usr/bin/env python3
"""
Batch-run the offline reservoir agent across all 25 ARC-AGI-3 environments.

Reuses arc_reservoir_agent.run_game with a fresh Arcade per process; writes a
single aggregates.csv summarizing levels_completed, success_proxy, and
escape_count (limit-cycle reflex activations) for every game.

Run:
  python3 arc_batch_runner.py --steps 60
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from arc_agi import Arcade, OperationMode

from arc_reservoir_agent import ENV_DIR, TRIALS_DIR, run_game

GAMES = sorted(p.name for p in Path(ENV_DIR).iterdir() if p.is_dir())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--steps", type=int, default=60)
    ap.add_argument("--games", default=None, help="comma-separated subset, default all")
    args = ap.parse_args()

    games = [g.strip() for g in args.games.split(",")] if args.games else GAMES

    arc = Arcade(operation_mode=OperationMode.OFFLINE, environments_dir=str(ENV_DIR))
    print(f"[arc_batch_runner] {len(games)} games, {args.steps} steps each")

    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    batch_dir = TRIALS_DIR / f"{ts}_batch25"
    batch_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    for g in games:
        trial_dir = batch_dir / f"{g}"
        trial_dir.mkdir(parents=True, exist_ok=True)
        result = run_game(arc, g, args.steps, trial_dir)
        (trial_dir / "trial_log.json").write_text(json.dumps(result, indent=2))
        (trial_dir / "errors.txt").write_text("\n".join(result.get("errors", [])) or "(no errors)")
        rows.append({
            "game": result.get("game", g),
            "actions_taken": result.get("actions_taken", 0),
            "final_state": result.get("final_state", "n/a"),
            "levels_completed": result.get("levels_completed", 0),
            "win_levels": result.get("win_levels", 0),
            "success_proxy": result.get("success_proxy", 0.0),
            "total_reward": result.get("total_reward", 0.0),
            "mean_phase_velocity": result.get("mean_phase_velocity", 0.0),
            "escape_count": result.get("escape_count", 0),
            "orphan_count": result.get("orphan_count", 0),
            "sieve_count": result.get("sieve_count", 0),
            "hypothesis_count": result.get("hypothesis_count", 0),
            "semantic_card_count": result.get("semantic_card_count", 0),
            "mean_agency_surprise": result.get("mean_agency_surprise", 0.0),
            "mean_spectral_radius": result.get("mean_spectral_radius", 0.0),
            "qutrit_total_reward": result.get("qutrit_total_reward", 0.0),
            "fatal_signatures": len(result.get("fatal_signatures", [])),
            "errors": len(result.get("errors", [])),


        })
        print(f"  {g:6s} actions={result.get('actions_taken',0):3d} "
              f"levels={result.get('levels_completed',0)}/{result.get('win_levels',0)} "
              f"escape={result.get('escape_count',0)} orphan={result.get('orphan_count',0)} "
              f"sieve={result.get('sieve_count',0)} errs={len(result.get('errors', []))}")

    # aggregate CSV
    agg_path = batch_dir / "aggregates.csv"
    if rows:
        with open(agg_path, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)

    completed_l1 = sum(1 for r in rows if r["levels_completed"] >= 1)
    print(f"\n[arc_batch_runner] {completed_l1}/{len(rows)} games completed >= Level 1")
    print(f"[arc_batch_runner] aggregate written to {agg_path}")


if __name__ == "__main__":
    sys.exit(main())
