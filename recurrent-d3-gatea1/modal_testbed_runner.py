#!/usr/bin/env python3
"""modal_testbed_runner.py: the Kaggle testbed loop, on Modal, as a scored sweep.

WHAT THIS IS
------------
The pulled Kaggle kernel `arc-agi-3-interactive-testbed-200-games` (22 cells)
plays games *offline in a notebook*: `Arcade(environments_dir=..., operation_mode
=OperationMode.OFFLINE)`, `arc.make(gid, seed=0, render_mode=None)`, then
`env.step(GameAction.ACTIONn, reasoning={...})`, with a random ACTION1-ACTION5
reference agent (cell 12) and a `submission.parquet` of
`row_id/game_id/end_of_game/score` (cells 17/20).

This module runs *that same loop* on Modal, headless, fanned out over all 25
public games, and returns RHAE-scored rows. A notebook demo shows a loop runs;
only a scored sweep across games can show a *research* claim survives contact
with the environment. So the point here is the ablation axis:

  random     testbed cell 12 pool (ACTION1..ACTION5, uniform). Reference floor.
  testbed    this file's auditable loop: the reservoir policy from
             `arc_reservoir_agent.choose_action`, plus per-level action
             accounting so `arc_rhae` can score every level.
  reservoir  `arc_reservoir_agent.run_game` called VERBATIM (729-d leaking
             reservoir + 360-degree peripherals + orphan escape + spectral
             agency + cognitive bridge). Imported, never forked.

`reservoir` vs `testbed` therefore isolates the agent stack (orphan escape,
stuck reflexes, spectral scanner) on top of the *same* reservoir policy at the
*same* budget; `testbed` vs `random` isolates the reservoir itself. That is the
evidence shape a novelty claim needs.

SCORING / BUDGETS (not invented here)
-------------------------------------
`arc_rhae` mirrors `arc_agi.scorecard.EnvironmentScoreCalculator` (verified 9/9
exact parity): level_score = min(((baseline/actions)**2)*100, 115), weighted by
1-indexed level, capped by completed-level weight. Budgets come from each game's
own `metadata.json` human baseline (`reference_budget`), because the 25 public
games need 171..1843 human actions each - a flat 60-step run cannot leave level
1 on most of them.

HONEST CAVEATS
--------------
- `score` written into `submission.parquet` is our RHAE value, not the private
  competition's normalized score; the row schema follows the testbed notebook.
- `p_boot_le_0` in the comparison block is a bootstrap sign probability over 25
  games, NOT a p-value. n=25 is small; treat deltas as suggestive.
- The `reservoir` policy records the requested `--seed` (so a rerun pairs with
  `random`/`testbed`), but `arc_reservoir_agent.run_game` seeds its own
  reservoir at 42 and takes no seed argument - it is the same run every time.
  Read `internal_seed: 42` in trial rows as a flag, not a variable.

RUN
---
  # local, zero cost: plan + budgets only (works in any interpreter)
  python3 modal_testbed_runner.py --dry-run

  # local, zero cost: exercise the real loop on a real game (CPU)
  python3 modal_testbed_runner.py --local-smoke --games tn36 --policies testbed --steps 6

  # on Modal (CPU only - no GPU needed for this validation sweep)
  python3 -m modal run modal_testbed_runner.py --policies random,testbed --games tn36
  python3 -m modal run modal_testbed_runner.py --policies random,testbed --seeds 0,1

Use `python3 -m modal`, not the standalone `modal` wrapper: the wrapper's
shebang runs a bare interpreter that has no arc_agi, so it cannot build the
local plan even though the container would be fine.

FIRST FINDING (from the action-space probe in this file's validation)
---------------------------------------------------------------------
7-8 of the 25 public games advertise ONLY the coordinate action
(`ft09, lp85, r11l, s5i5, tn36, vc33, su15`): `available_actions == [6]`, or
`[6, 7]`. The testbed's cell-12 random baseline samples uniform ACTION1-ACTION5,
so on those games it has nothing legal to send and the engine answers every step
with `KeyError: 'x'` (reproduced here on tn36 before `_random_action` was made
coordinate-aware). Any claim scored against that random baseline is therefore
undefined on ~1/3 of the corpus, and on those games ACTION6-with-coordinates is
the entire action space - which is exactly where coordinate reasoning decides
the score.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Sequence

import numpy as np

import modal

# Local checkout and in-container module locations. /root holds the agent
# closure copied in by the image below; /root/lib is the optional
# arc-project-code volume (arc_code_volume.py) if it happens to be mounted.
PROJECT_DIR = Path(__file__).parent
for _p in (str(PROJECT_DIR), "/root", "/root/lib"):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from arc_rhae import (  # noqa: E402
    DEFAULT_BASELINE_FRACTION,
    DEFAULT_MIN_LEVEL_ACTIONS,
    GameMeta,
    game_score,
    load_game_meta,
    reference_budget,
)

# `arc_agi` is imported LAZILY (see `_arcade_api`). App definition, `--dry-run`
# planning and budget math need only stdlib + arc_rhae, so the module imports
# cleanly even under an interpreter without the ARC wheelhouse. Note: the
# standalone `modal` CLI wrapper runs a bare interpreter (`#!/usr/bin/python3.14`
# here) that has no arc_agi, while `python3 -m modal` uses the env that does -
# so real runs use `python3 -m modal run ...` (documented in the module
# docstring). `from __future__ import annotations` keeps these annotations from
# being evaluated at def time.
Arcade = None
OperationMode = None

# ---------------------------------------------------------------------------
# Constants (parity anchors to the pulled testbed kernel + agent module)
# ---------------------------------------------------------------------------
ENV_LOCAL = Path("/home/ai-conceptions/workspace/kaggle_arc_agi3/environment_files")
WHEELS_DIR = Path("/home/ai-conceptions/workspace/kaggle_arc_agi3/arc_agi_3_wheels")
ARCENGINE_WHEEL = "arcengine-0.9.3-py3-none-any.whl"
ARCAGI_WHEEL = "arc_agi-0.9.8-py3-none-any.whl"

# In-container first, dev checkout second (arc_rhae.games_dir uses ARC_ENV_DIR).
GAMES_DIR_CANDIDATES = ("/root/games", str(ENV_LOCAL), "environment_files")

# Testbed cell 12: `POOL = (GameAction.ACTION1, ..., GameAction.ACTION5)`.
RANDOM_POOL: tuple[int, ...] = (1, 2, 3, 4, 5)

# Per-level action allowance observed in the game sources themselves: cd82 sets
# `self.iewrsdwok = 100` and `lose()`s its own run at `_action_count >= 100`;
# vc33 loses when its on-board `current_steps` display empties. `_action_count`
# is an engine counter that RESETS each level (arcengine/base_game.py:279, 321),
# so these allowances are per level, not per game. Spending a level's full
# allowance is a loss by construction, so budgets stop one action short of it.
# This is an observed engine allowance, not an official published number.
DEFAULT_LEVEL_ACTION_CAP = 100
# Notebook `_terminal()` (WIN/LOSE/LOST/GAME_OVER); the reservoir loop stops on
# GameState.WIN / GameState.GAME_OVER. Union, so both paths stop identically.
TERMINAL_NAMES = frozenset({"WIN", "LOSE", "LOST", "GAME_OVER"})

POLICIES = ("random", "testbed", "reservoir")

# The agent closure the image must copy in (imports stay one level deep).
AGENT_MODULES = (
    "arc_rhae.py",
    "arc_reservoir_agent.py",
    "arc_spatial_orphans.py",
    "arc_cognitive_bridge.py",
    "arc_spectral_agency.py",
    "arc_band.py",
)


# ---------------------------------------------------------------------------
# Environment / game discovery
# ---------------------------------------------------------------------------
def games_dir() -> Path:
    """Directory holding ``<game_stem>/<hash>/metadata.json`` (container first)."""
    for cand in GAMES_DIR_CANDIDATES:
        p = Path(cand)
        try:
            if p.is_dir():
                return p
        except OSError:  # /root/games is unreadable outside Modal
            continue
    return Path(GAMES_DIR_CANDIDATES[-1])


def list_games() -> list[str]:
    """Every offline game stem available in this environment, sorted."""
    try:
        return sorted(p.name for p in games_dir().iterdir() if p.is_dir())
    except OSError:
        return []


def state_name(obs: Any) -> str:
    st = getattr(obs, "state", None)
    return getattr(st, "name", "") if st is not None else ""


def is_terminal(obs: Any) -> bool:
    return obs is None or state_name(obs) in TERMINAL_NAMES


def available_actions(obs: Any) -> list[int]:
    """Advertised action ids, normalised ints; ACTION1-5 when unadvertised."""
    acts = getattr(obs, "available_actions", None)
    if acts is None:
        return [1, 2, 3, 4, 5]
    out: list[int] = []
    for a in acts:
        val = getattr(a, "value", a)
        try:
            out.append(int(val))
        except (TypeError, ValueError):
            continue
    return out or [1, 2, 3, 4, 5]


def make_env(arc: Arcade, game: str, seed: int = 0) -> Any:
    """`arc.make` with the testbed's kwargs, tolerant of older signatures."""
    try:
        return arc.make(game, seed=seed, render_mode=None)
    except TypeError:
        return arc.make(game)


