"""20-step ranked play loop on ls20-9607627b through ArcReservoirBridge.

Per-step policy: rank_actions(legal) -> step(top action). No hardcoded
action sequence. Stored reward = levels_completed delta (official field).

Writes one trace line per step: feature summary, legal actions, ranked
action, frame-changed flag, levels delta.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from arc_sdk_bridge import (
    ArcReservoirBridge,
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
    header = ("step | feat_summary | n_nodes/n_unique | legal(model) | "
              "ranked_top(action,conf,n) | frame_changed | "
              "levels_before->after(delta) | room_before->after | state_norm")
    lines.append(f"# {GAME_ID} ranked play loop, {N_STEPS} steps")
    lines.append(f"# reset: {feat_summary(feat0)} legal={legal_reset} "
                 f"levels={prev_levels}")
    lines.append(header)

    for i in range(1, N_STEPS + 1):
        legal_now = [int(a) for a in obs.available_actions] or legal_reset
        ranked = bridge.rank_actions(legal_now)
        # Tie-break: when every stored levels-delta is 0, no action looks
        # better than any other and confidence just rewards incumbency
        # (DOWN lock: n=0->19, conf 0.000->0.905). Pick least-sampled legal
        # action instead so all of 1..4 get tried with own changed/levels.
        all_zero = all(p.predicted_reward == 0.0 for p in ranked)
        if all_zero:
            top = min(ranked, key=lambda p: (p.n_neighbors, bridge.engine_id_for(p.action)))
            tiebreak = f"all-zero->least-sampled(n={top.n_neighbors})"
        else:
            top = ranked[0]
            tiebreak = "ranked-top"
        engine_id = bridge.engine_id_for(top.action)
        assert engine_id in legal_now, f"ranked {top.action} not legal in {legal_now}"
        # NOTE: arcengine GameAction is tuple-valued; value lookup fails, so use name.
        engine_act = GameAction[f"ACTION{engine_id}"] if engine_id != 0 else GameAction["RESET"]
        nxt = env.step(engine_act)
        grid = extract_single_layer(nxt.frame)
        changed = bool((grid != prev_grid).any())
        levels_after = int(nxt.levels_completed)
        res = bridge.step_transition(
            action=engine_act.name,
            next_grid=grid,
            reward=0.0,
            level=levels_after,
            done=False,
        )
        seg = segment_hashes(grid)
        lines.append(
            f"{i:02d} | {feat_summary(bridge.last_frame_features)} | "
            f"nodes={seg['n_nodes']}/uniq={seg['n_unique']} | "
            f"legal={legal_now} | "
            f"top={top.action}(conf={top.confidence:.3f},n={top.n_neighbors}) "
            f"-> engine={engine_id} [{tiebreak}] | "
            f"changed={changed} | "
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
