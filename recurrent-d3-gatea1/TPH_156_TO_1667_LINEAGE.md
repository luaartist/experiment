# TPH 156 → 1667 Lineage Map

**Scope:** reconstruct the historical Vessel-production method before adding Qwen.

**Primary conclusion:** the historical work is reproducible as a **156-site virtualized clone system that draws real TPH checkpoint heads from a 1,667-checkpoint library**. It is not evidence that one TPH network was widened from 156 to 1,667 parameters/layers.

**Qwen status:** intentionally excluded from this lineage. The current Qwen/ARC path is a separate lane.

---

## 1. The three numbers that must not be conflated

### 156 — virtual sites / clone actors

The 156 design is a 156-site logical architecture. The design notes describe:

- 156 logical sites/lanes;
- a shared heavy/base model rather than 156 independent full model copies;
- 156 state slots;
- batched evolution across the sites;
- site-specific adapters/state variation.

The implemented clone harness uses 156 Ray actors. The source comments and run summary refer to a 156-worker swarm.

### 1667 — real TPH checkpoint library

The Modal volume `TPH_1667` is a library of real TPH `.pth` checkpoints:

- approximately 1,667 files;
- approximately 17.3 MiB per file in the historical Modal run;
- each checkpoint has a TPH-style model state;
- the historical A100 sieve evaluated all 1,667 checkpoints.

The clone harness assigns checkpoint files to the 156 actors. With more than 156 checkpoints and the `sequential` strategy, the assignment is:

```text
model_index(clone_id) = (clone_id * number_of_models) // 156
```

Thus the 156 actors can each select a distinct real checkpoint from the larger library.

### 1667-dimensional theory/manifold claim

Some Vessel research documents derive 1,667 as a mathematical dimension and discuss `3 × 1667 = 5001`. That is a theory/geometry claim. It is **not** the checkpoint-library count and must not be used as evidence that the TPH checkpoint hidden size is 1,667.

The TPH checkpoint forensics show the actual model tensors are approximately:

```text
vocab:       1000
hidden:       256
folder layers: 5
params:       ~4.5M
```

The 1,667 checkpoint count is therefore an execution/library dimension, not the TPH hidden dimension.

---

## 2. Historical architecture

```text
                         ┌──────────────────────────────┐
                         │ TPH_1667 checkpoint volume  │
                         │ real tph_model_k8s_*.pth     │
                         └──────────────┬───────────────┘
                                        │
                         checkpoint selection per clone
                                        │
                                        ▼
┌─────────────────────────────────────────────────────────────────────┐
│ 156 Ray clone actors                                                  │
│                                                                     │
│ clone 0 ─┐                                                          │
│ clone 1 ─┤ each actor:                                                │
│ ...      ├─ load one real .pth checkpoint                             │
│ clone155 ┘   → extract token embedding                               │
│              → folder/SVD VLIW priority extraction                    │
│              → 5D operation priorities                                │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               ▼
                 BundleAware5DRouter / VLIW router
                               │
                               ▼
                    gate sequence / ternary operations
                               │
                               ▼
                 Quimb/Qiskit/Circuit execution probe
                               │
                               ▼
                    fidelity / error / hardware-bleed
                               │
                               ▼
                    clones.db / results.db / audit ledger
```

The intended conceptual split is:

```text
one heavy model family
        +
156 logical site-specific execution lanes
        +
a library of 1,667 checkpoint variants
        +
per-clone checkpoint selection
```

This is much closer to the historical work than a single 1,667-wide neural layer.

---

## 3. Source-backed implementation: `TPHVolumeHead`

Primary file:

```text
/home/ai-concepts/workspace/vessel-production/Prologue/05_Scripts/governance_tokens/iter_006/qubit_clone_ray_cluster.py
```

The class is explicitly named:

```python
class TPHVolumeHead:
    """Head surgery: real .pth checkpoint -> 5D routing priorities."""
```

### Actual load path

1. Read a real `.pth` file from `TPH_DIR` (historically `/models/PTH_Models`).
2. Prefer `model_state_dict` or the checkpoint dictionary itself.
3. Find `token_embedding.weight` or `embedding.weight`.
4. If no named embedding exists, select the first 2-D floating tensor.
5. Fail closed if no 2-D mappable tensor exists.

This is the important provenance guard: the historical code refuses silent mock mode when a selected checkpoint cannot be mapped.

