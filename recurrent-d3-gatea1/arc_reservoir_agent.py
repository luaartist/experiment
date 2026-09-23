#!/usr/bin/env python3
"""
ARC-AGI-3 offline reservoir agent (real game loop).

Corrected integration: ARC-AGI-3 is an agent game engine (arc_agi + arcengine),
NOT classic ARC grids. Plays real local games, projects each 64x64 int8 frame
into a 4096-d drive -> 729-d leaky reservoir (fading memory), chooses actions,
and records a governance reward (delta levels_completed).

Run:
  python3 arc_reservoir_agent.py --game ls20 --steps 60
"""

from __future__ import annotations

import argparse
import json
import time
import zlib
from datetime import datetime, timezone
import numpy as np

from pathlib import Path
from arc_agi import Arcade, OperationMode
from arcengine import GameAction, GameState
from arc_cognitive_bridge import ArcCognitiveBridge
from arc_spectral_agency import AgencySpectralScanner, SpectralSignature
from arc_band import BandTuner

# C1-v3 I6: reservoir-state entropy diagnostics (logging-only, zero policy
# effect).  Uses the existing cygmath_dsp_engine scipy fallback; the DSP
# singleton touches no RNG so W_in / W_spatial / null_rng streams are
# untouched.  Failure mode is NaN columns, never a policy branch.
import sys as _i6_sys
try:
    _i6_sys.path.insert(
        0,
        '/home/ai-conceptions/workspace/vessel-repo/vessel-production/Prologue/005_workers/worker_3')
    from cygmath_dsp_engine import get_dsp_engine
    _DSP = get_dsp_engine()  # cygmath_available=False path, scipy working
except Exception:
    _DSP = None

from arc_spatial_orphans import (
    OrphanTarget,
    DOWN,
    LEFT,
    RIGHT,
    UP,
    extract_360_peripherals,
    find_spatial_orphans,
    frame_to_image,
    peripheral_energy,
)

ENV_DIR = Path("/home/ai-conceptions/workspace/kaggle_arc_agi3/environment_files")
TRIALS_DIR = Path(__file__).parent / "brain_integration_trials"

RES = 729
CARRY_BETA = 0.35
INPUT_GAIN = 0.60
LEAK_LAMBDA = 0.35
EFFERENCE_GAIN = 0.15
HARMONIC_WEIGHT = 0.05
ACTION_DIM = 7
FRAME_DIM = 64 * 64
GRID = 64

# B2 profile channel -- default OFF.  arc_batch_runner --agent
# reservoir_profile sets these before calling run_game; with PROFILE_DIM == 0
# the reservoir draws are bit-identical to the pre-B2 code (W_prof is drawn
# after W_spatial, so the baseline tensors never see the extra entropy).
PROFILE_FEATURE_FN = None
PROFILE_DIM = 0

# C1-v2 floor instrument -- default OFF.  arc_batch_runner --agent null sets
# this to True before calling run_game.  When on, the action policy is a
# per-game seeded uniform draw over available_actions (seed =
# crc32(game_id) % 2**32, stable across processes; Python's hash() is
# process-salted and must not be used).  All telemetry (reservoir, scanner,
# tuner, qutrit reward) runs unchanged so the three-way arm table shares one
# instrument; forebrain, escape reflex, choose_action and the compartment-11
# sieve are bypassed -- a null agent is pure random valid actions.
NULL_AGENT = False


