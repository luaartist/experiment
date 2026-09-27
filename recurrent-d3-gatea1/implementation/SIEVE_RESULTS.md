# ARC-SIEVE PAIRED RESULTS — 2026-09-27

Controlled paired test per external review (2026-09-27). **Local synthetic
evidence ONLY — NOT competition evidence** (see `competition_policy`).

## Design

- Frozen split committed BEFORE ranker fit: `SIEVE_FROZEN_SPLIT.json`
  (sha256 recorded in `sieve_results/paired_summary.json`).
- Fixed generator: 118 programs (depth<=1), deterministic, no early exit,
  no verification inside. **Identical pool for both arms** (asserted in
  `arc_sieve_paired_run.py` + `tests/test_arc_sieve.py`).
- Control arm: enumeration order. Treatment arm: ridge ranker over reservoir
  features (fit on the 4 train-family tasks ONLY; features = demonstration
  grids + program prefix, no verifier outcome).
- Verifier budget per arm: **40 calls**. Same verifier, same tie-breaking.
- 7 new unit tests (invariants: identical candidate IDs, identical budget,
  deterministic tie-break, feature hygiene). Full suite: **118 passed**.

## Measured results (verifier calls to first exact match; budget 40)

| group | task | order changed | control | treatment | winner |
|---|---|---|---|---|---|
| train (in-sample diag) | recolor-1-2 | yes | 31 | 16 | treat |
| train (in-sample diag) | recolor-3-4 | yes | FAIL | 35 | treat |
| train (in-sample diag) | rot90-a | yes | 6 | 1 | treat |
| train (in-sample diag) | refl-a | yes | 9 | 1 | treat |
| **held-out in-family** | recolor-7-8 | yes | **FAIL** | **FAIL** | neither |
| **held-out in-family** | rot90-b | yes | **6** | **1** | **treat** |
| **held-out out-family** | translate-01 | yes | **FAIL** | **11** | **treat** |
| **held-out out-family** | translate-11 | yes | **FAIL** | **14** | **treat** |

All first-verified programs checked: exactly the correct program
(`rotate90([])`, `translate([0,1])`, `translate([1,1])`, ...) — no mis-matches.

### Acceptance test, part 1 — INTERVENTION: PASS
Order changed on 8/8 tasks while the candidate set stayed identical.

### Acceptance test, part 2 — UTILITY (held-out only): 3 wins, 0 losses, 1 mutual failure
- rot90-b: 6 -> 1 verifier calls.
- translate-01 / translate-11: control could not solve within budget
  (translate programs sit at enumeration positions 111-118); treatment solved
  both at 11 and 14 calls.
- recolor-7-8: NEITHER arm solved within budget — the correct program
  `recolor([7,8])` was not promoted into the top-40 by the ranker. Honest
  negative; the ranker did not generalize the unseen color pair (7,8), though
  it did generalize (3,4) in-sample.

## Honesty caveats (read before citing any number above)

1. Tiny corpus: 8 synthetic tasks, 4 train / 4 held-out, ONE seed, ONE
   reservoir config, ONE budget. No variance estimate. A single-seed win is
   an observation, not a result.
2. The out-family translate wins are surprising: the ranker never saw a
   positive translate label in training. No leakage path exists (features
   carry no verifier outcome; the ranker is fit only on train tasks —
   verified by test), but the promotion mechanism is unexplained. Hypothesis:
   demonstration-driven features (low-entropy single-object grids) interact
   with prefix features; this needs an ablation (score translate programs with
   prefix features zeroed) before any generalization claim.
3. Verifier caching means both arms measure ORDER quality over the same
   facts; real wall-clock savings depend on verifier cost, not measured here.
4. In-sample rows are diagnostics only — NOT evidence (the review's rule).
5. `verifier_calls` for a failed arm equals the budget (40) by definition.

## Next steps (preregistered before scaling)

1. Multi-seed sweep (seeds 7, 1234, 20260927) over the same frozen split;
   report mean +/- spread and per-seed win/loss.
2. Mechanism ablation for the translate promotion (prefix-feature zeroing).
3. Budget sweep (10/20/40) — does the treatment advantage grow as budget
   shrinks?
4. Only after 1-3: classic-ARC frozen benchmark split (real tasks, still
   local), then Level 4 Modal full-corpus with the three required manifests.