### Actual head conversion

The first path calls:

```python
extract_vliw_priorities_via_svd(emb, TPH_KEYS, device="cpu")
```

from:

```text
/home/ai-concepts/workspace/vessel-production/Prologue/05_Scripts/governance_tokens/iter_006/folder_surgery.py
```

The resulting five priorities are stored as log-probability-like values and later softmaxed when priorities are requested.

The code has a fallback mean-pooling path if SVD extraction fails. For a provenance-faithful reproduction, that fallback must be reported as degraded and should not be silently treated as equivalent to the SVD head.

### Important limitation

This historical head is not a full TPH forward pass. It extracts a routing signal from checkpoint tensors, especially the embedding, and maps it to five VLIW priorities.

Therefore the accurate statement is:

```text
real TPH checkpoint → head-surgery routing projection
```

not:

```text
real TPH checkpoint → full 1,667-model ensemble forward
```

---

## 4. 156 Ray/Quimb clone runtime

The same file defines a Ray actor per clone:

```python
@ray.remote
class RayQubitClone:
```

The actor owns:

- a deterministic seed;
- one `TPHVolumeHead`;
- one `BundleAware5DRouter`;
- a mutagen object;
- an optional Epoch-2 reference tensor;
- a local CPU device in the reviewed implementation.

The actor step is approximately:

```text
TPH checkpoint
  → TPHVolumeHead.priorities_dict()
  → five priority values
  → integer operation counts
  → BundleAware5DRouter.route_and_pack()
  → select_gate_seq()
  → Qiskit circuit operations
  → fidelity calculation
  → result row
```

The actor returns evidence including:

```text
clone_id
gate_seq_hash
probs_hash
vliw_log
fidelity
error_type
mitigation
tph_source
step
affinity_score
```

The main process then writes the results through a single SQLite writer. This avoids Ray actor write contention and makes the run inspectable after completion.

### Historical Modal wrapper

Primary file:

```text
/home/ai-concepts/workspace/vessel-production/Prologue/05_Scripts/governance_tokens/iter_006/modal_quimb_ray_test.py
```

The wrapper explicitly names the volumes:

```python
model_volume = modal.Volume.from_name("TPH_1667")
epoch2_volume = modal.Volume.from_name("156_epoch2")
```

It:

1. bundles the Iteration 006 scripts in the image;
2. binds `TPH_1667` at `/models`;
3. binds `156_epoch2` at `/epoch2`;
4. verifies `/models/PTH_Models` exists;
5. counts real `.pth` files;
6. runs `qubit_clone_ray_cluster.py`;
7. streams subprocess output;
8. reads `clones.db` after completion;
9. returns row count, distinct source count, and average fidelity.

The historical documented result was 780 rows from 156 sources, which is consistent with 156 actors × 5 evolution steps.

### Quimb reality check

The historical code imports Quimb and creates circuits/tensor-network probes, but the reviewed Modal wrapper describes the current test as a toy/validation pipeline. The Quimb layer should therefore be treated as a **validation/contraction subsystem**, not as proof that a full 156-node production PEPS is running.

The 156-node PEPS design appears in the research architecture notes; the executable clone harness should be inspected separately for what it actually constructs.

---

## 5. What the 1,667 A100 sieve actually does

Primary file:

```text
/home/ai-concepts/workspace/vessel-production/backend/internal/cloud/modal_full_1667_a100_sieve.py
```

This is explicitly a:

```text
Full 1,667 Checkpoint A100 GPU Sieve
```

It is not a model-width expander.

Its role is checkpoint forensics over the library:

- enumerate all 1,667 `.pth` checkpoints;
- load/inspect tensors;
- compute norms;
- compute Gram/spectral metrics;
- derive particle-match metadata;
- emit a sieve report.

The historical output confirms:

```text
total_models_evaluated: 1667
gpu: A100
execution time: ~1185.92 seconds
```

The checkpoint trajectory matrix reports 1,667 models in the volume, with 156 sampled checkpoints in the later matrix run. That is a library trajectory, not a 1,667-layer TPH.

---

## 6. Go Red

Primary files:

```text
/home/ai-concepts/workspace/vessel-production/Go_Red/main.go
/home/ai-concepts/workspace/vessel-production/Go_Red/vessel_loader.go
/home/ai-concepts/workspace/vessel-production/Go_Red/internal/registry/detachable_bridge.go
```

