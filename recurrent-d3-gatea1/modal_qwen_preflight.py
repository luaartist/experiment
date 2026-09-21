#!/usr/bin/env python3
"""modal_qwen_preflight.py: local (CPU-only) preflight for modal_qwen_harness.

Runs the *same* container-side loop as ArcQwenRunner.run_game -- offline Arcade
env, 729-d richer FadingMemoryReservoir (via reservoir_update + CARRY_BETA/LEAK_LAMBDA/INPUT_GAIN),
31-tone phase, somatic card, JSON hypothesis parse, commitment holds -- but with a
deterministic scripted "forebrain" instead of vLLM/Qwen. This catches env/API mismatches
before spending GPU time on Modal.

Mirrors the richer dynamics (tanh, independent leak/carry, efference) from harness.
Legacy CARRY/DRIVE_GAIN re-exported only for import compat.

Run:
  python3 modal_qwen_preflight.py --game tn36 --steps 8
"""

from __future__ import annotations

import argparse
import json

import numpy as np

from arc_agi import Arcade, OperationMode
from arcengine import GameAction, GameState

from modal_qwen_harness import (
    # Legacy names kept for compatibility (preflight used to import them directly)
    CARRY,
    DRIVE_GAIN,
    # Richer reservoir parameters + pure update (Task 4 mirror; torch-free)
    CARRY_BETA,
    LEAK_LAMBDA,
    INPUT_GAIN,
    EFFERENCE_GAIN,
    RES_DIM,
    FRAME_DIM,
    HISTORY_WINDOW,
    PERIPHERAL_RADIUS,
    STUCK_THRESHOLD,
    CENTER,
    brightest_cell,
    build_prompt,
    build_somatic_card,
    frame_grid,
    frame_to_drive,
    parse_hypothesis,
    phase_consonance,
    phase_degree,
    resolve_action,
    top_probes,
    reservoir_update,
)
from arc_spatial_orphans import (
    UP,
    extract_360_peripherals,
    find_spatial_orphans,
    frame_to_image,
    peripheral_energy,
)


def test_orphan_detector() -> None:
  """Deterministic unit test: a moving blob must outrank a static tile."""
  frames, states = [], []
  for i in range(6):
    img = np.zeros((64, 64), dtype=np.float32)
    img[20, 10 + 4 * i] = 1.0   # moving blob: temporal variance high
    img[50, 50] = 1.0            # static tile: variance zero -> never an orphan
    frames.append(img)
    states.append(np.full(RES_DIM, float(i), dtype=np.float32))
  orphan = find_spatial_orphans(frames, states)
  assert orphan is not None, "detector returned None for a moving blob"
  assert orphan.y == 20, f"expected row 20, got {orphan.y}"
  assert 10 <= orphan.x <= 30, f"expected blob column, got {orphan.x}"
  assert orphan.score > 1e-8
  print(f"  🎯 orphan detector: found blob at (x={orphan.x}, y={orphan.y}) "
        f"score={orphan.score:.4f}")


def scripted_forebrain(card: dict, step: int) -> str:
  """Deterministic stand-in for Qwen: exercises clicks, parse, and clamping.
  When somatic_feedback.is_stuck is true, occasionally pick a far-away coordinate
  or a directional action to break lock-in (refinement after richer reservoir baseline).
  """
  actions = card["available_actions"]
  sf = card.get("somatic_feedback", {})
  is_stuck = bool(sf.get("is_stuck", False))

  if 6 in actions:
    if step == 4:
      # deliberate out-of-range to exercise clamp
      x, y = 64 + step, -5
      reasoning = f"scripted out-of-range clamp probe at step {step}"
    elif is_stuck and (step % 3 != 0):
      # exploration when stuck: offset far from recommended orphan or pick directional
      rec = card["recommended_orphan_click"]
      # far offset (deterministic but different each time)
      x = (rec["x"] + 17 + (step * 3)) % 64
      y = (rec["y"] + 23) % 64
      reasoning = f"scripted STUCK exploration click (far offset) at step {step}"
    else:
      rec = card["recommended_orphan_click"]
      x, y = rec["x"], rec["y"]
      reasoning = f"scripted orphan click at step {step}"
    return json.dumps({
        "action": 6,
        "x": x,
        "y": y,
        "hold_steps": 2,
        "experience": f"probe click at step {step}: checking board refresh",
        "reasoning": reasoning,
    })

  # no coordinate action available, or we chose to probe directionally
  if is_stuck and len(actions) > 1:
    # prefer a non-recent directional when stuck
    action = actions[(step + 2) % len(actions)]
  else:
    action = actions[step % len(actions)]
  return json.dumps({
      "action": action,
      "x": None,
      "y": None,
      "hold_steps": 2,
      "reasoning": f"scripted directional probe at step {step} (stuck={is_stuck})",
  })