def _arcade_api() -> tuple[Any, Any]:
    """Import arc_agi on first use; a missing wheelhouse gets a usable message."""
    global Arcade, OperationMode
    if Arcade is None:
        try:
            from arc_agi import Arcade as _Arcade
            from arc_agi import OperationMode as _Mode
        except ImportError as exc:  # noqa: BLE001 - actionable hint beats a trace
            raise ImportError(
                "arc_agi is not importable in this interpreter "
                f"({sys.executable}). Use the env that has the ARC wheelhouse, "
                "e.g. `python3 -m modal run modal_testbed_runner.py ...`, or "
                f"install it from {WHEELS_DIR}. Original error: {exc}"
            ) from exc
        Arcade, OperationMode = _Arcade, _Mode
    return Arcade, OperationMode


def new_arcade() -> Any:
    arcade_cls, mode_cls = _arcade_api()
    return arcade_cls(operation_mode=mode_cls.OFFLINE,
                      environments_dir=str(games_dir()))


# ---------------------------------------------------------------------------
# RHAE accounting
# ---------------------------------------------------------------------------
def level_actions_from_levels(levels_after: Sequence[int]) -> list[int]:
    """Actions spent per level, index 0 = level 1 (arc_rhae convention).

    The level *in progress* during an action is the number of levels already
    completed before that action, so the action that completes level L is
    charged to level L - which is the honest reading of "what did this level
    cost". ``levels_after[i]`` is ``obs.levels_completed`` after action i.
    """
    counts: list[int] = []
    prev = 0
    for lvl in levels_after:
        idx = max(0, int(prev))
        while len(counts) <= idx:
            counts.append(0)
        counts[idx] += 1
        prev = int(lvl)
    return counts


def score_trial(game: str, levels_after: Sequence[int],
                levels_completed: int) -> dict | None:
    """RHAE block for a finished trial, or None when metadata is unavailable."""
    try:
        meta = load_game_meta(game)
    except Exception as exc:  # noqa: BLE001 - a missing metadata must not kill a sweep
        return {"error": f"load_game_meta failed: {type(exc).__name__}: {exc}"}
    return game_score(meta, level_actions_from_levels(levels_after),
                      levels_completed=levels_completed)


def resolve_budget(game: str, steps: int, baseline_fraction: float,
                   level_cap: int = DEFAULT_LEVEL_ACTION_CAP
                   ) -> tuple[int, int, str]:
    """Action budget for one game: ``(steps, human_total, note)``.

    Built PER LEVEL, because that is the scale the environment enforces:
    ``min(round(baseline_fraction * baseline_i), level_cap - 1)`` summed over the
    game's levels. Two hard constraints go into that expression:

    - `baseline_fraction` follows `arc_rhae.reference_budget`'s idea (the human
      baseline is the anchor), but applied per level. A flat whole-game budget
      cannot clear level 1 of a game whose human baseline is 748 actions (ar25)
      or 1843 (wa30).
    - `level_cap - 1` keeps the run short of each game's own per-level action
      allowance, which the game enforces by `lose()` (see
      `DEFAULT_LEVEL_ACTION_CAP`). Extra "headroom" past the allowance is not
      headroom - it is a losing move.

    `--steps` remains a floor, never a cap.
    """
    try:
        meta: GameMeta = load_game_meta(game)
    except Exception:  # noqa: BLE001
        return int(steps or DEFAULT_MIN_LEVEL_ACTIONS), 0, "no metadata"
    per_level_cap = max(1, int(level_cap) - 1)
    per_level = []
    for baseline in meta.baseline_actions:
        scaled = max(1, int(round(float(baseline_fraction) * int(baseline))))
        per_level.append(min(scaled, per_level_cap))
    budget = int(sum(per_level)) if per_level else int(DEFAULT_MIN_LEVEL_ACTIONS)
    note = f"per-level x{baseline_fraction} (cap {per_level_cap})"
    if steps and int(steps) > budget:
        return int(steps), meta.total_baseline, f"{note}, max(--steps, ...)"
    return budget, meta.total_baseline, note


