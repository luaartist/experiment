# Experiment Protocol

## Primary claim

A fixed reservoir-guided ranker improves candidate-program search efficiency or held-out exact-grid accuracy over an otherwise identical no-reservoir symbolic search.

## Arms

1. Deterministic baselines.
2. No-reservoir symbolic search.
3. Reservoir-guided symbolic search.
4. Optional 729-node reservoir comparison.
5. Optional no-lag versus fixed-lag ablation.

## Metrics

- exact grid accuracy;
- task solve rate;
- train-example exact match;
- candidate programs evaluated;
- nodes expanded;
- verifier calls;
- wall time;
- failure category counts;
- in-family versus out-of-family performance.

## Splits

- synthetic train families;
- synthetic validation compositions;
- synthetic held-out families;
- classic-ARC frozen benchmark split;
- optional ARC-AGI-3 adapter evaluation after offline work.

## Configurations

All configurations are serialized before execution. The following are fixed before test access:

```text
operator vocabulary
max program depth
beam width
node budget
reservoir size
reservoir leak/input scale/normalization
trace window
observation lag
ranker architecture
ranker epochs
ranker learning rate
random seeds
```

## No cherry-picking

- Every task is attempted.
- Every seed is included.
- Every failure is retained.
- Aggregate results are generated from all records.
- Example traces may be shown only as examples, not as replacements for aggregate reporting.
- Test results cannot select the best lag, reservoir size, ranker, or operator subset.