def run(game_id: str, steps: int, env_dir: str) -> dict:
  print(f"🧪 preflight: {game_id} for {steps} steps (env_dir={env_dir})")
  rng = np.random.default_rng(0)
  arcade = Arcade(
      operation_mode=OperationMode.OFFLINE, environments_dir=env_dir
  )
  print(f"🧪 discovered environments: {sorted(e.game_id for e in arcade.available_environments)[:6]} ...")

  env = arcade.make(game_id)
  if env is None:
    raise RuntimeError(f"could not load environment '{game_id}' from {env_dir}")
  obs = env.reset()
  assert obs is not None, "reset() returned None"

  state = np.zeros(RES_DIM, dtype=np.float32)
  W_in = rng.standard_normal((RES_DIM, FRAME_DIM)).astype(np.float32)
  W_in /= np.sqrt(FRAME_DIM)
  W_action = rng.standard_normal((RES_DIM, 8)).astype(np.float32) * 0.05

  first_id = int(obs.available_actions[0]) if obs.available_actions else 1
  current_action, current_data = GameAction.from_id(first_id), None
  active_hold = 0
  last_action_id = 0
  trial_log: list[dict] = []

  # Spatial-signal state, mirroring ArcQwenRunner.run_game exactly.
  # Now using richer reservoir_update (Task 4) for parity with harness.
  frame_history: list[np.ndarray] = []
  state_history: list[np.ndarray] = []
  heading_dir = UP
  prev_theta = None
  prev_image = None
  last_click: dict | None = None
  visited: set[tuple[int, int]] = set()
  unreactive_steps = 0
  prev_grid = None
  last_move_effect: dict = {}
  orphan_steps = 0

  for t in range(steps):
    drive_vec = frame_to_drive(obs.frame)
    assert drive_vec.shape == (FRAME_DIM,), drive_vec.shape
    a_vec = np.zeros(8, dtype=np.float32)
    if 0 <= last_action_id < 8:
      a_vec[last_action_id] = 1.0
    # Richer drive + update (matches harness Task 3): INPUT_GAIN on frame, reservoir_update for tanh/carry/leak
    drive = INPUT_GAIN * (W_in @ drive_vec) + EFFERENCE_GAIN * (W_action @ a_vec)
    state = reservoir_update(state, drive)  # uses CARRY_BETA/LEAK_LAMBDA/INPUT_GAIN (sidecar loaded)

    phase = phase_degree(state)
    energy = float(np.linalg.norm(state))
    assert 0 <= phase <= 30, phase

    # Spatial + agency signals (same math as the Modal container).
    image = frame_to_image(obs.frame)
    frame_history.append(image)
    state_history.append(state.copy())
    if len(frame_history) > HISTORY_WINDOW:
      frame_history.pop(0)
      state_history.pop(0)
    theta = float(np.arctan2(state[1], state[0]))
    phase_velocity = abs(theta - prev_theta) if prev_theta is not None else 0.0
    prev_theta = theta
    agency_surprise = (
        float(np.mean(np.abs(image - prev_image)))
        if prev_image is not None else 0.0
    )
    board_changed = (
        bool(np.count_nonzero(np.abs(image - prev_image) > 1e-4))
        if prev_image is not None else False
    )
    prev_image = image
    # Mappable per-click effect (mirror of the harness loop).
    grid = frame_grid(obs.frame)
    last_move_effect = {"changed": False, "n_cells": 0, "cells": [],
                         "correlates_with_last_click": False}
    if prev_grid is not None:
      diff = np.argwhere(grid != prev_grid)
      if len(diff):
        lc = last_click or {}
        cx, cy = lc.get("x"), lc.get("y")
        near = (isinstance(cx, int) and isinstance(cy, int)
                and any(abs(int(c) - cx) <= 4 and abs(int(r) - cy) <= 4
                        for r, c in diff))
        last_move_effect = {
            "changed": True,
            "n_cells": int(len(diff)),
            "cells": [[int(c), int(r), int(prev_grid[r, c]), int(grid[r, c])]
                      for r, c in diff[:40]],
            "correlates_with_last_click": bool(near),
        }
    prev_grid = grid
    consonance = phase_consonance(phase)
    peripheral = peripheral_energy(
        extract_360_peripherals(
            image, brightest_cell(image), heading_dir, PERIPHERAL_RADIUS
        )
    )
    orphan_target = find_spatial_orphans(frame_history, state_history)
    if orphan_target is not None:
      orphan_steps += 1

    if active_hold <= 0:
      card = build_somatic_card(
          game_id, t, phase, obs,
          reservoir_energy=energy,
          orphan_target=orphan_target,
          peripheral=peripheral,
          consonance=consonance,
          agency_surprise=agency_surprise,
          phase_velocity=phase_velocity,
          last_action=last_click,
          hold_remaining=active_hold,
          board_changed=board_changed,
          candidate_probes=top_probes(obs, visited),
          unreactive_steps=unreactive_steps,
          last_move_effect=last_move_effect,
      )
      prompt = build_prompt(card)
      assert "<|im_start|>assistant" in prompt
      assert len(prompt) < 22000, (
          f"prompt too large for max_model_len=8192: {len(prompt)} chars"
      )
      rec = card["recommended_orphan_click"]
      assert set(rec) >= {"x", "y", "score", "source"}, rec
      assert 0 <= rec["x"] <= 63 and 0 <= rec["y"] <= 63, rec
      assert set(card["peripheral_cues"]) == {
          "front_cue", "rear_cue", "left_cue", "right_cue",
      }, card["peripheral_cues"]
      assert {"consonance", "agency_surprise", "phase_velocity",
              "is_stuck", "board_changed", "unreactive_steps"} <= set(card["somatic_feedback"])
      assert isinstance(card["candidate_probes"], list), card["candidate_probes"]
      parsed = parse_hypothesis(scripted_forebrain(card, t), obs.available_actions)
      assert parsed["parse_ok"], parsed
      current_action, current_data, active_hold = resolve_action(
          parsed, obs.available_actions, orphan_target=orphan_target
      )
      unreactive_steps = 0
    else:
      if current_action.is_complex() and not board_changed:
        unreactive_steps += 1
      else:
        unreactive_steps = 0
      if unreactive_steps >= 2:
        active_hold = 0
      else:
        active_hold -= 1

    last_action_id = int(current_action.value)
    last_click = (
        {"action": last_action_id,
         "x": current_data.get("x"), "y": current_data.get("y")}
        if current_data else {"action": last_action_id}
    )
    if current_data:
      visited.add((int(current_data.get("x", CENTER)),
                   int(current_data.get("y", CENTER))))
    trial_log.append({
        "step": t,
        "action": last_action_id,
        "data": current_data,
        "atmr_31_degree": phase,
        "reservoir_energy": round(energy, 4),
        "levels_completed": int(obs.levels_completed),
        "hold_remaining": active_hold,
        "orphan_click": (
            {"x": int(orphan_target.x), "y": int(orphan_target.y)}
            if orphan_target is not None else None
        ),
        "agency_surprise": round(float(agency_surprise), 4),
        "phase_velocity": round(float(phase_velocity), 5),
        "board_changed": bool(board_changed),
        "unreactive_steps": int(unreactive_steps),
        "visited_size": len(visited),
    })

    next_obs = env.step(current_action, data=current_data)
    if next_obs is None:
      trial_log[-1]["engine_error"] = True
      print(f"  ⚠️ step {t}: engine returned no frame")
      fallback_id = int(obs.available_actions[0]) if obs.available_actions else 1
      current_action, current_data, active_hold = (
          GameAction.from_id(fallback_id), None, 0,
      )
      continue

    obs = next_obs
    assert len(obs.frame) > 0, "frame layers missing after step"
    if obs.state.name in (GameState.WIN.name, GameState.GAME_OVER.name):
      print(f"  🏁 step {t}: {obs.state.name}")
      break

  return {
      "game": game_id,
      "model": "scripted-preflight",
      "final_state": obs.state.name,
      "levels_completed": int(obs.levels_completed),
      "win_levels": int(obs.win_levels),
      "steps_taken": len(trial_log),
      "trial_log": trial_log,
  }


def main() -> None:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument("--game", default="tn36")
  parser.add_argument("--steps", type=int, default=8)
  parser.add_argument(
      "--env-dir",
      default="/home/ai-conceptions/workspace/kaggle_arc_agi3/environment_files",
  )
  parser.add_argument("--out", default="")
  args = parser.parse_args()

  print("🧪 unit: spatial orphan detector (moving blob must be found)")
  test_orphan_detector()

  result = run(args.game, args.steps, args.env_dir)
  print("\n=== PREFLIGHT RESULT ===")
  print(json.dumps(result, indent=2))
  if args.out:
    from pathlib import Path

    Path(args.out).write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"💾 written to {args.out}")
  print("\n✅ PREFLIGHT OK -- container-side loop, spatial card, orphan "
        "targeting, JSON parse all valid")


if __name__ == "__main__":
  main()