# ---------------------------------------------------------------------------
# Policies
# ---------------------------------------------------------------------------
def _random_action(rng: np.random.Generator, acts: list[int]
                   ) -> tuple[int, dict | None]:
    """Testbed cell 12's pool, made crash-proof.

    Cell 12 samples uniform ACTION1-ACTION5. That throws `KeyError: 'x'` on a
    game whose action space is coordinate-only (observed on tn36: the engine
    rejects ACTION6 with no `data`), so:
      - prefer the advertised simple subset of ACTION1-ACTION5;
      - if the game advertises no simple action, sample its complex action with
        uniform random coordinates (still a random baseline, now survivable);
      - never emit a complex action without `data`.
    """
    simple = [a for a in acts if a in RANDOM_POOL]
    if simple:
        return int(rng.choice(simple)), None
    complex_acts = [a for a in acts if a >= 6]
    if complex_acts:
        return int(rng.choice(complex_acts)), {
            "x": int(rng.integers(0, 64)), "y": int(rng.integers(0, 64))}
    return int(acts[0]), None


class _ReservoirPolicy:
    """The reservoir half of `arc_reservoir_agent`, imported not reimplemented.

    `choose_action` + `_complex_data` are the agent module's own functions, so
    the `testbed` policy really is "the reservoir agent's action choice, inside
    a loop that keeps per-level accounting".
    """

    def __init__(self, seed: int = 42) -> None:
        from arc_reservoir_agent import (FadingMemoryReservoir, _complex_data,
                                         choose_action, frame_to_drive)
        self._complex_data = _complex_data
        self._choose = choose_action
        self._frame_to_drive = frame_to_drive
        self.res = FadingMemoryReservoir(seed=seed)
        self.last_action_id: int | None = None

    def act(self, obs: Any, acts: list[int]) -> tuple[Any, dict | None]:
        drive = self._frame_to_drive(obs.frame)
        state_vec = self.res.step(drive, self.last_action_id)
        action, data = self._choose(state_vec, acts, self.res)
        if action.is_complex():
            if not isinstance(data, dict) or "x" not in data or "y" not in data:
                data = self._complex_data(state_vec, self.res)
            data = {"x": int(data["x"]) % 64, "y": int(data["y"]) % 64}
        else:
            data = None
        self.last_action_id = int(action.value)
        return action, data


def run_offline_trial(game: str, policy: str = "testbed", steps: int = 60,
                      seed: int = 0, trial_dir: Path | None = None,
                      arc: Arcade | None = None,
                      baseline_fraction: float = DEFAULT_BASELINE_FRACTION
                      ) -> dict:
    """Play one offline game with one policy; return the scored summary.

    Same interface as the testbed notebook (`Arcade(OFFLINE)` -> `arc.make` ->
    `env.step(GameAction...)`). Pure and CPU-only, so it runs locally for smoke
    tests and unchanged inside the Modal container.

    `reservoir` delegates to `arc_reservoir_agent.run_game` verbatim and then
    derives the same per-level accounting from its `metrics.csv`, so all three
    policies are scored by one code path.
    """
    if policy not in POLICIES:
        raise ValueError(f"policy must be one of {POLICIES}, got {policy!r}")
    if policy == "reservoir":
        return _run_reservoir_trial(game, steps, trial_dir, arc, seed=seed)

    from arcengine import GameAction

    arc = arc or new_arcade()
    env = make_env(arc, game, seed=seed)
    if env is None:
        return {"game": game, "policy": policy, "seed": seed,
                "error": "arc.make returned None"}

    rng = np.random.default_rng(seed)
    policy_impl = _ReservoirPolicy(seed=42) if policy == "testbed" else None

    obs = env.reset()
    levels_after: list[int] = []
    metrics: list[dict] = []
    errors: list[str] = []
    levels_completed = 0
    win_levels = 0
    final_state = state_name(obs) or "n/a"
    started = time.time()

    for t in range(int(steps)):
        if is_terminal(obs):
            break
        acts = available_actions(obs)
        if policy_impl is None:
            act_id, data = _random_action(rng, acts)
            action = GameAction.from_id(act_id)
        else:
            action, data = policy_impl.act(obs, acts)
        nxt = env.step(action, data=data, reasoning={
            "policy": policy, "step": t + 1, "seed": seed,
            "desired_action": action.name,
        })
        if nxt is None:
            errors.append(f"step {t}: env.step returned None")
            break
        levels_after.append(int(getattr(nxt, "levels_completed", levels_completed)))
        levels_completed = int(getattr(nxt, "levels_completed", levels_completed))
        win_levels = int(getattr(nxt, "win_levels", win_levels) or 0)
        final_state = state_name(nxt) or final_state
        metrics.append({
            "step": t,
            "action": action.name,
            "data": json.dumps(data) if data else "",
            "state": final_state,
            "levels_completed": levels_completed,
            "win_levels": win_levels,
        })
        obs = nxt
        if is_terminal(obs):
            break

    summary = {
        "game": game,
        "policy": policy,
        "seed": seed,
        "steps_requested": int(steps),
        "actions_taken": len(levels_after),
        "levels_completed": levels_completed,
        "win_levels": win_levels,
        "final_state": final_state,
        "terminal": is_terminal(obs),
        "elapsed_sec": round(time.time() - started, 3),
        "errors": errors,
    }
    summary["rhae"] = score_trial(game, levels_after, levels_completed)

    if trial_dir is not None:
        trial_dir = Path(trial_dir)
        trial_dir.mkdir(parents=True, exist_ok=True)
        _write_metrics_csv(trial_dir / "metrics.csv", metrics)
        (trial_dir / "trial.json").write_text(json.dumps(summary, indent=2))
        _write_submission_jsonl(summary, trial_dir / "submission.jsonl")
    return summary



