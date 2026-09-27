# Walkthrough

## 1. Load a task

A task is a set of integer color grids:

```text
train examples: (input grid, output grid)
test inputs:    input grids only
```

The loader validates shape and integer values, assigns stable task IDs, and records the source file and split.

## 2. Extract deterministic structure

The object extractor identifies connected components, bounding boxes, colors, shape descriptors, centroids, and simple relations. The object representation is an intermediate feature layer, not an answer generator.

## 3. Generate candidate programs

The symbolic search starts from small programs:

```text
empty program
one operator
two operators
...
bounded depth
```

Operators are typed. A candidate is rejected if it fails type validation or does not match every training output grid.

## 4. Encode the trace

For each candidate prefix, construct a fixed feature trace:

```text
grid summary
→ object graph
→ train-pair residuals
→ candidate prefix
→ verifier score
```

## 5. Update the reservoir

The reservoir receives the feature sequence and produces a fixed state:

```text
r_t = update(r_(t-1), u_t, config)
```

Configured observation lag is explicit. The lag extractor never reads future states.

## 6. Rank candidates

A small linear or shallow-MLP ranker scores:

```text
P(candidate valid | reservoir trace)
```

or:

```text
P(next operator | reservoir trace, candidate prefix)
```

The operator semantics and exact verifier remain deterministic.

## 7. Search and stop

The search keeps the highest-ranked candidates within the fixed node budget. It stops when:

- all training examples match exactly,
- the node budget is exhausted,
- the depth budget is exhausted,
- no typed candidate remains,
- an explicit runtime error occurs.

Every path is logged.

## 8. Evaluate without leakage

The frozen test manifest is loaded only after all choices are fixed. Results are reported for:

- deterministic baselines,
- no-reservoir search,
- reservoir-guided search,
- held-out task families,
- held-out compositions.

## 9. Reproduce

A second developer should be able to run:

```bash
python3 ../reproduce_tph_156_1667.py --verify
```

for the TPH research lane, and later run the ARC solver’s explicit commands from the implementation plan. The ARC solver will have its own source manifest and dry-run command.
