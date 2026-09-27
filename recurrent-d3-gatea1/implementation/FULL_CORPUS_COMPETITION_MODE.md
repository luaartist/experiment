# Full-Corpus Competition Mode

## Non-negotiable rule

Track 1 uses the **entire competition corpus**.

It does not use:

- a local fixture;
- a small development slice;
- a sampled subset;
- a random row subset;
- a train-only shortcut;
- a first-100 checkpoint list;
- an AMD/local execution path as competition evidence.

The system may use private diagnostics, but those are not competition results and must never be exported as such.

## Cloud-only execution

The competition run is executed in the configured cloud environment, normally Modal GPU/CPU resources. The notebook is a remote control surface. It must not require:

- local model weights;
- local GPU;
- local CUDA/ROCm;
- local dataset copies;
- local test execution.

## Full-corpus manifest

Before model execution, the cloud job must create and persist:

```text
corpus_manifest.json
```

The manifest must include:

```text
competition_name
corpus_version
corpus_root
all_task_ids
all_example_ids
row_count_by_source
split_definition
task_order_hash
file_list
file_sizes
file_sha256
loader_version
created_at
```

The loader must prove:

```text
loaded_task_count == manifest_task_count
loaded_example_count == manifest_example_count
missing_task_count == 0
missing_file_count == 0
```

If the manifest and loaded corpus differ, the run stops before inference.

## Model manifest

The model side must also be complete:

```text
model_manifest.json
```

It records every model/checkpoint used by the run:

```text
model_id
checkpoint_id
source_volume
source_path
sha256
architecture
parameter_count
dtype
load_status
```

No hidden “best checkpoint” selection is allowed after corpus evaluation. If checkpoint selection is used, the selection rule and all considered checkpoints are recorded.

## Competition notebook behavior

The submission notebook must:

1. call the Modal runner;
2. request full-corpus mode;
3. display the corpus manifest;
4. execute the complete corpus;
5. write a complete prediction bundle;
6. write a Kaggle-compatible submission artifact;
7. return the run ID and artifact locations.

It must not contain a local-test button or a local-fixture success path.

## Output bundle

```text
full_corpus_run/
  corpus_manifest.json
  model_manifest.json
  predictions.jsonl
  candidate_log.jsonl
  trace_reference.json
  failures.json
  environment.json
  source_hashes.json
  operator_vocabulary.json
  reservoir_config.json
  kaggle_submission.json
  run_manifest.json
```

## Current state

The strict schema, evaluator, operators, local search, and reservoir feature code exist for development. The **full-corpus cloud competition runner is not yet implemented**. The next competition implementation must replace the local-only build path with a Modal full-corpus runner and a Kaggle export.
