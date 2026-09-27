# Reproducible TPH–156–1667 Method Paper

## Reproducibility-First Reconstruction of a 156-Site TPH Execution Lattice and a 1,667-Checkpoint Spectral Sieve

**Status:** method reconstruction and reproducibility specification  
**Scope:** no Qwen, no ARC-AGI score claim, no claim of physical particle detection  
**Primary system:** TPH checkpoint head surgery → VLIW routing → Ray clone execution → Quimb/Qiskit validation  
**Companion analysis:** full 1,667-checkpoint spectral-forensics pass

---

## Abstract

This document reconstructs the historical TPH method from the Vessel-production repository and separates three artifacts that are often conflated:

1. a **156-site virtualized execution architecture**;
2. a **1,667-file TPH checkpoint library**;
3. a **full-library spectral sieve** that analyzes those checkpoints.

The method is not a single neural network whose width changes from 156 to 1,667. The 156 number denotes logical sites/actors in the historical Ray/Quimb architecture. The 1,667 number denotes the number of real TPH checkpoint files in the `TPH_1667` volume. A separate historical A100 script performs checkpoint-level spectral forensics over all files. The source-backed 156-clone path uses real TPH checkpoint heads, projects their weights to five VLIW priorities, routes those priorities into a gate sequence, evaluates the circuit with Qiskit/Quimb-compatible validation, and writes per-clone evidence.

The IBM hardware component is also separated. The 1,667 sweep is local/GPU spectral analysis and does not require IBM credentials. The optional IBM smoke path uses a named Modal secret, submits one small TPH-derived circuit, and records the IBM backend and job ID. It is not the 156-clone fan-out.

The reproducibility contract is intentionally conservative: every result must identify the repository revision, source hashes, Modal volumes, checkpoint counts, model selection strategy, backend, and evidence location. A particle label produced by nearest-mass matching is treated as a diagnostic annotation, not as a discovery of a physical particle.

---

## 1. Research question

Can a 156-site virtualized TPH execution system be reconstructed and rerun using real checkpoint weights, without relying on Qwen or an unrecorded mock model?

The answer has three parts:

- **Yes:** the historical 156-clone Ray/Quimb/VLIW path exists in source and has completed a Modal run with 1,667 mounted TPH files and 156 distinct checkpoint sources.
- **Yes, separately:** the full checkpoint library can be scanned by the A100 spectral sieve.
- **Not yet:** the two paths are not one end-to-end trained neural policy. The full sieve does not execute the Quimb clone actors, and the clone path does not perform the full 1,667-file spectral sieve.

This distinction is the central reproducibility finding.

---

## 2. Terminology and counts

### 2.1 156

The historical design describes 156 logical sites/lanes/actors. The source uses Ray actors for a configurable number of clones, with the intended production configuration set to 156.

The 156-site count is an execution topology. It is not automatically a hidden dimension, layer count, or parameter count of a TPH checkpoint.

### 2.2 1,667

The Modal volume `TPH_1667` contains 1,667 files matching:

```text
tph_model_k8s_*.pth
```

The 1,667 count is a checkpoint-library count. A checkpoint library can contain sequential training snapshots or variants; the count alone does not prove that every file is an independently useful policy.

### 2.3 729

The recurrent system and several model-line adapters use a 729-dimensional state. The 729 space is related to the ARC/reservoir coordination contract and is not identical to either 156 or 1,667.

### 2.4 8-qubit validation circuit

The Iter-006 clone prototype uses a small eight-qubit circuit/statevector for local validation. The full 1,667 sieve does not run that circuit for every checkpoint. It analyzes a selected 256×256 checkpoint weight matrix and its Gram spectrum.

---

## 3. Source architecture

### 3.1 Historical 156-clone path

```text
TPH_1667 volume
        │
        ├── 1,667 .pth files
        │
        └── deterministic checkpoint selection
                │
                ▼
        156 Ray clone actors
                │
                ├── TPHVolumeHead
                │     ├── load real checkpoint
                │     ├── find 2-D embedding tensor
                │     └── SVD VLIW priority extraction
                │
                ├── BundleAware5DRouter
                │     └── pack five priorities into operation bundles
                │
                ├── gate-sequence selection
                │     └── H/CNOT validation circuit
                │
                ├── Qiskit/Quimb-compatible fidelity probe
                │
                └── single-writer clones.db evidence
```

Primary sources:

- `vessel-production/Prologue/05_Scripts/governance_tokens/iter_006/modal_quimb_ray_test.py`
- `vessel-production/Prologue/05_Scripts/governance_tokens/iter_006/qubit_clone_ray_cluster.py`
- `vessel-production/Prologue/05_Scripts/governance_tokens/iter_006/folder_surgery.py`
- `vessel-production/Prologue/05_Scripts/governance_tokens/iter_006/vliw_5d_router.py`
- `vessel-production/Prologue/05_Scripts/governance_tokens/iter_006/constant_seq_prototype.py`

