# Quant Core / Mesh Prototype Review

**Review status:** evidence review, not a new benchmark claim  
**Primary source:** `vessel-production/backend/internal/cloud/`  
**Related framework:** `vessel-production/Site_Access/v2_production_site/`

## Executive finding

The prototype is a real **toy execution substrate**, not a complete production solver and not merely a visual mock. It is valuable because it already supplies a deterministic state-transition boundary that can be instrumented, hashed, persisted, and used as the substrate for the particle-ledger/time-series experiment.

The important distinction is:

```text
plank mesh core = executable state dynamics
model adapter = drive-field producer
bidirectional trader = safety/control consumer
Site_Access v2 = visualization and manifest frontend
```

Those pieces are related by interfaces, but the repository does not yet prove that the full TPH/Epoch-2 → mesh → trader → ledger call graph is complete.

## 1. `plank_mesh_core.py`

### What is real

`PlankMeshConfig` defines a three-plane 27×27 mesh:

```text
3 × 27 × 27 = 2,187 logical cells
```

`PlankMeshState` stores:

- `flux`
- `phase`
- `regulator_active`
- `safe_periods`
- `step`

`step_plank_mesh` performs a vectorized transition with:

- source/delta-mass/external input;
- model drive;
- in-plane neighbor coupling;
- cross-plane coupling;
- regulator suppression;
- finite-value checks;
- flux/entropy trigger thresholds;
- hysteresis recovery;
- per-step metrics;
- state checksum.

The transition is explicit and inspectable. It is suitable for a deterministic replay substrate.

### What it is not

The mesh core does not by itself:

- load the full TPH backbone;
- run the full Epoch-2 model;
- infer ARC action legality;
- construct ARC programs;
- select TPH checkpoints;
- persist events to SQLite/Parquet;
- prove physical quantum behavior.

It is the state substrate into which those signals can be projected.

## 2. `plank_mesh_models.py`

The model adapter projects a 3-plane latent representation, based on 729 dimensions per plane, into mesh drive fields. The adapter includes a model digest, tensor keys, weight/bias shapes, and a manifest.

This is a useful seam because it makes the model-to-mesh boundary explicit:

```text
model latent [3, 729]
→ learned/adapted drive [3, 27, 27]
→ plank mesh transition
```

The adapter correctly reports:

```json
"authoritative_full_inference": false
```

That status must remain visible. The adapter is a drive projection, not proof that the complete TPH/Epoch-2 forward pass is being executed.

## 3. `bidirectional_paper_trader.py`

This file supplies a real bidirectional control/safety loop. It is not the ARC policy, but it is a legitimate example of:

```text
state/tick
→ model-derived signal
→ safety decision
→ action or block
→ portfolio/state update
→ next event
```

Its value for the ARC track is architectural:

- it demonstrates action gating;
- it records blocked actions;
- it shows how a safety state interrupts normal execution;
- it provides a closed-loop consumer for ledger events.

The finance-specific price, quantity, and ROI semantics must not be copied directly into ARC. The reusable part is the control contract, not the trading policy.

## 4. Site_Access/v2_production_site

The v2 site is a static/deterministic visualization layer with:

- generated heavy-hex/156 and torus/729 manifests;
- Wolfram manifest loading;
- local/session storage helpers;
- consent-gated telemetry;
- quantum/dashboard/observatory pages;
- hardware capability detection;
- graceful fallback when manifests are unavailable.

It is useful for inspection and human-readable provenance, but it is not the executable model/runtime. A browser visualization of a mesh must not be reported as a model forward pass.

The site is a good place to expose notebook-style flags:

```text
state: active
backend: browser-manifest
authoritative_inference: false
source: assets/manifolds/*.json
```

## 5. What is genuinely working

The following claims have source/test support:

- deterministic 3-plane mesh state transition;
- per-cell trigger and recovery behavior;
- state checksum generation;
- 2,187-cell metric coverage;
- 3×729-to-3-plane model-drive adapter shape;
- bidirectional safety-gated action consumer;
- static visualization from deterministic manifests;
- graceful manifest/storage failure behavior.

These are sufficient to build a reproducible toy pipeline and a particle ledger.

## 6. What is currently a mock or unproven boundary

