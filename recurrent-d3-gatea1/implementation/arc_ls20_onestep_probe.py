"""One-step probe on ls20-9607627b: fresh reset per action, log pixel diff + centroid shift.

For each of actions 1..4: reset env, step once, diff post- vs reset-frame.
Logs only: n pixels changed, centroid shift (dx, dy) of the changed-pixel
mass, and bounding box of the change. No reservoir writes, no ranking.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from arc_sdk_bridge import extract_single_layer

GAME_ID = "ls20-9607627b"
ACTIONS = [1, 2, 3, 4]


def main() -> None:
    from arc_agi import Arcade
    from arc_agi.local_wrapper import GameAction

    arcade = Arcade()
    env = arcade.make(GAME_ID)
    assert env is not None, f"could not make {GAME_ID}"

    lines: list[str] = []
    lines.append(f"# {GAME_ID} one-step probe: reset -> single action -> diff")
    lines.append("action | n_changed | centroid_before(row,col) | centroid_after(row,col) | dx | dy | change_bbox")

    for aid in ACTIONS:
        obs = env.reset()
        before = extract_single_layer(obs.frame).astype(np.int32)
        ga = GameAction[f"ACTION{aid}"]
        nxt = env.step(ga)
        after = extract_single_layer(nxt.frame).astype(np.int32)
        mask = before != after
        n_changed = int(mask.sum())
        ys, xs = np.nonzero(mask)
        if n_changed:
            cy, cx = float(ys.mean()), float(xs.mean())
            r0, r1 = int(ys.min()), int(ys.max()) + 1
            c0, c1 = int(xs.min()), int(xs.max()) + 1
            bbox = f"rows[{r0}:{r1}] cols[{c0}:{c1}]"
            # direction: which side of the bbox holds the newly-appeared color?
            # compare mean position of pixels whose NEW value equals the mode
            # of changed-new-values vs mean of all changed pixels.
            new_vals = after[mask]
            vals, counts = np.unique(new_vals, return_counts=True)
            mode = int(vals[int(np.argmax(counts))])
            my, mx = np.nonzero(mask & (after == mode))
            dy = float(my.mean() - cy)
            dx = float(mx.mean() - cx)
        else:
            cy, cx = float("nan"), float("nan")
            dy, dx = 0.0, 0.0
            bbox = "-"
        lines.append(
            f"ACTION{aid} | n_changed={n_changed} | "
            f"centroid=({cy:.1f},{cx:.1f}) | dx={dx:+.1f} dy={dy:+.1f} | bbox={bbox}"
        )

    out_path = Path(__file__).resolve().parent / "arc_ls20_onestep_probe.md"
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"\nwrote {out_path}")


if __name__ == "__main__":
    main()