The Go Red path is an execution-control layer. It handles:

- QMCP consent payloads;
- verified claim factors;
- confidence/excitation fields;
- RUN/HALT `FValue` state;
- eBPF map updates;
- a `/qmcp/v1/consent` endpoint;
- BPF object loading and startup.

It is a gate/regulator around execution. It is not the TPH model, Quimb contraction, or checkpoint library.

There is historical documentation that describes Go Red as design/unimplemented in some broker paths, while the current `Go_Red` tree contains executable Go/BPF loader code. The map therefore records the concrete current code and flags the stale audit discrepancy rather than merging the two claims.

---

## 7. Sniper

Primary files:

```text
/home/ai-concepts/workspace/vessel-production/Site_Access/A-JEPA-DEMO/phantom_swarm/src/tph_l3_sniper.c
/home/ai-concepts/workspace/vessel-production/Site_Access/A-JEPA-DEMO/phantom_swarm/src/tph_l3_sniper_zmq.c
```

Sniper is the low-latency execution endpoint. Its documented responsibilities are:

- load a frozen TPH binary with `mmap`/`mlock`;
- run a small linear/layernorm/ReLU forward path;
- receive 5D metrics over ZMQ;
- publish `{action, confidence, price}` executions;
- receive a new binary path over the morph control channel;
- atomically swap the active model pointer;
- preserve a Blue/Green model while the new Green model loads;
- free the old context after the swap.

The important connection to the 156 method is **model swapping and execution stability**, not the checkpoint-selection algorithm itself.

Sniper does not currently consume the 1,667 TPH `.pth` files directly in the reviewed source. It uses frozen binary artifacts such as:

```text
tph_core_hft.bin
tph_full_stack.bin
tph_speech_only.bin
```

with manifests describing tensor keys and offsets.

Therefore:

```text
TPH_1667 volume → Ray clone head selection
Sniper binaries   → low-latency frozen execution/morphing
```

are adjacent historical lanes, not one verified call graph.

---

## 8. Paper-trading framework

Primary file:

```text
/home/ai-concepts/workspace/vessel-production/Site_Access/A-JEPA-DEMO/phantom_swarm/src/tph_paper_trader.py
```

The paper trader is the feedback/observability harness. It:

- subscribes to the Sniper execution pipe;
- receives `{action, confidence, price}`;
- runs a DynamicFlux risk/regulator model;
- performs safe-boot checks;
- records simulated trades;
- writes an immutable audit ledger;
- tracks ROI and shutdown state.

This is valuable because it closes the loop:

```text
model signal
  → execution endpoint
  → simulated action
  → risk/regulator
  → ledger
  → feedback/benchmark
```

It is not the TPH model and does not provide an ARC action policy by itself.

For the no-Qwen reconstruction, this paper-trading loop should be treated as the **evaluation/control-plane template** for a later ARC replay loop, not copied literally as a finance strategy.

---

## 9. EBGPPF status

The exact token `EBGPPF` was not found in the focused Vessel-production source/history search.

Searches for `EBGPPF` and close variants did not identify a source file, class, module, or paper acronym. Broad `EBG` matches were mostly WebGL text or unrelated generated data.

The source-backed names actually present are:

```text
Quimb
Ray
TPH_1667
TPHVolumeHead
BundleAware5DRouter
VLIW
Sniper
Go Red
DynamicFlux
Mutagen
paper trader
```

The lineage map should not invent an EBGPPF expansion. If EBGPPF is a local project name or a remembered acronym for a specific component, its definition needs to be supplied or located before wiring it into the reproduction.

---

## 10. Historical method status

### Implemented and evidenced

- 156 Ray clone actor pattern.
- Real checkpoint selection from `TPH_1667`.
- Checkpoint-to-five-priority head surgery.
- VLIW routing.
- Gate-sequence generation.
- Quimb/Qiskit validation probes.
- Fidelity/error evidence.
- Single-writer SQLite evidence logs.
- Go Red execution gate code.
- Sniper frozen binary execution and Blue/Green swap.
- Paper-trader feedback and audit ledger.
- 1,667-checkpoint A100 forensic sieve.

### Partially implemented / needs careful reproduction

