"""modal_qwen_harness.py: End-to-End ARC Agent with GPU-Accelerated Qwen Forebrain on Modal.

Runs on an A10G/A100 GPU:
- Ingress + 729-D Richer FadingMemoryReservoir (CARRY_BETA/LEAK_LAMBDA/INPUT_GAIN + tanh + efference)
  (production-aligned with arc_reservoir_agent.py + modal_d3_recurrent_loop.py)
- 31-Tone ATMR Consonance + 360° Peripherals
- vLLM Qwen2.5-7B-Instruct Forebrain
- 17-Step Commitment Holds

Legacy CARRY/DRIVE_GAIN kept only for preflight import compatibility.
Pure helpers (reservoir_update etc.) are torch-free for CPU preflight.
"""

import json
import os
import sys
from pathlib import Path

import modal
import numpy as np

# Persistent code volume mount point (arc-project-code, mounted by the Modal
# apps below). Locally /root/lib does not exist and this is a harmless no-op.
sys.path.insert(0, "/root/lib")

from arc_spatial_orphans import (
    DOWN,
    LEFT,
    RIGHT,
    UP,
    OrphanTarget,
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

app = modal.App("arc-agi3-qwen-agent")

# Local offline game files (mounted into the container at startup, not baked in)
ENV_LOCAL = Path(
    "/home/ai-conceptions/workspace/kaggle_arc_agi3/environment_files"
)

# Local prebuilt wheels for the ARC toolkit
WHEELS_DIR = Path("/home/ai-conceptions/workspace/kaggle_arc_agi3/arc_agi_3_wheels")
ARCENGINE_WHEEL = "arcengine-0.9.3-py3-none-any.whl"
ARCAGI_WHEEL = "arc_agi-0.9.8-py3-none-any.whl"

# Persistent HuggingFace cache volume so Qwen weights are only downloaded once
hf_cache = modal.Volume.from_name("arc-qwen-hf-cache", create_if_missing=True)
# Persistent code volume: the project's import closure, synced by
# `modal run arc_code_volume.py`. Mounted at /root/lib by all apps below.
code_vol = modal.Volume.from_name("arc-project-code", create_if_missing=True)

# Define high-speed remote cloud environment.
# NOTE: Modal requires `add_local_*` calls to come LAST. Build-time steps
# (`pip_install`, `run_commands`) must run before them, or the local files need
# `copy=True`. The wheels are copied in (copy=True) so `pip install` can see
# them; the game directory is added last so it is mounted on container startup.
image = (
    modal.Image.debian_slim(python_version="3.12")  # arcengine/arc_agi need >=3.12
    .pip_install(
        "vllm>=0.6.0",
        "torch>=2.2.0",
        "numpy>=1.24.0",
        "pydantic>=2.10.0",
        "flask>=3.1.0",
        "python-dotenv",
        "pillow",
        "matplotlib",
    )
    .env({
        # Persistent caches: everything lands on the mounted volume so cold
        # starts never re-download weights nor re-compile kernels.
        "HF_HOME": "/root/.cache/huggingface",
        "VLLM_CACHE_ROOT": "/root/.cache/huggingface/vllm",
        "TRITON_CACHE_DIR": "/root/.cache/huggingface/triton",
        "TORCHINDUCTOR_CACHE_DIR": "/root/.cache/huggingface/torchinductor",
        "FLASHINFER_CACHE_DIR": "/root/.cache/huggingface/flashinfer",
        # debian_slim has no nvcc, so FlashInfer's JIT sampler cannot build;
        # fall back to vLLM's native torch sampler.
        "VLLM_USE_FLASHINFER_SAMPLER": "0",
    })
    .add_local_file(
        str(WHEELS_DIR / ARCENGINE_WHEEL),
        f"/tmp/wheels/{ARCENGINE_WHEEL}",
        copy=True,
    )
    .add_local_file(
        str(WHEELS_DIR / ARCAGI_WHEEL),
        f"/tmp/wheels/{ARCAGI_WHEEL}",
        copy=True,
    )
    .run_commands(
        f"pip install /tmp/wheels/{ARCENGINE_WHEEL} /tmp/wheels/{ARCAGI_WHEEL}"
    )
    .add_local_dir(ENV_LOCAL, "/root/games")
    .add_local_file(str(Path(__file__).parent / "arc_spatial_orphans.py"), "/root/arc_spatial_orphans.py")
    .add_local_file(str(Path(__file__).parent / "arc_reservoir_agent.py"), "/root/arc_reservoir_agent.py")  # for richer reservoir class
    # NOTE: modal_qwen_harness.py itself is NOT baked into the image -- it lives
    # on the arc-project-code volume (mounted at /root/lib; keep that path
    # EMPTY in the image or Modal refuses the volume mount). Sync with:
    # modal run arc_code_volume.py
)


# ---------------------------------------------------------------------------
# Pure helpers (no torch / no vLLM) -- also importable for local preflight
# ---------------------------------------------------------------------------

RES_DIM = 729          # leaky reservoir width (architectural invariant)
FRAME_DIM = 4096       # drive width: 64x64 int8 game grid

# --- Richer reservoir parameters (production-aligned; see arc_reservoir_agent.py + modal_d3_recurrent_loop.py) ---
# Legacy CARRY/DRIVE_GAIN kept (with original values) for preflight import compatibility:
#   from modal_qwen_harness import CARRY, DRIVE_GAIN  (used in modal_qwen_preflight.py)
CARRY = 0.92           # legacy pole / leak factor (kept for backward compat; richer uses CARRY_BETA)
DRIVE_GAIN = 0.08      # legacy input gain (kept for backward compat; richer uses INPUT_GAIN)
CARRY_BETA   = 0.35    # recurrent carry (production default; was CARRY=0.92 in simple form)
LEAK_LAMBDA  = 0.35    # independent leak (new; decouples dissipation from recurrent coupling)
INPUT_GAIN   = 0.60    # drive gain (production default; was DRIVE_GAIN=0.08)
EFFERENCE_GAIN = 0.15  # efference copy gain (unchanged)

# Optional: load/override from active_reservoir_params.json if present (sidecar for sweeps)
try:
    import json as _json
    from pathlib import Path as _Path
    _cfg_path = _Path(__file__).parent / "active_reservoir_params.json"
    if _cfg_path.exists():
        _cfg = _json.loads(_cfg_path.read_text(encoding="utf-8"))
        if "CARRY_BETA" in _cfg:
            CARRY_BETA = float(_cfg["CARRY_BETA"])
        if "LEAK_LAMBDA" in _cfg:
            LEAK_LAMBDA = float(_cfg["LEAK_LAMBDA"])
        if "INPUT_GAIN" in _cfg:
            INPUT_GAIN = float(_cfg["INPUT_GAIN"])
        # EFFERENCE_GAIN not in sidecar; keep module default
except Exception:
    pass  # silent fallback to hardcoded defaults; preflight must not break

ATMR_TONES = 31        # 31-tone consonance ladder (degrees 0..30)
DEFAULT_HOLD = 17      # commitment hold length for deliberate moves
FALLBACK_HOLD = 5      # hold used when the forebrain response is unusable
GRID_LIMIT = 63        # arcengine ComplexAction clamps x/y to 0..63
CENTER = 32            # geometric centre -- last-resort click when no orphan found
STUCK_THRESHOLD = 0.001  # lowered for richer reservoir (CARRY_BETA/LEAK dynamics damp phase faster than legacy)
HISTORY_WINDOW = 30    # frames/states kept for spatial orphan detection
PERIPHERAL_RADIUS = 4  # egocentric 360-degree retina radius
BOARD_SIDE = 64        # lossless 64x64 board; A100 gives the 8k context to hold it
DEFAULT_GPU = "A100-80GB"  # 14B bf16 (~28 GiB weights) + 8192 ctx needs 80 GB
DEFAULT_MODEL = "Qwen/Qwen2.5-14B-Instruct"

# ---------------------------------------------------------------------------
# Richer reservoir primitives (pure NumPy, torch-free) -- importable by preflight
# Implements the production formulation from arc_reservoir_agent.py + modal_d3_recurrent_loop.py
# Task 2 per PLAN_RICHER_RESERVOIR_QWEN_INTEGRATION.md
# ---------------------------------------------------------------------------

def reservoir_update(x_prev, mesh_out, input_vec=None,
                     carry_beta=CARRY_BETA,
                     input_gain=INPUT_GAIN,
                     leak_lambda=LEAK_LAMBDA):
    """
    Unified Leaky Reservoir (numpy-only).
    Decouples dissipation (leak_lambda) from recurrent coupling (carry_beta).
    Matches modal_d3_recurrent_loop:136 and adapted for tanh per arc_reservoir_agent:82.
    In this harness, 'mesh_out' is the precomputed drive (W_in@frame + efference term).
    """
    driven = mesh_out + carry_beta * x_prev
    if input_vec is not None:
        driven = driven + input_gain * input_vec
    # tanh nonlinearity for bounded, structured state (as in FadingMemoryReservoir.step)
    act = np.tanh(driven.astype(np.float64)).astype(np.float32)
    x_next = (1.0 - leak_lambda) * x_prev + leak_lambda * act
    return x_next


def apply_reservoir_norm(x, mode="rms_only", target_rms=2.35):
    """
    Soft dynamic-range guard (numpy-only mirror of modal_d3 version).
    'rms_only' prevents explosion while keeping directional variance.
    """
    if mode == "unnormalized":
        return x
    elif mode == "rms_only":
        current_rms = np.sqrt(np.mean(x ** 2) + 1e-8)
        return x * (target_rms / (current_rms + 1e-8))
    else:  # standard_norm
        mean = np.mean(x)
        std = np.std(x) + 1e-8
        return (x - mean) / std


def compute_fading_memory_diagnostics(trajectory_history, input_history=None):
    """
    Lag-1 cosine + proxy memory capacity (numpy-only).
    Used to quantify fading memory; optional surface in somatic card / trial_log.
    """
    diagnostics = {}
    n = len(trajectory_history)
    if n < 2:
        return diagnostics
    # Lag-1 trajectory persistence (cosine)
    lag1 = []
    for t in range(1, n):
        a = trajectory_history[t].astype(np.float64)
        b = trajectory_history[t-1].astype(np.float64)
        denom = (np.linalg.norm(a) * np.linalg.norm(b) + 1e-8)
        c = float(np.dot(a, b) / denom)
        lag1.append(c)
    diagnostics["lag1_cosine_mean"] = float(np.mean(lag1)) if lag1 else 0.0
    # Proxy memory capacity (correlate current state with past drives; lags 1-4)
    # If no separate input_history provided, fall back to using trajectory itself as proxy.
    ih = input_history if (input_history is not None and len(input_history) >= n) else trajectory_history
    for lag in [1, 2, 3, 4]:
        if n > lag and len(ih) >= n:
            scores = []
            for t in range(lag, n):
                u_past = ih[t - lag].astype(np.float64)
                x_now = trajectory_history[t].astype(np.float64)
                denom = (np.linalg.norm(x_now) * np.linalg.norm(u_past) + 1e-8)
                scores.append(abs(float(np.dot(x_now, u_past) / denom)))
            diagnostics[f"memory_capacity_lag_{lag}"] = float(np.mean(scores)) if scores else 0.0
    return diagnostics


# GPU selection for the @app.cls decorator.
# Override at the shell with:  MODAL_GPU=A100 modal run modal_qwen_harness.py ...
# Valid values: A10G (default, good for 7B), A100, L4, L40S, H100, etc.
GPU_KIND = os.environ.get("MODAL_GPU", DEFAULT_GPU)


def frame_to_drive(frame, dim: int = FRAME_DIM) -> np.ndarray:
  """Collapse FrameDataRaw layers into a fixed-width float drive.

  Mirrors arc_reservoir_agent.frame_to_drive: max over layers, normalized by
  the frame maximum, then padded/trimmed to ``dim`` (64x64 = 4096). This is the
  repo convention -- ``FrameDataRaw.frame`` is a *list* of ndarrays, so it must
  never be flattened directly.
  """
  if not frame:
    return np.zeros(dim, dtype=np.float32)
  img = np.asarray(frame[0], dtype=np.float32)
  for layer in frame[1:]:
    img = np.maximum(img, np.asarray(layer, dtype=np.float32))
  maximum = float(img.max()) if img.size else 0.0
  if maximum > 0.0:
    img = img / maximum
  flat = img.reshape(-1).astype(np.float32)
  if flat.size < dim:
    flat = np.pad(flat, (0, dim - flat.size))
  return flat[:dim]


def phase_degree(state: np.ndarray, tones: int = ATMR_TONES) -> int:
  """Proprioceptive phase: arctan2 of two reservoir nodes -> 31-tone ladder."""
  theta = float(np.arctan2(state[1], state[0]))
  return int(tones * (theta % (2 * np.pi)) / (2 * np.pi))


def clamp_grid(value, default: int = 32) -> int:
  """Clamp a model-supplied coordinate into 0..63 (ComplexAction bound)."""
  try:
    coord = int(value)
  except (TypeError, ValueError):
    return default
  return max(0, min(GRID_LIMIT, coord))


def phase_consonance(phase: int, tones: int = ATMR_TONES) -> float:
  """Consonance proxy on the 31-tone ladder: 1.0 at tone 0, ~0 at the tritone.

  Pure function of the phase degree so the forebrain card stays cheap; the full
  BandTuner lives in arc_reservoir_agent.py's richer stack.
  """
  return 1.0 - min(int(phase), tones - int(phase)) / (tones / 2.0)


def brightest_cell(image: np.ndarray) -> tuple[int, int]:
  """Body focus for the egocentric 360-degree retina: brightest cell as (x, y)."""
  if image.size == 0:
    return (CENTER, CENTER)
  row, col = np.unravel_index(int(np.argmax(image)), image.shape)
  return (int(col), int(row))


def top_probes(obs, visited: set, k: int = 5) -> list[dict]:
  """Brightest not-yet-clicked cells, brightest first: concrete click aims.

  The forebrain needs a coordinate to click even when the temporal orphan
  detector has no history (first move) or the board is static. This ranks the
  frame's salient cells by brightness, skipping anything already clicked, and
  falls back to a coarse grid sweep when nothing salient is left unvisited.
  """
  image = frame_to_image(obs.frame)
  flat = image.reshape(-1)
  order = np.argsort(-flat)
  probes: list[dict] = []
  for idx in order:
    salience = float(flat[idx])
    if salience <= 1e-6:
      break  # order is descending; the rest are background
    x, y = int(idx % 64), int(idx // 64)
    if (x, y) in visited:
      continue
    probes.append({"x": x, "y": y, "salience": round(salience, 4)})
    if len(probes) >= k:
      return probes
  for y in range(3, 64, 10):
    for x in range(3, 64, 10):
      if (x, y) not in visited:
        probes.append({"x": x, "y": y, "salience": 0.0})
        if len(probes) >= k:
          return probes
  return probes


def frame_grid(frame) -> np.ndarray:
  """Collapsed 64x64 int grid (layer max): the raw board cell values."""
  if not frame:
    return np.zeros((64, 64), dtype=np.int64)
  grid = np.asarray(frame[0], dtype=np.int64)
  for layer in frame[1:]:
    grid = np.maximum(grid, np.asarray(layer, dtype=np.int64))
  if grid.ndim == 3:
    grid = grid.max(axis=2)
  return grid.reshape(64, 64)


def board_as_text(frame, side: int = BOARD_SIDE) -> str:
  """Hex render of the game frame: one char per cell, rows top->bottom.

  ``side`` sets output resolution (64 = lossless; 32/16 = block-max downsample).
  0 = empty/background, 1-f = tile values. This is the model's *visual field*.
  """
  if not frame:
    return ""
  grid = np.asarray(frame[0], dtype=np.int64)
  for layer in frame[1:]:
    grid = np.maximum(grid, np.asarray(layer, dtype=np.int64))
  if grid.ndim == 3:
    grid = grid.max(axis=2)
  grid = grid.reshape(64, 64)
  if side and side < 64:
    b = 64 // side
    grid = grid[: side * b, : side * b].reshape(side, b, side, b).max(axis=(1, 3))
  grid = np.clip(grid, 0, 15)
  hexmap = "0123456789abcdef"
  return "\n".join("".join(hexmap[int(v)] for v in row) for row in grid)


def build_somatic_card(
    game_id: str,
    step: int,
    phase: int,
    obs,
    reservoir_energy: float | None = None,
    orphans: list | None = None,
    *,
    orphan_target: "OrphanTarget | None" = None,
    peripheral: dict | None = None,
    consonance: float = 0.0,
    agency_surprise: float = 0.0,
    phase_velocity: float = 0.0,
    last_action: dict | None = None,
    hold_remaining: int = 0,
    board_changed: bool = False,
    candidate_probes: list | None = None,
    unreactive_steps: int = 0,
    affordance: str = "hold",
    spectral_agency: float = 0.0,
    last_move_effect: dict | None = None,
    belief_state: dict | None = None,
    observed_delta: dict | None = None,
    belief_update: str = "",
) -> dict:
  """Somatic card: interoceptive + *spatial* snapshot handed to the forebrain.

  The first trials showed the failure mode of a card without coordinates: the
  model defaulted to the geometric centre (32, 32). The card now carries the
  highest-scoring spatial orphan (temporal variance high, correlation with the
  reservoir attractor low), the 360-degree egocentric peripheral energies
  around the body's focus, and the agency/consonance residuals that say
  whether the last deliberate move changed anything.
  """
  card = {
      "game": game_id,
      "step": step,
      "atmr_31_degree": phase,
      "available_actions": [int(a) for a in obs.available_actions],
      "levels_completed": int(obs.levels_completed),
      "win_levels": int(obs.win_levels),
      "state": obs.state.name,
      "frame_layers": len(obs.frame),
      # The actual board, lossless. The forebrain's primary visual field:
      # 0 = empty, 1-f = tile values, rows top->bottom.
      "board": board_as_text(obs.frame, side=BOARD_SIDE),
      # Spatial targeting: where to aim the next coordinate click.
      "recommended_orphan_click": {
          "x": int(orphan_target.x) if orphan_target is not None else CENTER,
          "y": int(orphan_target.y) if orphan_target is not None else CENTER,
          "score": (round(float(orphan_target.score), 4)
                    if orphan_target is not None else 0.0),
          "source": ("spatial_orphan" if orphan_target is not None
                     else "grid_center_fallback"),
      },
      "peripheral_cues": {
          name: round(float(value), 4)
          for name, value in (peripheral or {}).items()
      },
      "somatic_feedback": {
          "reservoir_energy": (round(float(reservoir_energy), 4)
                               if reservoir_energy is not None else 0.0),
          "consonance": round(float(consonance), 4),
          "agency_surprise": round(float(agency_surprise), 4),
          "phase_velocity": round(float(phase_velocity), 5),
          "is_stuck": bool(step > 10 and phase_velocity < STUCK_THRESHOLD),
          "board_changed": bool(board_changed),
          "unreactive_steps": int(unreactive_steps),
          "affordance": affordance,
          "spectral_agency": round(float(spectral_agency), 4),
      },
      "candidate_probes": list(candidate_probes or []),
      # Mappable effect of the previous move: which cells changed, and whether
      # the change correlates with the click coordinates.
      "last_move_effect": dict(last_move_effect or {}),
      # Settled-transition attribution + falsifiable causal-belief state.
      "observed_delta": dict(observed_delta or {}),
      "belief_state": dict(belief_state or {}),
      "belief_update": belief_update,
      "last_action": dict(last_action or {}),
      "hold_remaining": int(hold_remaining),
      # tn36-style games advertise only NOOP while coordinate clicks still work.
      "coordinate_click_note": (
          "ACTION6 is a coordinate click; aim it at 'recommended_orphan_click'."
          if 6 in [int(a) for a in obs.available_actions]
          else "No coordinate click in this game; use the listed directional actions."
      ),
  }
  if reservoir_energy is not None:
    card["reservoir_energy"] = round(float(reservoir_energy), 4)
  if orphans:
    card["peripheral_orphans"] = list(orphans)
  return card


def build_prompt(card: dict) -> str:
  """Qwen chat prompt: strict JSON action contract + somatic card."""
  system = (
      "You are the cognitive forebrain of an embodied ARC-AGI-3 agent.\n"
      "The 'board' field is your visual field: a square grid of hex chars, one "
      "per cell (0 = empty, 1-f = tile values), rows top to bottom. READ it to "
      "find the puzzle objects and where to click.\n"
      "Choose an action from available_actions. When 6 is listed it is a "
      "coordinate click (x,y in 0..63); the other actions are directional "
      "moves.\n"
      "Aim coordinate clicks at 'recommended_orphan_click' when its 'source' "
      "is 'spatial_orphan' (a real, detected board change). When 'source' is "
      "'grid_center_fallback' or 'somatic_feedback.board_changed' is false, do "
      "NOT click the board centre -- click the first entry in "
      "'candidate_probes' instead (brightest unvisited cells).\n"
      "Never repeat a coordinate you already clicked (see 'last_action'); if "
      "'somatic_feedback.board_changed' stayed false, move to the next "
      "'candidate_probes' entry next deliberation.\n"
      "Use 'peripheral_cues' (front/rear/left/right energy) to avoid walls "
      "when moving, and treat 'somatic_feedback.is_stuck' as a signal to try "
      "a fundamentally different action.\n"
      "Causal protocol: every move must cite a hypothesis. Include in your "
      "JSON: \"hypothesis_id\" (the next unused id, e.g. H3), \"prediction\" "
      "as {\"cells\": [[x, y], ...], \"kind\": \"toggle|appear|disappear|move|"
      "none\"}, and \"confidence\" in 0..1.\n"
      "After each of your moves, 'observed_delta' reports the settled "
      "transition (changed cells [x, y, old, new, distance]) and "
      "'belief_update' tells you machine-verified verdicts. NEVER cite a "
      "hypothesis listed in 'belief_state.falsified_hypotheses'; if your last "
      "prediction was contradicted, propose the next id and update your model "
      "of the game.\n"
      "Respond ONLY with a JSON object:\n"
      '{"action": <int>, "x": <int or null>, "y": <int or null>, '
      '"hold_steps": 17, "hypothesis_id": "<id>", '
      '"prediction": {"cells": [[x, y]], "kind": "toggle"}, '
      '"confidence": 0.5, "experience": "<what changed / did it correlate>", '
      '"reasoning": "<string>"}'
  )
  return (
      f"<|im_start|>system\n{system}\n<|im_end|>\n"
      f"<|im_start|>user\n{json.dumps(card, sort_keys=True)}\n<|im_end|>\n"
      "<|im_start|>assistant\n"
  )


def parse_hypothesis(
    raw_resp: str, available_actions, default_hold: int = DEFAULT_HOLD
) -> dict:
  """Parse the forebrain response; always return a usable action dict."""
  actions = [int(a) for a in available_actions] or [1]
  fallback = {
      "action": actions[0],
      "x": 32,
      "y": 32,
      "hold_steps": FALLBACK_HOLD,
      "reasoning": "fallback: unparsable response",
      "parse_ok": False,
  }
  if not raw_resp:
    return fallback
  clean = raw_resp.replace("```json", "").replace("```", "").strip()
  start, end = clean.find("{"), clean.rfind("}")
  if start == -1 or end <= start:
    return fallback
  try:
    parsed = json.loads(clean[start : end + 1])
  except Exception:
    return fallback
  if not isinstance(parsed, dict):
    return fallback
  parsed["parse_ok"] = True
  parsed.setdefault("hold_steps", default_hold)
  return parsed


def resolve_action(
    parsed: dict, available_actions, orphan_target=None, max_hold: int = 64
) -> tuple:
  """Map a parsed hypothesis onto (GameAction, action data, hold length).

  On an unusable parse, an aimed orphan click beats a wasted NOOP: if a
  spatial orphan target exists, click it instead of idling.
  """
  from arcengine import GameAction

  actions = [int(a) for a in available_actions] or [1]
  if not parsed.get("parse_ok") and orphan_target is not None:
    return (
        GameAction.ACTION6,
        {"x": clamp_grid(orphan_target.x), "y": clamp_grid(orphan_target.y)},
        FALLBACK_HOLD,
    )
  try:
    action_id = int(parsed.get("action", actions[0]))
  except (TypeError, ValueError):
    action_id = actions[0]
  if action_id not in actions:
    action_id = actions[0]

  action = GameAction.from_id(action_id)
  data = None
  if action.is_complex():
    data = {"x": clamp_grid(parsed.get("x")), "y": clamp_grid(parsed.get("y"))}

  try:
    hold = int(parsed.get("hold_steps", DEFAULT_HOLD))
  except (TypeError, ValueError):
    hold = DEFAULT_HOLD
  return action, data, max(1, min(hold, max_hold))


def summarize_deliberations(result: dict, max_entries: int = 40) -> str:
  """Compact text digest of a run's deliberations for the QoS feedback call.

  Thoughts + choices + outcomes, no boards (keeps the feedback prompt small).
  Pure function, safe for preflight import.
  """
  lines = [
      f"game={result.get('game')} steps={result.get('steps_taken')} "
      f"levels={result.get('levels_completed')}/{result.get('win_levels')} "
      f"deliberations={result.get('deliberations')} "
      f"parse_failures={result.get('parse_failures')}",
  ]
  for h in result.get("hypotheses", [])[:max_entries]:
    lines.append(
        f"step {h.get('step')}: chose {h.get('chosen')} | "
        f"board_changed={h.get('board_changed_after')} | "
        f"thoughts: {str(h.get('reasoning', ''))[:220]}"
    )
  return "\n".join(lines)


# Shared QoS feedback contract (used by both ArcQwenRunner and QwenServe so
# the notebook and the harness get identical feedback behavior).
_FEEDBACK_SYSTEM = (
    "You are the forebrain of an embodied ARC-AGI-3 agent. You just played "
    "a session through a somatic card (board, phases, orphan targets, "
    "peripheral cues, candidate probes). Give honest engineering feedback "
    "on that interface so it can be improved.\n"
    "Respond ONLY with a JSON object:\n"
    '{"clarity_1_10": <int>, "confusing": ["..."], "helpful": ["..."], '
    '"suggestions": ["..."], "request_extra_warmup_steps": <int>, '
    '"ready": <bool>}'
)


def _feedback_prompt(transcript: str) -> str:
  return (
      f"<|im_start|>system\n{_FEEDBACK_SYSTEM}\n<|im_end|>\n"
      f"<|im_start|>user\n{transcript}\n<|im_end|>\n"
      "<|im_start|>assistant\n"
  )


def write_kaggle_submission(result: dict, output_path) -> None:
  """Competition-format `submission.jsonl` for one trial.

  Superset of the reservoir-agent convention (`{"game", "actions_taken",
  "levels_completed"}` per line) plus the full per-step action trace.
  Both agent paths converge on this single writer.
  """
  trial_log = result.get("trial_log", [])
  actions = []
  for step in trial_log:
    entry = {"action_id": step.get("action")}
    if step.get("data"):
      entry["data"] = step["data"]
    actions.append(entry)
  record = {
      "game": result.get("game"),
      "actions_taken": len(trial_log),
      "levels_completed": (trial_log[-1].get("levels_completed", 0)
                           if trial_log else 0),
      "win_levels": result.get("win_levels", 0),
      "final_state": result.get("final_state"),
      "model": result.get("model"),
      "actions": actions,
  }
  from pathlib import Path as P

  p = P(output_path)
  p.parent.mkdir(parents=True, exist_ok=True)
  with open(p, "a", encoding="utf-8") as f:
    f.write(json.dumps(record) + "\n")


_CHANGE_WORDS = ("changed", "opened", "moved", "triggered", "activated",
                 "flipped", "advanced")
_CONF_WORDS = ("confident", "certain", "sure", "clear")


def write_divergence_log(result: dict, output_path) -> int:
  """The 'is it deceiving itself' diff: stated thoughts vs measured outcomes.

  Flags every deliberation where the reasoning/experience text claims a change
  but the board did not change, or the BandTuner affordance says retract while
  the text sounds confident. Returns the divergence count; writes JSON.
  """
  divergences = []
  for h in result.get("hypotheses", []):
    text = f"{h.get('reasoning', '')} {h.get('experience', '')}".lower()
    if (any(w in text for w in _CHANGE_WORDS)
            and h.get("board_changed_after") is False):
      divergences.append({
          "step": h.get("step"),
          "type": "claimed_change_no_effect",
          "chosen": h.get("chosen"),
          "thoughts": str(h.get("reasoning", ""))[:300],
      })
    affordance = (h.get("card_seen", {})
                    .get("somatic_feedback", {}).get("affordance"))
    if affordance == "retract_query" and any(w in text for w in _CONF_WORDS):
      divergences.append({
          "step": h.get("step"),
          "type": "retract_while_confident",
          "chosen": h.get("chosen"),
          "thoughts": str(h.get("reasoning", ""))[:300],
      })
  from pathlib import Path as P

  p = P(output_path)
  p.parent.mkdir(parents=True, exist_ok=True)
  p.write_text(json.dumps(divergences, indent=2), encoding="utf-8")
  return len(divergences)


@app.cls(
    image=image,
    gpu=GPU_KIND,  # A10G (default) for 7B/8B bf16; set MODAL_GPU=A100 (or L40S/H100) for larger
    timeout=1200,
    startup_timeout=900,  # weight load + kernel warmup on a cold volume
    volumes={"/root/.cache/huggingface": hf_cache, "/root/lib": code_vol},
)
class ArcQwenRunner:

  # Per-container parameter: different models spin up their own GPU container,
  # which keeps model-comparison runs isolated while sharing the same image.
  model_id: str = modal.parameter(default=DEFAULT_MODEL)

  @modal.enter()
  def setup(self):
    from vllm import LLM, SamplingParams

    print(f"🚀 [Modal Cloud] Initializing vLLM with {self.model_id}...")
    self.llm = LLM(
        model=self.model_id,
        max_model_len=8192,  # full 4043-token board + card + output headroom
        gpu_memory_utilization=0.80,
        enforce_eager=True,  # skip CUDA-graph capture: faster, safer startup
    )
    self.sampling_params = SamplingParams(
        temperature=0.2,
        top_p=0.9,
        max_tokens=256,
        stop=["<|im_end|>"],
    )
    print("✅ [Modal Cloud] Forebrain ready on GPU.")

  @modal.method()
  def run_game(self, game_id: str = "tn36", steps: int = 20,
               hold_len: int = DEFAULT_HOLD, forebrain: str = "qwen",
               seed: int = 0) -> dict:
    from arc_agi import Arcade, OperationMode
    from arcengine import GameAction, GameState

    print(f"🎮 [Modal Cloud] {self.model_id} playing {game_id} ({steps} steps)...")
    rng = np.random.default_rng(seed)
    arcade = Arcade(
        operation_mode=OperationMode.OFFLINE, environments_dir="/root/games"
    )
    env = arcade.make(game_id)
    if env is None:
      raise RuntimeError(
          f"Arcade could not load local environment '{game_id}' from /root/games"
      )
    obs = env.reset()
    if obs is None:
      raise RuntimeError(f"Environment '{game_id}' returned no initial frame")

    # Fast 729-d leaky reservoir (fixed seed -> comparable across models)
    # Now using richer FadingMemoryReservoir dynamics via pure helpers (Task 3).
    # W_in / W_action construction unchanged for reproducibility (seed=0).
    # drive applies INPUT_GAIN to frame component + efference; update uses reservoir_update.
    state = np.zeros(RES_DIM, dtype=np.float32)
    W_in = rng.standard_normal((RES_DIM, FRAME_DIM)).astype(np.float32)
    W_in /= np.sqrt(FRAME_DIM)
    W_action = rng.standard_normal((RES_DIM, 8)).astype(np.float32) * 0.05

    first_id = int(obs.available_actions[0]) if obs.available_actions else 1
    current_action, current_data = GameAction.from_id(first_id), None
    active_hold = 0
    last_action_id = 0

    hypotheses: list[dict] = []
    trial_log: list[dict] = []

    # Spatial-signal state: frame/state history feeds orphan detection, the
    # heading orients the 360-degree retina, prev_* feeds velocity + agency.
    frame_history: list[np.ndarray] = []
    state_history: list[np.ndarray] = []
    heading_dir = UP
    prev_theta = None
    prev_image = None
    prev_grid = None
    last_move_effect: dict = {}
    last_click: dict | None = None
    # Causal-belief state: falsifiable hypotheses + settled-transition ledger.
    ledger = HypothesisLedger()
    prev_settled = None
    pre_action_sha = ""
    issued_hyp: dict | None = None
    last_delta: dict = {}
    last_correction = ""
    visited: set[tuple[int, int]] = set()
    unreactive_steps = 0

    # Richer reservoir-computing stack (modules live on the arc-project-code
    # volume / repo dir; graceful fallback if unavailable):
    # - BandTuner: real 31-tone consonance + affordance (vs phase proxy)
    # - AgencySpectralScanner: efference-copy self-model agency (vs frame delta)
    try:
      from arc_band import BandTuner
      tuner = BandTuner(tones=ATMR_TONES)
    except Exception as exc:  # noqa: BLE001 - fallback must never kill a run
      print(f"  (BandTuner unavailable -> phase proxy; {type(exc).__name__})")
      tuner = None
    try:
      from arc_spectral_agency import AgencySpectralScanner
      scanner = AgencySpectralScanner(
          state_dim=RES_DIM, action_dim=8, p_pole=0.92, seed=42
      )
    except Exception as exc:  # noqa: BLE001
      print(f"  (AgencySpectralScanner unavailable -> 0.0; {type(exc).__name__})")
      scanner = None

    for t in range(steps):
      # 1. Physical body update (frame drive + efference copy)
      # Richer path: INPUT_GAIN on frame drive term; reservoir_update does carry/tanh/leak.
      drive_vec = frame_to_drive(obs.frame)
      a_vec = np.zeros(8, dtype=np.float32)
      if 0 <= last_action_id < 8:
        a_vec[last_action_id] = 1.0
      drive = INPUT_GAIN * (W_in @ drive_vec) + EFFERENCE_GAIN * (W_action @ a_vec)
      state = reservoir_update(state, drive)  # richer: CARRY_BETA, tanh, LEAK_LAMBDA (from sidecar if present)

      # 2. Proprioception: 31-tone phase + reservoir energy
      phase = phase_degree(state)
      energy = float(np.linalg.norm(state))

      # 2b. Spatial + agency signals: orphan target, 360-degree peripherals,
      # phase velocity, and whether the last deliberate move changed anything.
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
      # Mappable per-click effect: exactly which cells the previous move
      # changed (x, y, old, new) and whether the change sits near the click.
      grid = frame_grid(obs.frame)
      last_move_effect = {"changed": False, "n_cells": 0, "cells": [],
                           "correlates_with_last_click": False}
      if prev_grid is not None:
        diff = np.argwhere(grid != prev_grid)
        if len(diff):
          cells = [[int(c), int(r), int(prev_grid[r, c]), int(grid[r, c])]
                   for r, c in diff[:40]]
          lc = last_click or {}
          cx, cy = lc.get("x"), lc.get("y")
          near = (
              isinstance(cx, int) and isinstance(cy, int)
              and any(abs(int(c) - cx) <= 4 and abs(int(r) - cy) <= 4
                      for r, c in diff)
          )
          last_move_effect = {
              "changed": True,
              "n_cells": int(len(diff)),
              "cells": cells,
              "correlates_with_last_click": bool(near),
          }
      prev_grid = grid
      # Action-to-transition ledger: attribute the PREVIOUS move's effect to
      # its settled transition (all returned frames hashed; delta measured
      # from the pre-action frame to the settled frame, distance recorded,
      # never required -- nonlocal effects are data, not violations).
      if prev_settled is not None:
        last_delta = observed_delta(
            prev_settled, grid,
            click=(last_click.get("x"), last_click.get("y"))
            if (last_click and isinstance(last_click.get("x"), int)
                and isinstance(last_click.get("y"), int)) else None,
        )
        verdict = verdict_for(
            (issued_hyp or {}).get("prediction"), last_delta
        )
        status = ledger.verify(
            (issued_hyp or {}).get("id", ""), verdict, last_delta, t
        ) if issued_hyp else "none"
        last_correction = ledger.correction(
            (issued_hyp or {}).get("id"), verdict, last_delta
        )
        if trial_log and "transition" not in trial_log[-1]:
          prev_levels = trial_log[-1].get("levels_completed", 0)
          if int(obs.levels_completed) > prev_levels:
            event = "WON_LEVEL"
          elif obs.state.name == "GAME_OVER":
            event = "GAME_OVER"
          elif obs.state.name == "WIN":
            event = "WIN"
          else:
            event = "move"
          trial_log[-1]["transition"] = {
              "step": trial_log[-1].get("step"),
              "pre_frame_sha256": pre_action_sha,
              "agent_intent": {
                  "hypothesis_id": (issued_hyp or {}).get("id"),
                  "prediction": (issued_hyp or {}).get("prediction"),
                  "claimed_experience": (issued_hyp or {}).get("experience"),
              },
              "requested_action": {
                  "type": trial_log[-1].get("action"),
                  "x": last_click.get("x") if last_click else None,
                  "y": last_click.get("y") if last_click else None,
              },
              "transition_frames": frame_layer_hashes(obs.frame),
              "settled_frame_sha256": sha256_array(grid),
              "observed_delta": last_delta,
              "prediction_verdict": verdict,
              "verify_status": status,
              "event": event,
          }
          trial_log[-1]["event"] = event
      issued_hyp = None
      prev_settled = settled_grid(obs.frame)
      # Outcome backfill for the previous deliberation (its move just landed):
      # this is what makes thoughts reviewable against their consequences.
      if hypotheses and "board_changed_after" not in hypotheses[-1]:
        hypotheses[-1]["board_changed_after"] = bool(board_changed)
        hypotheses[-1]["agency_surprise_after"] = round(float(agency_surprise), 4)
        hypotheses[-1]["board_effect"] = last_move_effect
        print(f"    ↳ outcome: board_changed={bool(board_changed)} "
              f"cells={last_move_effect.get('n_cells', 0)} "
              f"near_click={last_move_effect.get('correlates_with_last_click', False)} "
              f"agency={round(float(agency_surprise), 4)} "
              f"levels={int(obs.levels_completed)}/{int(obs.win_levels)}")
      if tuner is not None:
        tune_out = tuner.tune(theta)
        consonance = float(tune_out["consonance"])
        affordance = str(tune_out.get("affordance", "hold"))
      else:
        consonance = phase_consonance(phase)
        affordance = "hold"
      if scanner is not None:
        spectral_agency = float(
            scanner.record_transition_and_evaluate(state, last_action_id)[0]
        )
      else:
        spectral_agency = 0.0
      peripheral = peripheral_energy(
          extract_360_peripherals(
              image, brightest_cell(image), heading_dir, PERIPHERAL_RADIUS
          )
      )
      orphan_target = find_spatial_orphans(frame_history, state_history)

      # 3. Cognitive deliberation: forebrain wakes when the hold expires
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
            affordance=affordance,
            spectral_agency=spectral_agency,
            last_move_effect=last_move_effect,
            belief_state=ledger.state(),
            observed_delta=last_delta,
            belief_update=last_correction,
        )
        if self.forebrain == "random":
          # Seeded random baseline: legal action, hypothesis registered the
          # same way, so it is comparable under the identical budget.
          aid = int(rng.choice(list(obs.available_actions) or [1]))
          act_r = GameAction.from_id(aid)
          data_r = ({"x": int(rng.integers(0, 64)),
                     "y": int(rng.integers(0, 64))}
                    if act_r.is_complex() else None)
          hid = ledger.next_id()
          prediction = ({"cells": [[data_r["x"], data_r["y"]]],
                         "kind": "toggle"} if data_r
                        else {"cells": [], "kind": "none"})
          raw_resp = json.dumps({
              "action": aid, "x": data_r["x"] if data_r else None,
              "y": data_r["y"] if data_r else None, "hold_steps": 1,
              "hypothesis_id": hid, "prediction": prediction,
              "confidence": 0.5, "experience": "random baseline probe",
              "reasoning": "random baseline (seeded)", "parse_ok": True,
          })
          parsed = json.loads(raw_resp)
        else:
          outputs = self.llm.generate([build_prompt(card)], self.sampling_params)
          raw_resp = outputs[0].outputs[0].text.strip()
          parsed = parse_hypothesis(
              raw_resp, obs.available_actions, default_hold=hold_len
          )
        hid = str(parsed.get("hypothesis_id") or ledger.next_id())
        citation_status = ledger.cite(hid)
        if hid not in ledger.items:
          ledger.propose(hid, parsed.get("prediction"), t,
                         str(parsed.get("reasoning", "")))
        current_action, current_data, active_hold = resolve_action(
            parsed, obs.available_actions, orphan_target=orphan_target,
            max_hold=hold_len,
        )
        issued_hyp = {"id": hid, "prediction": parsed.get("prediction"),
                      "experience": parsed.get("experience", "")}
        # Full deliberation transcript: everything the forebrain saw, thought,
        # and chose. Stored in the ledger for after-the-fact review; the
        # thoughts + choice are also streamed live below (Ctrl-C stops the run).
        parsed.update({
            "step": t,
            "atmr_31_degree": phase,
            "raw_response": raw_resp,   # full, untruncated
            "reasoning": str(parsed.get("reasoning", "")),
            "hypothesis_id": hid,
            "citation": citation_status,
            "chosen": {
                "action": int(current_action.value),
                "x": (current_data or {}).get("x"),
                "y": (current_data or {}).get("y"),
                "hold": int(active_hold),
            },
            "card_seen": card,          # incl. the full board it looked at
        })
        hypotheses.append(parsed)
        unreactive_steps = 0
        print(f"\n  ⚡ DELIBERATION {len(hypotheses)} (step {t}): "
              f"chose {parsed['chosen']}")
        print(f"    🧠 thoughts: {parsed['reasoning'][:600]}")
      else:
        # Holding. Early wake-up: if a click keeps landing on a dead tile,
        # stop burning the hold budget and let the forebrain re-target.
        if current_action.is_complex() and not board_changed:
          unreactive_steps += 1
        else:
          unreactive_steps = 0
        if unreactive_steps >= 2:
          active_hold = 0  # re-deliberate next step
        else:
          active_hold -= 1

      # 4. Execute the move (step() returns None on engine failure)
      pre_action_sha = sha256_array(prev_settled) if prev_settled is not None else ""
      last_action_id = int(current_action.value)
      last_click = (
          {"action": last_action_id,
           "x": current_data.get("x"), "y": current_data.get("y")}
          if current_data else {"action": last_action_id}
      )
      if last_action_id in (UP, DOWN, LEFT, RIGHT):
        heading_dir = last_action_id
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
              {"x": int(orphan_target.x), "y": int(orphan_target.y),
               "score": round(float(orphan_target.score), 4)}
              if orphan_target is not None else None
          ),
          "peripheral_cues": {k: round(float(v), 4)
                              for k, v in peripheral.items()},
          "agency_surprise": round(float(agency_surprise), 4),
          "phase_velocity": round(float(phase_velocity), 5),
          "board_changed": bool(board_changed),
          "unreactive_steps": int(unreactive_steps),
          "visited_size": len(visited),
      })

      next_obs = env.step(current_action, data=current_data)
      if next_obs is None:
        trial_log[-1]["engine_error"] = True
        print(f"  ⚠️ step {t}: engine returned no frame, resetting intent")
        fallback_id = int(obs.available_actions[0]) if obs.available_actions else 1
        current_action, current_data, active_hold = (
            GameAction.from_id(fallback_id), None, 0,
        )
        continue

      obs = next_obs
      if obs.state.name in (GameState.WIN.name, GameState.GAME_OVER.name):
        print(f"  🏁 step {t}: {obs.state.name}")
        break

    return {
        "game": game_id,
        "model": self.model_id,
        "final_state": obs.state.name,
        "levels_completed": int(obs.levels_completed),
        "win_levels": int(obs.win_levels),
        "steps_taken": len(trial_log),
        "deliberations": len(hypotheses),
        "parse_failures": sum(1 for h in hypotheses if not h.get("parse_ok")),
        "hypotheses": hypotheses,
        "trial_log": trial_log,
    }

  @modal.method()
  def get_feedback(self, transcript: str) -> dict:
    """QoS pass: Qwen critiques the interface it was just given.

    Returns JSON with clarity score, what confused/helped, suggestions, and
    how many extra warm-up steps it would request (groundwork for letting the
    forebrain ask for more warm-ups before the scored run).
    """
    raw = self.llm.generate(
        [_feedback_prompt(transcript)], self.sampling_params
    )[0].outputs[0].text.strip()
    clean = raw.replace("```json", "").replace("```", "").strip()
    start, end = clean.find("{"), clean.rfind("}")
    try:
      parsed = json.loads(clean[start : end + 1]) if end > start else {}
      parsed["parse_ok"] = True
    except Exception:
      parsed = {"parse_ok": False, "raw_response": raw[:800]}
    print(f"\n  📋 QoS feedback: {json.dumps(parsed, indent=2)[:1200]}")
    return parsed


