#!/usr/bin/env python3
"""arc_rhae.py: ARC-AGI-3 official scoring (RHAE) computed locally.

The harness needs to know whether it is actually scoring, not just moving.
This module mirrors the official implementation in
``arc_agi.scorecard.EnvironmentScoreCalculator`` exactly:

    level_score = min(((baseline_actions / actions_taken) ** 2) * 100, 115.0)
    game_score  = sum(level_score[i] * w[i]) / sum(w[i])   w[i] = 1-indexed level
    cap         = (sum of w[i] for COMPLETED levels) / sum(w[i]) * 100
    game_score  = min(game_score, cap)
    total_score = mean(game_score over games)

Baselines come from each game's ``metadata.json`` -> ``baseline_actions``: the
upper-median human actions per level, recorded from first-time human play.

Why this matters to the loop: a level worth 0 cannot be rescued by efficiency,
and efficiency is quadratic. ar25's human baseline for level 1 is 32 actions;
the harness's old ``--steps 60`` *whole-game* budget was under 10% of a single
human level. ``min_actions_for_level`` is the exploration floor the loop must
spend before it is allowed to conclude anything about a level.

Usage:
    python3 arc_rhae.py --list
    python3 arc_rhae.py --game ar25                     # baselines + budget
    python3 arc_rhae.py --game ar25 --actions 32,90     # score a partial run
"""

from __future__ import annotations

import argparse
import glob
import json
import os
from dataclasses import dataclass, field
from pathlib import Path

# Candidate game directories, in priority order. The container mounts the
# offline game files at /root/games; a dev checkout keeps them under
# kaggle_arc_agi3/environment_files.
_GAMES_DIR_CANDIDATES = (
    "/root/games",
    "/home/ai-conceptions/workspace/kaggle_arc_agi3/environment_files",
    "environment_files",
)

# Default exploration floor: "do not give up on a level before it has had a
# real chance". 50 is the empirical median human per-level baseline across the
# 25 public games; the baseline fraction scales it up for expensive levels.
DEFAULT_MIN_LEVEL_ACTIONS = 50
DEFAULT_BASELINE_FRACTION = 0.25

# Official caps (mirror arc_agi.scorecard).
MAX_LEVEL_SCORE = 115.0


def _is_dir(path: str) -> bool:
  """isdir that never raises (e.g. /root/games is unreadable outside Modal)."""
  try:
    return os.path.isdir(path)
  except OSError:
    return False


def games_dir() -> str:
  """Resolve the directory holding ``<game_id>/<hash>/metadata.json``."""
  env = os.environ.get("ARC_ENV_DIR")
  if env and _is_dir(env):
    return env
  for cand in _GAMES_DIR_CANDIDATES:
    if _is_dir(cand):
      return cand
  return _GAMES_DIR_CANDIDATES[0]


@dataclass
class GameMeta:
  """Per-game facts the loop needs: levels, human baselines, action surface."""

  game_id: str
  title: str = ""
  tags: list[str] = field(default_factory=list)
  baseline_actions: list[int] = field(default_factory=list)
  default_fps: int = 0
  path: str = ""

  @property
  def n_levels(self) -> int:
    return len(self.baseline_actions)

  @property
  def total_baseline(self) -> int:
    return int(sum(self.baseline_actions))

  @property
  def short_id(self) -> str:
    return self.game_id.split("-")[0]

  @property
  def has_coordinate_action(self) -> bool:
    """True when the game advertises coordinate clicks (ACTION6).

    Tags are the only *a priori* hint: 'click' and 'keyboard_click' games use
    ACTION6, 'keyboard' games do not (sending ACTION6 there changes nothing,
    which is exactly the board-never-changes symptom seen on ls20).
    """
    return any(t in ("click", "keyboard_click") for t in self.tags)


def load_game_meta(game_id: str) -> GameMeta:
  """Load metadata.json for ``game_id`` (accepts short id or id-hash)."""
  short = game_id.split("-")[0]
  hits: list[str] = []
  for pattern in (f"{game_id}/*/metadata.json", f"{short}/*/metadata.json"):
    hits.extend(glob.glob(os.path.join(games_dir(), pattern)))
  if not hits:
    raise FileNotFoundError(
        f"no metadata.json for '{game_id}' under {games_dir()}"
    )
  # Newest downloaded version wins, matching the Arcade loader's choice.
  hits.sort(key=lambda p: os.path.getmtime(p), reverse=True)
  with open(hits[0], "r", encoding="utf-8") as fh:
    raw = json.load(fh)
  return GameMeta(
      game_id=str(raw.get("game_id", short)),
      title=str(raw.get("title", "")),
      tags=[str(t) for t in raw.get("tags", [])],
      baseline_actions=[int(v) for v in raw.get("baseline_actions", [])],
      default_fps=int(raw.get("default_fps", 0) or 0),
      path=hits[0],
  )


def all_game_meta() -> list[GameMeta]:
  """Every locally available game, cheapest human budget first."""
  metas: list[GameMeta] = []
  pattern = os.path.join(games_dir(), "*", "*", "metadata.json")
  for meta_path in sorted(glob.glob(pattern)):
    try:
      with open(meta_path, "r", encoding="utf-8") as fh:
        raw = json.load(fh)
    except (OSError, ValueError):
      continue
    metas.append(GameMeta(
        game_id=str(raw.get("game_id", meta_path)),
        title=str(raw.get("title", "")),
        tags=[str(t) for t in raw.get("tags", [])],
        baseline_actions=[int(v) for v in raw.get("baseline_actions", [])],
        default_fps=int(raw.get("default_fps", 0) or 0),
        path=meta_path,
    ))
  metas.sort(key=lambda m: m.total_baseline)
  return metas


