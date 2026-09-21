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


def _qwen_batch(games: list[str], args, batch_dir: Path) -> list[dict]:
    """Qwen forebrain on Modal GPU, same decision cadence as single-game runs."""
    from modal_qwen_harness import (ArcQwenRunner, DEFAULT_MODEL,
                                    summarize_deliberations,
                                    write_kaggle_submission)

    model = args.model or DEFAULT_MODEL
    runner = ArcQwenRunner(model_id=model)
    print(f"[arc_batch_runner] qwen agent: {model}, hold={args.hold}, "
          f"warmup={args.warmup}, feedback={args.feedback}")
    rows: list[dict] = []
    for g in games:
        if args.warmup > 0:
            runner.run_game.remote(g, args.warmup, hold_len=args.hold)
        result = runner.run_game.remote(g, args.steps, hold_len=args.hold)
        if args.feedback:
            result["qos_feedback"] = runner.get_feedback.remote(
                summarize_deliberations(result))
        trial_dir = batch_dir / g
        trial_dir.mkdir(parents=True, exist_ok=True)
        (trial_dir / "trial_log.json").write_text(json.dumps(result, indent=2))
        write_kaggle_submission(result, trial_dir / "submission.jsonl")
        rows.append({
            "game": result.get("game", g),
            "agent": "qwen",
            "model": model,
            "actions_taken": result.get("steps_taken", 0),
            "final_state": result.get("final_state", "n/a"),
            "levels_completed": result.get("levels_completed", 0),
            "win_levels": result.get("win_levels", 0),
            "deliberations": result.get("deliberations", 0),
            "parse_failures": result.get("parse_failures", 0),
            "errors": 0,
        })
        print(f"  {g:6s} steps={result.get('steps_taken', 0):3d} "
              f"levels={result.get('levels_completed', 0)}/"
              f"{result.get('win_levels', 0)} "
              f"delib={result.get('deliberations', 0)} "
              f"parse_fail={result.get('parse_failures', 0)}")
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--steps", type=int, default=60)
    ap.add_argument("--games", default=None, help="comma-separated subset, default all")
    ap.add_argument("--agent", choices=["reservoir", "qwen"], default="reservoir",
                    help="reservoir = local CPU agent; qwen = Modal GPU forebrain")
    ap.add_argument("--hold", type=int, default=17,
                    help="qwen: max commitment hold (lower = more deliberations)")
    ap.add_argument("--warmup", type=int, default=0,
                    help="qwen: GPU warm-up steps per game before the scored run")
    ap.add_argument("--feedback", action="store_true",
                    help="qwen: QoS feedback pass after each scored run")
    ap.add_argument("--model", default=None, help="qwen: HF model id override")
    args = ap.parse_args()

    games = [g.strip() for g in args.games.split(",")] if args.games else GAMES

    arc = Arcade(operation_mode=OperationMode.OFFLINE, environments_dir=str(ENV_DIR))
    print(f"[arc_batch_runner] {len(games)} games, {args.steps} steps each")

    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    batch_dir = TRIALS_DIR / f"{ts}_batch25"
    batch_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    if args.agent == "qwen":
        rows = _qwen_batch(games, args, batch_dir)
        games = []  # skip the reservoir loop below; aggregates consume rows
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
        fieldnames = list({k for r in rows for k in r})
        with open(agg_path, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fieldnames)
            w.writeheader()
            w.writerows(rows)

    completed_l1 = sum(1 for r in rows if r["levels_completed"] >= 1)
    print(f"\n[arc_batch_runner] {completed_l1}/{len(rows)} games completed >= Level 1")
    print(f"[arc_batch_runner] aggregate written to {agg_path}")


if __name__ == "__main__":
    sys.exit(main())