### 3.2 Full 1,667-checkpoint spectral sieve

```text
TPH_1667 volume
        │
        └── 1,667 checkpoint files
                │
                └── one A100 function invocation
                        ├── load checkpoint
                        ├── select folder_layers.0.connection_weights.weight
                        ├── compute W W^T
                        ├── compute trace/norms/mutation delta
                        ├── eigvalsh(Gram)
                        ├── primary spectral gap
                        └── nearest PDG mass annotation
```

Primary source:

- `vessel-production/backend/internal/cloud/modal_full_1667_a100_sieve.py`

This path is a forensic/spectral analysis pass. It is not the Ray clone execution pass and does not require IBM.

---

## 4. Mathematical method

### 4.1 Checkpoint tensor selection

For checkpoint state dictionary `S`, the head-surgery code selects the first available embedding tensor:

\[
E =
\begin{cases}
S[\texttt{token\_embedding.weight}], & \text{if present}\\
S[\texttt{embedding.weight}], & \text{if present}\\
\text{first floating 2-D tensor in } S, & \text{otherwise}
\end{cases}
\]

If no mappable two-dimensional tensor exists, the historical clone path raises a falsification error instead of silently selecting a mock model.

### 4.2 Five-dimensional VLIW priority extraction

The historical `folder_surgery` path maps the selected embedding to five named priorities:

\[
p = \operatorname{SVDHead}(E), \qquad p \in \mathbb{R}_{>0}^{5}
\]

with key ordering:

```text
[alu, valu, load, store, flow]
```

The clone actor applies an optional deterministic jitter at later steps. With zero jitter, the checkpoint-derived priorities remain fixed.

### 4.3 VLIW operation counts and routing

The clone actor converts the five priorities to integer operation counts:

\[
n_k = \left\lfloor 10p_k \right\rfloor
\]

The `BundleAware5DRouter` then detects the bundle profile, assigns priorities to slots, packs the operation counts, and returns a VLIW routing record.

The router is a scheduling/routing layer. It is not a learned end-to-end TPH optimizer.

### 4.4 Gate-sequence construction

The local prototype maps the five-priority record to a small gate sequence containing H and CNOT operations on an eight-qubit validation circuit. The exact sequence must be recorded as `gate_seq_hash` for reproducibility.

The historical prototype uses a deterministic per-clone random seed and shuffles the selected sequence. Therefore seed, clone ID, and source checkpoint all belong in the provenance record.

### 4.5 Clone assignment

For `M` available checkpoint files and 156 clones, the sequential assignment is:

\[
\operatorname{index}(i,M) =
\begin{cases}
\left\lfloor \frac{iM}{156} \right\rfloor, & M>156\\
i \bmod M, & M\leq156
\end{cases}
\]

The historical run supports three strategies:

```text
sequential
random
hash
```

The selected strategy must be recorded. The 156-clone Modal run used `sequential` and produced 156 distinct sources from 1,667 files.

### 4.6 Full-library spectral sieve

For each checkpoint, the sieve selects:

\[
W_0 = S[\texttt{folder\_layers.0.connection\_weights.weight}]
\]

and computes:

\[
G = W_0W_0^\top
\]

\[
\operatorname{tr}(G) = \|W_0\|_F^2
\]

\[
\lambda_i = \operatorname{eigvalsh}(G)_i
\]

\[
\Delta_{\mathrm{primary}} = \lambda_{\max} - \lambda_{\mathrm{second\ largest}}
\]

It also computes the L2 mutation distance from the first checkpoint’s selected matrix. The `node_156_id = checkpoint_index mod 156` field is an indexing label only. It is not evidence that a checkpoint physically belongs to a particular hardware site.

### 4.7 Nearest-mass annotation

The sieve searches a local PDG ledger for a mass within a tolerance, currently 0.05 GeV:

\[
\hat{m} = \arg\min_{m \in \mathrm{PDG}} |\Delta_{\mathrm{primary}} - m|
\]

If the minimum distance is within tolerance, the checkpoint receives a diagnostic particle label.

This is a **nearest-value annotation**. It is not a particle detector, a fitted physical mass, or evidence that a TPH checkpoint encodes a Standard Model particle. The paper therefore calls it a *derived PDG nearest-mass match*, not a physical discovery.

---

## 5. Evidence and persistence

### 5.1 Clone evidence

The historical clone database is `clones.db`. The current schema records:

```text
clone_id
gate_seq_hash
probs_hash
vliw_log
fid
timestamp
error_type
mitigation
non_error_flag
hardware_mimic_fid
tph_source
step
affinity_score
```