def _run_reservoir_trial(game: str, steps: int, trial_dir: Path | None,
                         arc: Arcade | None, seed: int = 42) -> dict:
    """Full agent stack, called verbatim, then scored with the same RHAE path.

    `seed` is the *requested* seed, recorded so this row pairs with the
    `random`/`testbed` rows for the same `(game, seed)`. It does not change the
    run: `arc_reservoir_agent.run_game` seeds its reservoir at 42 internally and
    takes no seed argument. `internal_seed` records that constant, so a reader
    can see the reservoir arm has no seed variance instead of inferring it.
    """
    import arc_reservoir_agent as reservoir_agent

    arc = arc or new_arcade()
    work = (Path(trial_dir) if trial_dir is not None
            else Path(tempfile.mkdtemp(prefix=f"reservoir_{game}_")))
    work.mkdir(parents=True, exist_ok=True)
    started = time.time()
    result = reservoir_agent.run_game(arc, game, int(steps), work)

    levels_after = _levels_from_metrics_csv(work / "metrics.csv")
    levels_completed = int(result.get("levels_completed", 0))
    summary = {
        "game": game,
        "policy": "reservoir",
        "seed": int(seed),  # requested seed: pairs with random/testbed rows
        "internal_seed": 42,  # run_game seeds its reservoir at 42, always
        "steps_requested": int(steps),
        "actions_taken": int(result.get("actions_taken", len(levels_after))),
        "levels_completed": levels_completed,
        "win_levels": int(result.get("win_levels", 0) or 0),
        "final_state": result.get("final_state", "n/a"),
        "terminal": result.get("final_state") in TERMINAL_NAMES,
        "escape_count": result.get("escape_count", 0),
        "orphan_count": result.get("orphan_count", 0),
        "hypothesis_count": result.get("hypothesis_count", 0),
        "elapsed_sec": round(time.time() - started, 3),
        "errors": list(result.get("errors", [])),
    }
    if "error" in result:
        summary["error"] = result["error"]
    summary["rhae"] = score_trial(game, levels_after, levels_completed)

    if trial_dir is not None:
        trial_dir = Path(trial_dir)
        trial_dir.mkdir(parents=True, exist_ok=True)
        (trial_dir / "trial.json").write_text(json.dumps(summary, indent=2))
        _write_submission_jsonl(summary, trial_dir / "submission.jsonl")
        # `run_game` writes its own trace inside work/; keep it beside the other
        # policies' metrics.csv so artifacts line up across the ablation.
        src, dst = work / "metrics.csv", trial_dir / "metrics.csv"
        if src.is_file() and src.resolve() != dst.resolve():
            dst.write_text(src.read_text())
    return summary


def _levels_from_metrics_csv(path: Path) -> list[int]:
    """Reconstruct per-step `levels_completed` from a reservoir metrics.csv."""
    if not path.is_file():
        return []
    out: list[int] = []
    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            try:
                out.append(int(float(row.get("levels_completed", 0) or 0)))
            except (TypeError, ValueError):
                out.append(out[-1] if out else 0)
    return out


def _write_metrics_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        path.write_text("")
        return
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def _write_submission_jsonl(summary: dict, path: Path) -> None:
    """Per-trial ledger. Schema-compatible with the harness's
    `write_kaggle_submission` (the harness stays the single *GPU-side* writer;
    this keeps the CPU sweep runnable without the vLLM image)."""
    record = {
        "game": summary.get("game"),
        "policy": summary.get("policy"),
        "actions_taken": summary.get("actions_taken"),
        "levels_completed": summary.get("levels_completed"),
        "win_levels": summary.get("win_levels"),
        "final_state": summary.get("final_state"),
        "rhae_score": (summary.get("rhae") or {}).get("score_raw"),
        "rhae_max_possible": (summary.get("rhae") or {}).get("max_possible_raw"),
    }
    path.write_text(json.dumps(record) + "\n")


# ---------------------------------------------------------------------------
# Modal app: the same loop, fanned out across the corpus
# ---------------------------------------------------------------------------
app = modal.App("arc-testbed-runner")

# Per-trial traces (trial.json / metrics.csv / submission.jsonl). The local
# entrypoint writes the aggregate tables; this volume keeps the raw traces.
results_vol = modal.Volume.from_name("arc-testbed-results", create_if_missing=True)

# CPU-only image. The wheelhouse in kaggle_arc_agi3/arc_agi_3_wheels is the same
# pinned set the testbed kernel installs (arc_agi 0.9.8 + arcengine 0.9.3), so
# the engine inside the container is the engine in the notebook, not a
# lookalike. No GPU: scoring a policy needs the environment, not a forebrain.
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("numpy>=1.26.0", "pandas>=2.0.0", "pyarrow>=14.0.0")
    .add_local_dir(str(WHEELS_DIR), "/tmp/wheels", copy=True)
    .run_commands(
        "pip install --no-index --find-links /tmp/wheels "
        f"/tmp/wheels/{ARCENGINE_WHEEL} /tmp/wheels/{ARCAGI_WHEEL}"
    )
    .env({"ARC_ENV_DIR": "/root/games", "MPLBACKEND": "agg"})
)
# Agent closure (non-copy: mounted at container start) then the games dir LAST -
# Modal requires `add_local_*` calls to come after build steps.
for _mod in AGENT_MODULES:
    image = image.add_local_file(str(PROJECT_DIR / _mod), f"/root/{_mod}")
image = image.add_local_dir(str(ENV_LOCAL), "/root/games")


@app.function(image=image, timeout=1800, cpu=4.0, memory=8192,
              max_containers=12, volumes={"/results": results_vol})
def run_one(game: str, policy: str, steps: int, seed: int,
            run_tag: str) -> dict:
    """One game x one policy x one seed, inside the container."""
    trial_dir = Path("/results") / run_tag / policy / f"{game}_seed{seed}"
    trial_dir.mkdir(parents=True, exist_ok=True)
    summary = run_offline_trial(game, policy=policy, steps=steps, seed=seed,
                                trial_dir=trial_dir)
    (trial_dir / "rhae.json").write_text(json.dumps(summary.get("rhae"),
                                                    indent=2))
    results_vol.commit()
    return summary


