#!/usr/bin/env python3
"""arc_qwen_cli.py: interactive harness CLI -- put the forebrain's thinking on
the foreground of the game.

Renders, in the terminal and in real time, the exact loop the GPU harness
runs: somatic dashboard -> model turn (raw chatter + parsed tool call) ->
env transition (observed delta) -> beliefs ledger verdict + machine
correction -> next dashboard. It reuses modal_qwen_harness's
build_somatic_card / build_prompt / parse_hypothesis / resolve_action and the
same causal schemas, so the model receives byte-identical input to the
container run -- gaps (too-tight hold, dead card fields, ignored feedback)
become visible from the inside, not inferred from artifacts afterwards.

Backends:
  scripted  deterministic stand-in (CPU only, zero GPU cost)
  serve     deployed QwenServe endpoint (modal deploy arc_qwen_server.py)
  runner    deployed ArcQwenRunner GPU class (same as the harness app)

Run:
  python3 arc_qwen_cli.py --game tn36 --steps 8 --backend scripted
  python3 arc_qwen_cli.py --game tn36 --steps 20 --backend serve --interactive
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))

from arc_agi import Arcade, OperationMode
from arcengine import GameAction, GameState
from arc_spatial_orphans import (
    DOWN,
    LEFT,
    RIGHT,
    UP,
    extract_360_peripherals,
    find_spatial_orphans,
    frame_to_image,
    peripheral_energy,
)
from arc_beliefs import (
    HypothesisLedger,
    frame_layer_hashes,
    observed_delta,
    settled_grid,
    sha256_array,
    verdict_for,
)
from modal_qwen_harness import (
    CENTER,
    DEFAULT_MODEL,
    EXPLORATION_HOLD_CAP,
    FALLBACK_HOLD,
    HISTORY_WINDOW,
    MIN_BOARD_CHANGES,
    MIN_LEVEL_ACTIONS,
    PERIPHERAL_RADIUS,
    RES_DIM,
    RESET_ON_GAME_OVER,
    STUCK_THRESHOLD,
    board_as_text,
    brightest_cell,
    build_prompt,
    build_somatic_card,
    coerce_available_action,
    frame_grid,
    frame_to_drive,
    game_score,
    level_budget,
    load_game_meta,
    make_action_intent,
    make_effect_attribution,
    make_environment_transition,
    make_observation_ref,
    force_exploration_action,
    parse_hypothesis,
    phase_degree,
    phase_consonance,
    resolve_action,
    reservoir_update,
    top_probes,
)
try:
  from arc_reservoir_agent import ENV_DIR
except Exception:  # noqa: BLE001 -- CLI must run outside the repo too
  ENV_DIR = Path("/home/ai-conceptions/workspace/kaggle_arc_agi3/environment_files")
try:
  from reservoir_springboard import springboard_bundle
except Exception:  # noqa: BLE001
  springboard_bundle = None


# ---------------------------------------------------------------------------
# Forebrain backends -- respond(card) -> raw model text
# ---------------------------------------------------------------------------
class ScriptedForebrain:
  """Deterministic stand-in (same spirit as modal_qwen_preflight)."""

  def __init__(self, seed: int = 0, model_id: str = ""):
    self.rng = np.random.default_rng(seed)
    self._n = 0

  def respond(self, card: dict) -> str:
    self._n += 1
    actions = card["available_actions"]
    orphan = card["recommended_orphan_click"]
    probe = (card.get("candidate_probes") or [None])[0]
    x = y = None
    if 6 in actions and (probe is None or self._n % 3 == 0):
      x, y = orphan["x"], orphan["y"]
      reason = "orphan click: aim the coordinate tool at the detected change"
    elif 6 in actions and probe is not None:
      x, y = probe["x"], probe["y"]
      reason = f"probe salient unvisited cell (salience {probe.get('salience')})"
    if x is None:
      pool = [a for a in actions if a != 6] or [1]
      aid = int(self.rng.choice(pool))
      reason = "directional move (no coordinate tool advertised)"
      body = {"action": aid, "x": None, "y": None, "hold_steps": 2,
              "hypothesis_id": f"H{self._n}",
              "prediction": {"cells": [], "kind": "none"},
              "confidence": 0.5, "experience": "scripted probe",
              "reasoning": reason}
    else:
      body = {"action": 6, "x": x, "y": y, "hold_steps": 2,
              "hypothesis_id": f"H{self._n}",
              "prediction": {"cells": [[x, y]], "kind": "toggle"},
              "confidence": 0.5, "experience": "scripted probe",
              "reasoning": reason}
    return json.dumps(body)


class ServeForebrain:
  """Calls the deployed QwenServe endpoint (same 72B-AWQ + sampling params)."""

  def __init__(self, seed: int = 0, model_id: str = ""):
    import modal

    self._cls = modal.Cls.from_name("arc-qwen-server", "QwenServe")

  def respond(self, card: dict) -> str:
    return self._cls().generate.remote(build_prompt(card))


class RunnerForebrain:
  """Uses the harness ArcQwenRunner GPU class directly (same app as `modal run`)."""

  def __init__(self, seed: int = 0, model_id: str = DEFAULT_MODEL):
    from modal_qwen_harness import ArcQwenRunner, app as harness_app

    # .remote() needs an app-run context; a plain script opens it explicitly
    # and keeps it open for the CLI's lifetime.
    self._ctx = harness_app.run()
    self._ctx.__enter__()
    self._runner = ArcQwenRunner(model_id=model_id)

  def respond(self, card: dict) -> str:
    return self._runner.generate_raw.remote(build_prompt(card))


BACKENDS = {"scripted": ScriptedForebrain,
            "serve": ServeForebrain,
            "runner": RunnerForebrain}

# ---------------------------------------------------------------------------
# Terminal rendering
# ---------------------------------------------------------------------------
def render_dashboard(card: dict) -> None:
  sf = card.get("somatic_feedback", {})
  rs = card.get("reservoir_springboard") or {}
  orc = card.get("recommended_orphan_click", {})
  print(f"╭─ STEP {card.get('step')} ─ somatic dashboard "
        f"╴levels {card.get('levels_completed')}/{card.get('win_levels')} "
        f"state={card.get('state')}")
  print(f"│ tools       : {card.get('available_actions')}")
  print(f"│ somatic     : energy={sf.get('reservoir_energy')} "
        f"phase={card.get('atmr_31_degree')}/31 "
        f"agency_surprise={sf.get('agency_surprise')} "
        f"phase_velocity={sf.get('phase_velocity')} "
        f"stuck={sf.get('is_stuck')} board_changed={sf.get('board_changed')}")
  print(f"│ springboard : novelty={rs.get('novelty')} "
        f"retention={rs.get('retention')} "
        f"injected_alignment={rs.get('injected_alignment')} "
        f"novelty_change_corr={rs.get('novelty_change_correlation')}")
  print(f"│ orphan      : ({orc.get('x')},{orc.get('y')}) "
        f"src={orc.get('source')} score={orc.get('score')}")
  probes = card.get("candidate_probes") or []
  print("│ probes      : " + " ".join(
      f"({p['x']},{p['y']}@{p.get('salience')})" for p in probes[:4]))
  lm = card.get("last_move_effect") or {}
  print(f"│ last move   : changed={lm.get('changed')} "
        f"cells={lm.get('n_cells')} "
        f"near_click={lm.get('correlates_with_last_click')}")
  od = card.get("observed_delta") or {}
  print(f"│ settled Δ   : changed={od.get('changed')} cells={od.get('n_cells')} "
        f"click_dist=[{od.get('min_distance_from_click')},"
        f"{od.get('max_distance_from_click')}]")
  print(f"│ hold        : remaining={card.get('hold_remaining')}")
  bs = card.get("belief_state") or {}
  print(f"│ beliefs     : active={bs.get('active_hypotheses')} "
        f"falsified={bs.get('falsified_hypotheses')}")
  if card.get("belief_update"):
    print(f"│ ⚖ correction : {card.get('belief_update')}")
  print("╰" + "─" * 64)


def render_board(card: dict, side: int) -> None:
  """Print the hex board the model saw (card carries the 64-wide hex render)."""
  board = card.get("board")
  if not board:
    print("│ board: <unavailable>")
    return
  rows = str(board).splitlines()
  b = 64 // side if side < 64 else 1
  for row in rows[::b]:
    print("│   " + row[::b])


def render_model_turn(raw: str, parsed: dict) -> None:
  print("╭─ MODEL TURN (Qwen tool call) " + "─" * 38)
  print(f"│ 🧠 thinking : {parsed.get('reasoning', '')}")
  x, y = parsed.get("x"), parsed.get("y")
  tool = "ACTION6.click" if int(parsed.get("action", 0)) == 6 else \
      f"ACTION{parsed.get('action')}"
  args = f"{{x: {x}, y: {y}}}" if x is not None else "{}"
  print(f"│ 🔧 tool call: {tool} {args}  hold={parsed.get('hold_steps')} "
        f"conf={parsed.get('confidence')}")
  print(f"│   hypothesis: {parsed.get('hypothesis_id')}  "
        f"prediction={json.dumps(parsed.get('prediction'))}")
  if not parsed.get("parse_ok", True):
    print("│ ⚠️ parse fallback engaged (raw kept for audit)")
  print("╰" + "─" * 64)


def render_transition(t: dict) -> None:
  d = t["observed_delta"]
  print(f"╭─ ENV TRANSITION {t['transition_id']} "
        f"{t['pre_observation_id']}→{t['post_observation_id']} " + "─" * 18)
  print(f"│ event={t['event']} changed={d.get('changed')} "
        f"cells={d.get('n_cells')} "
        f"click_dist=[{d.get('min_distance_from_click')},"
        f"{d.get('max_distance_from_click')}]")
  for c in (d.get("cells") or [])[:5]:
    print(f"│   cell {c}")
  print("╰" + "─" * 64)


def render_ledger(status: str, verdict: str, correction: str,
                  ledger: HypothesisLedger) -> None:
  print("╭─ BELIEFS LEDGER " + "─" * 48)
  print(f"│ verdict={verdict}  verify={status}")
  if correction:
    print(f"│ ⚖ {correction}")
  st = ledger.state()
  print(f"│ active={st['active_hypotheses']} "
        f"falsified={st['falsified_hypotheses']}")
  print("╰" + "─" * 64)

# ---------------------------------------------------------------------------
# The loop (mirrors ArcQwenRunner.run_game with a live UI layer)
# ---------------------------------------------------------------------------
def run(args, forebrain) -> dict:
  rng = np.random.default_rng(args.seed)
  arcade = Arcade(operation_mode=OperationMode.OFFLINE,
                  environments_dir=str(ENV_DIR))
  env = arcade.make(args.game)
  if env is None:
    raise RuntimeError(f"cannot load game '{args.game}'")
  obs = env.reset()

  state = np.zeros(RES_DIM, dtype=np.float32)
  W_in = rng.standard_normal((RES_DIM, 4096)).astype(np.float32)
  W_in /= np.sqrt(4096)
  W_action = rng.standard_normal((RES_DIM, 8)).astype(np.float32) * 0.05
  ledger = HypothesisLedger()

  observation_refs, action_intents, env_transitions = [], [], []
  effect_attributions, hypotheses = [], []
  frame_history, state_history = [], []
  visited: set = set()
  heading_dir = UP
  prev_theta, prev_image, prev_grid = None, None, None
  prev_settled = None
  pre_obs = None
  last_intent = None
  prev_pre_obs_id = ""
  last_exec_acked = False
  tried_actions: set = set()   # every action id actually executed
  dead_streak = 0              # consecutive executed moves with NO board change
  issued_hyp = None
  last_delta, last_correction, event = {}, "", "move"
  last_click = None
  last_action_id = 0
  unreactive_steps = 0
  energy_hist: list = []
  phase_hist: list = []
  novelty_hist: list = []
  change_hist: list = []
  prev_state_vec = None
  top_set_prev = None

  first_id = int(obs.available_actions[0]) if obs.available_actions else 1
  current_action, current_data = GameAction.from_id(first_id), None
  active_hold = 0
  t = -1

  # --- Minimum-action / RHAE policy state (same rules as the GPU harness) ---
  game_meta = None
  if load_game_meta is not None:
    try:
      game_meta = load_game_meta(args.game)
    except Exception as exc:  # noqa: BLE001
      print(f"│ (no game metadata for {args.game}: {exc})")
  game_tags = list(getattr(game_meta, "tags", []) or [])
  if game_meta is not None:
    print(f"│ 📊 {game_meta.game_id}: {game_meta.n_levels} levels, human "
          f"baseline {game_meta.baseline_actions} ({game_meta.total_baseline} "
          f"actions total), tags={game_tags}")
  level_actions: list = []
  actions_this_level = 0
  changes_this_level = 0
  levels_done = 0
  resets_used = 0
  budget = level_budget(1, game_meta)
  print(f"│ ⏱️  level 1 floor: {budget['exploration_floor']} actions / "
        f"{MIN_BOARD_CHANGES} board changes (human baseline "
        f"{budget['human_baseline_actions']}); judgement stays locked until "
        f"both are met")

  for t in range(args.steps):
    pre_sha = sha256_array(settled_grid(obs.frame)) if obs.frame else ""
    pre_obs = make_observation_ref(t, obs, pre_sha, {})
    observation_refs.append(pre_obs)

    # 1. body update (frame drive + efference copy, richer reservoir dynamics)
    drive_vec = frame_to_drive(obs.frame)
    a_vec = np.zeros(8, dtype=np.float32)
    if 0 <= last_action_id < 8:
      a_vec[last_action_id] = 1.0
    drive = W_in @ drive_vec + 0.15 * (W_action @ a_vec)
    state = reservoir_update(state, drive)

    # 2. spatial + agency signals
    image = frame_to_image(obs.frame)
    frame_history.append(image)
    state_history.append(state.copy())
    if len(frame_history) > HISTORY_WINDOW:
      frame_history.pop(0)
      state_history.pop(0)
    theta = float(np.arctan2(state[1], state[0]))
    phase = phase_degree(state)
    energy = float(np.linalg.norm(state))
    phase_velocity = abs(theta - prev_theta) if prev_theta is not None else 0.0
    prev_theta = theta
    agency_surprise = (float(np.mean(np.abs(image - prev_image)))
                       if prev_image is not None else 0.0)
    board_changed = (bool(np.count_nonzero(np.abs(image - prev_image) > 1e-4))
                     if prev_image is not None else False)
    if board_changed:
      changes_this_level += 1
    change_hist.append(bool(board_changed))
    prev_image = image
    grid = frame_grid(obs.frame)
    last_move_effect = {"changed": False, "n_cells": 0, "cells": [],
                        "correlates_with_last_click": False}
    if prev_grid is not None:
      diff = np.argwhere(grid != prev_grid)
      if len(diff):
        cells = [[int(c), int(r), int(prev_grid[r, c]), int(grid[r, c])]
                 for r, c in diff[:40]]
        last_move_effect = {"changed": True, "n_cells": int(len(diff)),
                            "cells": cells,
                            "correlates_with_last_click": False}
    prev_grid = grid
    prev_injected = (state - prev_state_vec) if prev_state_vec is not None else None
    reservoir_bundle = None
    if springboard_bundle is not None:
      sb = springboard_bundle(state, prev_state_vec, prev_injected,
                              energy_hist, phase_hist, novelty_hist,
                              change_hist, top_set_prev)
      reservoir_bundle = sb["bundle"]
      novelty_hist.append(sb["novelty"])
      top_set_prev = sb["top_set"]
      prev_state_vec = state.copy()
    energy_hist.append(round(energy, 4))
    phase_hist.append(phase)

    # 2b. attribute the PREVIOUS execution to its settled transition
    if prev_settled is not None:
      last_delta = observed_delta(
          prev_settled, grid,
          click=(last_click.get("x"), last_click.get("y"))
          if (last_click and isinstance(last_click.get("x"), int)
              and isinstance(last_click.get("y"), int)) else None)
      verdict = verdict_for((issued_hyp or {}).get("prediction"), last_delta)
      status = ledger.verify((issued_hyp or {}).get("id", ""), verdict,
                             last_delta, t) if issued_hyp else "none"
      last_correction = ledger.correction(
          (issued_hyp or {}).get("id"), verdict, last_delta)
      issued_hyp = None  # consume: holds must not re-verify the same claim
      if last_intent is not None:
        trans = make_environment_transition(
            step=t - 1,
            pre_obs_id=prev_pre_obs_id or last_intent.pre_observation_id,
            post_obs_id=pre_obs.observation_id,
            action_id=last_intent.action_id,
            delta=last_delta, frames=frame_layer_hashes(obs.frame),
            settled_sha=sha256_array(grid), event=event)
        env_transitions.append(trans)
        if last_intent.status == "pending":
          last_intent.status = "executed"
        cause_class = "direct" if last_delta.get("changed") else "null"
        effect_attributions.append(make_effect_attribution(
            step=t - 1, action_id=last_intent.action_id,
            trans_id=trans.transition_id, delta=last_delta,
            cause_class=cause_class))
        if last_delta.get("changed"):
          dead_streak = 0
        else:
          dead_streak += 1
        render_transition(asdict(trans))
        render_ledger(status, verdict, last_correction, ledger)
      if hypotheses:
        hypotheses[-1]["board_changed_after"] = bool(board_changed)
        hypotheses[-1]["board_effect"] = last_move_effect
        print(f"│ ↳ outcome of last decision: changed={board_changed} "
              f"cells={last_move_effect.get('n_cells')} "
              f"levels={int(obs.levels_completed)}/{int(obs.win_levels)}")

    issued_hyp = None
    prev_settled = settled_grid(obs.frame)

    peripheral = peripheral_energy(extract_360_peripherals(
        image, brightest_cell(image), heading_dir, PERIPHERAL_RADIUS))
    orphan_target = find_spatial_orphans(frame_history, state_history)

    # 3. cognitive deliberation (forebrain wakes when the hold expires)
    if active_hold <= 0:
      card = build_somatic_card(
          args.game, t, phase, obs,
          reservoir_energy=energy,
          orphan_target=orphan_target,
          peripheral=peripheral,
          consonance=phase_consonance(phase),
          agency_surprise=agency_surprise,
          phase_velocity=phase_velocity,
          last_action=last_click,
          hold_remaining=active_hold,
          board_changed=board_changed,
          candidate_probes=top_probes(obs, visited),
          unreactive_steps=unreactive_steps,
          affordance="hold",
          spectral_agency=0.0,
          last_move_effect=last_move_effect,
          belief_state=ledger.state(),
          observed_delta=last_delta,
          belief_update=last_correction,
          tried_actions=sorted(tried_actions),
          budget=budget,
          game_tags=game_tags,
          actions_this_level=actions_this_level,
          changes_this_level=changes_this_level,
          dead_streak=dead_streak,
          reservoir_springboard=reservoir_bundle,
          reservoir_ablated=False)
      if args.board != "none":
        render_board(card, 32 if args.board == "32" else 64)
      render_dashboard(card)
      if args.show_prompt:
        prompt = build_prompt(card)
        print("╭─ PROMPT (exact bytes to the model) " + "─" * 24)
        print(prompt[:1800] + ("\n… [display truncated]"
                               if len(prompt) > 1800 else ""))
        print("╰" + "─" * 64)
      raw = forebrain.respond(card)
      parsed = parse_hypothesis(raw, obs.available_actions,
                                default_hold=args.hold)
      render_model_turn(raw, parsed)
      if args.interactive:
        cmd = input("│ [enter]=execute  r=<json override>  q=quit > ").strip()
        if cmd.lower() == "q":
          print("│ stopping by user request")
          break
        if cmd.startswith("r"):
          parsed = json.loads(input("decision json> "))
          parsed.setdefault("parse_ok", True)
      hid = str(parsed.get("hypothesis_id") or ledger.next_id())
      citation = ledger.cite(hid)
      if hid not in ledger.items:
        ledger.propose(hid, parsed.get("prediction"), t,
                       str(parsed.get("reasoning", "")))
      print(f"│ citation check: {citation} (hypothesis {hid})")
      issued_hyp = {"id": hid, "prediction": parsed.get("prediction"),
                    "experience": parsed.get("experience", "")}
      current_action, current_data, active_hold = resolve_action(
          parsed, obs.available_actions, orphan_target=orphan_target,
          max_hold=args.hold)
      # Anti-fixation enforcement (same rule as the GPU harness): during the
      # exploration phase a single dead move already forces a new class, and
      # the hold is capped so the agent keeps sampling new effects.
      exploring = (actions_this_level < budget["exploration_floor"]
                   or changes_this_level < MIN_BOARD_CHANGES)
      if exploring and active_hold > EXPLORATION_HOLD_CAP:
        print(f"│ ⏳ exploration phase: hold {active_hold} -> "
              f"{EXPLORATION_HOLD_CAP} (floor {actions_this_level}/"
              f"{budget['exploration_floor']}, changes {changes_this_level}/"
              f"{MIN_BOARD_CHANGES})")
        active_hold = EXPLORATION_HOLD_CAP
      if dead_streak >= (1 if exploring else 2):
        f_id, f_data = force_exploration_action(
            obs.available_actions, tried_actions, visited)
        if f_id is not None and (f_id != int(current_action.value)
                                 or f_data is not None):
          parsed["forced_by_harness"] = {
              "action": f_id, "data": f_data,
              "reason": (f"dead_streak={dead_streak}: repeated no-effect "
                         "moves; forcing untried action class"),
          }
          print(f"│ 🔧 harness override: dead_streak={dead_streak} -> "
                f"forcing ACTION{f_id} (untried class)")
          current_action = GameAction.from_id(f_id)
          current_data = f_data
          active_hold = 1
      intent = make_action_intent(
          step=t, action=int(current_action.value), data=current_data,
          hyp=issued_hyp, pre_obs_id=pre_obs.observation_id,
          hold=active_hold)
      action_intents.append(intent)
      last_intent = intent
      hypotheses.append({
          "step": t, "reasoning": parsed.get("reasoning", ""),
          "raw_response": raw, "hypothesis_id": hid,
          "citation": citation, "prediction": parsed.get("prediction"),
          "chosen": {"action": int(current_action.value),
                     "x": (current_data or {}).get("x"),
                     "y": (current_data or {}).get("y"),
                     "hold": int(active_hold)},
          "levels": int(obs.levels_completed),
      })
      unreactive_steps = 0
    else:
      if current_action.is_complex() and not board_changed:
        unreactive_steps += 1
      else:
        unreactive_steps = 0
      active_hold = (0 if unreactive_steps >= 2 else active_hold - 1)

    # 4. execute the move
    prev_pre_obs_id = pre_obs.observation_id if pre_obs else prev_pre_obs_id
    last_action_id = int(current_action.value)
    # Legality gate (same rule as the GPU harness): an action the game does not
    # advertise is ignored by the engine, so substitute a legal one.
    coerced_id, coerced_data = coerce_available_action(
        last_action_id, current_data, obs.available_actions)
    if coerced_id != last_action_id:
      print(f"│ 🚫 ACTION{last_action_id} not in {list(obs.available_actions)}"
            f" -> forced ACTION{coerced_id}")
      current_action = GameAction.from_id(coerced_id)
      current_data = coerced_data
      last_action_id = coerced_id
    elif coerced_data != current_data:
      current_data = coerced_data
    actions_this_level += 1
    tried_actions.add(last_action_id)
    last_click = ({"action": last_action_id,
                   "x": current_data.get("x"), "y": current_data.get("y")}
                  if current_data else {"action": last_action_id})
    if last_action_id in (UP, DOWN, LEFT, RIGHT):
      heading_dir = last_action_id
    if current_data:
      visited.add((int(current_data.get("x", CENTER)),
                   int(current_data.get("y", CENTER))))
    print(f"│ ▶ executing ACTION{last_action_id} "
          f"({last_click.get('x')},{last_click.get('y')}) "
          f"hold_remaining={active_hold}")

    next_obs = env.step(current_action, data=current_data)
    if next_obs is None:
      print(f"│ ⚠️ engine returned no frame at step {t}")
      last_exec_acked = False
      prev_pre_obs_id = pre_obs.observation_id if pre_obs else prev_pre_obs_id
      fb = int(obs.available_actions[0]) if obs.available_actions else 1
      current_action, current_data, active_hold = GameAction.from_id(fb), None, 0
      continue
    obs = next_obs
    last_exec_acked = True
    # Level bookkeeping: RHAE credits the actions spent on a CLEARED level.
    if int(obs.levels_completed) > levels_done:
      level_actions.append(actions_this_level)
      levels_done = int(obs.levels_completed)
      actions_this_level = 0
      changes_this_level = 0
      budget = level_budget(levels_done + 1, game_meta)
      cred = (game_score(game_meta, level_actions, len(level_actions))
              if (game_score is not None and game_meta is not None) else {})
      print(f"│ 🎯 LEVEL {levels_done} cleared in {level_actions[-1]} actions "
            f"(human baseline {budget['human_baseline_actions']} next)")
      if cred:
        print(f"│    RHAE so far: {cred['score']} / max {cred['max_possible']}")
    if int(obs.win_levels) > 0 and int(obs.levels_completed) >= int(obs.win_levels):
      event = "WIN"
      print(f"│ 🏆 all {obs.win_levels} levels complete at step {t}")
      break
    if obs.state.name == GameState.WIN.name:
      event = "WIN"
      print(f"│ 🏁 WIN at step {t}")
      break
    if obs.state.name == GameState.GAME_OVER.name and RESET_ON_GAME_OVER:
      # A death is not an exit: RESET and retry (quitting scores 0.0).
      resets_used += 1
      print(f"│ ☠️  GAME_OVER -> RESET and retry (#{resets_used})")
      reset_obs = env.step(GameAction.RESET)
      if reset_obs is None:
        break
      obs = reset_obs
      prev_settled, prev_grid, prev_image = None, None, None
      last_exec_acked = False
      active_hold = 0
      fb = int(obs.available_actions[0]) if obs.available_actions else 1
      current_action, current_data = GameAction.from_id(fb), None
    elif obs.state.name == GameState.GAME_OVER.name:
      event = "GAME_OVER"
      print(f"│ 🏁 GAME_OVER at step {t} (retry disabled)")
      break

  # 5. finalize the last causal link (same rule as the GPU harness)
  if (last_exec_acked and prev_settled is not None and obs.frame
      and last_intent is not None):
    final_grid = settled_grid(obs.frame)
    final_post = make_observation_ref(t + 1, obs, sha256_array(final_grid), {})
    observation_refs.append(final_post)
    final_delta = observed_delta(prev_settled, final_grid)
    final_trans = make_environment_transition(
        step=t,
        pre_obs_id=(pre_obs.observation_id if pre_obs
                    else last_intent.pre_observation_id),
        post_obs_id=final_post.observation_id,
        action_id=last_intent.action_id, delta=final_delta,
        frames=frame_layer_hashes(obs.frame),
        settled_sha=sha256_array(final_grid),
        event=(obs.state.name if obs.state.name in
               (GameState.WIN.name, GameState.GAME_OVER.name) else "move"))
    env_transitions.append(final_trans)
    if last_intent.status == "pending":
      last_intent.status = "executed"
    effect_attributions.append(make_effect_attribution(
        step=t, action_id=last_intent.action_id,
        trans_id=final_trans.transition_id, delta=final_delta,
        cause_class=("direct" if final_delta.get("changed") else "null")))
    render_transition(asdict(final_trans))

  rhae = (game_score(game_meta, level_actions, len(level_actions))
          if (game_score is not None and game_meta is not None) else None)
  if rhae:
    print(f"\n│ OFFICIAL SCORE (RHAE): {rhae['score']} "
          f"(max possible {rhae['max_possible']})")
    print(f"│   levels {rhae['levels_completed']}/{rhae['n_levels']}, "
          f"actions/level {rhae['level_actions']}, "
          f"human baselines {rhae['level_baselines']}")
    if rhae["score"] == 0.0:
      print("│   0.0 = no level credited; this is why the exploration floor "
            "exists (an uncompleted level cannot be rescued by efficiency).")
  return {
      "game": args.game, "backend": args.backend, "model": args.model,
      "final_state": obs.state.name,
      "levels_completed": int(obs.levels_completed),
      "steps_taken": t + 1,
      "rhae": rhae,
      "level_actions": level_actions,
      "actions_spent_current_level": actions_this_level,
      "board_changes_current_level": changes_this_level,
      "resets_used": resets_used,
      "game_tags": game_tags,
      "human_baselines": (list(game_meta.baseline_actions)
                          if game_meta is not None else []),
      "min_actions_policy": {
          "floor": MIN_LEVEL_ACTIONS,
          "min_board_changes": MIN_BOARD_CHANGES,
          "exploration_hold_cap": EXPLORATION_HOLD_CAP,
          "reset_on_game_over": RESET_ON_GAME_OVER,
      },
      "observation_refs": [asdict(o) for o in observation_refs],
      "action_intents": [asdict(a) for a in action_intents],
      "env_transitions": [asdict(x) for x in env_transitions],
      "effect_attributions": [asdict(e) for e in effect_attributions],
      "hypotheses": hypotheses,
      "ledger": ledger.state(),
  }


def main() -> None:
  ap = argparse.ArgumentParser(
      description="Interactive harness CLI: the forebrain's thinking on the "
                  "foreground of the game.")
  ap.add_argument("--game", default="tn36")
  ap.add_argument("--steps", type=int, default=12)
  ap.add_argument("--hold", type=int, default=4,
                  help="commitment hold (low = model turns often; default 4 "
                       "so the CLI shows frequent thinking)")
  ap.add_argument("--backend", default="scripted",
                  choices=["scripted", "serve", "runner"])
  ap.add_argument("--model", default=DEFAULT_MODEL)
  ap.add_argument("--seed", type=int, default=0)
  ap.add_argument("--interactive", action="store_true",
                  help="pause before each executed tool call")
  ap.add_argument("--show-prompt", action="store_true",
                  help="print the exact prompt bytes sent to the model")
  ap.add_argument("--board", default="32", choices=["none", "32", "64"])
  ap.add_argument("--out", default="")
  args = ap.parse_args()

  forebrain = BACKENDS[args.backend](seed=args.seed, model_id=args.model)
  print(f"🔌 backend={args.backend} model={args.model} game={args.game} "
        f"steps={args.steps} hold={args.hold}")

  result = run(args, forebrain)
  executed = [a for a in result["action_intents"] if a["status"] == "executed"]
  linked = {x["action_id"] for x in result["env_transitions"]}
  print("\n=== CAUSAL AUDIT ===")
  print(f"observations={len(result['observation_refs'])} "
        f"intents={len(result['action_intents'])} "
        f"executed={len(executed)} "
        f"transitions={len(result['env_transitions'])} "
        f"attributions={len(result['effect_attributions'])} "
        f"unlinked={len([a for a in executed if a['action_id'] not in linked])}")
  print(f"final={result['final_state']} "
        f"levels={result['levels_completed']} "
        f"falsified={result['ledger']['falsified_hypotheses']}")
  if args.out:
    Path(args.out).write_text(json.dumps(result, indent=2, default=str))
    print(f"💾 ledger written to {args.out}")


if __name__ == "__main__":
  main()