class FadingMemoryReservoir:
    """Leaky echo-state reservoir: x' = (1-leak)*x + leak*tanh(carry*x + gain*(W_in@u))."""

    def __init__(
        self,
        res: int = RES,
        frame_dim: int = FRAME_DIM,
        action_dim: int = ACTION_DIM,
        seed: int = 42,
        prof_dim: int = 0,
    ) -> None:
        rng = np.random.default_rng(seed)
        self.W_in = rng.standard_normal((res, frame_dim)).astype(np.float32)
        self.W_in /= np.sqrt(frame_dim)
        # Efference copy: maps discrete action -> state-space drive (agency loop).
        self.W_action = (rng.standard_normal((res, action_dim)) * 0.05).astype(np.float32)
        self.action_dim = action_dim
        # Spatial readout: transposed linear layer 729 -> 64x64 for ACTION6 argmax
        self.W_spatial = rng.standard_normal((GRID * GRID, res)).astype(np.float32)
        self.W_spatial /= np.sqrt(res)
        # B2 profile channel: drawn AFTER W_spatial and only when prof_dim > 0,
        # so prof_dim == 0 leaves the rng stream untouched (bit-identical baseline).
        if prof_dim > 0:
            self.W_prof = (rng.standard_normal((res, prof_dim))
                           / np.sqrt(prof_dim)).astype(np.float32)
        else:
            self.W_prof = None
        self.x = np.zeros(res, dtype=np.float32)
        self.history: list[np.ndarray] = []

    def step(self, drive: np.ndarray, action_id: int | None = None,
             prof: np.ndarray | None = None) -> np.ndarray:
        """Closed-loop step: frame drive + efference copy + optional profile channel."""
        eff = np.zeros(self.action_dim, dtype=np.float32)
        if action_id is not None and 0 <= action_id < self.action_dim:
            eff[action_id] = 1.0
        pre = (
            CARRY_BETA * self.x
            + INPUT_GAIN * (self.W_in @ drive)
            + EFFERENCE_GAIN * (self.W_action @ eff)
        )
        if prof is not None and self.W_prof is not None:
            # Same INPUT_GAIN as the frame drive: the C1 ablation adds a frozen
            # feature pathway, it does not retune the existing one.
            pre = pre + INPUT_GAIN * (self.W_prof @ prof)
        act = np.tanh(pre.astype(np.float64)).astype(np.float32)
        self.x = (1.0 - LEAK_LAMBDA) * self.x + LEAK_LAMBDA * act
        self.history.append(self.x.copy())
        return self.x

    def spatial_argmax(self) -> tuple[int, int]:
        """Project 729-d state onto the 64x64 grid; return argmax (u, v)."""
        flat = self.W_spatial @ self.x
        idx = int(np.argmax(flat))
        return idx % GRID, idx // GRID


def frame_to_drive(frame) -> np.ndarray:
    """Collapse frame layers into a 4096-d float drive (max over layers)."""
    if not frame:
        return np.zeros(FRAME_DIM, dtype=np.float32)
    img = frame[0].astype(np.float32)
    for layer in frame[1:]:
        img = np.maximum(img, layer.astype(np.float32))
    mx = float(img.max()) if img.size else 1.0
    if mx > 0:
        img = img / mx
    return img.reshape(-1).astype(np.float32)


def _complex_data(state_vec, res=None) -> dict:
    """Coordinates for complex ACTION6 (must be in [0, 63]).

    Prefer spatial_argmax projection of the 729-d state onto the 64x64 grid;
    fall back to the state-based heuristic if no reservoir is provided.
    """
    if res is not None:
        x, y = res.spatial_argmax()
        return {"x": int(x) % 64, "y": int(y) % 64}
    return {"x": int(abs(int(state_vec[0] * 100)) % 64),
            "y": int(abs(int(state_vec[1] * 100)) % 64)}


def choose_action(state_vec, available_actions, res=None):
    """Deterministic-but-state-dependent action choice from the available set."""
    acts = [GameAction.from_id(a) for a in available_actions]
    if not acts:
        return GameAction.RESET, None
    if len(acts) == 1:
        action = acts[0]
        return action, (_complex_data(state_vec, res) if action.is_complex() else None)
    k = len(acts)
    scores = [np.mean(state_vec[j::k]) for j in range(k)]
    action = acts[int(np.argmax(scores))]
    return action, (_complex_data(state_vec, res) if action.is_complex() else None)


def escape_limit_cycle(state_vec, available_actions, last_actions, res=None):
    """Limit-cycle escape reflex: pick the action least like recent history.

    v_escape = proj_⊥(x_t − x_{t−1}) — shift the actuator projection directly
    away from the loop direction. Practically: exclude recent actions and, for
    complex ACTION6, jump the click to the opposite corner of the grid.
    """
    acts = [GameAction.from_id(a) for a in available_actions]
    if not acts:
        return GameAction.RESET, None
    recent = set(last_actions[-5:]) if last_actions else set()
    candidates = [a for a in acts if a not in recent] or acts
    k = len(candidates)
    idx = int(np.argmax([np.mean(state_vec[j::k]) for j in range(k)])) % k
    action = candidates[idx]
    data = None
    if action.is_complex():
        if res is not None:
            x, y = res.spatial_argmax()
            data = {"x": int((x + 32) % 64), "y": int((y + 32) % 64)}
        else:
            data = _complex_data(state_vec, None)


    return action, data


