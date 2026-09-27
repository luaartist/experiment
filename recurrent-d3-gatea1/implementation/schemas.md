# Planned Schemas

These schemas are the contract to implement after plan approval. They are not yet implementation code.

## Grid

```text
Grid = tuple[tuple[int, ...], ...]
```

Rules:

- at least one row and one column;
- all rows have equal length;
- every value is an integer color;
- no hidden metadata in the grid itself.

## Task

```text
TaskExample(input_grid, output_grid, example_id)
ArcTask(task_id, train_examples, test_inputs, metadata)
```

Train and test data are separate types at the loader boundary.

## Program

```text
ProgramStep(operator, arguments)
Program(steps, source, seed)
```

Programs are immutable and serialized before execution. Rejected programs remain in the log.

## Candidate

```text
CandidateResult(
  program,
  valid_examples,
  rejected_examples,
  train_exact_match,
  score,
  failure_category
)
```

## Reservoir trace

```text
TraceSequence(
  input_features,
  object_features,
  relation_features,
  residual_features,
  candidate_prefix_features,
  verifier_features,
  reservoir_states,
  lagged_states
)
```

The trace schema stores configuration and source-task IDs. It never stores test outputs during search.

## Run manifest

```text
RunManifest(
  run_id,
  source_revision,
  source_hashes,
  dataset_manifest_hash,
  split_hash,
  config_hash,
  seed,
  operator_vocabulary_hash,
  search_budget,
  timestamp
)
```

## Prediction

```text
Prediction(
  task_id,
  test_index,
  output_grid,
  program,
  status,
  failure_category
)
```

Every field is written even when the output is `None`.