@app.local_entrypoint()
def main(
    game: str = "tn36",
    steps: int = 20,
    model: str = DEFAULT_MODEL,
    hold: int = DEFAULT_HOLD,
    warmup: int = 0,
    warmup_game: str = "",
    feedback: bool = False,
    forebrain: str = "qwen",
    seed: int = 0,
    skip_preflight: bool = False,
    out: str = "",
):
  """Dispatch one game to the Modal GPU and persist the full trial ledger.

  Phases, in order:
  1. CPU preflight (scripted forebrain) -- aborts before GPU cost if the loop
     is broken; `--skip-preflight` bypasses.
  2. `--warmup N`: a *GPU pre-pass* -- Qwen plays N steps (default: same game;
     `--warmup-game G` for a different one) with live deliberations. A warm-up
     for both the model and the vLLM container; not the scored run.
  3. The scored run.
  4. `--feedback`: QoS pass -- Qwen critiques the interface it was given and
     says how many extra warm-up steps it would request.

  `--hold N` caps the commitment hold: lower N = more deliberations.
  """
  if not skip_preflight:
    # The gate runs as a subprocess: the modal CLI may execute this entrypoint
    # under an interpreter without arc_agi installed (e.g. python3.14), while
    # the local python3 (3.12) has the full ARC toolchain. A nonzero exit
    # aborts the run before any GPU cost.
    import subprocess

    pre_script = str(Path(__file__).parent / "modal_qwen_preflight.py")
    cmd = ["python3", pre_script, "--game", game,
           "--steps", str(min(steps, 10)), "--env-dir", str(ENV_LOCAL)]
    print("🧪 preflight (CPU, scripted forebrain) -- validates env, frames, "
          "card, parse, holds before GPU cost...")
    proc = subprocess.run(cmd)
    if proc.returncode != 0:
      raise RuntimeError(
          f"preflight failed (exit {proc.returncode}) -- not dispatching to GPU"
      )
    print("✅ preflight passed -- dispatching to GPU.\n")

  print(f"⚡ Dispatching {game} ({steps} steps) to Modal {GPU_KIND} Cloud GPU...")
  print(f"🧠 Forebrain: {model} | max hold: {hold} "
        f"(~{max(1, steps // (hold + 1))}+ deliberations)")
  runner = ArcQwenRunner(model_id=model)

  warmup_result = None
  qos: dict = {}
  if warmup > 0:
    wg = warmup_game or game
    print(f"\n🔥 GPU WARM-UP PASS: {wg} for {warmup} steps "
          f"(live deliberations, not the scored run)...")
    warmup_result = runner.run_game.remote(wg, warmup, hold_len=hold)
    wsum = {k: v for k, v in warmup_result.items() if k != "hypotheses"}
    wsum["hypotheses"] = [
        {k: v for k, v in h.items() if k != "card_seen"}
        for h in warmup_result.get("hypotheses", [])
    ]
    warmup_result = wsum  # keep transcripts, drop duplicate boards
    print(f"🔥 warm-up done: {json.dumps({k: v for k, v in wsum.items() if k != 'hypotheses' and k != 'trial_log'}, indent=2)}")
    if feedback:
      print("\n📋 QoS feedback on warm-up pass:")
      qos["warmup"] = runner.get_feedback.remote(
          summarize_deliberations(warmup_result)
      )
    print()

  result = runner.run_game.remote(game, steps, hold_len=hold,
                                  forebrain=forebrain, seed=seed)

  if feedback:
    print("\n📋 QoS feedback on scored run:")
    qos["main"] = runner.get_feedback.remote(summarize_deliberations(result))
    result["qos_feedback"] = qos

  print("\n=== MODAL EXECUTION RESULT ===")
  summary = {k: v for k, v in result.items() if k not in ("hypotheses", "trial_log")}
  print(json.dumps(summary, indent=2))

  if out:
    if warmup_result is not None:
      result["warmup"] = warmup_result
    out_path = Path(out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"💾 Ledger written to {out_path}")
    # Competition artifact + divergence audit next to the ledger, always.
    write_kaggle_submission(result, out_path.parent / "submission.jsonl")
    n_div = write_divergence_log(result, out_path.parent / "divergence.json")
    print(f"💾 submission.jsonl + divergence.json written "
          f"(divergences: {n_div})")
    # Provenance bundle: manifest + per-step trace JSONL + metrics parquet.
    import hashlib
    import inspect
    import platform
    import subprocess as sp
    from datetime import datetime, timezone

    out_dir = out_path.parent
    try:
      git_sha = sp.run(["git", "rev-parse", "--short", "HEAD"],
                       cwd=str(Path(__file__).parent),
                       capture_output=True, text=True).stdout.strip()
    except Exception:
      git_sha = "unknown"
    key_files: dict[str, str] = {}
    for name in ("modal_qwen_harness.py", "modal_qwen_preflight.py",
                 "arc_beliefs.py", "arc_spatial_orphans.py",
                 "arc_band.py", "arc_spectral_agency.py"):
      fp = Path(__file__).parent / name
      if fp.exists():
        key_files[name] = hashlib.sha256(fp.read_bytes()).hexdigest()
    manifest = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "git_sha": git_sha,
        "model": model,
        "gpu": GPU_KIND,
        "forebrain": forebrain,
        "seed": seed,
        "steps": steps,
        "hold": hold,
        "max_model_len": 8192,
        "python": platform.python_version(),
        "prompt_template_sha256": hashlib.sha256(
            inspect.getsource(build_prompt).encode()).hexdigest(),
        "key_files_sha256": key_files,
    }
    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8")
    with open(out_dir / "trace.jsonl", "w", encoding="utf-8") as tf:
      for row in result.get("trial_log", []):
        rec = {"step": row.get("step"), "event": row.get("event"),
               "action": row.get("action"), "data": row.get("data"),
               "levels_completed": row.get("levels_completed")}
        if row.get("transition"):
          rec["transition"] = row["transition"]
        tf.write(json.dumps(rec) + "\n")
    try:
      import pandas as pd

      pd.DataFrame(result.get("trial_log", [])).drop(
          columns=["data"], errors="ignore"
      ).to_parquet(out_dir / "metrics.parquet")
    except Exception as exc:
      print(f"(metrics parquet skipped: {type(exc).__name__})")
    print("💾 manifest.json + trace.jsonl + metrics.parquet written")