def action_signature(action: GameAction, data: dict | None) -> tuple:
    """Stable signature for the current trial's observed action history."""
    if action.is_complex() and data:
        return action.name, int(data.get("x", -1)), int(data.get("y", -1))
    return (action.name,)


def action_sieve(action, data, fatal_signatures, available_actions, res):
    """Compartment-11 runtime sieve based on observed fatal transitions only."""
    if action_signature(action, data) not in fatal_signatures:
        return action, data, False
    safe = [GameAction.from_id(a) for a in available_actions
            if action_signature(GameAction.from_id(a), None) not in fatal_signatures]
    if not safe:
        return action, data, False
    candidate = safe[0]
    candidate_data = _complex_data(res.x, res) if candidate.is_complex() else None
    return candidate, candidate_data, True


def speculative_probe_name(action, available_actions) -> str:
    """Name the next available action held in the speculative VLIW slot."""
    for raw in available_actions:
        candidate = GameAction.from_id(raw)
        if candidate is not action:
            return candidate.name
    return "NONE"


def _classify_termination(game_id: str) -> tuple:
    """C1-v3 I2 dispatch: classify a game's termination organ from its own
    source file (logging-only, no policy effect).  Returns
    (term_type, term_value).  Reads ONE game directory only --
    no workspace-wide scan.  Known organs:
      step_budget -- e.g. cd82 'self.iewrsdwok = N'
      lives       -- e.g. ft09 sve/lph() + level data 'kCv': N
    """
    import re as _re2
    try:
        gdir = ENV_DIR / game_id
        if not gdir.is_dir():
            return ("unknown", -1)
        subs = [p for p in gdir.iterdir() if p.is_dir()]
        src_txt = ""
        for sub in sorted(subs):
            cand = sub / f"{game_id}.py"
            if cand.is_file():
                src_txt = cand.read_text()
                break
        if not src_txt:
            return ("unknown", -1)
        m = _re2.search(r"self\.iewrsdwok\s*=\s*(\d+)", src_txt)
        if m:
            return ("step_budget", int(m.group(1)))
        if "def lph" in src_txt and "lpw" in src_txt:
            # kCv appears once per level; the governing budget is the max.
            import re as _re3
            ks = [int(v) for v in _re3.findall(r"\"kCv\"\s*:\s*(\d+)", src_txt)]
            return ("lives", max(ks) if ks else -1)
        if "self.lose()" in src_txt:
            return ("event_driven", -1)
        return ("unknown", -1)
    except Exception:
        return ("error", -1)


