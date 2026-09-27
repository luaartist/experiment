# Reproducibility and Anti-Cherry-Picking Checklist

## Before any training

- [ ] Claim is written as a comparison, not as a guarantee.
- [ ] Training, validation, test, and synthetic family manifests are separate files.
- [ ] Task IDs are disjoint across splits.
- [ ] Family IDs are disjoint across held-out family splits.
- [ ] Test data is inaccessible to feature selection and hyperparameter tuning.
- [ ] Seeds and search budgets are recorded before the first run.
- [ ] Operator vocabulary is frozen before the final test.

## Every run

- [ ] Source revision and source hashes are saved.
- [ ] Dataset manifest and split hash are saved.
- [ ] Full config is saved.
- [ ] Every seed is run, including failures.
- [ ] Every task is attempted, including failures.
- [ ] Every candidate program is retained.
- [ ] Every verifier result is retained.
- [ ] Every output grid is retained.
- [ ] Candidate count and node budget are reported.
- [ ] Runtime and resource use are reported.
- [ ] Exceptions become explicit failure records.

## Fair comparison

- [ ] Baseline and reservoir arms use the same task set.
- [ ] Both arms use the same operator vocabulary.
- [ ] Both arms use the same max program depth.
- [ ] Both arms use the same node/evaluation budget.
- [ ] Both arms use the same split and seed set.
- [ ] The only intended difference is reservoir-guided ranking.
- [ ] Ranker training data does not include validation/test families.

## Final report

- [ ] Exact-grid accuracy is the primary metric.
- [ ] Task solve rate is reported separately.
- [ ] Candidate efficiency is reported separately.
- [ ] In-family and out-of-family results are separated.
- [ ] Failure categories are published.
- [ ] No cherry-picked task traces are presented as aggregate performance.
- [ ] No game score is described as ARC exact-grid performance.


## Phase 1 code-slice status

- [x] Grid schema implemented.
- [x] Classic JSON loader rejects test outputs.
- [x] Exact-grid evaluator implemented.
- [x] Deterministic baselines implemented.
- [x] Five unit tests pass.
- [ ] Full benchmark manifest integrated.
- [ ] Operator DSL and bounded search implemented.
- [ ] Reservoir/ranker ablation run.
- [ ] IBM solver-generated circuit integration run.
