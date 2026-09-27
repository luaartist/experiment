"""modal_qwen_harness.py: End-to-End ARC Agent with GPU-Accelerated Qwen Forebrain on Modal.

Runs on an A10G/A100 GPU:
- Ingress + 729-D Richer FadingMemoryReservoir (CARRY_BETA/LEAK_LAMBDA/INPUT_GAIN + tanh + efference)
  (production-aligned with arc_reservoir_agent.py + modal_d3_recurrent_loop.py)
- 31-Tone ATMR Consonance + 360° Peripherals
- vLLM Qwen Forebrain (DEFAULT_MODEL: Qwen2.5-72B-Instruct-AWQ on A100-80GB)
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

# Causal-belief primitives: falsifiable hypotheses + settled-transition
# attribution live in arc_beliefs.py -- a sibling file locally, and synced to
# /root/lib on the arc-project-code volume inside containers (sys.path already
# includes /root/lib above). Without this import the causal ledger inside
# ArcQwenRunner.run_game raises NameError at step 0.
from arc_beliefs import (
    HypothesisLedger,
    frame_layer_hashes,
    observed_delta,
    settled_grid,
    sha256_array,
    verdict_for,
)

# Official scoring + human-baseline budgets (arc_rhae.py mirrors
# arc_agi.scorecard.EnvironmentScoreCalculator: verified 9/9 exact parity).
# Gives the loop the two numbers it was missing: what a level is *worth* and
# how many actions a human needed before judging the level unwinnable.
try:
  from arc_rhae import (
      DEFAULT_BASELINE_FRACTION,
      DEFAULT_MIN_LEVEL_ACTIONS,
      GameMeta,
      game_score,
      load_game_meta,
      min_actions_for_level,
      reference_budget,
  )
except Exception as _rhae_exc:  # noqa: BLE001 - loop must never die on import
  print(f"(arc_rhae unavailable -> scoring disabled; {_rhae_exc})")
  DEFAULT_BASELINE_FRACTION = 0.25
  DEFAULT_MIN_LEVEL_ACTIONS = 50
  GameMeta = None
  game_score = None
  load_game_meta = None
  min_actions_for_level = None
  reference_budget = None

# Geometric perception: what the board IS (floor, void, walls, objects,
# doorways, odd-one-out, HUD bands) instead of how bright its cells are.
# v4 ranked targets by palette value, so the agent chased the highest colour
# index and the temporal-orphan detector sent it to the status bar at y=63.
try:
  import arc_geometry as geo
except Exception as _geo_exc:  # noqa: BLE001
  print(f"(arc_geometry unavailable -> structure view disabled; {_geo_exc})")
  geo = None

from dataclasses import dataclass, asdict, field
from typing import Any, Optional


@dataclass
class ObservationRef:
    """Canonical pre/post observation snapshot with explicit ID for causal linking.
    Separates model timeline (deliberation at pre) from env transition timeline.
    """
    observation_id: str
    step: int
    sha256: str
    levels_completed: int
    state: str
    available_actions: list[int]
    frame_summary: dict = field(default_factory=dict)  # e.g. {"n_layers": , "nonzero": }


@dataclass
class ActionIntent:
    """Model's committed choice BEFORE env step. action_id + pre_observation_id are the join keys.
    status: pending | executed | retried
    """
    action_id: str
    pre_observation_id: str
    action: int
    data: Optional[dict]
    hypothesis_id: Optional[str] = None
    prediction: Optional[dict] = None
    status: str = "pending"
    hold_steps: int = 1
    # For delayed-effect support
    candidate_action_ids: list[str] = field(default_factory=list)


@dataclass
class EnvironmentTransition:
    """Env response AFTER step. transition_id + post_observation_id.
    All frames are hashed; settled delta computed from pre->post.
    """
    transition_id: str
    pre_observation_id: str
    post_observation_id: str
    action_id: str
    observed_delta: dict
    transition_frames: list[dict]
    settled_frame_sha256: str
    event: str  # move | WON_LEVEL | GAME_OVER | WIN


@dataclass
class EffectAttribution:
    """Causal attribution linking intent -> transition.
    cause_class distinguishes direct, delayed_supported (via candidate_action_ids), composite, null.
    eligibility_trace and counterfactual_verified are hooks for future richer attributor.
    """
    effect_id: str
    cause_action_id: str
    transition_id: str
    cause_class: str  # direct | delayed_supported | composite | null | unknown
    eligibility_trace: float = 1.0
    counterfactual_verified: bool = False
    # Optional: list of other actions that could have contributed
    supporting_action_ids: list[str] = field(default_factory=list)


def make_observation_ref(step: int, obs, sha256: str, frame_summary: Optional[dict] = None) -> ObservationRef:
    """Factory for ObservationRef from live obs + pre-computed sha."""
    return ObservationRef(
        observation_id=f"O{step}",
        step=step,
        sha256=sha256,
        levels_completed=int(getattr(obs, 'levels_completed', 0)),
        state=getattr(getattr(obs, 'state', None), 'name', 'UNKNOWN'),
        available_actions=[int(a) for a in getattr(obs, 'available_actions', []) or []],
        frame_summary=frame_summary or {},
    )


def make_action_intent(step: int, action: int, data: Optional[dict],
                       hyp: Optional[dict], pre_obs_id: str, hold: int = 1) -> ActionIntent:
    """Factory. action_id encodes the concrete choice for join with transition."""
    aid = f"A{step}_{action}"
    return ActionIntent(
        action_id=aid,
        pre_observation_id=pre_obs_id,
        action=action,
        data=data,
        hypothesis_id=(hyp or {}).get("id"),
        prediction=(hyp or {}).get("prediction"),
        status="pending",
        hold_steps=hold,
    )


def make_environment_transition(step: int, pre_obs_id: str, post_obs_id: str,
                                 action_id: str, delta: dict, frames: list,
                                 settled_sha: str, event: str) -> EnvironmentTransition:
    return EnvironmentTransition(
        transition_id=f"T{step}",
        pre_observation_id=pre_obs_id,
        post_observation_id=post_obs_id,
        action_id=action_id,
        observed_delta=delta,
        transition_frames=frames,
        settled_frame_sha256=settled_sha,
        event=event,
    )


def make_effect_attribution(step: int, action_id: str, trans_id: str,
                            delta: dict, cause_class: str = "direct") -> EffectAttribution:
    return EffectAttribution(
        effect_id=f"E{step}",
        cause_action_id=action_id,
        transition_id=trans_id,
        cause_class=cause_class,
        eligibility_trace=1.0 if delta.get("changed") else 0.0,
        counterfactual_verified=False,
    )

# Reservoir springboard (advanced faded-memory readouts for the forebrain).
# Locally: the springboard repo. In containers: the arc-project-code volume
# copy at /root/lib. Ablation-capable via --reservoir-signals off.
sys.path.insert(0, "/home/ai-conceptions/workspace/springboard")
try:
  from reservoir_springboard import (novelty_change_correlation,
                                     springboard_bundle)
except Exception:  # noqa: BLE001 - ablation fallback, never kill a run
  springboard_bundle = None
  novelty_change_correlation = None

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
        "pandas>=2.0.0",
        "pyarrow>=14.0.0",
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
DEFAULT_GPU = "A100-80GB"  # 72B-AWQ (~40 GiB) + 8192 ctx fits 80 GB
DEFAULT_MODEL = "Qwen/Qwen2.5-72B-Instruct-AWQ"

# --- Minimum-action / anti-give-up policy (official-scoring aware) ---------
# RHAE gives ZERO credit for an uncompleted level no matter how efficient the
# play was, and the human baselines (metadata.json -> baseline_actions) are
# 6..578 actions per level (median ~60). The old default of 60 steps for a
# WHOLE game was below a single human level. So:
#   * MIN_LEVEL_ACTIONS is a hard floor of actions to spend on a level before
#     the loop is allowed to conclude anything about it ("the model needs a
#     minimum number of actions before it can advance").
#   * MIN_BASELINE_FRACTION scales that floor by the level's own human
#     baseline, so expensive levels get proportionally more budget.
#   * RESET_ON_GAME_OVER keeps playing after a death (RESET, retry) instead of
#     abandoning the game: 0 completed levels = 0.0 score.
MIN_LEVEL_ACTIONS = int(os.environ.get("ARC_MIN_LEVEL_ACTIONS",
                                       DEFAULT_MIN_LEVEL_ACTIONS))
MIN_BASELINE_FRACTION = float(os.environ.get("ARC_MIN_BASELINE_FRACTION",
                                             DEFAULT_BASELINE_FRACTION))
# Board-change floor: "50 moves or board changes" -- a level is judged only
# after the agent has actually made the world move this many times, so an
# agent that sat on dead clicks cannot call a level unsolvable.
MIN_BOARD_CHANGES = int(os.environ.get("ARC_MIN_CHANGES", 25))
# While the exploration floor is unspent, a long commitment hold is a waste:
# the agent must re-deliberate quickly and keep sampling NEW action effects.
EXPLORATION_HOLD_CAP = int(os.environ.get("ARC_EXPLORATION_HOLD", 3))

# --- Context budget -------------------------------------------------------
# The card carries the 64x64 board as text (4096 chars + newlines), the system
# contract, and the reservoir springboard bundle, so prompt size varies per
# game and per step. 8192 was too tight: ft09 crossed it and vLLM raised
# "prompt contains at least 8193 input tokens", killing a 25-game batch on game
# 2. A100-80GB holds 72B-AWQ (~40 GiB) plus a 32k KV cache comfortably, so the
# ceiling is raised and BOARD_SIDE_FALLBACKS gives the loop a way to shrink the
# visual field instead of crashing if a card is ever still too big.
MAX_MODEL_LEN = int(os.environ.get("ARC_MAX_MODEL_LEN", 16384))
BOARD_SIDE_FALLBACKS = (64, 32, 16, 8)
RESET_ON_GAME_OVER = os.environ.get("ARC_RESET_ON_GAME_OVER", "1") != "0"
ENFORCE_AVAILABLE_ACTIONS = os.environ.get("ARC_ENFORCE_ACTIONS", "1") != "0"

# The full ARC-AGI-3 SDK action enum: the forebrain's selectable toolbox.
# Semantics are fixed by the SDK (docs.arcprize.org/actions): ACTION1-4 are
# directionally mapped (up/down/left/right), ACTION5 is the game-defined
# interact/select, ACTION6 is the only coordinate action, ACTION7 is ALWAYS
# undo. Each game advertises its live subset via available_actions.
ACTION_LEGEND = {
    0: "RESET (restart the level/game; also the only legal action after GAME_OVER)",
    1: "ACTION1 (simple; semantically up)",
    2: "ACTION2 (simple; semantically down)",
    3: "ACTION3 (simple; semantically left)",
    4: "ACTION4 (simple; semantically right)",
    5: "ACTION5 (simple; interact/select/rotate/execute - game-defined)",
    6: "ACTION6 (coordinate click: x, y in 0..63)",
    7: "ACTION7 (undo the previous action)",
}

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


def _json_safe(obj):
  """Recursively convert non-JSON types (sets, numpy scalars/arrays) into
  plain Python types. The somatic card is serialized with json.dumps for the
  forebrain prompt; the reservoir springboard bundle embeds raw structures
  (e.g. top_set is a set of node indices) that must be normalized."""
  if isinstance(obj, dict):
    return {str(k): _json_safe(v) for k, v in obj.items()}
  if isinstance(obj, (list, tuple)):
    return [_json_safe(v) for v in obj]
  if isinstance(obj, set):
    return sorted(_json_safe(v) for v in obj)
  if isinstance(obj, np.ndarray):
    return _json_safe(obj.tolist())
  if isinstance(obj, np.integer):
    return int(obj)
  if isinstance(obj, np.floating):
    return float(obj)
  if isinstance(obj, np.bool_):
    return bool(obj)
  return obj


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
    reservoir_springboard: dict | None = None,
    reservoir_ablated: bool = False,
    tried_actions: list | None = None,
    dead_streak: int = 0,
    budget: dict | None = None,
    game_tags: list | None = None,
    actions_this_level: int = 0,
    changes_this_level: int = 0,
    structure_map: str = "",
    geometry: dict | None = None,
    candidate_targets: list | None = None,
    effect_memory: dict | None = None,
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
      "selectable_tools": {
          "legend": ACTION_LEGEND,
          "available_now": [int(a) for a in obs.available_actions],
          "coordinate_capable": [6],
      },
      "levels_completed": int(obs.levels_completed),
      "win_levels": int(obs.win_levels),
      "level_index": int(obs.levels_completed) + 1,
      "state": obs.state.name,
      # Minimum-action rule, made explicit to the forebrain. The floor is the
      # level's human baseline scaled down; the model may NOT conclude that a
      # level is unsolvable while actions_until_judgement > 0.
      "budget": {
          "human_baseline_actions": int((budget or {}).get("human_baseline_actions", 0)),
          "exploration_floor": int((budget or {}).get("exploration_floor", 0)),
          "actions_spent_this_level": int(actions_this_level),
          "actions_until_judgement": max(
              0, int((budget or {}).get("exploration_floor", 0))
              - int(actions_this_level)),
          "judgement_unlocked": (
              int(actions_this_level) >= int((budget or {}).get("exploration_floor", 0))
              and int(changes_this_level) >= MIN_BOARD_CHANGES),
          "board_changes_this_level": int(changes_this_level),
          "min_board_changes": MIN_BOARD_CHANGES,
          "changes_until_judgement": max(0, MIN_BOARD_CHANGES
                                         - int(changes_this_level)),
          "reference_actions_whole_game": int((budget or {}).get("reference_actions", 0)),
          "scoring": ("RHAE: level = (human_baseline/your_actions)^2, capped at "
                      "115%; an uncompleted level scores 0 no matter how "
                      "efficient the play was."),
      },
      "game_tags": [str(t) for t in (game_tags or [])],
      "frame_layers": len(obs.frame),
      # The actual board, lossless, AND the structural reading of it.
      # 'structure_map' is the primary visual field: a floor plan the model can
      # reason over. 'board' is kept as the raw pixel truth underneath it.
      "board": board_as_text(obs.frame, side=BOARD_SIDE),
      "structure_map": structure_map,
      "structure_legend": {
          "#": "wall or void (impassable)",
          ".": "open floor (the playfield you can move through)",
          "A-Z": "a distinct object, letters assigned largest-first",
          "+": "doorway: a narrow gap in a wall line",
          "!": "odd-one-out object (the structure that breaks the pattern)",
          "*": "where you last acted",
      },
      "geometry": geometry or {},
      "candidate_targets": list(candidate_targets or []),
      "effect_memory": effect_memory or {},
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
      # Legacy brightness ranking, kept only so old transcripts stay readable.
      # It ordered cells by palette value; it is NOT structure and must not be
      # used for targeting.
      "legacy_brightness_probes": {
          "values": list(candidate_probes or []),
          "warning": ("ranked by palette value (largest colour index first), "
                      "not by structure -- do not target from this"),
      },
      # Mappable effect of the previous move: which cells changed, and whether
      # the change correlates with the click coordinates.
      "last_move_effect": dict(last_move_effect or {}),
      # Settled-transition attribution + falsifiable causal-belief state.
      "observed_delta": dict(observed_delta or {}),
      "belief_state": dict(belief_state or {}),
      "belief_update": belief_update,
      "tried_actions": [int(a) for a in (tried_actions or [])],
      "dead_streak": int(dead_streak),
      "reservoir_springboard": (_json_safe(reservoir_springboard)
                                if reservoir_springboard is not None else None),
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
  if reservoir_ablated:
    # Ablation run: strip every reservoir-derived scalar from the card so
    # with/without runs at identical budget prove or refute the subsystem.
    card["somatic_feedback"] = {"ablated": True}
    card["reservoir_springboard"] = None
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
      "Exploration contract: 'tried_actions' lists the action ids you already "
      "used, and 'dead_streak' counts consecutive moves that produced NO "
      "board change.\n"
      "- If dead_streak >= 1, your recent move class is useless in this game "
      "state: SWITCH class. Try directional ACTIONs (1-5) you have not used "
      "recently; only click when you have a concrete target "
      "('recommended_orphan_click' with source 'spatial_orphan').\n"
      "- If dead_streak >= 2, your strategy is wrong: choose an action id "
      "that is NOT in 'tried_actions' at all.\n"
      "- Never fixate on board edges (x=63 or y=63 are walls in most games) "
      "and never repeat a coordinate you already clicked.\n"
      "MINIMUM-ACTION RULE (hard, from the game's human baseline): "
      "'budget.exploration_floor' is how many actions THIS level is granted "
      "before any conclusion is allowed, and 'budget.actions_until_judgement' "
      "counts it down. Humans needed "
      "'budget.human_baseline_actions'. While 'judgement_unlocked' is false you "
      "are still in the exploration phase: keep issuing NEW probes (untried "
      "action classes, unvisited coordinates). Do not stop, do not wait, and "
      "do not reuse a move that produced no board change. A level you do not "
      "complete scores 0 regardless of how few actions you used, so spending "
      "the floor on real exploration is never the wrong choice.\n"
      "LEGALITY (hard): only ever choose an id listed in 'available_actions'. "
      "ACTION6 coordinates exist only when 6 is listed -- in games tagged "
      "'keyboard' there is no clicking and a click returns an unchanged board. "
      "ACTION1-4 are up/down/left/right, ACTION5 is interact/select, ACTION7 "
      "always undoes the previous action, and RESET (0) restarts the level "
      "after a GAME_OVER.\n"
      "Respond ONLY with a JSON object:\n"
      '{"action": <int from available_actions>, "x": <int or null>, '
      '"y": <int or null>, '
      '"hold_steps": 17, "hypothesis_id": "<id>", '
      '"prediction": {"cells": [[x, y]], "kind": "toggle"}, '
      '"confidence": 0.5, "experience": "<what changed / did it correlate>", '
      '"level_status": "exploring|solved|unsolvable", '
      '"reasoning": "<string>"}\n'
      "Set level_status to \"exploring\" unless the board itself proves the "
      "level is finished or impossible; it must be \"exploring\" whenever "
      "'budget.judgement_unlocked' is false."
  )
  return (
      f"<|im_start|>system\n{system}\n<|im_end|>\n"
      f"<|im_start|>user\n{json.dumps(card, sort_keys=True)}\n<|im_end|>\n"
      "<|im_start|>assistant\n"
  )


def force_exploration_action(available_actions, tried: set, visited: set
                             ) -> tuple[int, Optional[dict]]:
  """Anti-fixation override after repeated no-effect moves.

  Prefer untried directional actions (ACTION1-5), then untried game-defined
  specials (>=7), then rotate directional ids, then an unvisited coarse-grid
  cell for coordinate games. RESET (0) is never chosen here.
  Returns (action_id, data); data is only non-None for ACTION6.
  """
  actions = [int(a) for a in (available_actions or [1])]
  directional = [a for a in actions if 1 <= a <= 5]
  specials = [a for a in actions if a >= 7]
  for a in directional:
    if a not in tried:
      return a, None
  for a in specials:
    if a not in tried:
      return a, None
  if directional:
    return directional[len(tried) % len(directional)], None
  if 6 in actions:
    for y in range(3, 64, 10):
      for x in range(3, 64, 10):
        if (x, y) not in visited:
          return 6, {"x": x, "y": y}
    return 6, {"x": CENTER, "y": CENTER}
  return (actions[0], None) if actions else (1, None)


def coerce_available_action(action_id: int, data: Optional[dict],
                            available_actions) -> tuple[int, Optional[dict]]:
  """Guarantee the executed action is one the game actually advertises.

  The engine silently ignores an unavailable action: the frame returns
  byte-identical and the loop burns budget learning nothing. That is exactly
  how the 72B model fixated on ACTION6 in an ``available_actions=[1,2,3,4]``
  keyboard game for 60 steps with 0 changed cells.
  """
  actions = [int(a) for a in (available_actions or [])]
  if not ENFORCE_AVAILABLE_ACTIONS or not actions:
    return int(action_id), data
  aid = int(action_id)
  if aid in actions:
    if aid != 6:
      # Coordinates are only meaningful (and only legal) for ACTION6.
      return aid, None
    data = data or {}
    return aid, {"x": clamp_grid(data.get("x")), "y": clamp_grid(data.get("y"))}
  fallback = next((a for a in actions if 1 <= a <= 5), actions[0])
  return int(fallback), None


def level_budget(level_index: int, meta) -> dict:
  """Per-level budget: the human baseline, the floor, and the whole-game ref.

  ``exploration_floor`` is the number of actions the loop must spend on this
  level before it is allowed to conclude that the level is unsolvable or that
  its strategy failed -- the minimum-action rule, anchored on real human play.
  """
  baseline = 0
  if meta is not None and getattr(meta, "baseline_actions", None):
    idx = max(0, min(int(level_index) - 1, len(meta.baseline_actions) - 1))
    baseline = int(meta.baseline_actions[idx])
  if min_actions_for_level is not None and meta is not None:
    floor = int(min_actions_for_level(
        meta, level_index, floor=MIN_LEVEL_ACTIONS,
        baseline_fraction=MIN_BASELINE_FRACTION,
    ))
  else:
    floor = int(max(MIN_LEVEL_ACTIONS, baseline * MIN_BASELINE_FRACTION))
  ref = (int(reference_budget(meta, 1.0))
         if (reference_budget is not None and meta is not None) else 0)
  return {"human_baseline_actions": baseline,
          "exploration_floor": floor,
          "reference_actions": ref}


def generate_with_board_fallback(llm, sampling_params, card, frame
                                 ) -> tuple[str, dict]:
  """Generate a deliberation, shrinking the board if the prompt will not fit.

  An over-long prompt raises inside vLLM's renderer *before* any generation, so
  a retry costs only the tokenization. Returns ``(raw_text, card_used)`` -- the
  card actually sent, so ``card_seen`` records what the model really saw rather
  than what we hoped to send.
  """
  last_exc: Exception | None = None
  for side in BOARD_SIDE_FALLBACKS:
    used = card
    if side != BOARD_SIDE:
      used = {**card, "board": board_as_text(frame, side=side),
              "board_side": side}
    try:
      out = llm.generate([build_prompt(used)], sampling_params)
      if side != BOARD_SIDE:
        print(f"    📉 board downsampled to {side}x{side} to fit the "
              f"{MAX_MODEL_LEN}-token context")
      return out[0].outputs[0].text.strip(), used
    except Exception as exc:  # noqa: BLE001 - only context errors are retried
      msg = str(exc).lower()
      if "context length" not in msg and "input_tokens" not in msg:
        raise
      last_exc = exc
  if last_exc is not None:
    raise last_exc
  raise RuntimeError("could not fit the prompt even at the coarsest board")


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
    "You are the forebrain of an embodied ARC-AGI-3 agent. You just played a "
    "session through a somatic card (full board, hypothesis ledger with "
    "machine verdicts, orphan targets, peripheral cues, candidate probes, "
    "reservoir springboard). Audit your own cognition honestly and in depth.\n"
    "Requirements: cite specific steps as evidence; separate what the board "
    "actually did from what you expected; name signals you lacked or did not "
    "understand; judge whether your hypothesis protocol is working.\n"
    "Respond ONLY with a JSON object:\n"
    '{"clarity_1_10": <int>, "evidence": ["step N: ..."], '
    '"confusing": ["..."], "helpful": ["..."], "missing_tools": ["..."], '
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
    gpu=GPU_KIND,  # A100-80GB default (72B-AWQ + 8192 ctx); override: MODAL_GPU=... shell env
    # 5400s = 90 min. Raised from 1200s when the minimum-action policy landed:
    # the exploration floor caps hold at 3, so a run at human-baseline parity
    # (ar25 = 748 actions, wa30 = 1843) deliberates ~6x more often than the old
    # 17-step-hold loop and a full game can legitimately exceed 20 minutes.
    timeout=5400,
    startup_timeout=900,  # weight load + kernel warmup on a cold volume
    volumes={"/root/.cache/huggingface": hf_cache, "/root/lib": code_vol},
    max_containers=1,  # one warm vLLM container: sequential batch games reuse it (cost guard)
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
        max_model_len=MAX_MODEL_LEN,  # 16384: 64x64 board + contract + headroom
        # (8192 was enough for the board alone but not board + card + springboard)
        gpu_memory_utilization=0.80,
        enforce_eager=True,  # skip CUDA-graph capture: faster, safer startup
    )
    self.sampling_params = SamplingParams(
        temperature=0.2,
        top_p=0.9,
        max_tokens=768,
        stop=["<|im_end|>"],
    )
    self.feedback_params = SamplingParams(
        temperature=0.4,
        top_p=0.9,
        max_tokens=1024,
    )
    print("✅ [Modal Cloud] Forebrain ready on GPU.")

  @modal.method()
  def run_game(self, game_id: str = "tn36", steps: int = 20,
               hold_len: int = DEFAULT_HOLD, forebrain: str = "qwen",
               seed: int = 0, reservoir_signals: bool = True) -> dict:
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
    # Causal ledger state (new explicit schemas)
    observation_refs: list[ObservationRef] = []
    action_intents: list[ActionIntent] = []
    env_transitions: list[EnvironmentTransition] = []
    effect_attributions: list[EffectAttribution] = []
    pre_obs: ObservationRef | None = None
    last_intent: ActionIntent | None = None
    prev_pre_obs_id: str = ""   # observation id snapped at the top of the previous iteration
    last_exec_acked = False     # True once the final loop turn actually executed
    tried_actions: set[int] = set()  # every action id actually executed
    dead_streak = 0             # consecutive executed moves with NO board change

    # Legacy alias kept during migration (will be removed)
    runtime_transitions: list[dict] = []  # renamed from state_transition

    # Causal-belief state: falsifiable hypotheses + settled-transition ledger.
    ledger = HypothesisLedger()
    prev_settled = None
    pre_action_sha = ""
    issued_hyp: dict | None = None
    last_delta: dict = {}
    last_correction = ""
    event = "move"  # defensive default; the transition block overwrites per step
    # Reservoir springboard histories (faded-memory evidence + ablation data).
    energy_hist: list = []
    phase_hist: list = []
    novelty_hist: list = []
    change_hist: list = []
    prev_state_vec: np.ndarray | None = None
    top_set_prev: set | None = None
    reservoir_bundle: dict | None = None
    visited: set[tuple[int, int]] = set()
    unreactive_steps = 0

    # --- Minimum-action / RHAE scoring state -------------------------------
    # The loop must know what each level is worth and how much exploration it
    # owes before judging that level, so it never gives up early and never
    # concludes "unsolvable" from a handful of dead moves.
    game_meta = None
    if load_game_meta is not None:
      try:
        game_meta = load_game_meta(game_id)
      except Exception as exc:  # noqa: BLE001 - metadata is an optimisation
        print(f"  (no game metadata for {game_id}: {exc})")
    game_tags = list(getattr(game_meta, "tags", []) or [])
    if game_meta is not None:
      print(f"  📊 {game_meta.game_id}: {game_meta.n_levels} levels | human "
            f"baseline {game_meta.baseline_actions} | total "
            f"{game_meta.total_baseline} actions | tags={game_tags}")
      if not getattr(game_meta, "has_coordinate_action", True):
        print("  ⌨️  keyboard game: ACTION6 is not offered (clicks are no-ops)")
    level_actions: list[int] = []   # actions spent per COMPLETED level (RHAE)
    actions_this_level = 0          # actions spent on the current level
    changes_this_level = 0          # executed moves that actually moved the board
    levels_done = 0                 # last observed levels_completed
    resets_used = 0
    budget = level_budget(1, game_meta)
    print(f"  ⏱️  level 1 budget: human={budget['human_baseline_actions']} "
          f"floor={budget['exploration_floor']} "
          f"(whole-game reference {budget['reference_actions']} actions)")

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
      # === ATOMIC CAUSAL TURN: snapshot pre BEFORE any deliberation ===
      pre_sha = sha256_array(settled_grid(obs.frame)) if obs.frame else ""
      pre_settled_grid = settled_grid(obs.frame) if obs.frame else np.zeros((64, 64), dtype=np.int64)
      pre_obs = make_observation_ref(
          t, obs, pre_sha,
          frame_summary={"n_layers": len(obs.frame or []), "nonzero": int(np.count_nonzero(frame_grid(obs.frame))) if obs.frame else 0}
      )
      observation_refs.append(pre_obs)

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
      energy_hist.append(round(energy, 4))
      phase_hist.append(phase)
      prev_injected = (state - prev_state_vec) if prev_state_vec is not None else None
      if springboard_bundle is not None and reservoir_signals:
        sb = springboard_bundle(state, prev_state_vec, prev_injected,
                                energy_hist, phase_hist, novelty_hist,
                                change_hist, top_set_prev)
        reservoir_bundle = sb["bundle"]
        novelty_hist.append(sb["novelty"])
        top_set_prev = sb["top_set"]
        prev_state_vec = state.copy()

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
      change_hist.append(bool(board_changed))
      if board_changed:
        changes_this_level += 1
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

        # === EXPLICIT CAUSAL TRANSITION + ATTRIBUTION (post previous action) ===
        # At this point in loop t (t>=1), the current obs/grid is the *post* of
        # the action executed last turn. The transition's pre_observation_id is
        # the observation snapped at the top of the PREVIOUS iteration
        # (prev_pre_obs_id) -- NOT the deliberation-time observation -- so
        # holds chain O(k) -> O(k+1) -> O(k+2)... under the governing intent
        # (whose action_id is the stable join key across its held executions).
        if last_intent is not None and prev_settled is not None:
          post_sha = sha256_array(grid)
          post_obs_id = pre_obs.observation_id if pre_obs else f"O{t}"
          trans = make_environment_transition(
              step=t - 1,
              pre_obs_id=prev_pre_obs_id or last_intent.pre_observation_id,
              post_obs_id=post_obs_id,
              action_id=last_intent.action_id,
              delta=last_delta or {},
              frames=frame_layer_hashes(obs.frame),
              settled_sha=post_sha,
              event=event,
          )
          env_transitions.append(trans)
          if last_intent.status == "pending":
            last_intent.status = "executed"
          # cause_class: a settled change observed for THIS execution is a
          # direct effect; no observed change is a null cause.
          # delayed_supported stays reserved for the future counterfactual
          # attributor (candidate_action_ids) that can prove delayed effects.
          cause_class = ("direct" if (last_delta and last_delta.get("changed"))
                         else "null")
          attr = make_effect_attribution(
              step=t - 1,
              action_id=last_intent.action_id,
              trans_id=trans.transition_id,
              delta=last_delta or {},
              cause_class=cause_class,
          )
          effect_attributions.append(attr)
          # Anti-fixation signal: track consecutive no-effect executions.
          if last_delta and last_delta.get("changed"):
            dead_streak = 0
          else:
            dead_streak += 1
          # Optional: also record in the legacy runtime_transitions for now
          runtime_transitions.append({
              "transition_id": trans.transition_id,
              "pre_observation_id": trans.pre_observation_id,
              "post_observation_id": trans.post_observation_id,
              "action_id": trans.action_id,
              "observed_delta": trans.observed_delta,
              "settled_frame_sha256": trans.settled_frame_sha256,
              "event": trans.event,
              "cause_class": attr.cause_class,
          })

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
            tried_actions=sorted(tried_actions),
            dead_streak=dead_streak,
            budget=budget,
            game_tags=game_tags,
            actions_this_level=actions_this_level,
            changes_this_level=changes_this_level,
            reservoir_springboard=(reservoir_bundle
                                   if reservoir_signals else None),
            reservoir_ablated=not reservoir_signals,
        )
        if forebrain == "random":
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
          # Context-safe generation: ft09's card crossed the old 8192 ceiling
          # and killed a batch mid-run, so the board downsamples instead.
          raw_resp, card = generate_with_board_fallback(
              self.llm, self.sampling_params, card, obs.frame
          )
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
        # Anti-fixation enforcement: after repeated no-effect moves, override
        # the model's choice with an untried action class (directional first,
        # then specials) or an unvisited cell; hold=1 so the model sees the
        # consequence on its very next look.
        # During the exploration phase (floor not yet spent) ONE no-effect move
        # is enough: the entire point of the floor is to buy a wide sample of
        # action effects, so the loop may not repeat a dead class twice.
        exploring = (actions_this_level < budget["exploration_floor"]
                     or changes_this_level < MIN_BOARD_CHANGES)
        if exploring and active_hold > EXPLORATION_HOLD_CAP:
          print(f"    ⏳ exploration phase: hold {active_hold} -> "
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
            print(f"    🔧 harness override: dead_streak={dead_streak} -> "
                  f"forcing ACTION{f_id} (untried class)")
            current_action = GameAction.from_id(f_id)
            current_data = f_data
            active_hold = 1
        issued_hyp = {"id": hid, "prediction": parsed.get("prediction"),
                      "experience": parsed.get("experience", "")}
        # === NEW: explicit ActionIntent (links pre_obs -> chosen action + hyp) ===
        intent = make_action_intent(
            step=t,
            action=int(current_action.value),
            data=current_data,
            hyp=issued_hyp,
            pre_obs_id=pre_obs.observation_id if pre_obs else f"O{t}",
            hold=active_hold,
        )
        action_intents.append(intent)
        last_intent = intent
        # also wire into legacy issued_hyp for existing ledger paths (kept during migration)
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
      # The pre_obs snapped at the top of THIS iteration is the "pre" side of
      # the transition env.step below causes; the next iteration's transition
      # block reads it via prev_pre_obs_id.
      prev_pre_obs_id = pre_obs.observation_id if pre_obs else prev_pre_obs_id
      pre_action_sha = sha256_array(prev_settled) if prev_settled is not None else ""
      last_action_id = int(current_action.value)
      # Legality gate: an action the game does not advertise is silently
      # ignored by the engine (frame unchanged = burned budget), so substitute
      # a legal one. This is what stopped ACTION6 fixation on keyboard games.
      coerced_id, coerced_data = coerce_available_action(
          last_action_id, current_data, obs.available_actions)
      if coerced_id != last_action_id:
        print(f"  🚫 step {t}: ACTION{last_action_id} not in "
              f"{list(obs.available_actions)} -> forced ACTION{coerced_id}")
        current_action = GameAction.from_id(coerced_id)
        current_data = coerced_data
        last_action_id = coerced_id
      elif coerced_data != current_data:
        current_data = coerced_data
      # Every executed action counts against the level's exploration floor and
      # against RHAE once the level is credited.
      actions_this_level += 1
      tried_actions.add(last_action_id)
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
        # obs did not change: the fallback action's transition next iteration
        # must chain from THIS iteration's observation, and no final link
        # should be fabricated for an action the engine never applied.
        prev_pre_obs_id = pre_obs.observation_id if pre_obs else prev_pre_obs_id
        last_exec_acked = False
        fallback_id = int(obs.available_actions[0]) if obs.available_actions else 1
        current_action, current_data, active_hold = (
            GameAction.from_id(fallback_id), None, 0,
        )
        continue

      obs = next_obs
      last_exec_acked = True  # env applied the move: its transition is recordable

      # --- Level bookkeeping: RHAE credits the actions spent on a CLEARED level
      if int(obs.levels_completed) > levels_done:
        level_actions.append(actions_this_level)
        levels_done = int(obs.levels_completed)
        actions_this_level = 0
        changes_this_level = 0
        budget = level_budget(levels_done + 1, game_meta)
        cred = (game_score(game_meta, level_actions, len(level_actions))
                if (game_score is not None and game_meta is not None) else {})
        print(f"  🎯 LEVEL {levels_done}/{int(obs.win_levels)} CLEARED in "
              f"{level_actions[-1]} actions (human baseline "
              f"{budget['human_baseline_actions']} for the next level)")
        if cred:
          print(f"     RHAE so far: {cred['score']} "
                f"(max possible {cred['max_possible']}) "
                f"per-level={cred['level_scores']}")

      # The minimum-action policy is auditable: log the floor countdown so a
      # run that quits early is visibly a policy failure, not a mystery.
      if t % 10 == 0:
        print(f"  ·  step {t}: L{levels_done + 1} "
              f"actions={actions_this_level}/{budget['exploration_floor']} "
              f"changes={changes_this_level}/{MIN_BOARD_CHANGES} (floors) "
              f"levels={int(obs.levels_completed)}/{int(obs.win_levels)} "
              f"state={obs.state.name} tried={sorted(tried_actions)}")

      if int(obs.win_levels) > 0 and int(obs.levels_completed) >= int(obs.win_levels):
        print(f"  🏆 step {t}: ALL {obs.win_levels} LEVELS COMPLETE")
        break
      if obs.state.name == GameState.WIN.name:
        print(f"  🏁 step {t}: WIN")
        break
      if obs.state.name == GameState.GAME_OVER.name and RESET_ON_GAME_OVER:
        # A death is not an exit: RESET puts us back on the same level. Quitting
        # here is what makes a run score 0.0 no matter how well it was playing.
        resets_used += 1
        print(f"  ☠️  step {t}: GAME_OVER -> RESET and retry (reset "
              f"#{resets_used}; abandoning the level would score 0.0)")
        reset_obs = env.step(GameAction.RESET)
        if reset_obs is None:
          print("  ⚠️ RESET returned no frame; ending the game")
          break
        obs = reset_obs
        # The post-reset frame is a new episode: never chain a causal link or
        # an image delta across the discontinuity.
        prev_settled = None
        prev_grid = None
        prev_image = None
        last_exec_acked = False
        active_hold = 0
        fallback_id = int(obs.available_actions[0]) if obs.available_actions else 1
        current_action, current_data = GameAction.from_id(fallback_id), None
      elif obs.state.name == GameState.GAME_OVER.name:
        print(f"  🏁 step {t}: GAME_OVER (retry disabled)")
        break

    # === FINALIZE the last causal link (t=N edge case) ===
    # The in-loop attribution runs at the START of the following turn, so the
    # FINAL action's transition is never recorded by it — the run ends first
    # (WIN/GAME_OVER break or step budget exhausted). Close the chain here for
    # the last executed action regardless of intent status: a held intent was
    # already marked executed in-loop, but it still governs this execution and
    # its transition must chain O{t} -> O{t+1} (terminal observation).
    if (last_exec_acked and prev_settled is not None and obs.frame
        and last_intent is not None):
      final_grid = settled_grid(obs.frame)
      final_post = make_observation_ref(
          t + 1, obs, sha256_array(final_grid),
          frame_summary={"n_layers": len(obs.frame),
                         "nonzero": int(np.count_nonzero(frame_grid(obs.frame)))},
      )
      observation_refs.append(final_post)
      final_delta = observed_delta(
          prev_settled, final_grid,
          click=(last_click.get("x"), last_click.get("y"))
          if (last_click and isinstance(last_click.get("x"), int)
              and isinstance(last_click.get("y"), int)) else None,
      )
      final_event = ("WIN" if obs.state.name == "WIN"
                     else "GAME_OVER" if obs.state.name == "GAME_OVER"
                     else "move")
      final_trans = make_environment_transition(
          step=t,
          pre_obs_id=(pre_obs.observation_id if pre_obs
                      else last_intent.pre_observation_id),
          post_obs_id=final_post.observation_id,
          action_id=last_intent.action_id, delta=final_delta,
          frames=frame_layer_hashes(obs.frame),
          settled_sha=sha256_array(final_grid), event=final_event,
      )
      env_transitions.append(final_trans)
      if last_intent.status == "pending":
        last_intent.status = "executed"
      final_attr = make_effect_attribution(
          step=t, action_id=last_intent.action_id,
          trans_id=final_trans.transition_id, delta=final_delta,
          cause_class=("direct" if final_delta.get("changed") else "null"),
      )
      effect_attributions.append(final_attr)
      print(f"  🔗 finalized causal link {final_trans.transition_id} "
            f"({final_event}, cause_class={final_attr.cause_class})")

    return {
        "game": game_id,
        "model": self.model_id,
        "final_state": obs.state.name,
        "levels_completed": int(obs.levels_completed),
        "win_levels": int(obs.win_levels),
        "steps_taken": len(trial_log),
        "deliberations": len(hypotheses),
        # === Official scoring (RHAE) + minimum-action accounting ===
        # rhae.score is the number the leaderboard would give this game.
        "rhae": (game_score(game_meta, level_actions, len(level_actions))
                 if (game_score is not None and game_meta is not None) else None),
        "level_actions": level_actions,
        "actions_spent_current_level": actions_this_level,
        "board_changes_current_level": changes_this_level,
        "human_baselines": (list(game_meta.baseline_actions)
                            if game_meta is not None else []),
        "level_exploration_floors": (
            [level_budget(i, game_meta)["exploration_floor"]
             for i in range(1, (game_meta.n_levels if game_meta else 0) + 1)]
            if game_meta is not None else []),
        "game_tags": game_tags,
        "resets_used": resets_used,
        "min_actions_policy": {
            "floor": MIN_LEVEL_ACTIONS,
            "baseline_fraction": MIN_BASELINE_FRACTION,
            "min_board_changes": MIN_BOARD_CHANGES,
            "exploration_hold_cap": EXPLORATION_HOLD_CAP,
            "reset_on_game_over": RESET_ON_GAME_OVER,
            "enforce_available_actions": ENFORCE_AVAILABLE_ACTIONS,
        },
        "parse_failures": sum(1 for h in hypotheses if not h.get("parse_ok")),
        "reservoir_novelty_change_correlation": (
            novelty_change_correlation(novelty_hist, change_hist)
            if novelty_change_correlation is not None else None),
        # === NEW explicit causal timeline (separate model deliberation from env transitions) ===
        "observation_refs": [asdict(o) for o in observation_refs],
        "action_intents": [asdict(a) for a in action_intents],
        "env_transitions": [asdict(t) for t in env_transitions],
        "effect_attributions": [asdict(e) for e in effect_attributions],
        # legacy during migration
        "runtime_transitions": runtime_transitions,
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
        [_feedback_prompt(transcript)], self.feedback_params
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

  @modal.method()
  def generate_raw(self, prompt: str) -> str:
    """Single-prompt passthrough (CLI/interactive harness, notebook front-end).

    Same sampling params as the game loop; returns the raw completion text.
    """
    return self.llm.generate([prompt], self.sampling_params
                             )[0].outputs[0].text.strip()


@app.local_entrypoint()
def main(
    game: str = "tn36",
    steps: int = 300,  # human baselines run 171..1843 actions per game
    model: str = DEFAULT_MODEL,
    hold: int = DEFAULT_HOLD,
    warmup: int = 0,
    warmup_game: str = "",
    feedback: bool = False,
    forebrain: str = "qwen",
    seed: int = 0,
    reservoir_signals: str = "on",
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

  # Budget advisory (RHAE-aware): human baselines run 171..1843 actions per
  # game, so a small --steps cannot reach the later levels at all. This never
  # overrides the caller's budget; it states the gap so a "0 levels" result is
  # never misread as a reasoning failure when it is a budget failure.
  if load_game_meta is not None:
    try:
      _meta = load_game_meta(game)
      _human_total = _meta.total_baseline
      if steps < _human_total:
        print(f"⚠️  --steps {steps} < human baseline {_human_total} for {game} "
              f"({_meta.n_levels} levels, per-level {_meta.baseline_actions}): "
              f"later levels are unreachable at this budget. "
              f"Use --steps {_human_total} for full play.")
      else:
        print(f"⏱️  budget {steps} >= human baseline {_human_total} "
              f"(per-level {_meta.baseline_actions})")
    except Exception:  # noqa: BLE001 - advisory only
      pass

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
                                  forebrain=forebrain, seed=seed,
                                  reservoir_signals=(reservoir_signals == "on"))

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
                 "arc_band.py", "arc_spectral_agency.py", "arc_rhae.py"):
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
        "max_model_len": MAX_MODEL_LEN,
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