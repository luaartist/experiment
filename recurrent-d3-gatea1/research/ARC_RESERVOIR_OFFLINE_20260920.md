# ARC-AGI-3 Offline Reservoir Integration — 2026-09-20

Verified this session (NOT aspirational — real runs).

## Corrected understanding

ARC-AGI-3 is an **agent game engine**, not classic ARC grids. The prior
`arc-agi_training_challenges.json` + `(5,5)` grid assumption in
`arc_jepa_poc.py` / `arc_kaggle_test.py` was WRONG. Real data:

- Packages: `arc_agi` (wrapper) + `arcengine` (2D sprite engine), installed at
  `~/.local/lib/python3.12/site-packages/`.
- 25 local games under
  `/home/ai-conceptions/workspace/kaggle_arc_agi3/environment_files/<id>/<hash>/`.
- Frame: `64x64` int8, values `0..12` (sprite/color indices), 1+ layers.
- `FrameDataRaw`: `frame`, `state` (`NOT_FINISHED/WIN/GAME_OVER`),
  `levels_completed`, `win_levels`, `available_actions` (subset of `[1..7]`),
  `guid`, `full_reset`.
- `GameAction`: RESET(0), ACTION1..7; ACTION6 is complex (x,y in [0,63]).

## Verified runs (offline, `OPERATION_MODE=offline`)

`arc_reservoir_agent.py` plays real games end-to-end with a leaky 729-d
reservoir (beta=0.35, gain=0.60, leak=0.35) and a deterministic-but-state-
dependent action policy:

| game | win_levels | avail actions | result (actions / errs) |
|------|-----------|---------------|--------------------------|
| ls20 | 7        | [1,2,3,4]     | 40 / 0                  |
| su15 | 9        | [6,7]         | 20 / 0                  |
| sb26 | 8        | [5,6,7]       | 20 / 0                  |
| tn36 | 7        | [6]           | 25 / 0 (after fix)      |

**Real bug found & fixed as data:** `tn36` exposes only `ACTION6` (complex). The
first `choose_action` returned `data=None` for the single-action path, so
`env.step` returned `None`. Fix: emit `{x,y}` for complex actions in the
single-action branch too. This is exactly the kind of bug the summary predicted
("real bugs found as data").

All 4 games now run with **0 errors**. Waveform (temporal-difference of
successive drives) measured in `0.23–0.31` band.

## Remapping note

Reuse `FadingMemoryReservoir` + `frame_to_drive` (max-over-layers → 4096-d →
729-d) + `choose_action` as the backbone. Replace classic-ARC loaders.

## Next (unblocked)

- Wire `brain_layer.py` (MLP / later Qwen3-8B) to rank actions from the
  reset-state emergent vector.
- Governance reward already recorded (`delta levels_completed`); hook it to
  policy improvement.
- Supabase point-cloud for cross-game frame/action analogy.
