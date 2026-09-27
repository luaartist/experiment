# V11 SCORE RECORD — ARC-AGI-3, canonical measurement

Status: **verified, 0 errors, deterministic, reproduced on Modal.** This is the
score-bearing artifact for the ARC Prize 2026 Paper Track "Accuracy" category.

## CANONICAL RESULT (Modal, pinned competition wheels)

| Metric | Value |
|---|---|
| levels_completed | **17 / 183** |
| success_proxy | **0.0929** |
| games with >=1 level | **16 / 25** |
| RHAE score (official) | **16.406 / 61.024** = 26.88% of attainable |
| errors | **0** |
| wall clock | 188.7 s (25 games, 10 containers) |
| engine | arc_agi 0.9.8 / arcengine 0.9.3 / numpy 2.4.4 (competition wheelhouse) |
| agent | KASIF HIBRIT v11, MIT-0, `RUN_SEED = 0` |

RHAE is the competition's own efficiency-weighted metric (`arc_rhae.game_score`),
not a level count: 26.88% is the fraction of the *attainable* score for a
17/183 partial run, not the fraction of all 183 levels.

## Local vs Modal: exact agreement

Both runs produce identical `levels_completed` AND identical `actions_taken` on
all 25 games (0 mismatches), across different numpy versions (1.26.4 local vs
2.4.4 Modal) and different machines. The agent is deterministic and the
measurement is stable. The Modal run is the citable one because its dependency
set is the competition's own.

## History of the number

| Config | Levels | Games | success_proxy |
|---|---|---|---|
| Reservoir agent (C1-v2, prior work) | 0 | 0/25 | 0.0000 |
| v11 @ 2x human baseline | 14 | 13/25 | 0.0765 |
| v11 @ 4x + V1_BUTCE lifted (canonical) | **17** | **16/25** | **0.0929** |

`win_levels` = 183 is the **total number of levels that exist** across the 25
games (ar25 has 8, bp35 has 9, ...). It is a denominator, not a score.
`success_proxy = levels_completed / win_levels`. Do not report `win_levels` as a result.

## The two findings that produced the score

1. **A stale path, not a weak agent.** `play_offline.py` pointed at
   `/tmp/v11play`, which no longer existed. A prior session recorded 0 because
   the harness could not run, not because the agent could not play.

2. **A hidden self-termination wall.** The agent stops at exactly 1254 actions
   on 9 games -- including `wa30`, which had 3686 actions available. Cause:
   `HibritAjan.V1_BUTCE = 1200` caps the agent *regardless of the outer budget*.
   Lifting it to 6000 with a 4x human-baseline budget converted `cd82`, `ls20`,
   `su15` from 0 to 1 each, **with zero regressions** (14 -> 17). The agent's own
   source documents the same pathology at line 3923: "1254 eylemin 1254'u FAZ
   B'de dondu" (1254 of 1254 actions stuck in phase B).

## Where the remaining failures live

Seven games still return 0 after 1401-6054 actions: `bp35`, `cn04`, `dc22`,
`ka59`, `re86`, `sk48`, `tr87`, `wa30`. Extra time does not convert them --
this is a **planning** limit, not a budget limit, and it bounds what any budget
tuning can buy. This is the concrete target for the paper's forward work.

## Method

- Agent: `my_agent.py` (KASIF HIBRIT v11), 23 classes, extracted from
  `submission_paper_track/arc-agi-3-v11-agent-paper-track-public.ipynb` cell 2.
  MIT-0 licensed.
- Base class shim: `agents/` (4 files copied verbatim from the Kaggle framework,
  because the upstream `agents/__init__.py` eagerly imports langgraph).
- Games: `/home/ai-conceptions/workspace/kaggle_arc_agi3/environment_files` (25).
- Wheels: `kaggle_arc_agi3/arc_agi_3_wheels` (official competition set).

## Commands

Canonical (cloud, pinned):

    cd /home/ai-conceptions/workspace/experiment/recurrent-d3-gatea1/v11play
    V11_GAMES=all V11_FRACTION=4.0 V11_BUTCE=6000 modal run modal_v11_sweep.py

Local (same numbers, no cloud):

    python3 sweep_v11.py --games all --fraction 4.0 --v1-butce 6000 \
        --out v11_sweep_4x_lift

Config is passed via env vars, not flags: `modal run` intercepts unknown
`--flags`, and with a single app function it also auto-generates a CLI from that
function's parameters (which silently swallowed `--games`/`--v1-butce`).

## Files

- `modal_v11_sweep.py` — canonical cloud harness (Modal, pinned wheels, RHAE)
- `sweep_v11.py` — local batch harness
- `modal_v11_sweep/modal_sweep.json` — canonical artifact (config + rows + summary)
- `v11_sweep_2x/`, `v11_sweep_4x_lift/` — local artifacts
- `modal_canonical.log`, `v11_sweep_*.log` — raw run logs

## Honest limits

- 17/183 levels (9.3%) is a nonzero, honest score, not a strong one. Accuracy
  remains the weakest rubric category.
- All games end `NOT_FINISHED`; no game reaches `WIN`.
- The agent contains per-game fixes (an sb26 stop-fill-confirm gate, a g50t
  planner) that are engineering, not a general method. The paper must not
  present per-game tuning as a general algorithmic result.
- The **Kaggle submission itself is not yet made**. The Paper Track requires a
  linked code submission for eligibility; the number above is offline.