The main process is the single writer. Ray actors return records; the main process writes them after collecting results. This avoids concurrent SQLite writes.

### 5.2 Full-sieve evidence

The A100-class sieve returns a JSON object containing:

```text
total_models_evaluated
total_execution_seconds
gpu_hardware
mean_primary_gap_gev
total_pdg_derived_hits
unique_particles_derived
checkpoint_records[]
```

The current code writes the complete result under:

```text
vessel-production/storage_deals/full_1667_a100_sieve_<timestamp>.json
```

The previous hard-coded Windows output path was replaced with a repository-relative path for Modal/local portability.

### 5.3 IBM hardware evidence

The optional IBM smoke path records only non-secret provenance:

```text
run_id
checkpoint
backend_requested
backend
backend_num_qubits
shots
priority_values
circuit_depth
transpiled_depth
transpiled_ops
job_id
status
elapsed_s
result_type
```

The API token is read from the Modal secret named `ibm-quantum-api` and is never printed.

---

## 6. Reproduction stages

### Stage 0 — verify source and dependencies

Run:

```bash
cd /home/ai-concepts/workspace/vessel-production
python3 reproduce_tph_166_1667.py --verify
```

The driver must report:

- repository revision;
- source SHA-256 values;
- presence of the Iter-006 implementation files;
- required Modal volume names;
- required IBM secret name, without reading its value.

### Stage 1 — 156-clone CPU/Quimb/VLIW validation

The historical Modal wrapper is:

```bash
cd /home/ai-concepts/workspace/vessel-production
modal run Prologue/05_Scripts/governance_tokens/iter_006/modal_quimb_ray_test.py::run_ray_cluster_test \
  --num-clones 156 \
  --steps 5 \
  --mode unbound \
  --tph-strategy sequential
```

Expected evidence:

```text
TPH_1667 bound: 1667 .pth files
156 distinct .pth files assigned
156 clones spawned
5 evolution steps
780 clones.db rows
156 distinct tph_source values
```

The exact result depends on the source revision and dependency versions. The driver should not call this stage “trained”; it is checkpoint-head execution and validation.

### Stage 2 — full 1,667-checkpoint spectral sieve

Run:

```bash
cd /home/ai-concepts/workspace/vessel-production
modal run backend/internal/cloud/modal_full_1667_a100_sieve.py
```

The current source requests Modal GPU class `A100` and uses `batch_size=0`, meaning all available files in one Modal function invocation. The actual allocated GPU must be read from the report; the previously observed run reported `NVIDIA A100-SXM4-40GB`. Files are still loaded and released one at a time on the GPU. This is not an artificial 100-file batch and does not attempt to hold 1,667 checkpoints simultaneously in VRAM.

The run must report:

```text
total_models_evaluated = 1667
```

or explicitly list any per-checkpoint errors. A result with only 100 evaluated records is not a full sweep.

### Stage 3 — optional one-circuit IBM hardware smoke

Create the Modal secret:

```bash
modal secret create ibm-quantum-api QISKIT_IBM_TOKEN="$IBM_TOKEN"
```

Do not print the token. Do not commit it. If the account supports an explicit instance, optionally add:

```text
IBM_QUANTUM_INSTANCE=<instance>
```

to the same secret.

Run the safe plan first:

```bash
cd /home/ai-concepts/workspace/vessel-production
modal run Prologue/05_Scripts/governance_tokens/iter_006/modal_ibm_tph_hardware_smoke.py::run_ibm_smoke \
  --dry-run \
  --backend-name ibm_fez \
  --shots 256
```

Then run one live circuit:

```bash
modal run Prologue/05_Scripts/governance_tokens/iter_006/modal_ibm_tph_hardware_smoke.py::run_ibm_smoke \
  --no-dry-run \
  --backend-name ibm_fez \
  --shots 256
```

The IBM smoke path must not fall back to Aer or simulated noise after live submission is requested. A missing token, authentication failure, unavailable backend, or failed job must be recorded as an error.

### Stage 4 — Go Red/Sniper/paper-trader framework

These components are historically adjacent but not one verified call graph with the clone wrapper.

- Go Red: consent/regulator/eBPF execution gate.
- Sniper: low-latency frozen-binary execution and Blue/Green model morphing.
- Paper trader: ZMQ execution consumer, DynamicFlux risk/regulator, simulated portfolio, and audit ledger.

Reproduce them as separate subsystem tests before claiming they are part of the TPH model. Do not copy financial assumptions into an ARC claim without an explicit ARC adapter.

---

## 7. Falsification and acceptance criteria

### Clone-path acceptance

A run is accepted as a faithful 156-clone execution reproduction only if:

1. the `TPH_1667` volume is mounted;
2. 1,667 `.pth` files are discovered;
3. 156 real checkpoint sources are assigned under the selected strategy;
4. no clone silently falls back to a mock TPH head;
5. five priority values are finite for every evaluated clone;
6. gate sequence hashes and probability hashes are recorded;
7. Qiskit/Quimb-compatible results are recorded;
8. SQLite evidence contains the expected number of rows;
9. source revision and source hashes are attached to the report.

### Full-sieve acceptance

A run is accepted as a full-library sieve only if:

1. all 1,667 files are considered;
2. each record is either a valid metric record or an explicit error record;
3. `checkpoint_records` length equals 1,667;
4. the output says `batch_size=all`;
5. the actual GPU name is recorded;
6. the report does not describe nearest-mass labels as physical detections;
7. the source revision and checkpoint volume identity are recorded.

### IBM acceptance

A live hardware smoke is accepted only if:

1. the named Modal secret is mounted;
2. authentication succeeds;
3. the selected backend is recorded;
4. a non-empty IBM job ID is returned;
5. `job.result()` completes;
6. the result parser reports shots and counts;
7. no token is printed or persisted.

---

## 8. Known limitations

1. The 156-clone wrapper currently uses a local validation circuit/statevector path; it is not a full ARC environment.
2. The clone actors use CPU in the reviewed unbound path. `locked` mode requests fractional GPU resources, but that is not equivalent to loading 156 full TPH models into VRAM.
3. The 1,667 sieve is spectral checkpoint forensics, not neural-policy evaluation.
4. The `node_156_id` assignment is a deterministic label, not a discovered hardware-site mapping.
5. The nearest PDG mass annotation is heuristic and must not be presented as particle identification.
6. The Sniper binaries are not proven to be generated from every file in `TPH_1667`.
7. Go Red, Sniper, and the paper trader are framework components whose integration with the TPH clone path is not yet one executable call graph.
8. The TPH/Epoch-2/729/Quimb/Qiskit/ARC assembly remains a separate model-integration problem.
9. Public checkpoint and ARC evaluation splits must be separated by game identity to avoid trajectory leakage.

---

## 9. Contribution statement

The reproducible contribution is not “we found particles in a neural network.” It is:

> A source-traceable reconstruction of a 156-site virtualized TPH execution method that maps real checkpoint tensors to VLIW routing priorities, executes clone-local quantum-circuit validation, records per-clone evidence, and analyzes the complete 1,667-checkpoint library with a separate spectral-forensics pass.

That contribution is technically meaningful, falsifiable, and reproducible without requiring Qwen or a physical-particle claim.

---

## 10. Source index

### Primary implementation

- `vessel-production/Prologue/05_Scripts/governance_tokens/iter_006/modal_quimb_ray_test.py`
- `vessel-production/Prologue/05_Scripts/governance_tokens/iter_006/qubit_clone_ray_cluster.py`
- `vessel-production/Prologue/05_Scripts/governance_tokens/iter_006/folder_surgery.py`
- `vessel-production/Prologue/05_Scripts/governance_tokens/iter_006/vliw_5d_router.py`
- `vessel-production/Prologue/05_Scripts/governance_tokens/iter_006/constant_seq_prototype.py`
- `vessel-production/backend/internal/cloud/modal_full_1667_a100_sieve.py`

### Historical architecture records

- `vessel-production/brainstorm/010_156_LATTICE_VIRTUALIZATION_TPH_VS_BITNET_DERIVATION.md`
- `vessel-production/brainstorm/016_156_QUIMB_SWARM_JUSTIFICATION.md`
- `vessel-production/brainstorm/018_RESEARCH_PAPER_ITER_006_GOVERNANCE_AND_CLONED_QUBITS.md`
- `vessel-production/Prologue/05_Scripts/governance_tokens/iter_006/FULL_SYSTEM_INTEGRATION_PLAN.md`
- `vessel-production/Prologue/05_Scripts/governance_tokens/iter_006/CLONED_QUBIT_REFINED_PLAN.md`

### Framework components

- `vessel-production/Go_Red/`
- `vessel-production/Site_Access/A-JEPA-DEMO/phantom_swarm/src/tph_l3_sniper_zmq.c`
- `vessel-production/Site_Access/A-JEPA-DEMO/phantom_swarm/src/tph_paper_trader.py`

### Storage

- Modal volume `TPH_1667`: real TPH checkpoint library
- Modal volume `156_epoch2`: Epoch-2/checkpoint artifacts
- Modal volume `Quantum_Mesh`: mesh artifacts
- Modal volume `Quantum_PT`: evidence/results
- Modal secret `ibm-quantum-api`: optional IBM authentication; never commit or print its value