def run_game(arc: Arcade, game_id: str, steps: int, trial_dir: Path) -> dict:
    env = arc.make(game_id)
    if env is None:
        return {"game": game_id, "error": "env not found"}

    res = FadingMemoryReservoir(seed=42, prof_dim=PROFILE_DIM)
    scanner = AgencySpectralScanner(state_dim=RES, action_dim=ACTION_DIM, p_pole=0.92, seed=42)
    tuner = BandTuner(tones=31)
    heading_dir = UP
    metrics_rows: list[dict] = []
    errors: list[str] = []
    start = time.time()

    fd = env.reset()
    total_actions = 0
    # C1-v3 I2 dispatch: classify ONCE at game start, log into every row.
    # Pure read of this game's own source dir; no policy effect.
    try:
        _i2_term_type, _i2_term_value = _classify_termination(game_id)
    except Exception:
        _i2_term_type, _i2_term_value = "error", -1
    last_action_id: int | None = None
    last_score = 0
    gov_rewards: list[float] = []
    qutrit_rewards: list[float] = []
    prev_orphan_score = 0.0
    spectral_telemetry: list[dict] = []
    success_proxy = 0.0
    final_state = "n/a"
    frame_history: list[np.ndarray] = []
    state_history: list[np.ndarray] = []
    fatal_signatures: set[tuple] = set()
    sieve_count = 0
    orphan_count = 0
    win_levels = 0
    prev_phase = None
    phase_velocities: list[float] = []
    last_actions: list[GameAction] = []
    bridge = ArcCognitiveBridge(mode="combinatorial_tree")
    hypothesis_history: list[dict] = []
    semantic_cards: list[dict] = []
    pending_level_delta = 0
    escape_count = 0
    previous_state_vec: np.ndarray | None = None
    STUCK_THRESHOLD = 0.005
    # C1-v2 floor instrument: one draw-stream per game, keyed by crc32(game_id)
    # so the same game always replays the same action sequence across processes
    # (Python's hash() is process-salted -- never use it for a seed).
    null_rng = (np.random.default_rng(zlib.crc32(game_id.encode()) % (1 << 32))
                if NULL_AGENT else None)
    for t in range(steps):

        drive = frame_to_drive(fd.frame)
        prof = (PROFILE_FEATURE_FN(fd.frame)
                if (PROFILE_FEATURE_FN is not None and PROFILE_DIM) else None)
        state_vec = res.step(drive, last_action_id, prof=prof)

        # Agency residual + Koopman spectral scan (efference-copy based self-model)
        agency_surprise, signature = scanner.record_transition_and_evaluate(state_vec, last_action_id)
        spectral_telemetry.append(signature.as_dict())

        tail = res.history[-2:] if len(res.history) >= 2 else [drive, drive]
        waveform = float(np.linalg.norm(tail[-1] - tail[-2]))

        # Phase angle of the reservoir state (normalized alpha -> Bloch phase)
        norm = float(np.linalg.norm(state_vec))
        phase = np.arctan2(float(state_vec[1]), float(state_vec[0])) if norm > 1e-9 else 0.0
        phase_velocity = abs(phase - prev_phase) if prev_phase is not None else 0.0
        prev_phase = phase
        phase_velocities.append(phase_velocity)

        image = frame_to_image(fd.frame)
        frame_history.append(image)

        # 360-degree egocentric retina: what is ahead vs. behind the body's focus.
        char_x, char_y = res.spatial_argmax()
        cues = extract_360_peripherals(image, (char_x, char_y), heading_dir, radius=4)
        periph = peripheral_energy(cues)

        # ATMR harmonic tuner: Bloch phase -> 31-tone degree -> consonance -> affordance.
        tune = tuner.tune(phase, state_vec)
        state_history.append(state_vec.copy())
        if len(frame_history) > 30:
            frame_history.pop(0)
            state_history.pop(0)

        orphan_target: OrphanTarget | None = find_spatial_orphans(frame_history, state_history)
        if orphan_target is not None:
            orphan_count += 1
        stuck = bool(t > 10 and phase_velocity < STUCK_THRESHOLD)


        state_perturbation = (
            float(np.linalg.norm(state_vec - previous_state_vec))
            if previous_state_vec is not None else 0.0
        )
        previous_state_vec = state_vec.copy()
        orphan_score = orphan_target.score if orphan_target is not None else 0.0
        should_deliberate, trigger = bridge.should_deliberate(
            t, phase_velocity, orphan_score, pending_level_delta, state_perturbation
        )
        if NULL_AGENT:
            # C1-v2 floor instrument: uniform draw over the valid set.
            # Forebrain, hold, escape reflex and choose_action are all
            # bypassed -- this arm measures the budget floor, not a policy.
            _acts = [GameAction.from_id(a) for a in fd.available_actions]
            if not _acts:
                action, data = GameAction.RESET, None
            else:
                action = _acts[int(null_rng.integers(len(_acts)))]
                data = ({"x": int(null_rng.integers(64)),
                         "y": int(null_rng.integers(64))}
                        if action.is_complex() else None)
            escape_mode = "null_random"
        elif should_deliberate:
            hypothesis = bridge.deliberate(
                game_name=game_id,
                step=t,
                available_actions=list(fd.available_actions),
                blocked_actions=sorted(fatal_signatures, key=str),
                orphan_coords=(orphan_target.x, orphan_target.y) if orphan_target else (32, 32),
                orphan_score=orphan_score,
                phase_velocity=phase_velocity,
                recent_actions=[int(action.value) for action in last_actions[-5:]],
                trigger=trigger,
            )
            hypothesis_history.append(hypothesis.as_dict())
            semantic_cards.append({
                "game": game_id,
                "step": t,
                "somatic_state": "LIMIT_CYCLE_STUCK" if stuck else "STATE_TRANSITION",
                "phase_velocity": phase_velocity,
                "recent_actions": [int(action.value) for action in last_actions[-5:]],
                "fatal_signatures_blocked": [list(sig) for sig in sorted(fatal_signatures, key=str)],
                "high_variance_orphan": orphan_target.as_dict() if orphan_target else None,
                "available_actions": list(fd.available_actions),
                "trigger": trigger,
            })
            action = GameAction.from_id(hypothesis.action)
            data = hypothesis.data
            escape_mode = f"forebrain_{trigger}"
        elif bridge.current_plan is not None and bridge.active_hold > 0:
            hypothesis = bridge.current_plan
            action = GameAction.from_id(hypothesis.action)
            data = hypothesis.data
            escape_mode = "forebrain_hold"
        elif stuck and orphan_target is not None and 6 in fd.available_actions:
            action = GameAction.ACTION6
            data = {"x": orphan_target.x, "y": orphan_target.y}
            escape_count += 1
            escape_mode = "orphan_directed"
        elif stuck:
            action, data = escape_limit_cycle(state_vec, fd.available_actions,
                                              last_actions, res)
            escape_count += 1
            escape_mode = "fallback_orthogonal"
        else:
            action, data = choose_action(state_vec, fd.available_actions, res)
            escape_mode = "none"

        if NULL_AGENT:
            # Fatal-signature rerouting is a policy; the null arm has none.
            sieve_changed = False
        else:
            action, data, sieve_changed = action_sieve(
                action, data, fatal_signatures, fd.available_actions, res
            )
            if sieve_changed:
                sieve_count += 1

        if action.is_complex():
            if not isinstance(data, dict) or "x" not in data or "y" not in data:
                data = _complex_data(state_vec, res)
            data = {"x": int(data["x"]) % 64, "y": int(data["y"]) % 64}
        else:
            data = None

        last_actions.append(action)
        last_action_id = int(action.value)
        if last_action_id in (UP, DOWN, LEFT, RIGHT):
            heading_dir = last_action_id
        total_actions += 1
        nxt = env.step(action, data=data, reasoning={
            "desired_action": action.name,
            "reservoir_norm": norm,
            "waveform": waveform,
            "phase_velocity": phase_velocity,
            "escape": stuck,
            "escape_mode": escape_mode,
            "orphan_target": orphan_target.as_dict() if orphan_target else None,
            "sieve_changed": bool(sieve_changed),
        })
        if nxt is None:
            errors.append(f"step {t}: env.step returned None")
            break

        if nxt.state is GameState.GAME_OVER:
            fatal_signatures.add(action_signature(action, data))

        reward = float(nxt.levels_completed - last_score)
        last_score = nxt.levels_completed
        gov_rewards.append(reward)
        pending_level_delta = int(reward)
        win_levels = nxt.win_levels
        success_proxy = float(nxt.levels_completed) / max(float(win_levels), 1.0)

        # Qutrit governance reward: R_env + delta(orphan_score) + I(Δθ > threshold) * 0.1
        orphan_delta = orphan_score - prev_orphan_score
        prev_orphan_score = orphan_score
        qutrit_intrinsic = (
            float(orphan_delta)
            + (0.1 if phase_velocity > STUCK_THRESHOLD else 0.0)
            + HARMONIC_WEIGHT * float(tune["consonance"])
        )
        qutrit_reward = reward + qutrit_intrinsic
        qutrit_rewards.append(qutrit_reward)

        # C1-v3 I6: reservoir-state entropy snapshot.  Logging-only: computed
        # here, consumed by nothing.  Sampled every 10 steps; failure mode is
        # NaN columns, never a policy branch.  sampling_rate stays 250.0
        # (dimensionless for res.x; spectral axis is spatial here).
        _i6_feats: dict = {}
        if _DSP is not None and (t % 10 == 0):
            try:
                _i6_feats = _DSP.extract_all_features(
                    np.asarray(state_vec, dtype=np.float64))
            except Exception:
                _i6_feats = {}

        metrics_rows.append({
            "res_shannon": round(float(_i6_feats.get("shannon_entropy", float("nan"))), 5),
            "res_spectral": round(float(_i6_feats.get("spectral_entropy", float("nan"))), 5),
            "res_sample": round(float(_i6_feats.get("sample_entropy", float("nan"))), 5),
            "res_theta_beta": round(float(_i6_feats.get("theta_beta_ratio", float("nan"))), 5),
            "res_alpha_peak": round(float(_i6_feats.get("alpha_peak_freq", float("nan"))), 3),
            "step": t,
            "action": action.name,
            "state": nxt.state.name,
            "levels_completed": nxt.levels_completed,
            "win_levels": win_levels,
            "reward": reward,
            "success_proxy": round(success_proxy, 4),
            "reservoir_norm": round(norm, 4),
            "waveform": round(waveform, 4),
            "phase_velocity": round(phase_velocity, 5),
            "escape": 1 if stuck else 0,
            "escape_mode": escape_mode,
            "orphan_x": orphan_target.x if orphan_target else "",
            "orphan_y": orphan_target.y if orphan_target else "",
            "orphan_score": round(orphan_target.score, 5) if orphan_target else 0.0,
            "vliw_primary_action": action.name,
            "vliw_speculative_probe": speculative_probe_name(action, fd.available_actions),
            "vliw_orphan_target": f"{orphan_target.x},{orphan_target.y}" if orphan_target else "NONE",
            "vliw_recovery_phase": "HOLD" if stuck else "ACTIVE",
            "forebrain_trigger": trigger if should_deliberate else "hold" if bridge.active_hold > 0 else "none",
            "hypothesis_action": bridge.current_plan.action if bridge.current_plan is not None else "",
            "hypothesis_hold_remaining": bridge.active_hold,
            "sieve_changed": 1 if sieve_changed else 0,
            "frame_layers": len(nxt.frame),
            "agency_surprise": round(agency_surprise, 5),
            "spectral_radius": round(signature.spectral_radius, 5),
            "phase_coherence": round(signature.phase_coherence, 5),
            "is_periodic_attractor": 1 if signature.is_periodic_attractor else 0,
            "aperture_f_stop": signature.aperture_f_stop,
            "qutrit_intrinsic": round(qutrit_intrinsic, 5),
            "qutrit_reward": round(qutrit_reward, 5),
            "tune_degree": int(tune["degree"]),
            "harmonic_consonance": round(float(tune["consonance"]), 5),
            "affordance": tune["affordance"],
            "tonic_f0": tune["tonal_key"]["tonic_f0"],
            "key_mode": tune["tonal_key"]["mode"],
            "front_cue": round(periph.get("front_cue", 0.0), 4),
            "rear_cue": round(periph.get("rear_cue", 0.0), 4),
            "left_cue": round(periph.get("left_cue", 0.0), 4),
            "right_cue": round(periph.get("right_cue", 0.0), 4),




        })

        # C1-v3 I1/I3/I4/I5: environment-facing instruments, logging-only.
        # _action_count / iewrsdwok = deadline utilization (cd82.py:610-611).
        # valid_count sampled every 10 = action-space collapse detector.
        # board sha256 delta = productive-vs-null discriminator.
        # full_reset observer = H3 runtime check (base_game.py:321).
        try:
            _inner = (getattr(env, "game", None) or
                      getattr(env, "_game", None) or
                      getattr(env, "_env", None) or
                      getattr(env, "fd", None))
            _i1_n = int(getattr(_inner, "_action_count", -1)) if _inner is not None else int(getattr(env, "_action_count", -1))
        except Exception:
            _i1_n = -1
        try:
            _inner2 = (getattr(env, "game", None) or
                       getattr(env, "_game", None) or
                       getattr(env, "_env", None) or
                       getattr(env, "fd", None))
            _i1_deadline = int(getattr(_inner2, "iewrsdwok", -1)) if _inner2 is not None else int(getattr(env, "iewrsdwok", -1))
        except Exception:
            _i1_deadline = -1
        try:
            _i3_valid = int(len(fd.available_actions))
        except Exception:
            _i3_valid = -1
        try:
            import hashlib as _i4_hl
            _i4_board = _i4_hl.sha256(
                np.asarray(image, dtype=np.int8).tobytes()).hexdigest()[:16]
        except Exception:
            _i4_board = ""
        try:
            _i5_full = int(bool(getattr(fd, "full_reset", False)))
        except Exception:
            _i5_full = -1
        try:
            # Previous STEP's board (metrics_rows[-2]); [-1] is the row just
            # appended above, which has no i4_board yet at compare time.
            _i4_prev = metrics_rows[-2].get("i4_board", "") if len(metrics_rows) >= 2 else ""
            _i35_changed = 0 if (not _i4_prev or not _i4_board) else (
                0 if _i4_prev == _i4_board else 1)
        except Exception:
            _i35_changed = -1
        metrics_rows[-1].update({
            "i1_action_count": _i1_n,
            "i2_iewrsdwok": _i1_deadline,
            "i2_term_type": _i2_term_type,
            "i2_term_value": _i2_term_value,
            "i3_valid_count": (_i3_valid if (t % 10 == 0) else ""),
            "i4_board": _i4_board,
            "i4_board_changed": _i35_changed,
            "i5_full_reset": _i5_full,
        })

        fd = nxt
        final_state = fd.state.name
        if fd.state in (GameState.WIN, GameState.GAME_OVER):
            break

    elapsed = time.time() - start
    result = {
        "game": game_id,
        "actions_taken": total_actions,
        "final_state": final_state,
        "levels_completed": last_score,
        "win_levels": win_levels,
        "success_proxy": round(success_proxy, 4),
        "total_reward": float(np.sum(gov_rewards)) if gov_rewards else 0.0,
        "mean_waveform": round(float(np.mean([m["waveform"] for m in metrics_rows])), 4) if metrics_rows else 0.0,
        "mean_phase_velocity": round(float(np.mean(phase_velocities)), 5) if phase_velocities else 0.0,
        "escape_count": escape_count,
        "orphan_count": orphan_count,
        "sieve_count": sieve_count,
        "hypothesis_count": len(hypothesis_history),
        "semantic_card_count": len(semantic_cards),
        "semantic_cards": semantic_cards,
        "spectral_telemetry": spectral_telemetry,
        "mean_agency_surprise": round(float(np.mean([m["agency_surprise"] for m in metrics_rows])), 5) if metrics_rows else 0.0,
        "mean_spectral_radius": round(float(np.mean([m["spectral_radius"] for m in metrics_rows])), 5) if metrics_rows else 0.0,
        "qutrit_total_reward": round(float(np.sum(qutrit_rewards)), 5) if qutrit_rewards else 0.0,
        "mean_harmonic_consonance": round(float(np.mean([m["harmonic_consonance"] for m in metrics_rows])), 5) if metrics_rows else 0.0,
        "hypotheses": hypothesis_history,
        "fatal_signatures": [list(sig) for sig in sorted(fatal_signatures, key=str)],
        "elapsed_sec": round(elapsed, 3),
        "errors": errors,
    }

    if metrics_rows:
        with open(trial_dir / "metrics.csv", "w") as f:
            f.write(",".join(metrics_rows[0].keys()) + "\n")
            for row in metrics_rows:
                f.write(",".join(str(v) for v in row.values()) + "\n")

    return result


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--game", default="ls20")
    ap.add_argument("--steps", type=int, default=60)
    args = ap.parse_args()

    arc = Arcade(operation_mode=OperationMode.OFFLINE, environments_dir=str(ENV_DIR))
    n_env = len(arc.get_environments())
    print(f"[arc_reservoir_agent] offline environments available: {n_env}")

    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    trial_dir = TRIALS_DIR / f"{ts}_{args.game}_reservoir_agent"
    trial_dir.mkdir(parents=True, exist_ok=True)

    result = run_game(arc, args.game, args.steps, trial_dir)

    (trial_dir / "trial_log.json").write_text(json.dumps(result, indent=2))
    (trial_dir / "errors.txt").write_text("\n".join(result["errors"]) or "(no errors)")
    (trial_dir / "README.md").write_text(
        "# Trial {ts} — {game} offline reservoir agent\n\n"
        "Real arc_agi/arcengine loop. 64x64 int8 frames -> 729-d drive -> leaky "
        "reservoir (beta={cb}, gain={ig}, leak={ll}).\n\n"
        "```json\n{payload}\n```\n".format(
            ts=ts, game=args.game, cb=CARRY_BETA, ig=INPUT_GAIN, ll=LEAK_LAMBDA,
            payload=json.dumps(result, indent=2),
        )
    )
    (trial_dir / "submission.jsonl").write_text(
        json.dumps({"game": args.game,
                    "actions_taken": result["actions_taken"],
                    "levels_completed": result["levels_completed"]}) + "\n"
    )

    print(json.dumps(result, indent=2))
    print(f"[arc_reservoir_agent] trial written to {trial_dir}")


if __name__ == "__main__":
    main()