# --------------------------------------------------------------------------
# Scoring (official parity)
# --------------------------------------------------------------------------

def level_score(baseline_actions: int, actions_taken: int) -> float:
  """RHAE per-level score: quadratic efficiency, capped at 115% of human."""
  if actions_taken <= 0:
    return 0.0
  return min(((baseline_actions / actions_taken) ** 2) * 100.0, MAX_LEVEL_SCORE)


def game_score(meta: GameMeta, actions_per_level: list[int],
               levels_completed: int | None = None) -> dict:
  """Weighted-average game score with the official max-score cap.

  ``actions_per_level`` is the action count spent on each level, index 0 =
  level 1. Levels beyond ``levels_completed`` score 0 but still carry their
  weight, which is what caps a partial run (e.g. 4/5 levels => 66.7% max).
  """
  n = len(meta.baseline_actions)
  if levels_completed is None:
    levels_completed = len(actions_per_level)
  levels_completed = max(0, min(int(levels_completed), n))

  scores: list[float] = []
  actions: list[int] = []
  for i in range(n):
    taken = int(actions_per_level[i]) if i < len(actions_per_level) else 0
    completed = i < levels_completed
    scores.append(level_score(meta.baseline_actions[i], taken) if completed
                  else 0.0)
    actions.append(taken)

  total_score = 0.0
  total_weights = 0
  max_weights = 0
  for i, score in enumerate(scores):
    weight = i + 1
    total_score += score * weight
    total_weights += weight
    if score > 0:
      max_weights += weight
  raw = total_score / total_weights if total_weights else 0.0
  cap = max_weights / total_weights * 100.0 if total_weights else 0.0
  return {
      "game_id": meta.game_id,
      "level_scores": [round(s, 4) for s in scores],
      "level_actions": actions,
      "level_baselines": list(meta.baseline_actions),
      "levels_completed": levels_completed,
      "n_levels": n,
      "score": round(min(raw, cap), 4),
      "max_possible": round(cap, 4),
      # Unrounded values: exact-parity comparisons with the official scorer.
      "score_raw": min(raw, cap),
      "max_possible_raw": cap,
      "actions_total": int(sum(actions)),
  }


def min_actions_for_level(meta: GameMeta, level_index: int = 1,
                          floor: int = DEFAULT_MIN_LEVEL_ACTIONS,
                          baseline_fraction: float = DEFAULT_BASELINE_FRACTION
                          ) -> int:
  """Exploration floor for a level: actions to spend before judging it.

  Humans needed ``baseline_actions[level-1]`` actions, so a system that
  concludes anything after 3 dead clicks has not been given a fair sample.
  Returns ``max(floor, ceil(baseline_fraction * baseline))``.
  """
  if not meta.baseline_actions:
    return int(floor)
  idx = max(0, min(int(level_index) - 1, len(meta.baseline_actions) - 1))
  baseline = meta.baseline_actions[idx]
  return int(max(floor, (baseline * baseline_fraction + 0.9999) // 1))


def reference_budget(meta: GameMeta, fraction: float = 1.0) -> int:
  """Whole-game action budget anchored on the human total (default: parity)."""
  return int(max(meta.total_baseline * fraction, DEFAULT_MIN_LEVEL_ACTIONS))


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def _cmd_list() -> None:
  metas = all_game_meta()
  print(f"games_dir = {games_dir()}")
  print(f"{len(metas)} games, "
        f"{sum(m.total_baseline for m in metas)} total human baseline actions\n")
  print(f"{'game':7} {'lvls':>4} {'total':>6} {'max_lvl':>7}  tags")
  for m in metas:
    print(f"{m.short_id:7} {m.n_levels:4d} {m.total_baseline:6d} "
          f"{max(m.baseline_actions or [0]):7d}  {','.join(m.tags) or '-'}")


def _cmd_game(game_id: str) -> None:
  meta = load_game_meta(game_id)
  print(f"{meta.game_id}  title={meta.title}  tags={meta.tags}  "
        f"fps={meta.default_fps}")
  print(f"levels={meta.n_levels}  human total={meta.total_baseline}  "
        f"coordinate(ACTION6)={'yes' if meta.has_coordinate_action else 'no'}")
  print(f"\n{'lvl':>3} {'human':>6} {'floor@50/0.25':>14}")
  for i, baseline in enumerate(meta.baseline_actions, start=1):
    print(f"{i:3d} {baseline:6d} {min_actions_for_level(meta, i):14d}")
  print(f"\nreference budget (full human parity): "
        f"{reference_budget(meta, 1.0)} actions")


def main() -> None:
  ap = argparse.ArgumentParser(description="ARC-AGI-3 RHAE scoring (local).")
  ap.add_argument("--list", action="store_true", help="list all local games")
  ap.add_argument("--game", default="", help="game id (ar25) or id-hash")
  ap.add_argument("--actions", default="",
                  help="comma-separated actions spent per completed level")
  ap.add_argument("--levels-completed", type=int, default=None,
                  help="levels completed (default: len(--actions))")
  args = ap.parse_args()

  if args.list or not args.game:
    _cmd_list()
    if not args.game:
      return
  if not args.actions:
    _cmd_game(args.game)
    return

  meta = load_game_meta(args.game)
  actions = [int(v) for v in args.actions.split(",") if v.strip() != ""]
  result = game_score(meta, actions, args.levels_completed)
  print(json.dumps(result, indent=2))
  if result["score"] == 0.0:
    print("\n0.0 mirrors the official outcome: score = 0 means NO level was "
          "credited. 0/0 disables any efficiency multiplier.")


if __name__ == "__main__":
  main()
