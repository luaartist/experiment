#!/usr/bin/env python3
"""
Batch-run the offline reservoir agent across all 25 ARC-AGI-3 environments.

Reuses arc_reservoir_agent.run_game with a fresh Arcade per process; writes a
single aggregates.csv summarizing levels_completed, success_proxy, and
escape_count (limit-cycle reflex activations) for every game.

For --agent qwen it drives modal_qwen_harness.ArcQwenRunner across the games and
adds the official RHAE score per game (arc_rhae.py) plus a minimum-action audit
(level_actions, exploration floors, resets_used, board changes).

Each game's action budget is sized from its own human baseline in
metadata.json (--steps-from-baseline, on by default): humans need 171..1843
actions per game, so a flat 60-step run cannot leave level 1.

Run:
  python3 arc_batch_runner.py --steps 60
  python3 arc_batch_runner.py --agent qwen --steps-from-baseline \
      --baseline-fraction 1.0 --gpu A100-80GB
  python3 arc_batch_runner.py --agent qwen --no-steps-from-baseline --steps 60
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from arc_agi import Arcade, OperationMode

from arc_reservoir_agent import ENV_DIR, TRIALS_DIR, run_game

# Official scoring (RHAE) + human-baseline budgets. The step budget is derived
# from each game's own metadata.json rather than a single global number: the
# 25 public games need 171..1843 human actions each, so "60 steps" is a small
# fraction of a single level for most of them.
try:
    from arc_rhae import game_score, load_game_meta, reference_budget
except Exception as _exc:  # noqa: BLE001 - batch must still run without it
    print(f"[arc_batch_runner] arc_rhae unavailable ({_exc}); "
          f"RHae scoring and baseline budgets disabled")
    game_score = load_game_meta = reference_budget = None

GAMES = sorted(p.name for p in Path(ENV_DIR).iterdir() if p.is_dir())


def _steps_for(game: str, args) -> tuple[int, int, str]:
    """Action budget for one game, anchored on the human baseline.

    Returns (steps, human_total, note). ``--steps-from-baseline`` keeps the
    loop honest: if humans needed 748 actions on ar25, a 60-action run cannot
    reach level 2, whatever the policy. ``--steps`` stays a hard floor.
    """
    if load_game_meta is None or not getattr(args, "steps_from_baseline", True):
        return int(args.steps), 0, "global --steps"
    try:
        meta = load_game_meta(game)
    except Exception:
        return int(args.steps), 0, "no metadata"
    human_total = meta.total_baseline
    scaled = int(-(-human_total * args.baseline_fraction // 1))
    steps = max(int(args.steps), scaled)
    return steps, human_total, (f"baseline {human_total}x"
                                f"{args.baseline_fraction}={scaled}")


def _causal_audit(result: dict) -> dict:
    """Verify the explicit causal timeline of one run and summarize its links.

    Join-key integrity: every executed ActionIntent must appear as the
    action_id of at least one EnvironmentTransition (intents_unlinked == 0
    means the beliefs pipeline closed every deliberation -> effect loop).
    """
    intents = {a["action_id"]: a for a in result.get("action_intents", [])}
    transitions = result.get("env_transitions", [])
    attributions = result.get("effect_attributions", [])
    executed = {aid for aid, a in intents.items() if a.get("status") == "executed"}
    linked = {t.get("action_id") for t in transitions}
    classes: dict[str, int] = {}
    for e in attributions:
        classes[e.get("cause_class", "?")] = classes.get(e.get("cause_class", "?"), 0) + 1
    return {
        "observations": len(result.get("observation_refs", [])),
        "intents": len(intents),
        "transitions": len(transitions),
        "attributions": len(attributions),
        "intents_executed": len(executed),
        "intents_unlinked": len(executed - linked),
        "cause_classes": json.dumps(classes, sort_keys=True),
    }


def _qwen_batch(games: list[str], args, batch_dir: Path) -> list[dict]:
    """Qwen forebrain on Modal GPU, same decision cadence as single-game runs."""
    # modal_qwen_harness reads MODAL_GPU at import time (GPU_KIND) to size the
    # ArcQwenRunner container (default A100-80GB for the 72B-AWQ forebrain);
    # the override must be set BEFORE that import takes effect.
    if getattr(args, "gpu", None):
        os.environ["MODAL_GPU"] = args.gpu
    from modal_qwen_harness import (ArcQwenRunner, DEFAULT_MODEL,
                                    summarize_deliberations,
                                    write_kaggle_submission,
                                    app as harness_app)

    model = args.model or DEFAULT_MODEL
    reservoir_signals = (args.reservoir_signals == "on")
    runner = ArcQwenRunner(model_id=model)
    print(f"[arc_batch_runner] qwen agent: {model}, hold={args.hold}, "
          f"warmup={args.warmup}, feedback={args.feedback}, "
          f"seed={args.seed}, forebrain={args.forebrain}, "
          f"reservoir_signals={reservoir_signals}, "
          f"gpu={os.environ.get('MODAL_GPU', 'harness default (A100-80GB)')}")
    rows: list[dict] = []
    # .remote() calls only hydrate inside an app-run context (modal run does
    # this for @app.local_entrypoint(); a plain script must open it explicitly).
    with harness_app.run():
      for g in games:
        game_steps, human_total, note = _steps_for(g, args)
        print(f"  [{g}] budget: {game_steps} actions ({note})")
        if args.warmup > 0:
            runner.run_game.remote(g, args.warmup, hold_len=args.hold,
                                   forebrain=args.forebrain, seed=args.seed,
                                   reservoir_signals=reservoir_signals)
        try:
            result = runner.run_game.remote(g, game_steps, hold_len=args.hold,
                                            forebrain=args.forebrain,
                                            seed=args.seed,
                                            reservoir_signals=reservoir_signals)
        except Exception as exc:  # noqa: BLE001
            # One bad game must never kill a 25-game, multi-hour batch. The
            # v4 run died on game 2 because an over-long prompt raised inside
            # vLLM and nothing caught it: cd82's results survived but games
            # 3..25 were never attempted.
            msg = f"{type(exc).__name__}: {str(exc)[:600]}"
            print(f"  {g:6s} ❌ GAME FAILED (continuing): {msg}")
            (batch_dir / f"{g}_failed.txt").write_text(msg + "\n")
            rows.append({
                "game": g, "agent": "qwen", "model": model,
                "error": msg,
                "steps_budget": game_steps,
                "human_baseline_total": human_total,
                "final_state": "FAILED",
                "levels_completed": 0, "win_levels": 0,
                "rhae_score": 0.0, "rhae_max_possible": 0.0,
                "errors": 1,
            })
            continue
        if args.feedback:
            result["qos_feedback"] = runner.get_feedback.remote(
                summarize_deliberations(result))
        trial_dir = batch_dir / g
        trial_dir.mkdir(parents=True, exist_ok=True)
        (trial_dir / "trial_log.json").write_text(json.dumps(result, indent=2))
        write_kaggle_submission(result, trial_dir / "submission.jsonl")
        audit = _causal_audit(result)
        rhae = result.get("rhae") or {}
        rows.append({
            "game": result.get("game", g),
            "agent": "qwen",
            "model": model,
            "actions_taken": result.get("steps_taken", 0),
            "steps_budget": game_steps,
            "human_baseline_total": human_total,
            "final_state": result.get("final_state", "n/a"),
            "levels_completed": result.get("levels_completed", 0),
            "win_levels": result.get("win_levels", 0),
            "deliberations": result.get("deliberations", 0),
            "parse_failures": result.get("parse_failures", 0),
            "errors": 0,
            # === official score (RHAE) + minimum-action audit ===
            "rhae_score": rhae.get("score", 0.0),
            "rhae_max_possible": rhae.get("max_possible", 0.0),
            "rhae_level_scores": json.dumps(rhae.get("level_scores", [])),
            "level_actions": json.dumps(result.get("level_actions", [])),
            "level_exploration_floors": json.dumps(
                result.get("level_exploration_floors", [])),
            "resets_used": result.get("resets_used", 0),
            "board_changes_current_level": result.get(
                "board_changes_current_level", 0),
            "game_tags": ",".join(result.get("game_tags", [])),
            "min_actions_policy": json.dumps(
                result.get("min_actions_policy", {})),
            **audit,
        })
        print(f"  {g:6s} steps={result.get('steps_taken', 0):4d}/"
              f"{game_steps} levels={result.get('levels_completed', 0)}/"
              f"{result.get('win_levels', 0)} "
              f"rhae={rhae.get('score', 0.0)} "
              f"(max {rhae.get('max_possible', 0.0)}) "
              f"lvl_actions={result.get('level_actions', [])} "
              f"resets={result.get('resets_used', 0)} "
              f"delib={result.get('deliberations', 0)} "
              f"parse_fail={result.get('parse_failures', 0)} "
              f"causal[obs={audit['observations']} intents={audit['intents']} "
              f"trans={audit['transitions']} attr={audit['attributions']} "
              f"unlinked={audit['intents_unlinked']}]")
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--steps", type=int, default=60)
    ap.add_argument("--steps-from-baseline", dest="steps_from_baseline",
                    action="store_true", default=True,
                    help="size each game's action budget from its own human "
                         "baseline in metadata.json (--steps stays the floor)")
    ap.add_argument("--no-steps-from-baseline", dest="steps_from_baseline",
                    action="store_false",
                    help="use the flat --steps budget for every game")
    ap.add_argument("--baseline-fraction", type=float, default=1.0,
                    help="human-baseline multiplier for the per-game budget "
                         "(1.0 = spend what a human spent)")
    ap.add_argument("--games", default=None, help="comma-separated subset, default all")
    ap.add_argument("--agent", choices=["reservoir", "reservoir_profile",
                                        "null", "qwen"],
                    default="reservoir",
                    help="reservoir = local CPU agent; reservoir_profile = same "
                         "agent + frozen neighbor-profile channel (C1 ablation); "
                         "null = seeded random valid actions (C1-v2 floor "
                         "instrument); qwen = Modal GPU forebrain")
    ap.add_argument("--hold", type=int, default=17,
                    help="qwen: max commitment hold (lower = more deliberations)")
    ap.add_argument("--warmup", type=int, default=0,
                    help="qwen: GPU warm-up steps per game before the scored run")
    ap.add_argument("--feedback", action="store_true",
                    help="qwen: QoS feedback pass after each scored run")
    ap.add_argument("--model", default=None, help="qwen: HF model id override")
    ap.add_argument("--seed", type=int, default=0,
                    help="qwen: RNG seed (comparable reservoir + random baseline)")
    ap.add_argument("--forebrain", default="qwen", choices=["qwen", "random"],
                    help="qwen = LLM forebrain; random = seeded baseline under the same budget")
    ap.add_argument("--reservoir-signals", default="on", choices=["on", "off"],
                    help="qwen: reservoir springboard ablation switch")
    ap.add_argument("--gpu", default=None,
                    help="override MODAL_GPU for the harness container "
                         "(harness default: A100-80GB for the 72B-AWQ forebrain)")
    args = ap.parse_args()

    games = [g.strip() for g in args.games.split(",")] if args.games else GAMES

    arc = Arcade(operation_mode=OperationMode.OFFLINE, environments_dir=str(ENV_DIR))
    if args.steps_from_baseline and load_game_meta is not None:
        print(f"[arc_batch_runner] {len(games)} games, per-game budget = "
              f"max({args.steps} floor, {args.baseline_fraction}x human baseline)")
    else:
        print(f"[arc_batch_runner] {len(games)} games, {args.steps} steps each")

    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    batch_dir = TRIALS_DIR / f"{ts}_batch25"
    batch_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    # C1 ablation: identical seeds/tasks/harness; the only difference between
    # the two reservoir arms is the frozen profile channel module state.
    import arc_reservoir_agent as _ara
    # C1-v2 floor instrument: --agent null replaces only the action policy with
    # per-game seeded random draws (seed = crc32(game_id) % 2**32 -- NOT hash(),
    # which is process-salted). Reservoir telemetry still runs, so
    # qutrit_total_reward stays comparable across all three arms.
    _ara.NULL_AGENT = args.agent == "null"
    if args.agent == "reservoir_profile":
        import arc_profile_features as _apf
        _ara.PROFILE_FEATURE_FN = _apf.frame_profile_vector
        _ara.PROFILE_DIM = _apf.PROFILE_DIM
        (batch_dir / "profile_provenance.json").write_text(json.dumps({
            "agent": "reservoir_profile",
            "coeff_version": _apf.COEFF_VERSION,
            "coeff_path": _apf.COEFF_PATH,
            "phi_frame": _apf.COEFF_FRAME,
            "k_per_neighbor": _apf.K,
            "profile_dim": _apf.PROFILE_DIM,
        }, indent=2))
        print(f"[arc_batch_runner] profile channel ON: dim={_apf.PROFILE_DIM} "
              f"k={_apf.K} coeff v{_apf.COEFF_VERSION} frame={_apf.COEFF_FRAME}")
    else:
        _ara.PROFILE_FEATURE_FN = None
        _ara.PROFILE_DIM = 0
        if args.agent == "reservoir":
            print("[arc_batch_runner] profile channel OFF (baseline arm)")
        elif args.agent == "null":
            print("[arc_batch_runner] null agent: seeded random actions "
                  "(profile channel OFF, floor instrument)")
    if args.agent == "qwen":
        rows = _qwen_batch(games, args, batch_dir)
        games = []  # skip the reservoir loop below; aggregates consume rows
    for g in games:
        trial_dir = batch_dir / f"{g}"
        trial_dir.mkdir(parents=True, exist_ok=True)
        # Budget bug fix (C1-v2 Amendment 1): this loop previously hardcoded
        # args.steps, so --steps-from-baseline/--baseline-fraction were
        # silently ignored for every non-qwen arm (why v1 ran flat 60 even
        # though baseline sizing is documented as default-on).
        game_steps, human_total, note = _steps_for(g, args)
        print(f"  [{g}] budget: {game_steps} actions ({note})")
        result = run_game(arc, g, game_steps, trial_dir)
        (trial_dir / "trial_log.json").write_text(json.dumps(result, indent=2))
        (trial_dir / "errors.txt").write_text("\n".join(result.get("errors", [])) or "(no errors)")
        rows.append({
            "game": result.get("game", g),
            "steps_budget": game_steps,
            "human_baseline_total": human_total,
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
        print(f"  {g:6s} actions={result.get('actions_taken',0):4d}/{game_steps} "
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
    if rows and "rhae_score" in rows[0]:
        mean_rhae = sum(float(r["rhae_score"]) for r in rows) / len(rows)
        mean_max = sum(float(r.get("rhae_max_possible", 0.0))
                       for r in rows) / len(rows)
        credited = [r for r in rows if float(r["rhae_score"]) > 0]
        print(f"[arc_batch_runner] RHAE: mean score {mean_rhae:.4f} "
              f"(mean max possible {mean_max:.4f}); "
              f"{len(credited)}/{len(rows)} games scored > 0")
        for r in sorted(rows, key=lambda x: -float(x["rhae_score"]))[:5]:
            print(f"    {r['game']:6s} score={float(r['rhae_score']):7.4f} "
                  f"max={float(r.get('rhae_max_possible', 0)):7.4f} "
                  f"levels={r['levels_completed']}/{r['win_levels']} "
                  f"actions={r['level_actions']}")
        zero = [r["game"] for r in rows if float(r["rhae_score"]) == 0.0]
        if zero:
            print(f"    scored 0.0 (no level completed): {zero}")
    print(f"[arc_batch_runner] aggregate written to {agg_path}")


if __name__ == "__main__":
    sys.exit(main())