The following must remain flagged:

- `QuantumMeshGateProjection` is not authoritative full model inference.
- the 3×729 latent source is not yet connected to the live TPH/Epoch-2 run in one verified call graph;
- mesh state is not yet persisted in a replayable database;
- the Site_Access frontend does not run model inference;
- physical spin is not established by the mesh phase;
- “binary movement” is not yet a documented end-to-end file/byte protocol;
- the bidirectional trader is not an ARC action policy;
- the 156/729 mesh visualization is not proof of a 156-qubit hardware run;
- IBM hardware is a separate verified smoke lane, not yet integrated into this mesh/ARC path.

## 7. Configuration and lag options

The prototype should expose every operational option explicitly rather than burying it in defaults:

```text
planes
rows
columns
time_step
source
alpha per plane
delta_mass
external_input
in_plane_coupling
cross_plane_coupling
regulator_strength
flux_threshold
entropy_threshold
recovery_flux_threshold
recovery_entropy_threshold
recovery_periods
state_limit
observation_lag
trace_window
event_sample_rate
snapshot_policy
```

The first experiment should freeze these values in a manifest. Lag and threshold changes are ablations, not values selected after seeing a successful run.

## 8. Particle-ledger integration

### Proposed call graph

```text
TPH/Epoch-2/model adapter
→ model latent
→ QuantumMeshGateProjection
→ plank mesh state transition
→ metrics/checksum
→ append-only ledger event
→ control/safety consumer
→ next event
```

Each event should record:

```text
model_digest
mesh_config_digest
parent_state_checksum
input_digest
drive_digest
state_checksum
trigger_mask
recovery_mask
entropy/flux metrics
action or block
backend/device/seed
```

### Byte-level question

If the model output or mesh drive changes when input data moves, the system should be able to distinguish:

```text
same input / same model / same seed → same output
same model / changed input → changed input digest
same input / changed model checkpoint → changed model digest
same model/input / changed state history → changed parent checksum
```

This is the useful interpretation of “byte-byte information that changes when data is moved.” It does not require calling every coordinate a particle. It requires persistent provenance and state comparison.

## 9. TODOs

### P0 — Make the toy path reproducible

- [ ] Add a pinned config manifest.
- [ ] Add seed/backend/device metadata.
- [ ] Export per-cell metrics to Parquet or SQLite.
- [ ] Export a compact CSV view.
- [ ] Save selected state snapshots in safetensors.
- [ ] Verify a fixed run reproduces the same state checksum.

### P1 — Connect the model boundary

- [ ] Define a TPH latent contract.
- [ ] Define an Epoch-2 latent contract.
- [ ] Decide whether the two models are parallel, sequential, or fused.
- [ ] Record model and projection digests in every mesh event.
- [ ] Keep `authoritative_full_inference` explicit.

### P2 — Make the ledger causal

- [ ] Retrieve prior mesh/model events by digest and tensor similarity.
- [ ] Restore a selected prior state.
- [ ] Feed the retrieved state into the next model call.
- [ ] Compare next output with and without retrieval.
- [ ] Record the counterfactual result.

### P3 — Make the control boundary reusable

- [ ] Replace finance-specific action names with a generic structured action contract.
- [ ] Keep safety-gate behavior as a reusable policy.
- [ ] Add ARC action legality and program signatures.
- [ ] Do not use ROI as an ARC score.

### P4 — IBM integration

- [x] Verify one TPH-derived circuit on IBM.
- [ ] Add solver-generated circuit submission.
- [ ] Store IBM job/backend/result IDs in the same ledger.
- [ ] Compare simulation and hardware result digests.
- [ ] Treat hardware failure as evidence, not as a reason to hide the model.

## 10. Recommended interpretation

The prototype supports a strong but modest claim:

> We implemented a deterministic, vectorized quantum-inspired mesh state layer with model-driven fields, safety-gated bidirectional control, deterministic manifests, and a reproducibility path for byte/tensor/event provenance.

It does not yet support:

> We implemented a complete TPH/Epoch-2 quantum solver that learns ARC tasks from physical particle states.

That distinction should be preserved in the paper, but it does not make the prototype useless. It gives the ledger/time-series experiment a real executable substrate to attach to.
