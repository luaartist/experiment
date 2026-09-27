"""Random-action baseline on ls20-9607627b: full passes to termination, scored in levels_completed.

Same scoring unit as the leaderboard (levels completed per pass, mean over
N passes). No reservoir, no ranking. This is the floor the bridge must beat.
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

GAME_ID = "ls20-9607627b"
N_PASSES = 20
MAX_STEPS_PER_PASS = 400


def main(seed: int = 7) -> None:
    from arc_agi import Arcade
    from arc_agi.local_wrapper import GameAction

    rng = random.Random(seed)
    arcade = Arcade()
    env = arcade.make(GAME_ID)
    assert env is not None, f"could not make {GAME_ID}"

    rows: list[dict] = []
    for p in range(1, N_PASSES + 1):
        obs = env.reset()
        steps = 0
        while steps < MAX_STEPS_PER_PASS:
            legal = [int(a) for a in obs.available_actions] or [1, 2, 3, 4]
            aid = rng.choice(legal)
            ga = GameAction[f"ACTION{aid}"] if aid != 0 else GameAction["RESET"]
            nxt = env.step(ga)
            steps += 1
            obs = nxt
            state = str(getattr(nxt, "state", ""))
            if "WIN" in state or "GAME_OVER" in state:
                break
        rows.append({
            "pass": p,
            "steps": steps,
            "levels_completed": int(obs.levels_completed),
            "state": str(getattr(obs, "state", "")),
        })

    levels = [r["levels_completed"] for r in rows]
    mean = sum(levels) / len(levels)
    import statistics
    sd = statistics.pstdev(levels) if len(levels) > 1 else 0.0
    summary = {
        "game": GAME_ID,
        "policy": "random",
        "seed": seed,
        "n_passes": N_PASSES,
        "max_steps_per_pass": MAX_STEPS_PER_PASS,
        "levels_per_pass": levels,
        "levels_mean": mean,
        "levels_sd": sd,
        "nonzero_passes": sum(1 for v in levels if v > 0),
    }
    out_path = Path(__file__).resolve().parent / "arc_random_baseline.json"
    out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"\nwrote {out_path}")


if __name__ == "__main__":
    main()
