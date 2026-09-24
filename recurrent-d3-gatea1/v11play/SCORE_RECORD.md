# V11 SCORE RECORD — ARC-AGI-3, offline 25-game sweep

Status: **verified, 0 errors, reproducible.** This is the score-bearing artifact
for the ARC Prize 2026 Paper Track "Accuracy" category.

## Headline

| Config | Levels completed | Games with >=1 level | success_proxy |
|---|---|---|---|
| Reservoir agent (prior work, C1-v2) | **0** | 0/25 | 0.0000 |
| v11 @ 2x human baseline | **14** | 13/25 | 0.0765 |
| **v11 @ 4x + V1_BUTCE lifted** | **17** | **16/25** | **0.0929** |

`win_levels` = 183 is the **total number of levels that exist** across the 25
games (ar25 has 8, bp35 has 9, ...). It is a denominator, not a score.
`success_proxy = levels_completed / win_levels`. Do not report `win_levels` as a result.

## The two findings that produced the score

1. **Budget was the binding constraint at 2x.** The v11 agent self-terminates at
   `HibritAjan.V1_BUTCE = 1200` (~1254 actions) *regardless of the outer budget*.
   Nine games sat exactly on that wall, including wa30 which had 3686 actions
   available but stopped at 1254. Lifting `V1_BUTCE` to 6000 and the budget to
   4x human baseline converted cd82, ls20, su15: **0 -> 1 each, no regressions.**
   The agent's own source documents a related pathology at line 3923:
   "1254 eylemin 1254'u FAZ B'de dondu" (1254 of 1254 actions stuck in phase B).

2. **More time alone does not crack the rest.** cn04, ka59, sk48, wa30, re86,
   dc22, bp35 all still return 0 at 2605-6054 actions. The remaining failures are
   planning failures, not budget failures. This bounds what any budget change can buy.

## Method

- Agent: `my_agent.py` (KASIF HIBRIT v11), 23 classes, extracted from
  `submission_paper_track/arc-agi-3-v11-agent-paper-track-public.ipynb` cell 2.
  MIT-0 licensed.
- Base class shim: `agents/` (4 files copied verbatim from the Kaggle framework,
  because the upstream `agents/__init__.py` eagerly imports langgraph).
- Engine: `arc-agi 0.9.8`, `arcengine 0.9.3`, `OperationMode.OFFLINE`.
- Games: `/home/ai-conceptions/workspace/kaggle_arc_agi3/environment_files` (all 25).
- Deterministic: `RUN_SEED = 0`, no randomness in the offline path. Re-running
  reproduces these numbers exactly.

## Commands

    cd /home/ai-conceptions/workspace/experiment/recurrent-d3-gatea1/v11play
    python3 sweep_v11.py --games all --fraction 4.0 --v1-butce 6000 --out v11_sweep_4x_lift

## Files

- `sweep_v11.py` — batch runner (the score-producing harness)
- `play_offline.py` — single-game runner; path bug fixed to resolve the shim
  relative to the file instead of the deleted `/tmp/v11play`
- `v11_sweep_2x/sweep.json` — baseline config
- `v11_sweep_4x_lift/sweep.json` — headline config
- `v11_sweep_2x.log`, `v11_sweep_4x_lift.log` — raw run logs

## Honest limits

- 17/183 levels is 9.3%. This is a nonzero, honest score, not a strong one.
  Accuracy will remain the weakest rubric category.
- All games end `NOT_FINISHED`; no game reaches `WIN`.
- The agent contains per-game fixes (an sb26 stop-fill-confirm gate, a g50t
  planner) that are engineering, not a general method. The paper must not
  present per-game tuning as a general algorithmic result.
- The Kaggle submission itself is **not yet made**; the Paper Track requires a
  linked code submission for eligibility. The score above is offline and local.
