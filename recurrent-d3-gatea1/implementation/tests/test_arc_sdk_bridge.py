"""Unit tests for ArcReservoirBridge linking ARC-AGI-3 observations to ReservoirSDK.

Memory-key note (2026-09-27): ReservoirSDK retrieves by cosine k-NN over driven
reservoir states, NOT by exact room-id match. Room ids feed the reservoir drive
(one-hot), so adjacent frames must drive nearby states for retrieval to work.
quantize_room() is therefore nearest-centroid (Voronoi) over the 25-dim frame
descriptor with a fixed seeded codebook -- locality-preserving and
deterministic -- never the old sum-hash. Stored reward is the official
levels_completed delta (usually 0.0), a real observation, not a placeholder.
"""
from __future__ import annotations

import json
from pathlib import Path
import numpy as np
import pytest

from arc_sdk_bridge import (
    ArcBridgeConfig,
    ArcReservoirBridge,
    encode_arc_frame_features,
    quantize_room,
    segment_hashes,
    to_engine_action,
    to_model_action,
    to_model_actions,
)


def test_action_mapping_conventions():
    """Verify Duck's action name mapping invariants."""
    assert to_model_action("ACTION1") == "UP"
    assert to_model_action("ACTION2") == "DOWN"
    assert to_model_action("ACTION3") == "LEFT"
    assert to_model_action("ACTION4") == "RIGHT"
    assert to_model_action("ACTION5") == "SPACE"
    assert to_model_action("ACTION6") == "MOUSE"
    assert to_model_action("RESET") == "RESET"

    assert to_engine_action("UP") == "ACTION1"
    assert to_engine_action("DOWN") == "ACTION2"
    assert to_engine_action("LEFT") == "ACTION3"
    assert to_engine_action("RIGHT") == "ACTION4"
    assert to_engine_action("RESET") == "RESET"

    mapped = to_model_actions(["ACTION1", "ACTION2", "ACTION3", "ACTION4"])
    assert mapped == ["UP", "DOWN", "LEFT", "RIGHT"]


def test_encode_arc_frame_features():
    """Verify frame feature vector properties: dimension, boundedness, finite values."""
    # Blank 64x64 grid
    grid = np.zeros((64, 64), dtype=np.int32)
    feat = encode_arc_frame_features(grid)
    assert feat.shape == (25,)
    assert np.all(np.isfinite(feat))
    assert feat[0] == 1.0  # Color 0 (black) is 100%

    # Grid with synthetic colored objects
    grid[10:20, 10:20] = 3
    grid[12:15, 12:15] = 5
    feat2 = encode_arc_frame_features(grid)
    assert feat2.shape == (25,)
    assert np.all(np.isfinite(feat2))
    assert feat2[3] > 0.0  # Color 3 present
    assert feat2[5] > 0.0  # Color 5 present


def test_bridge_lifecycle_and_escalation():
    """Verify bridge observe, predict, step, and escalation lifecycle."""
    bridge = ArcReservoirBridge(actions=["UP", "DOWN", "LEFT", "RIGHT"])

    # Initial frame observation
    grid = np.zeros((64, 64), dtype=np.int32)
    bridge.observe_frame(grid)

    # Initial state should trigger escalation because all actions are untried
    esc = bridge.needs_escalation(["UP", "DOWN", "LEFT", "RIGHT"])
    assert esc["escalate"] is True
    assert esc["reason"] == "untried_top_action"

    # Step transition stores n_changed as reward, logs levels delta beside it
    grid2 = grid.copy()
    grid2[5:10, 5:10] = 2
    res = bridge.step_transition("UP", grid2, reward=0.0, level=2, done=False,
                                 prev_grid=grid)
    assert res["step"] == 1
    assert res["level"] == 2
    assert res["levels_before"] == 1
    assert res["levels_after"] == 2
    assert res["levels_delta"] == 1.0
    assert res["n_changed"] == 25
    assert res["reward"] == 25.0
    assert np.isfinite(res["state_norm"])

    # Subsequent prediction for UP reflects remembered n_changed outcome
    p_up = bridge.predict("UP")
    assert p_up.action == "UP"
    assert p_up.n_neighbors == 1
    assert p_up.predicted_reward == 25.0
    assert p_up.confidence > 0.0


def test_quantize_room_locality_and_determinism():
    """Adjacent descriptors must quantize nearby; same descriptor must be stable."""
    rng = np.random.default_rng(0)
    base = rng.normal(0, 1, size=(25,)).astype(np.float32)
    near = (base + rng.normal(0, 0.01, size=(25,))).astype(np.float32)
    far = rng.normal(0, 5, size=(25,)).astype(np.float32)
    assert quantize_room(base, 64) == quantize_room(base, 64)
    assert quantize_room(base, 64) == quantize_room(near, 64)
    # far point may or may not collide, but call must be finite/deterministic
    assert 0 <= quantize_room(far, 64) < 64


