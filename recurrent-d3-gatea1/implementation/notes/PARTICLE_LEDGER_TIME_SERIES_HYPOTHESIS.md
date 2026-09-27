# Particle-Ledger / Time-Series Hypothesis

**Status:** design hypothesis; not an implemented ARC solver claim  
**Track:** `ARC_RESERVOIR_COMPUTING`  
**Purpose:** preserve and compare byte-level model-state changes across TPH, Epoch-2, GPU tensor, and optional IBM runs.

## 1. What the proposal appears to be

The proposal is not “replace the TPH with a transformer.” It is:

```text
model run
→ observe model tensors and state transitions
→ write a persistent particle/state ledger
→ compare later runs against exact bytes, tensor metrics, and temporal context
→ retrieve or rewind the relevant prior state
→ feed selected history/features into the next model call
```

The 1,667 TPH checkpoints can act as a finite library of model states. The ledger can make the behavior of that library observable without repeatedly downloading or rerunning every checkpoint.

## 2. Important terminology correction

### 1,667 is not currently a token vocabulary

The verified artifact is a library of 1,667 `tph_model_k8s_*.pth` checkpoint files.

That means:

```text
checkpoint_id / model_id / time-series state identity
```

not necessarily a language vocabulary of 1,667 learned tokens.

A 1,667-entry model-state vocabulary can be defined, but it must be called a **checkpoint-state vocabulary** or **model-state index**, not a transformer vocabulary, unless a separate token embedding proves that meaning.

### A particle ledger is initially provenance, not internal memory

An append-only ledger can remember:

- what checkpoint ran;
- what input was supplied;
- what tensors changed;
- what output was produced;
- what action/program was selected;
- what happened next.

That is external memory/replay memory. It becomes model memory only if retrieved ledger information is fed back into the model or used to condition its next state.

## 3. Proposed event model

Each event should contain an immutable identifier and parent relationship:

```text
Event
  event_id
  run_id
  parent_event_id
  model_id / checkpoint_id
  phase_id
  time_index
  input_digest
  state_digest
  output_digest
  action_or_program
  environment_result_digest
  tensor_metrics
  backend
  seed
  schema_version
```

The event chain provides a time-series representation:

```text
E0 → E1 → E2 → E3 → ...
```

A later model call can record which prior events and checkpoint states contributed to it.

## 4. Byte-level change detection

For every selected model/run boundary, compute:

```text
before_bytes_digest
after_bytes_digest
before_tensor_digest
after_tensor_digest
byte_length_before
byte_length_after
byte_equal
```

Important distinctions:

- equal file bytes do not prove equal runtime behavior if seeds, backend, or execution order differ;
- changed bytes do not prove useful semantic change;
- tensor changes are more meaningful than serialized JSON changes;
- output changes are needed to connect internal movement to behavior.

The ledger should record both:

```text
storage identity
runtime identity
```

## 5. GPU tensor metrics

The following are cheap and reproducible candidate metrics:

- tensor Frobenius norm;
- mean and variance;
- max absolute value;
- cosine similarity to the previous state;
- L2 delta from the previous state;
- top changed element indices;
- active-unit count under a fixed threshold;
- spectral radius or top singular value;
- Gram-matrix trace;
- primary spectral gap;
- entropy of normalized absolute values;
- phase coordinate, if derived from a documented transform;
- gate/action activation summary;
- output-logit or program-score delta;
- finite/non-finite status.

These are measurements, not automatically particle properties.

### Spin language

“Spin” should remain a metaphor unless the system has a real physical or formal spin variable.

Safer labels are:

```text
phase coordinate
phase velocity
orientation coordinate
spin_proxy
```

A later paper can define exactly how a spin-like variable is computed and test whether it is stable, predictive, and useful. It should not call a generic tensor coordinate a physical spin merely because it is periodic.

## 6. What CSV can and cannot do

CSV is useful as a derived, inspectable view:

```text
events.csv
```

Recommended columns:

```text
run_id,event_id,parent_event_id,model_id,phase_id,time_index,
input_digest,state_digest,output_digest,action_id,program_signature,
l2_delta,cosine_previous,norm_before,norm_after,entropy,
backend,job_id,seed,error
```

CSV alone is not sufficient as the source of truth because:

- tensor arrays are awkward to store efficiently;
- nested JSON becomes slow to scan;
- exact binary blobs should not be duplicated into every row;
- concurrent writers need transactions;
- rewind requires complete parent/state relationships.

Recommended storage hierarchy:

```text
SQLite WAL or DuckDB/Parquet = source-of-truth event index
CSV                            = human-readable export
safetensors/blob storage      = selected before/after tensor states
manifest/checksums             = file and volume identity
```

The database should be append-only. Corrections should be new events, not silent edits.

## 7. Replay and rewind

A ledger supports replay when it stores enough information:

```text
model_id
input sequence
random seeds
selected operator/action sequence
environment observations
state snapshots or state deltas
```

A true rewind requires one of:

1. restoring a saved model checkpoint;
2. restoring a model hidden/recurrent state;
3. replaying the input sequence from a known state;
4. using a reversible event/delta representation.

A CSV row by itself cannot rewind a neural model. It can identify what happened, but the model state or checkpoint must be available for restoration.

For a recurrent/state-space model, the ideal rewind record is:

```text
checkpoint_id
hidden_state_at_parent
input_prefix_digest
action_prefix_digest
```

If the model does not expose its hidden state, checkpoint-based replay is the honest fallback.

## 8. Time-series sieve concept

The proposed sieve can rank candidate prior states or events by similarity to a current query:

```text
current model state
+ current task/observation
+ candidate program prefix
→ distance/similarity over ledger events
```

Candidate retrieval dimensions:

- checkpoint ID;
- tensor cosine;
- tensor L2 delta;
- spectral similarity;
- phase/orientation proximity;
- prior action/program similarity;
- same-game/task history;
- time since event;
- success/failure outcome;
- exact output-grid match when ground truth is available.

This creates a “memory” only if the retrieved event is used in the next model call. Otherwise it is a search index or audit database.

## 9. Proposed particle record

A particle record should be data, not a story:

```json
{
  "event_id": "...",
  "model_id": "tph_1667:000123",
  "phase_id": "phase_03",
  "time_index": 42,
  "parent_event_id": "...",
  "input_digest": "...",
  "state_digest": "...",
  "output_digest": "...",
  "tensor_metrics": {
    "l2_delta": 0.0,
    "cosine_previous": 1.0,
    "norm": 0.0,
    "entropy": 0.0,
    "spectral_radius": 0.0
  },
  "action_or_program": "...",
  "outcome": "..."
}
```

The particle interpretation is strongest only if particles have:

- persistent identity;
- parentage;
- measurable state change;
- temporal context;
- outcome/reward or exact-match evidence;
- a retrieval/use policy.

## 10. Cost-controlled logging

Not every GPU operation should write a full tensor.

### Always write

- event ID;
- model/checkpoint ID;
- input/output digests;
- selected scalar tensor metrics;
- action/program signature;
- error/status;
- seed/backend.

### Conditionally write

- full tensor snapshots at phase boundaries;
- full state when a trigger fires;
- before/after states for a sampled subset;
- hidden/recurrent state when exposed.

### Do not write

- full 729/4096/1536 tensors for every ordinary step by default;
- duplicate model weights in every event;
- private credentials or raw secret values;
- large blobs inside CSV rows.

A sampling policy is required:

```text
full snapshot: phase start/end, anomalies, exact successes, selected rewind points
scalar metrics: every step
CSV export: selected columns
```

## 11. IBM hardware lane

The IBM key is now available through the named Modal secret.

Verified evidence:

```text
job_id: daqspuuekp0c73ar8o80
backend: ibm_fez
status: DONE
shots: 256
```

This proves one TPH-derived circuit can complete on IBM hardware.

It does not yet prove:

- an ARC solver-generated circuit works on IBM;
- the 1,667 checkpoint library maps to IBM circuits;
- particle-ledger state can be reconstructed from IBM results;
- IBM results improve ARC decisions.

Those are explicit TODOs, not reasons to discard the TPH model.

## 12. What should be built next

Recommended order:

1. Define a small event schema and storage interface.
2. Instrument one existing TPH/Epoch-2 GPU run with scalar tensor metrics and digests.
3. Verify byte equality, tensor equality, and deterministic replay for a fixed seed.
4. Add SQLite/Parquet event storage and a CSV export.
5. Add state checkpoint/delta restoration for one model.
6. Add event retrieval and prove that retrieved state changes the next output.
7. Add the IBM adapter for solver-generated circuits.
8. Compare the same TPH/Epoch-2 run with and without ledger retrieval.
9. Add the results to the paper as measured state-dynamics evidence, not as a benchmark victory claim.

## 13. Core feedback

The strongest part of the proposal is the idea that a model can be studied as a **time series of persistent state transitions** rather than as a single static checkpoint.

The risky parts are:

- treating 1,667 checkpoints as a language vocabulary;
- treating a tensor coordinate as physical spin without a definition;
- expecting CSV alone to provide model memory;
- claiming a particle ledger causes reasoning without testing retrieval use;
- comparing runs with different seeds/backends as if byte changes were causal;
- overwriting old data before a reproducible rewind exists.

The architecture is plausible and the existing TPH/Epoch-2 work gives it a real foundation. The next proof is not leaderboard performance. It is:

> Can the ledger reconstruct a known prior model state, retrieve it, and produce a demonstrably different next model output under a controlled comparison?

If that works, the particle-ledger idea has an operational meaning rather than only a metaphorical one.
