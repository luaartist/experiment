# Quant Movement Prototype Review

**Source:** `MuonAnomalyStudy/quantum_research/00_Quantom_Prototypes/`  
**Review status:** existing standalone prototype; no claim that it is currently attached to TPH, ARC, or the particle ledger  
**Important spelling note:** the directory is `00_Quantom_Prototypes`, not `qunatum_research`.

## Executive finding

This prototype family is relevant to the ledger idea because it already contains several operations that resemble point/data movement:

- normalize data to a bounded range;
- encode values as complex points on a unit circle;
- map data to tesseract vertices;
- chunk rows into operations;
- pad/truncate/flatten/unflatten data;
- keep redundant copies;
- detect disagreement;
- sign/checkpoint state;
- dispatch algorithms based on state/resources;
- record dispatch history.

However, the current code does **not yet implement a persistent point ledger**. It mostly transforms arrays in memory and returns processed arrays. There is no durable row identity, parent event, before/after digest, replay pointer, alternate-row store, or database transaction connecting one neural model state to the next.

## 1. What the prototype actually moves

### `BaseQuantumCore`

This is a common interface template:

```text
initialize()
process_quantum_data(data)
verify_integrity()
get_stats()
update_stats()
reset_stats()
```

It is a useful module contract for attaching prototypes to individual networks. It does not itself move data.

### `QuantumBridgePrototype`

The core transform is conceptually:

```python
normalized = 2 * (data - min) / (max - min) - 1
angle = pi * normalized
complex_point = cos(angle) + i * sin(angle)
```

The inverse maps the complex angle back to a normalized value.

This is a quantum-inspired encoding, not a physical quantum state. It is reversible only under the exact same min/max and branch conditions. The source normalization metadata is therefore part of the data contract.

### `TesseractPrototype`

The tesseract mapper places values into 16 vertices. It can:

- copy the first 16 values;
- use connected-neighbor data;
- use modulo fallback;
- pad/truncate input;
- map data to a fixed vertex count.

This is a real point-layout operation, but the current mapping is not a durable spatial model. The mapping rule and the original row ID must be persisted to reconstruct it.

### `BigDataQuantumProcessor`

This is the strongest candidate for the “stacked points” behavior:

```text
input rows
  → chunk rows
  → flatten each row
  → split long rows
  → pad short operations
  → map to tesseract operations
  → process
  → remove padding
  → flatten
  → trim to original length
  → reshape to original shape
```

That is a real data-movement pipeline. It is also where data can be lost or moved incorrectly:

- padding can be confused with real zero values;
- trimming can remove valid data if an operation expands;
- reshaping can fail if counts do not round-trip;
- row identity is not preserved across chunks;
- the original shape is retained locally but not persisted as a ledger event;
- failure may return the original input rather than an explicit quarantine record.

### `SecureErrorCorrectionPrototype`

This prototype provides a useful redundancy model:

- encode data into repeated state copies;
- sign an encoded packet;
- detect positions where redundant copies disagree;
- decode by selecting/aggregating values;
- create a signed checkpoint.

This is the closest existing component to a durable integrity layer. It needs a ledger event ID, parent checksum, model/checkpoint digest, and a persistent storage target before it becomes part of the particle system.

### `QutritQubitBridge`

This provides a structured 3-state to 2-state translation boundary with:

- state validation;
- coherence checks;
- translation counters;
- error counters;
- reverse lookup;
- Qiskit/Cirq export hooks;
- dimensional/lossless validation helpers.

It is relevant to Epoch-2/quantum-inspired coordination, but it is not a neural-network forward pass by itself.

### `QuantumAlgorithmDispatcher`

This is a resource/state-aware control layer:

```text
state F
  → candidate algorithms
  → resource estimates
  → score
  → select algorithm
  → execute
  → update performance
  → append dispatch history
```

This is useful for selecting a per-model or per-state processing method. It is not a model trainer by itself.

## 2. What is not present

The focused prototype tree does not currently show:

- a `config.ini` loader for the movement stack;
- a durable CSV/SQLite event table;
- a live-data versus alternate-row database;
- a stable point ID carried through every transformation;
- a parent/child event chain;
- byte-level before/after hashes;
- reversible movement from the ledger;
- a proof that a moved point changes the next neural output;
- a full TPH/Epoch-2 adapter attached to each network;
- an ARC task/action adapter.

These are integration TODOs, not reasons to discard the prototypes.

## 3. Correct relationship to TPH/Epoch-2

The intended one-track architecture is:

```text
TPH
  → model latent/state
  → movement/bridge prototype
  → point/event ledger
  → resource-aware dispatcher
  → structured action/program
  → environment
  → next model state
```

Epoch-2 can sit at the 1536→729/quantum-inspired head boundary. The movement prototype can consume the resulting latent as a point cloud or state vector. The prototypes should not be connected blindly to every layer; each adapter must declare its input/output contract and whether the operation is reversible.

## 4. Data movement vs data destruction

A movement event must distinguish:

```text
moved: original data still exists and can be retrieved
copied: original and new representation both exist
transformed: original is preserved; derived representation is new
destroyed: original bytes are no longer available
quarantined: movement failed and the original is retained separately
```

The current prototypes implement parts of `transformed`, `copied`, and `redundant`, but do not yet persist the distinction.

Required event fields:

```text
point_id
source_row
source_digest
target_id
target_digest
movement_type
parent_event_id
padding_added
padding_removed
original_shape
output_shape
lossless
error_count
```

## 5. Live data and alternate rows

The ledger should support at least two streams:

```text
live_events       = current/observed data path
alternate_rows    = alternative transforms/counterfactuals
```

They must not overwrite each other. Every event needs:

```text
stream_id = live | alternate
parent_event_id
branch_reason
seed/config digest
```

A useful comparison is:

```text
same input
→ live transform
→ alternate transform
→ compare output digest/state metrics
```

That lets us test whether a movement/bridge choice changes the next model state without losing the original data.

## 6. Proposed integration TODO

### P0 — Preserve data

- Add row/point IDs before any chunking or padding.
- Persist original bytes and shape.
- Reject or quarantine lossy transforms unless explicitly marked.
- Store padding/trim counts separately.

### P1 — Make transforms reversible

- Persist min/max or normalization metadata.
- Persist tesseract vertex mapping.
- Persist bridge type and version.
- Verify decode(encode(x)) within a declared tolerance.

### P2 — Attach one network

- Choose one TPH or Epoch-2 adapter.
- Define latent output shape.
- Feed the latent into a bridge/tesseract operation.
- Compare native output and movement-projected output.

### P3 — Add the ledger

- SQLite/Parquet event source of truth.
- CSV export for notebooks.
- Parent event chain.
- Model/checkpoint/config digests.
- State and output digests.

### P4 — Test causality

- Run the same input with no movement, live movement, and alternate movement.
- Compare next model outputs.
- Record whether the downstream action/program changes.
- Keep failed and lossy paths.

### P5 — IBM lane

- Convert the selected model/bridge output to a Qiskit circuit.
- Submit through the existing named secret.
- Store backend/job/result IDs in the same ledger.
- Compare simulation and hardware output digests.

## 7. Review conclusion

The prototype is a useful set of building blocks, not a finished particle database. The most important contribution to the current track is the realization that “moving points” needs explicit semantics:

```text
source identity
→ transform
→ target identity
→ integrity check
→ persistent event
→ retrieval/replay
```

The current code already supplies the transform and redundancy pieces. The missing work is the persistent identity, event, and causal-retrieval layer. That is a concrete implementation path rather than a reason to label the work a mock or gatekeep it.