- Full 156-node PEPS lattice semantics.
- Full TPH forward pass per clone.
- SVD/folder-surgery parity across all checkpoint variants.
- A single executable that joins TPH_1667 → Ray clones → Go Red → Sniper → feedback ledger.
- ARC-specific transition/action semantics in place of the finance/control-plane simulator.

### Not established by the historical sources

- That 1667 is a TPH hidden width.
- That 1667 is a 1667-layer TPH.
- That the 1,667 checkpoints are 1,667 independently trained full ARC policies.
- That the Sniper frozen binaries are derived from every TPH_1667 checkpoint.
- That the paper trader is an ARC policy trainer.

---

## 11. Correct no-Qwen reconstruction target

The first reconstruction should reproduce the historical system shape, not Qwen and not a new model:

```text
TPH_1667 volume
  → deterministic 156-clone assignment
  → TPHVolumeHead per clone
  → VLIW 5D router
  → Quimb/Qiskit validation
  → fidelity/evidence database
  → Go Red-style RUN/HALT gate
  → Sniper-style frozen execution/morph test
  → ledger/replay evaluation
```

### Stage A — faithful historical smoke

- no Qwen;
- no ARC environment;
- 156 actors;
- one or a few steps;
- real TPH_1667 checkpoints;
- verify distinct source count and finite priorities;
- verify gate sequences and fidelity rows.

### Stage B — head-surgery audit

For a sample of checkpoints:

- compare selected embedding tensor;
- record checkpoint hash;
- record SVD priority vector;
- record mean-pooling fallback status;
- verify no silent mock;
- verify the 1667→156 assignment is deterministic.

### Stage C — Sniper/Go Red bridge

- convert one verified TPH head output into a Sniper-style execution record;
- feed a RUN/HALT gate;
- test Blue/Green binary swap independently;
- keep TPH_1667 checkpoint selection separate from Sniper binary loading until a conversion contract exists.

### Stage D — ARC adapter

Only after the historical pipeline is reproduced:

```text
ARC observation/metric vector
  → 156-site virtualizer
  → TPH checkpoint head/router
  → action/priority record
  → delayed environment result
  → ledger/replay evaluator
```

This is the point where ARC-specific training belongs. It should not be mixed into the historical reconstruction.

---

## 12. Bottom line

The historical method is recoverable and the evidence is stronger than the current Qwen-first path.

The accurate reconstruction is:

```text
156 logical clone sites
+ 1,667 real TPH checkpoint variants
+ deterministic checkpoint-to-clone assignment
+ checkpoint head surgery
+ VLIW routing
+ Quimb/Qiskit validation
+ Go Red gating
+ Sniper execution/swap
+ paper-trader feedback/audit
```

The first no-Qwen experiment should therefore be:

> **Reproduce the 156-actor TPH_1667 head-surgery/router/Quimb pipeline and prove that 156 distinct real checkpoint sources produce finite, traceable 5D priorities and validation records.**

It should not be:

> “Train Qwen on ARC text and call it the 156-to-1667 method.”

**Sources of truth:**

- `vessel-production/Prologue/05_Scripts/governance_tokens/iter_006/qubit_clone_ray_cluster.py`
- `vessel-production/Prologue/05_Scripts/governance_tokens/iter_006/folder_surgery.py`
- `vessel-production/Prologue/05_Scripts/governance_tokens/iter_006/vliw_5d_router.py`
- `vessel-production/Prologue/05_Scripts/governance_tokens/iter_006/modal_quimb_ray_test.py`
- `vessel-production/backend/internal/cloud/modal_full_1667_a100_sieve.py`
- `vessel-production/Go_Red/`
- `vessel-production/Site_Access/A-JEPA-DEMO/phantom_swarm/src/tph_l3_sniper_zmq.c`
- `vessel-production/Site_Access/A-JEPA-DEMO/phantom_swarm/src/tph_paper_trader.py`
- `vessel-production/brainstorm/010_156_LATTICE_VIRTUALIZATION_TPH_VS_BITNET_DERIVATION.md`
- `vessel-production/brainstorm/016_156_QUIMB_SWARM_JUSTIFICATION.md`
- `vessel-production/brainstorm/018_RESEARCH_PAPER_ITER_006_GOVERNANCE_AND_CLONED_QUBITS.md`
- Modal volumes `TPH_1667`, `156_epoch2`, `Quantum_Mesh`, `Quantum_PT`
