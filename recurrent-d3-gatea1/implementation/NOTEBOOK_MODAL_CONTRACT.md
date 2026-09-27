# Notebook → Modal Contract

## Purpose

The completed ARC/reservoir system must be callable from a notebook running against Modal. The notebook is the experiment surface; it must not need to import local model files, know local paths, or manually reconstruct the runtime.

## Required public surface

The implementation should expose one stable class or entrypoint:

```python
runner = ModalArcRunner(
    app_name="arc-reservoir-system",
    model_manifest=".../run_manifest.json",
    profile="reservoir_guided",
)

result = runner.run(
    task_id="...",
    split="test",
    seed=1234,
    max_steps=...,
    return_trace=True,
)
```

The exact Python name can change, but the notebook contract must remain stable.

## Result contract

Every notebook call returns a JSON-serializable object with:

```text
run_id
status
track_id
model_manifest
split_manifest
seed
profile
operator_vocabulary_hash
candidate_count
node_budget
exact_grid_accuracy
predictions
failure_categories
trace_reference
checkpoint_reference
provenance
```

A result is not successful merely because a container returned. `status` must distinguish:

```text
completed
solved
failed
budget_exhausted
invalid_input
runtime_error
leakage_detected
```

## Notebook modes

The Modal API should support explicit modes:

```text
audit        inspect data/config/volumes; no solving
baseline     deterministic baselines only
search       no-reservoir symbolic search
reservoir    reservoir-guided search
ablation     baseline/search/reservoir under one budget
trace        return per-candidate and per-step trace
submit       export a submission-compatible artifact
```

There must be no hidden default that silently chooses a model, profile, split, or test data.

## Modal resources

The notebook must call a Modal app that owns:

- model/checkpoint volume;
- ARC data volume;
- experiment output volume;
- source revision/image;
- optional GPU selection;
- optional IBM secret for an explicitly requested hardware validation.

The notebook must not require a local GPU, local checkpoint path, or local model import.

## Paper-track handoff

A completed run must export a bundle containing:

```text
run_manifest.json
predictions.jsonl
candidate_log.jsonl
trace_reference.json
failures.json
environment.json
source_hashes.json
operator_vocabulary.json
reservoir_config.json
```

The paper track reads the same bundle. It does not reconstruct results from notebook memory.

## Submission-track handoff

Submission export must contain:

```text
task_id
test_index
output_grid
program_signature
status
provenance_reference
```

If a test case is not solved, the submission exporter must either emit an explicit failed record for internal tracking or omit it according to the official format. It must not fabricate a grid.

## Status now

**TODO — contract documented, callable Modal runner not yet complete.**

The current ARC implementation is local and tested in pieces. The notebook adapter is deliberately a post-assembly deliverable, not a claim that the complete system already exists.