# ---------------------------------------------------------------------------
# Aggregation (local: the entrypoint owns the tables)
# ---------------------------------------------------------------------------
def row_from_summary(summary: dict, budget: int) -> dict:
    """One flat row per trial; every field a comparison table can use."""
    rhae = summary.get("rhae") or {}
    return {
        "policy": summary.get("policy", ""),
        "game": summary.get("game", ""),
        "seed": summary.get("seed", 0),
        "steps_budget": budget,
        "actions_taken": summary.get("actions_taken", 0),
        "levels_completed": summary.get("levels_completed", 0),
        "n_levels": rhae.get("n_levels", 0),
        "win_levels": summary.get("win_levels", 0),
        "rhae_score": round(float(rhae.get("score_raw", 0.0)), 6),
        "rhae_max_possible": round(float(rhae.get("max_possible_raw", 0.0)), 6),
        "level_actions": json.dumps(rhae.get("level_actions", [])),
        "level_scores": json.dumps(rhae.get("level_scores", [])),
        "terminal": int(bool(summary.get("terminal"))),
        "won": int(str(summary.get("final_state")) == "WIN"),
        "final_state": summary.get("final_state", ""),
        "escape_count": summary.get("escape_count", ""),
        "orphan_count": summary.get("orphan_count", ""),
        "elapsed_sec": summary.get("elapsed_sec", 0),
        "error": summary.get("error", "") or "; ".join(summary.get("errors", [])),
    }


AGGREGATE_FIELDS = (
    "policy", "game", "seed", "steps_budget", "actions_taken",
    "levels_completed", "n_levels", "win_levels", "rhae_score",
    "rhae_max_possible", "level_actions", "level_scores", "terminal", "won",
    "final_state", "escape_count", "orphan_count", "elapsed_sec", "error",
)


def write_aggregates_csv(path: Path, rows: Sequence[dict]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(AGGREGATE_FIELDS))
        writer.writeheader()
        for r in rows:
            writer.writerow({k: r.get(k, "") for k in AGGREGATE_FIELDS})


def _write_submission_csv(path: Path, rows: Sequence[dict]) -> None:
    """Testbed-schema rows as CSV, so the artifact survives a missing pyarrow.

    Same four columns as the notebook's `submission.parquet` (cells 17/20);
    `score` is our RHAE value, documented as such.
    """
    ordered = sorted(rows, key=lambda r: (str(r.get("game")), int(r.get("seed", 0))))
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["row_id", "game_id", "end_of_game", "score"])
        for i, r in enumerate(ordered):
            writer.writerow([f"{i}_{r.get('seed', 0)}", r.get("game"),
                             int(r.get("terminal", 0)),
                             float(r.get("rhae_score", 0.0))])


def _write_submission_parquet(path: Path, rows: Sequence[dict]) -> bool:
    """Testbed notebook row schema (cells 17/20): row_id/game_id/end_of_game/
    score. `score` is our RHAE value, documented as such - not the private
    competition's normalization. Returns False when the write is unavailable
    (no pandas, or pandas without pyarrow - the usual case on this host)."""
    ordered = sorted(rows, key=lambda r: (str(r.get("game")), int(r.get("seed", 0))))
    records = [
        {
            "row_id": f"{i}_{r.get('seed', 0)}",
            "game_id": r.get("game"),
            "end_of_game": int(r.get("terminal", 0)),
            "score": float(r.get("rhae_score", 0.0)),
        }
        for i, r in enumerate(ordered)
    ]
    try:
        import pandas as pd
        pd.DataFrame(records,
                     columns=["row_id", "game_id", "end_of_game", "score"]
                     ).to_parquet(path, index=False)
    except Exception:  # noqa: BLE001 - parquet is a convenience, not the ledger.
        # `import pandas` succeeds without pyarrow; the ImportError surfaces at
        # `to_parquet`, so the guard has to wrap the write, not just the import.
        return False
    return True


