"""20-step ranked play loop on ls20-9607627b through ArcReservoirBridge.

Per-step policy: rank_actions(legal) -> step(top action). Stored SDK reward
is n_changed (measured pixel diff for the step); levels delta is logged
beside it, NOT stored. Tie-break: among tied top predicted rewards, pick
the least-sampled action.

Writes one trace line per step: feature summary, legal actions, ranked
action, frame-changed flag, n_changed + dx/dy audit, levels delta.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from arc_sdk_bridge import (
    ArcReservoirBridge,
    change_stats,
    encode_arc_frame_features,
    extract_single_layer,
    segment_hashes,
)

GAME_ID = "ls20-9607627b"
N_STEPS = 20


def feat_summary(feat: np.ndarray) -> str:
    hist = feat[:16]
    seg = feat[16:]
    top_color = int(np.argmax(hist))
    return (f"topcolor={top_color}:{float(hist[top_color]):.3f} "
            f"n_obj~{float(seg[0]) * 50:.0f} "
            f"edge={float(seg[5]) * 16:.2f}/{float(seg[6]) * 16:.2f}")


def main() -> None:
    from arc_agi import Arcade
    from arc_agi.local_wrapper import GameAction

    arcade = Arcade()
    env = arcade.make(GAME_ID)
    assert env is not None, f"could not make {GAME_ID}"
    obs = env.reset()
    legal_reset = [int(a) for a in obs.available_actions]
    bridge = ArcReservoirBridge(actions=legal_reset)
    grid0 = extract_single_layer(obs.frame)
    feat0 = bridge.observe_frame(grid0)
    bridge.current_level = int(obs.levels_completed)
    prev_grid = grid0
    prev_levels = int(obs.levels_completed)

    lines: list[str] = []
    header = ("step | feat_summary | n_nodes/n_unique | legal | "
              "ranked_top(action,conf,n) -> engine [tiebreak] | "
              "changed n_changed dx dy bbox | "
              "levels_before->after(delta) | room_before->after | state_norm")
    lines.append(f"# {GAME_ID} ranked play loop, {N_STEPS} steps; "
                 f"stored reward = n_changed, levels delta logged not stored")
    lines.append(f"# reset: {feat_summary(feat0)} legal={legal_reset} "
                 f"levels={prev_levels}")
    lines.append(header)

    for i in range(1, N_STEPS + 1):
        legal_now = [int(a) for a in obs.available_actions] or legal_reset
        ranked = bridge.rank_actions(legal_now)
        # One-time sample prefix: while any legal action is untried (n == 0),
        # step the least-sampled untried action. Expires after each legal
        # action has been stepped once; afterwards the tied-top rule runs
        # unmodified and the ranker may lock -- report the lock, don't patch.
        untried = [p for p in ranked if p.n_neighbors == 0]
        if untried:
            top = min(untried, key=lambda p: bridge.engine_id_for(p.action))
            tiebreak = f"sample-prefix(n={top.n_neighbors})"
        else:
            # Tie-break (widened): among the tied top predicted rewards, pick the
            # least-sampled action -- not only when every prediction is 0.0.
            # Otherwise one 52-px mover locks the same way DOWN did.
            best_r = max(p.predicted_reward for p in ranked)
            tied = [p for p in ranked if p.predicted_reward == best_r]
            if len(tied) > 1:
                top = min(tied, key=lambda p: (p.n_neighbors, bridge.engine_id_for(p.action)))
                tiebreak = f"tied@{best_r:.0f}->least-sampled(n={top.n_neighbors})"
            else:
                top = ranked[0]
                tiebreak = "ranked-top"
        engine_id = bridge.engine_id_for(top.action)
        assert engine_id in legal_now, f"ranked {top.action} not legal in {legal_now}"
        # NOTE: arcengine GameAction is tuple-valued; value lookup fails, so use name.
        engine_act = GameAction[f"ACTION{engine_id}"] if engine_id != 0 else GameAction["RESET"]
        nxt = env.step(engine_act)
        grid = extract_single_layer(nxt.frame)
        stats = change_stats(prev_grid, grid)
        changed = stats["n_changed"] > 0
        levels_after = int(nxt.levels_completed)
        res = bridge.step_transition(
            action=engine_act.name,
            next_grid=grid,
            reward=float(stats["n_changed"]),
            level=levels_after,
            done=False,
        )
        seg = segment_hashes(grid)
        cy, cx = stats["centroid"]
        lines.append(
            f"{i:02d} | {feat_summary(bridge.last_frame_features)} | "
            f"nodes={seg['n_nodes']}/uniq={seg['n_unique']} | "
            f"legal={legal_now} | "
            f"top={top.action}(conf={top.confidence:.3f},n={top.n_neighbors}) "
            f"-> engine={engine_id} [{tiebreak}] | "
            f"changed={changed} n={stats['n_changed']} "
            f"dx={stats['dx']:+.1f} dy={stats['dy']:+.1f} bbox={stats['bbox']} | "
            f"levels {res['levels_before']}->{res['levels_after']}"
            f"({res['levels_delta']:+.0f}) | "
            f"room {res['before_room']}->{res['after_room']} | "
            f"norm={res['state_norm']:.3f}"
        )
        prev_grid = grid
        prev_levels = levels_after
        obs = nxt

    out_path = (Path(__file__).resolve().parent / "arc_bridge_ls20_trace.md")
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"\nwrote {out_path}")


if __name__ == "__main__":
    main()
