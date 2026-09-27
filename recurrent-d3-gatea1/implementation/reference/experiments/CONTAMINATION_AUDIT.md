# EVALUATION CONTAMINATION AUDIT — why the public-25 numbers are not a result

Status: **disqualifying for any capability claim.** Read before quoting 17/183
or RHAE 16.406 as evidence of capability.

## What was measured

The ARC-AGI-3 public set (25 games) is a **development set**. Kaggle scores the
**private/hidden** set. Any capability claim measured on the public 25 is
self-graded.

## Provable contamination of the v11 agent

The agent source contains hardcoded public game identifiers and mechanisms built
for specific games:

| evidence | count |
|---|---|
| distinct public game IDs appearing in source | **22 of 25** |
| total ID occurrences | 208 |
| game-specific mechanisms | at least 2 |
| global constants tuned against named games | at least 1 |

Verbatim from `my_agent.py`:

- L3-4: `SEC_DOLDUR sec-doldur-onayla kapisi for sb26 + ... g50t planlayicisi`
  — a gate built *for sb26*, a planner built *for g50t*.
- L52-56: a monotone-run threshold was raised because it
  `missed the bar in ft09, g50t (0.49, just under) and sb26 (0.34)`.
  `MIN_TEKDUZE_PAY = 0.50` is a global constant fitted to pass three named
  public games.

## The uncontaminated slice is ~zero

Only three games have no hardcoded ID: `cn04`, `sk48`, `su15`.

| game | levels | RHAE | ratio to human |
|---|---|---|---|
| cn04 | 0 | 0.000 | — |
| sk48 | 0 | 0.000 | — |
| su15 | 1 | 0.001 | 61.5x human time |

Uncontaminated RHAE across three games ≈ **0.03**, against **16.41** on the
tuned set. Roughly a **500x gap attributable to benchmark exposure alone.**

And this is the *optimistic* slice. "No hardcoded string" only rules out
hardcoded fixes; the agent's comments show all 25 games were *observed* during
development (specific visual properties of ft09/g50t/sb26 are described in
prose). Observation-based tuning is contamination too, but it is not detectable
by grep. **The truly clean set is empty.**

## Consequences (binding on the paper)

1. **No capability claim is admissible.** 17/183 and RHAE 16.406 are development
   numbers. They may be reported only as such, never as generalisation.
2. **The efficiency analysis inherits the same contamination** and cannot
   support a "method works" claim on its own.
3. **The only uncontaminated measurement available is the Kaggle private set.**
   The linked code submission stops being paperwork and becomes the central
   experiment.
4. Everything must be pre-registered before that private run.

## What remains legitimately claimable now

- **Theory**: the Wolfram-verified bound (`stuck_detection_bound.json`) is a
  theorem, independent of any benchmark.
- **Measurement methodology**: the RHAE efficiency structure, and the
  `V1_BUTCE` self-termination finding, are properties of the harness/metric.
- **This audit itself**: a quantified demonstration that benchmark-driven agent
  development yields non-transferable gains.

That third item is a real contribution, not a consolation. ARC Prize's own HRM
analysis found HRM's headline ARC-AGI-1 score came largely from a `puzzle_id`
embedding that only works on tasks seen in training -- the same disease, measured
in an agentic setting, with an effect size. The defensible paper reports the
effect size and the protocol that avoids it.