# ---------------------------------------------------------------------------
# Statistics (what turns rows into evidence)
# ---------------------------------------------------------------------------
def paired_bootstrap_ci(deltas: Sequence[float], n_boot: int = 10000,
                        seed: int = 0, alpha: float = 0.05) -> dict:
    """Bootstrap CI + sign probability for a paired per-game RHAE delta.

    NOT a p-value. It resamples the games actually observed and reports how
    often the resampled mean delta is <= 0. With n=25 games the interval is wide
    by construction - that width is the honest state of the evidence, and it is
    printed rather than rounded away.
    """
    d = np.asarray([float(x) for x in deltas], dtype=float)
    if d.size == 0:
        return {"n": 0, "note": "no paired games"}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, d.size, size=(int(n_boot), d.size))
    means = d[idx].mean(axis=1)
    lo, hi = np.percentile(means, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    return {
        "n": int(d.size),
        "mean_delta": round(float(d.mean()), 6),
        "median_delta": round(float(np.median(d)), 6),
        "ci_low": round(float(lo), 6),
        "ci_high": round(float(hi), 6),
        "p_boot_le_0": round(float((means <= 0).mean()), 4),
        "wins": int((d > 0).sum()),
        "losses": int((d < 0).sum()),
        "ties": int((d == 0).sum()),
    }


def summarize_policies(rows: Sequence[dict], reference: str = "random") -> dict:
    """Per-policy RHAE summary + paired deltas against `reference`.

    Pairing key is (game, seed) and only pairs present for BOTH policies enter a
    delta, so a partially failed sweep cannot silently inflate a comparison.
    """
    by_policy: dict[str, list[dict]] = {}
    for r in rows:
        by_policy.setdefault(str(r.get("policy")), []).append(r)

    summary: dict[str, Any] = {"reference_policy": reference,
                               "policies": {}, "paired": {}}
    for pol, rs in sorted(by_policy.items()):
        scores = np.asarray([float(r.get("rhae_score", 0.0)) for r in rs])
        levels = np.asarray([float(r.get("levels_completed", 0)) for r in rs])
        actions = np.asarray([float(r.get("actions_taken", 0)) for r in rs])
        budgets = np.asarray([float(r.get("steps_budget", 0)) for r in rs])
        summary["policies"][pol] = {
            "trials": len(rs),
            "games": len({r.get("game") for r in rs}),
            "mean_rhae": round(float(scores.mean()), 6) if scores.size else 0.0,
            "median_rhae": round(float(np.median(scores)), 6) if scores.size else 0.0,
            "max_rhae": round(float(scores.max()), 6) if scores.size else 0.0,
            "mean_levels": round(float(levels.mean()), 4) if levels.size else 0.0,
            "games_with_progress": int((levels > 0).sum()),
            # A WIN is the only unambiguous success. `terminal` also counts
            # GAME_OVER, and the games themselves call lose() when their own
            # per-level action allowance is exhausted (cd82: `_action_count >=
            # 100 -> lose()`), so a terminal run is NOT evidence of a solved
            # level and must never be counted as one.
            "wins": sum(1 for r in rs if str(r.get("final_state")) == "WIN"),
            "level_progress_runs": sum(1 for r in rs
                                       if float(r.get("levels_completed", 0)) > 0),
            "errors": sum(1 for r in rs if r.get("error")),
            # `terminated` + `budget_bound` are the environment's own accounting:
            # a game that ends a run below budget is enforcing its own per-level
            # action allowance, so the grant was never the binding constraint.
            "terminated": sum(1 for r in rs if r.get("terminal")),
            # ended below the granted budget => the environment stopped it, so
            # the grant was never the binding constraint.
            "ended_below_budget": int((actions < budgets).sum()),
            "mean_actions": round(float(actions.mean()), 2) if actions.size else 0.0,
            "mean_budget": round(float(budgets.mean()), 2) if budgets.size else 0.0,
        }

    ref = {(str(r.get("game")), int(r.get("seed", 0))): r
           for r in by_policy.get(reference, [])}
    if ref:
        for pol, rs in sorted(by_policy.items()):
            if pol == reference:
                continue
            deltas: list[float] = []
            for r in rs:
                base = ref.get((str(r.get("game")), int(r.get("seed", 0))))
                if base is None:
                    continue
                deltas.append(float(r.get("rhae_score", 0.0))
                              - float(base.get("rhae_score", 0.0)))
            summary["paired"][f"{pol}_vs_{reference}"] = paired_bootstrap_ci(deltas)
    return summary


def format_budget_table(plan: Iterable[tuple]) -> str:
    """Markdown rows for the (game -> human baseline -> budget) decision.

    Entries are `(game, policy, seed, budget, human_total, note)`.
    """
    seen: dict[str, tuple[int, str]] = {}
    for game, _policy, _seed, budget, human_total, note in plan:
        seen.setdefault(str(game), (human_total, f"{budget} ({note})"))
    lines = ["| Game | Human baseline | Actions granted |", "| --- | --- | --- |"]
    for game, (human, granted) in sorted(seen.items()):
        lines.append(f"| `{game}` | {human or 'n/a'} | {granted} |")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Planning
# ---------------------------------------------------------------------------
def build_plan(games: Sequence[str], policies: Sequence[str],
               seeds: Sequence[int], steps: int, baseline_fraction: float,
               level_cap: int = DEFAULT_LEVEL_ACTION_CAP
               ) -> tuple[list[tuple], dict[str, tuple[int, int, str]]]:
    """Expand games x policies x seeds into (game, policy, seed, budget, ...) rows.

    `reservoir` is pinned to the first seed on purpose: `run_game` seeds its own
    reservoir at 42, so extra seeds would re-buy the identical run. Stated in
    the report so a single-seed arms race cannot be mistaken for seed averaging.
    """
    entries: list[tuple] = []
    budget_map: dict[str, tuple[int, int, str]] = {}
    for game in games:
        budget, human, note = resolve_budget(game, steps, baseline_fraction,
                                            level_cap)
        budget_map[game] = (budget, human, note)
        for policy in policies:
            pol_seeds = [seeds[0]] if (policy == "reservoir" and seeds) else list(seeds)
            for seed in pol_seeds:
                entries.append((game, policy, int(seed), budget, human, note))
    return entries, budget_map


def parse_csv(value: str, cast=str) -> list[str]:
    return [cast(v.strip()) for v in str(value).split(",") if str(v).strip()]


def default_out_dir() -> Path:
    return PROJECT_DIR / "tmp" / "artifacts"


def make_run_tag(tag: str = "") -> str:
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%SZ")
    return tag or f"testbed_sweep_{ts}_v1"


# ---------------------------------------------------------------------------
# Reporting
# ---------------------------------------------------------------------------
def format_policy_table(summary: dict) -> str:
    lines = ["| Policy | Trials | Games | Mean RHAE | Median | Max | Mean levels "
             "| Level progress | Wins | Errors |",
             "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for pol, s in sorted(summary["policies"].items()):
        lines.append(
            f"| `{pol}` | {s['trials']} | {s['games']} | {s['mean_rhae']:.4f} | "
            f"{s['median_rhae']:.4f} | {s['max_rhae']:.4f} | {s['mean_levels']:.3f} | "
            f"{s['level_progress_runs']} | {s['wins']} | {s['errors']} |")
    return "\n".join(lines)


def format_paired_table(summary: dict) -> str:
    if not summary.get("paired"):
        return ("(no paired comparison: two policies must cover the same "
                "game+seed pairs)")
    lines = ["| Comparison | n | Mean delta | 95% CI | P(boot mean <= 0) | W/L/T |",
             "| --- | --- | --- | --- | --- | --- |"]
    for name, s in sorted(summary["paired"].items()):
        if not s.get("n"):
            lines.append(f"| `{name}` | 0 | - | - | - | - |")
            continue
        lines.append(
            f"| `{name}` | {s['n']} | {s['mean_delta']:+.4f} | "
            f"[{s['ci_low']:+.4f}, {s['ci_high']:+.4f}] | "
            f"{s['p_boot_le_0']:.4f} | {s['wins']}/{s['losses']}/{s['ties']} |")
    return "\n".join(lines)


def write_report_md(path: Path, config: dict, rows: Sequence[dict],
                    summary: dict, budget_table: str, run_tag: str) -> None:
    n_games = len({r.get("game") for r in rows})
    md = f"""# Kaggle-testbed loop on Modal - scored sweep ({run_tag})

Generated {config['generated_utc']}. Mode: `{config['mode']}`.

## What ran

The pulled testbed notebook's offline loop (`Arcade(OFFLINE)` -> `arc.make` ->
`env.step(GameAction...)`), headless, fanned out over **{n_games} games**:

- **games**: {config['games']}
- **policies**: {config['policies']}
- **seeds**: {config['seeds']}
- **action budget**: per level, `min(round(baseline_i x {config['baseline_fraction']}), \
{config['level_action_cap'] - 1})` summed over the game's levels, from each game's own \
`metadata.json` human baseline; floor `--steps={config['steps']}`.
  Two constraints, both from the environment: a 60-action run cannot clear level 1 of a \
game whose human baseline is 748 actions (`ar25`), and every game runs its OWN per-level \
action allowance, enforced by `lose()` once `arcengine`'s per-level `_action_count` \
reaches it (e.g. `cd82`'s `self.iewrsdwok = 100`, `vc33`'s empty `current_steps` display). \
Spending the full allowance is a loss, so budgets stop one action short of it.
- **scoring**: `arc_rhae.game_score` (RHAE parity with
  `arc_agi.scorecard.EnvironmentScoreCalculator`, verified 9/9 exact).

## Policy results

{format_policy_table(summary)}

## Paired deltas vs `{summary.get('reference_policy')}`

{format_paired_table(summary)}

## Action budgets

{budget_table}

## Reproduction

```bash
python3 modal_testbed_runner.py --dry-run                     # plan only, no cost
modal run modal_testbed_runner.py --policies {config['policies'].replace(' ', '')}
```

## Caveats (read before citing)

1. `score` in the parquet is our **RHAE** value, not the private competition's
   normalized score; the row schema follows the testbed notebook.
2. `P(boot mean <= 0)` is a bootstrap sign probability over n={n_games} games,
   **not a p-value**. The interval is wide because n is small.
3. `reservoir` records the requested seed (so it pairs with `random`/`testbed`),
   but `arc_reservoir_agent.run_game` seeds its own reservoir at 42 and takes
   no seed argument - the reservoir arm has no seed variance by construction
   (`internal_seed: 42` in the trial rows).
4. `testbed` vs `reservoir` isolates the agent stack (orphan escape, stuck
   reflexes, spectral scanner) over an identical reservoir policy; `testbed` vs
   `random` isolates the reservoir itself. Neither comparison is a forebrain
   (Qwen) result - that path lives in `modal_qwen_harness.py`.
"""
    path.write_text(md, encoding="utf-8")


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------
def _dump_plan(out: Path, tag: str, entries: Sequence[tuple],
               budget_map: dict) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    payload = {
        "run_tag": tag,
        "trials": [
            {"game": g, "policy": p, "seed": s, "budget": b,
             "human_baseline": h, "budget_note": n}
            for (g, p, s, b, h, n) in entries
        ],
        "budgets": {g: {"budget": b, "human_baseline": h, "note": n}
                    for g, (b, h, n) in budget_map.items()},
    }
    path = out / f"{tag}_plan.json"
    path.write_text(json.dumps(payload, indent=2))
    return path


def _app_is_running() -> bool:
    """True when we are already inside an app context (i.e. under `modal run`).

    `modal run`'s local entrypoint owns the app, and calling `app.run()` inside
    it raises `InvalidError("App is already running...")`. This mirrors the exact
    check Modal's own runner performs (`modal/runner.py` tests `app._running_app`)
    so the two can never disagree; `run_sweep(app_running=...)` overrides it.
    """
    return getattr(app, "_running_app", None) is not None


def _dispatch_to_modal(payload: list[tuple], app_running: bool = False
                       ) -> list[dict]:
    """Run the trials on Modal, from either entry path (docstring RUN section).

    `app_running=True` means the caller is already inside a Modal app context
    (a `local_entrypoint` under `modal run`), where `app.run()` would raise
    `InvalidError("App is already running...")`. The flag is passed explicitly by
    `modal_cli`, because Modal 1.x does not reliably expose the state before
    `app.run()` is entered (`app._running_app` was still unset at that point, so
    the check below is only a best-effort backstop).
    """
    if app_running or _app_is_running():
        return list(run_one.starmap(payload))
    with modal.enable_output():
        with app.run():
            return list(run_one.starmap(payload))


def _run_entries_locally(entries: Sequence[tuple], out: Path, tag: str,
                         use_budget: bool, steps: int, only_games: Sequence[str]
                         ) -> list[dict]:
    """Run trials in-process (no Modal). `use_budget=False` truncates to `steps`.

    Truncated runs are for plumbing verification only: they score near zero by
    construction, so they must never be cited as results.
    """
    rows: list[dict] = []
    arc = new_arcade()
    for (game, policy, seed, budget, _human, _note) in entries:
        if only_games and game not in set(only_games):
            continue
        used = int(budget) if use_budget else int(steps)
        trial_dir = out / "trials" / tag / policy / f"{game}_seed{seed}"
        summary = run_offline_trial(game, policy=policy, steps=used, seed=seed,
                                    trial_dir=trial_dir, arc=arc)
        rows.append(row_from_summary(summary, used))
        rhae = summary.get("rhae") or {}
        flag = f" ⚠️ {summary.get('error')}" if summary.get("error") else ""
        if summary.get("errors"):
            flag += f" ⚠️ {len(summary['errors'])} step errors"
        print(f"  [{policy:9s}] {game} seed={seed} "
              f"actions={summary.get('actions_taken')} "
              f"levels={summary.get('levels_completed')} "
              f"rhae={rhae.get('score_raw', '-')}{flag}")
    return rows


def run_sweep(games: str = "all", policies: str = "random,testbed",
              seeds: str = "0", steps: int = 60,
              baseline_fraction: float = DEFAULT_BASELINE_FRACTION,
              level_cap: int = DEFAULT_LEVEL_ACTION_CAP,
              dry_run: bool = False, local_smoke: bool = False,
              local_run: bool = False, out_dir: str = "", run_tag: str = "",
              reference: str = "random", write_parquet: bool = True,
              app_running: bool = False) -> int:
    out = Path(out_dir) if str(out_dir) else default_out_dir()
    tag = make_run_tag(run_tag)
    mode = ("dry-run" if dry_run else "local-smoke" if local_smoke
            else "local" if local_run else "modal")

    corpus = list_games()
    if not corpus:
        print(f"❌ no offline games found under {games_dir()} - check the mount")
        return 2
    wanted = corpus if str(games) in ("", "all") else parse_csv(games)
    unknown = [g for g in wanted if g not in set(corpus)]
    if unknown:
        print(f"⚠️  unknown games ignored: {', '.join(unknown)}")
    selected = [g for g in wanted if g in set(corpus)]
    if not selected:
        print("❌ no known games selected")
        return 2

    policies_list = parse_csv(policies) or ["testbed"]
    bad = [p for p in policies_list if p not in POLICIES]
    if bad:
        print(f"❌ unknown policies {bad}; choose from {list(POLICIES)}")
        return 2
    seed_list = parse_csv(seeds, int) or [0]

    entries, budget_map = build_plan(selected, policies_list, seed_list,
                                     int(steps), float(baseline_fraction),
                                     int(level_cap))
    budget_table = format_budget_table(entries)
    print(f"🧪 testbed sweep [{tag}] mode={mode}: {len(selected)} games x "
          f"{policies_list} x seeds={seed_list} -> {len(entries)} trials")
    print(budget_table)

    if dry_run:
        plan_path = _dump_plan(out, tag, entries, budget_map)
        print(f"\n--dry-run: nothing executed, no cost. Plan written to {plan_path}")
        return 0

    steps_used = int(steps) if int(steps) > 0 else 6
    if local_smoke:
        print(f"\n▶ local-smoke on {selected[0]} at {steps_used} actions "
              "(truncated plumbing check, NOT evidence)")
        rows = _run_entries_locally(entries, out, tag, use_budget=False,
                                    steps=steps_used, only_games=selected[:1])
    elif local_run:
        print("\n▶ local run at full baseline budgets (in-process, no Modal)")
        rows = _run_entries_locally(entries, out, tag, use_budget=True,
                                    steps=steps_used, only_games=[])
    else:
        print(f"\n▶ dispatching {len(entries)} trials to Modal "
              "(CPU only: this app never requests a GPU)")
        payload = [(g, p, b, s, tag) for (g, p, s, b, _h, _n) in entries]
        results = _dispatch_to_modal(payload, app_running=app_running)
        rows = [row_from_summary(s, budget_map[str(s.get("game"))][0])
                for s in results]

    summary = summarize_policies(rows, reference=reference)
    out.mkdir(parents=True, exist_ok=True)
    csv_path = out / f"{tag}_results.csv"
    json_path = out / f"{tag}_summary.json"
    md_path = out / f"{tag}_report.md"
    parquet_path = out / f"{tag}_submission.parquet"

    write_aggregates_csv(csv_path, rows)
    config = {
        "run_tag": tag,
        "mode": mode,
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "games": ",".join(selected),
        "policies": ",".join(policies_list),
        "seeds": ",".join(str(s) for s in seed_list),
        "steps": steps_used,
        "baseline_fraction": float(baseline_fraction),
        "level_action_cap": int(level_cap),
        "reference_policy": reference,
        "games_dir": str(games_dir()),
        "budgets": {g: {"budget": b, "human_baseline": h, "note": n}
                    for g, (b, h, n) in budget_map.items()},
    }
    json_path.write_text(json.dumps({**config, "summary": summary, "rows": rows},
                                    indent=2))
    write_report_md(md_path, config, rows, summary, budget_table, tag)
    parquet_ok = False
    if write_parquet:
        try:
            parquet_ok = _write_submission_parquet(parquet_path, rows)
        except Exception as exc:  # noqa: BLE001 - parquet is not the ledger
            print(f"⚠️  parquet write failed ({type(exc).__name__}: {exc})")

    print("\n=== policy summary ===")
    print(format_policy_table(summary))
    print("\n=== paired deltas ===")
    print(format_paired_table(summary))
    artifacts = f"{csv_path}\n             {json_path}\n             {md_path}"
    if parquet_ok:
        artifacts += f"\n             {parquet_path}"
    print(f"\n✅ artifacts: {artifacts}")
    if local_smoke:
        print("\n⚠️  local-smoke used a truncated budget: plumbing only, "
              "do not cite these scores.")
    return 0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--games", default="all",
                    help="'all' or comma-separated game stems (e.g. tn36,ls20)")
    ap.add_argument("--policies", default="random,testbed",
                    help=f"comma-separated subset of {list(POLICIES)}")
    ap.add_argument("--seeds", default="0",
                    help="comma-separated seeds (random/testbed only)")
    ap.add_argument("--steps", type=int, default=60,
                    help="action-budget FLOOR; baseline x fraction wins when larger")
    ap.add_argument("--baseline-fraction", type=float,
                    default=DEFAULT_BASELINE_FRACTION,
                    help="human-baseline fraction used as the per-level budget")
    ap.add_argument("--level-action-cap", dest="level_cap", type=int,
                    default=DEFAULT_LEVEL_ACTION_CAP,
                    help="observed per-level action allowance; budgets stop 1 short "
                         "of it because spending it is a guaranteed loss")
    ap.add_argument("--reference", default="random",
                    help="policy the paired deltas are computed against")
    ap.add_argument("--out-dir", default="",
                    help="artifact directory (default tmp/artifacts)")
    ap.add_argument("--run-tag", default="", help="artifact name prefix")
    ap.add_argument("--dry-run", action="store_true",
                    help="print the plan + budgets, call nothing")
    ap.add_argument("--local-smoke", action="store_true",
                    help="run one game briefly in-process (plumbing check)")
    ap.add_argument("--local", dest="local_run", action="store_true",
                    help="run the whole sweep in-process at full budgets")
    ap.add_argument("--no-parquet", dest="write_parquet", action="store_false",
                    help="skip the testbed-schema parquet")
    ap.set_defaults(write_parquet=True)
    return ap


def main(argv: Sequence[str] | None = None) -> int:
    return run_sweep(**vars(build_parser().parse_args(argv)))


@app.local_entrypoint()
def modal_cli(games: str = "all", policies: str = "random,testbed",
              seeds: str = "0", steps: int = 60,
              baseline_fraction: float = DEFAULT_BASELINE_FRACTION,
              level_cap: int = DEFAULT_LEVEL_ACTION_CAP,
              reference: str = "random", out_dir: str = "", run_tag: str = "",
              dry_run: bool = False, local_smoke: bool = False,
              local: bool = False) -> int:
    """`modal run modal_testbed_runner.py --policies random,testbed`"""
    # app_running=True: `modal run` already owns the app context, so run_sweep
    # must NOT call app.run() (Modal raises InvalidError otherwise).
    return run_sweep(games=games, policies=policies, seeds=seeds, steps=steps,
                     baseline_fraction=baseline_fraction, level_cap=level_cap,
                     reference=reference,
                     out_dir=out_dir, run_tag=run_tag, dry_run=dry_run,
                     local_smoke=local_smoke, local_run=local,
                     app_running=True)


if __name__ == "__main__":
    raise SystemExit(main())