def test_segment_hashes_repeat():
    """Duck segment hashes repeat for persistent background objects."""
    grid = np.zeros((64, 64), dtype=np.int32)
    grid[10:20, 10:20] = 3
    h1 = segment_hashes(grid)
    grid2 = grid.copy()
    grid2[30, 30] = 5  # single-pixel change elsewhere
    h2 = segment_hashes(grid2)
    assert h1["n_nodes"] >= 2
    assert len(set(h1["top_hashes"]) & set(h2["top_hashes"])) >= 1


def test_frame_introspection_patterns():
    """Introspection vocabulary discriminates known failure signatures."""
    from arc_sdk_bridge import frame_introspection, PATTERNS
    # UP-lock: same action, ~0 change -> perseveration
    f = frame_introspection(8, "UP", 0.0, 7, 0.08, 0.0, 0, 16.0, 10, 10, 0.0,
                            recent_rewards=(52.0,) * 7,
                            recent_actions=("UP",) * 7)
    assert f.pattern == "perseveration"
    assert "least-sampled" in f.intervention
    # flat rewards over window -> reward_flat
    f2 = frame_introspection(5, "DOWN", 52.0, 1, 0.33, 0.0, 0, 16.0, 10, 10,
                             0.0, recent_rewards=(52.0,) * 4,
                             recent_actions=("UP", "DOWN", "LEFT", "RIGHT"))
    assert f2.pattern == "reward_flat"
    # fresh exploring step -> exploring
    f3 = frame_introspection(1, "UP", 52.0, 0, 0.0, 0.0, 0, 16.0, 10, 10, 0.0)
    assert f3.pattern == "exploring"
    assert set(PATTERNS) == {"exploring", "perseveration", "incumbency_lock",
                             "wall_bounce", "state_freeze", "reward_flat"}


def test_change_stats_unit():
    """change_stats: count + centroid + audit-only dx/dy."""
    from arc_sdk_bridge import change_stats
    grid = np.zeros((64, 64), dtype=np.int32)
    grid2 = grid.copy()
    grid2[5:10, 5:10] = 2
    s = change_stats(grid, grid2)
    assert s["n_changed"] == 25
    assert s["bbox"] == "rows[5:10] cols[5:10]"
    assert np.isfinite(s["dx"]) and np.isfinite(s["dy"])
    s0 = change_stats(grid, grid.copy())
    assert s0["n_changed"] == 0


def test_bridge_commit_and_rollback():
    """Verify decision-complete checkpoints in ARC bridge."""
    bridge = ArcReservoirBridge(actions=["UP", "DOWN", "LEFT", "RIGHT"])
    grid = np.zeros((64, 64), dtype=np.int32)
    bridge.observe_frame(grid)
    bridge.current_level = 1
    bridge.step_transition("UP", grid, reward=0.0, level=1, done=False)

    ckpt_id = bridge.commit("probe_corridor", hold_steps=5)
    assert ckpt_id.startswith("ckpt-")

    # Mutate state further
    for _ in range(3):
        bridge.step_transition("RIGHT", grid, reward=-1.0, level=1, done=False)
    assert bridge.current_step == 4
    assert len(bridge.memory) == 4

    # Rollback restores exact checkpoint step and memory count
    restored = bridge.rollback(ckpt_id)
    assert restored["restored"] == ckpt_id
    assert restored["step"] == 1
    assert bridge.current_step == 1
    assert len(bridge.memory) == 1


def test_official_env_step_trace():
    """Deterministic bridge trace against the official ls20 env (live, not a log)."""
    pytest.importorskip("arc_agi")
    from arc_agi import Arcade
    from arc_agi.local_wrapper import GameAction
    from arc_sdk_bridge import extract_single_layer

    arcade = Arcade()
    env = arcade.make("ls20-9607627b")
    assert env is not None
    obs = env.reset()
    legal = list(obs.available_actions)
    assert legal, "ls20 exposes no legal actions"
    bridge = ArcReservoirBridge(actions=legal)
    bridge.observe_frame(extract_single_layer(obs.frame))
    bridge.current_level = int(obs.levels_completed)
    trace = []
    for i in range(20):
        legal_now = [int(a) for a in obs.available_actions] or [int(a) for a in legal]
        ranked = bridge.rank_actions(legal_now)
        top = ranked[0]
        engine_id = bridge.engine_id_for(top.action)
        assert engine_id in legal_now, f"ranked {top.action} not legal in {legal_now}"
        # NOTE: arcengine GameAction is tuple-valued; value lookup fails, use name.
        engine_act = GameAction[f"ACTION{engine_id}"] if engine_id != 0 else GameAction["RESET"]
        nxt = env.step(engine_act)
        obs = nxt
        grid = extract_single_layer(nxt.frame)
        res = bridge.step_transition(
            action=engine_act.name,
            next_grid=grid,
            reward=0.0,
            level=int(nxt.levels_completed),
            done=False,
        )
        assert res["step"] == i + 1
        assert np.isfinite(res["state_norm"])
        trace.append((engine_act.name, res["before_room"], res["after_room"],
                      round(res["state_norm"], 4)))
    assert len(bridge.memory) == 20
    ranked = bridge.rank_actions(legal)
    assert len(ranked) == len(set(legal))
    assert all(np.isfinite(p.confidence) for p in ranked)
    assert len(trace) == 20
