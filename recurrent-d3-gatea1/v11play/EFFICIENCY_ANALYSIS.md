# RHAE EFFICIENCY ANALYSIS — the honest score picture

Derived from `modal_v11_sweep/modal_sweep.json` (canonical, 25 games, 0 errors).
Read this before quoting "17 levels" anywhere.

## The metric pays for SPEED, not for levels

    level_score = min( (human_baseline / actions_taken)^2 * 100 , 115 )

The square is the whole story: **halving the actions on a level multiplies its
score by 4.** Completing a level slowly is close to worth nothing.

## Per-level: our actions vs the human baseline

| game | lvl | ours | human | ratio | score |
|---|---|---|---|---|---|
| sp80 | 1 | 33 | 39 | **0.8x** | 115.00 |
| lp85 | 1 | 10 | 17 | **0.6x** | 115.00 |
| m0r0 | 1 | 33 | 30 | 1.1x | 82.64 |
| ar25 | 1 | 534 | 32 | 16.7x | 0.36 |
| ar25 | 2 | 72 | 50 | 1.4x | 48.23 |
| tu93 | 1 | 30 | 19 | 1.6x | 40.11 |
| vc33 | 1 | 19 | 7 | 2.7x | 13.57 |
| vc33 | 2 | 35 | 18 | 1.9x | 26.45 |
| vc33 | 3 | 58 | 44 | 1.3x | 57.55 |
| g50t | 1 | 236 | 78 | 3.0x | 10.92 |
| ft09 | 1 | 244 | 43 | 5.7x | 3.11 |
| s5i5 | 1 | 93 | 20 | 4.7x | 4.62 |
| cd82 | 1 | 352 | 55 | 6.4x | 2.44 |
| r11l | 1 | 241 | 22 | 11.0x | 0.83 |
| tn36 | 1 | 416 | 32 | 13.0x | 0.59 |
| lf52 | 1 | 403 | 32 | 12.6x | 0.63 |
| sb26 | 1 | 311 | 18 | 17.3x | 0.33 |
| su15 | 1 | 1352 | 22 | **61.5x** | 0.03 |
| ls20 | 1 | 2163 | 22 | **98.3x** | 0.01 |

## Three consequences

1. **"17 levels" overstates the result.** Six games that solved a level
   (`r11l`, `tn36`, `lf52`, `sb26`, `su15`, `ls20`) contribute essentially zero
   score because they took 11x-98x human time. **Top 4 games carry 86% of all
   RHAE** (14.16 of 16.41). Quoting the level count without this table would
   mislead a reviewer.

2. **The real score of a full run is 2500, not 183.** Ceiling = 25 games x 100
   (all levels at human efficiency). Current 16.406 = **0.66% of ceiling**. The
   183 figure is a level count, a different unit entirely.

3. **The unsolved games are not where the value is.** The 8 zero-level games
   contribute 0 by definition. The recoverable score is concentrated in games
   already solved *slowly* — that is where cutting wasted actions pays, and
   because the metric is quadratic, it pays superlinearly.

## What this licenses the reservoir to claim

The honest, bounded claim: **v11's dominant failure is spinning** (61x and 98x
human time; the documented 1254-action phase-B loop), and the stuck detector
licensed by `stuck_detection_bound.json` is the intervention that converts spin
into progress. Falsifiable, measured on actions-per-level, with a quadratic
payoff.

The dishonest claim: that the reservoir unlocks levels it cannot currently
touch. It cannot, and the pre-registered gate must not pretend otherwise.

## Recommended gate (replaces the qutrit gate)

Primary: **actions-to-next-level** on games where v11 currently succeeds slowly
(`ls20`, `su15`, `sb26`, `r11l`, `tn36`, `lf52`), plus RHAE as reported metric.
Never `qutrit_total_reward` again.
