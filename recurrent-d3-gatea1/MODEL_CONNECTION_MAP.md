# ARC Model Connection Map

**Purpose:** reconstruct the model before evaluating or training it.

This document separates what is physically implemented from what is proposed. A component is not considered connected merely because a research note, volume, checkpoint, or helper function mentions it.

## 1. The core finding

The repository currently contains **multiple model arms**, not one finished TPH/Epoch-2/reservoir/Qwen model.

The current live competition path is approximately:

```text
ARC-AGI-3 environment
    │
    ├── frame / board text
    ├── fast 729-d reservoir signals in the Qwen harness
    ├── orphan/peripheral/agency/board-difference signals
    ▼
Qwen2.5 instruction model (vLLM)
    │
    ├── structured hypothesis JSON
    ├── action type and optional coordinates
    ▼
ARC environment action
```

The current TPH and Epoch-2 paths are **standalone model-line probes**:

```text
synthetic/probe input
    │
    ├── TPH hidden state ──> learned/small 729-d projection
    └── Epoch-2 1536-d state ──> 1536-to-729 adapter
             │
             ▼
       729-d reservoir diagnostics
```

They are not yet feeding the live Qwen action loop.

The current text trainer is a separate branch:

```text
ARC parquet state
    │
    └── run-length text encoding
            ▼
       Qwen 7B LoRA
            ▼
       adapter/report
```

That branch does not currently include TPH, Epoch-2, the reservoir, or the cognitive bridge.

---

## 2. Implemented lanes

### Lane A — Live Qwen/ARC path

**Source files:**

- `modal_qwen_harness.py`
- `arc_qwen_server.py`
- `arc_spatial_orphans.py`
- `arc_band.py`
- `arc_spectral_agency.py`
- `arc_beliefs.py`
- `modal_qwen_preflight.py`

**Storage:**

- model weights: Modal volume `arc-qwen-hf-cache`
- code: Modal volume `arc-project-code`, mounted at `/root/lib`
- local ARC environments: mounted into the Qwen image, normally at `/root/games`

**Actual path:**

```text
Arcade environment
  -> observation frame
  -> board_as_text(frame)
  -> build_somatic_card(...)
  -> build_prompt(card)
  -> Qwen/vLLM
  -> parse_hypothesis(...)
  -> resolve_action(...)
  -> GameAction
  -> env.step(...)
```

The live prompt includes the full board, available actions, phase/reservoir-derived signals, orphan candidates, peripheral cues, board deltas, and experience/causal information.

**Qwen role:** slow event-driven controller/forebrain.

**Qwen is currently connected to:**

- the ARC environment;
- board text;
- local signal helpers;
- action parsing and coordinate resolution;
- live deliberation/hold cadence.

**Qwen is not currently connected to:**

- TPH checkpoint execution;
- Epoch-2 checkpoint execution;
- the 729-d TPH/Epoch-2 feature vector;
- the stitched native head;
- the 400-tree model;
- the `ArcCognitiveBridge` class itself.

The repository documentation says the heuristic `ArcCognitiveBridge` was intentionally replaced by the Qwen forebrain and hold cadence in the Modal harness. The bridge remains implemented in the local reservoir agent, but is not the live Qwen controller.

**Important current default conflict:**

- `modal_qwen_harness.py` declares `DEFAULT_MODEL = "Qwen/Qwen2.5-72B-Instruct-AWQ"`.
- Older `SOFTWARE_MAP.md` text says Qwen 14B is the default.

The executable code is authoritative for the current harness: it is configured for the 72B-AWQ path unless `MODEL_GPU`/model parameters override the runtime.

---

### Lane B — Local reservoir/reflex agent

**Source files:**

- `arc_reservoir_agent.py`
- `arc_cognitive_bridge.py`
- `reservoir_memory.py`
- `arc_profile_features.py`

**Actual tensor path:**

```text
ARC frame
  -> max-combine frame layers
  -> flatten to 4096-d drive
  -> W_in: 4096 -> 729
  -> reservoir update with W_action: 8 -> 729
  -> 729-d state
  -> W_spatial: 729 -> 64x64 spatial map
  -> ACTION6 coordinates or reflex action
```

The reservoir is approximately:

```text
pre_t = CARRY_BETA * x_(t-1)
       + INPUT_GAIN * (W_in @ drive_t)
       + EFFERENCE_GAIN * (W_action @ one_hot(action_(t-1)))
x_t = (1 - LEAK_LAMBDA) * x_(t-1)
      + LEAK_LAMBDA * tanh(pre_t)
```

The local bridge is connected in this lane:

```text
reservoir state
  -> phase/energy/novelty/state-change signals
  -> ArcCognitiveBridge.should_deliberate(...)
  -> ArcCognitiveBridge.deliberate(...)
  -> action hypothesis
  -> ARC environment
```

**This lane is real, but it is not the current Modal Qwen path.** The repository documentation describes `arc_reservoir_agent.py` as superseded for live Qwen operation, while preserving its helpers and reservoir formulation.

---

### Lane C — TPH model-line probe

**Source files:**

- `poc_tph_forward.py`
- `modal_d3_recurrent_loop.py`
- `sweep_reservoir_corridor.py`

**Checkpoint storage:**

- TPH weights: Modal volume `156_epoch2`
- primary file used by the POC: `model-001.safetensors`
- modeling/configuration code is loaded from the checkpoint volume

**Native TPH path:**

```text
probe token / byte
  -> TPHForCausalLM token embedding
  -> position embedding
  -> folder_layers
  -> last hidden state h
  -> Linear(hidden -> 729)
  -> tanh mesh drive
  -> 729-d reservoir
```

The TPH hidden dimension is read from the checkpoint at runtime; the POC does not hard-code it as a universal model width.

**Critical limitation:** the current TPH POC is a byte/probe forward path. It is not yet an ARC board encoder and does not currently feed Qwen.

The 729 projection is explicitly documented as a small initialized bridge in the POC; it is not evidence that a trained TPH-to-ARC head exists.

---

### Lane D — Epoch-2 model-line probe

**Source files:**

- `modal_epoch2_brain_forward.py`
- `smoke_epoch2_arm.py`
- `modal_d3_recurrent_loop.py`
- `sweep_reservoir_corridor.py`

**Checkpoint storage:**

- Epoch-2 weights: Modal volume `Epoch_2`
- mesh/checkpoint artifacts: `Quantum_Mesh`
- evidence/results: `Quantum_PT`
- tree artifacts: `springboard-400-trees`

**Native Epoch-2 path:**

```text
probe token / byte
  -> token embedding
  -> 20 QuantumBlocks
  -> LayerNorm
  -> 1536-d final state
  -> Linear(1536 -> 729) coordination adapter
  -> tanh mesh drive
  -> 729-d reservoir
```

The Epoch-2 checkpoint provides a real 20-block, 1536-wide backbone. The 1536-to-729 adapter is the explicit bridge to the reservoir contract.

**Critical limitation:** the adapter is documented as initialized/coordination scaffolding, not a trained ARC head. The POC is also a probe path, not the live ARC/Qwen policy.

---

### Lane E — Stitched native 729 head

**Source file:** `stitched_native_head.py`

**Path:**

```text
source model token embedding
  -> source blocks
  -> LayerNorm
  -> 729-wide arithmetic head
```

The wrapper preserves a native 729-wide `arithmetic_head.weight` when it exists. If the expected native tensor is absent, it initializes a small random 729-wide head.

**Status:** diagnostic/historical exact-width adapter.

It is not the same thing as the TPH 729 projection or the Epoch-2 1536-to-729 adapter. It must not be silently substituted for either one without a tensor/provenance comparison.

There is no live ARC/Qwen call site currently using this wrapper in the production path.

---

### Lane F — 400-tree model

**Source:** `models/grok_400_trees.py`

**Contract:**

```text
100 input features
  -> 200 random-forest tree leaves + 200 ExtraTrees leaves
  -> scalar/feature decision outputs
```

This is a real model artifact, but it is not connected to the ARC frame, TPH, Epoch-2, reservoir, or Qwen prompt. It belongs to a separate decision-forest line and should not be described as part of the current hybrid until an explicit 100-feature producer and consumer are defined.

---

### Lane G — Real ARC transition text-training branch

**Source files:**

- `arc_transition_data.py`
- `modal_qwen_arc_train.py`

**Path:**

```text
fredericowieser/arc-agi-3-wm-traces parquet
  -> stream state/action/next_state rows
  -> compact RLE text representation
  -> Qwen 7B tokenizer
  -> Qwen 7B LoRA
  -> adapter/report on Modal B200
```

This is a real training implementation and has completed a 32-example B200 policy smoke run.

It is currently:

- behavior cloning from recorded actions;
- a text encoding baseline;
- disconnected from TPH;
- disconnected from Epoch-2;
- disconnected from the 729-d reservoir;
- disconnected from the cognitive bridge.

It must be labeled as a **text baseline**, not as the assembled ARC model.

---

## 3. The actual assembly candidates

There are three different assemblies we could build. They are not equivalent.

### Assembly 1 — Preserve the proven live lane

```text
ARC frame
  -> board text + local signals
  -> Qwen action controller
  -> ARC action
```

This is the closest to the current competition path. It does not yet use TPH/Epoch-2.

### Assembly 2 — Add a real model-line memory vector

```text
ARC frame
  -> TPH or Epoch-2 board encoder
  -> 729-d learned representation
  -> temporal reservoir
  -> projected feature/summary
  -> Qwen prefix/prompt context
  -> structured ARC action
```

This is the intended TPH/Epoch-2/reservoir architecture. The missing work is the real ARC encoder path and the feature-to-Qwen interface.

### Assembly 3 — Head/controller assembly

```text
ARC frame
  -> TPH/Epoch-2 features
  -> 729-d reservoir
  -> a dedicated action/readout head
  -> optional Qwen slow controller
```

This is more direct than putting a 729-d vector into a long text prompt. It preserves the model-line output as a learned controller signal instead of forcing the entire system to communicate through natural language.

---

## 4. The 729-dimensional contract

The repository repeatedly uses 729 dimensions, but the reasons differ:

```text
ARC spatial shape       = 64 * 64 = 4096
Reservoir state         = 729
Spatial readout         = 729 -> 64 * 64
TPH bridge              = hidden_TPH -> 729
Epoch-2 bridge          = 1536 -> 729
Stitched head           = hidden_backbone -> 729
```

These are compatible only at the tensor-shape level. A 729-d output is not automatically semantically compatible with another 729-d output.

Before joining two 729-d vectors, we need:

1. a common coordinate/semantic basis;
2. a stated normalization;
3. a known action convention;
4. a provenance record for every vector;
5. a controlled test that the two features are not merely same-shaped.

---

## 5. Current connection status

| Connection | Status | Evidence |
|---|---|---|
| ARC environment -> Qwen board prompt | Implemented | `modal_qwen_harness.py` |
| Qwen -> action parser -> ARC | Implemented | `modal_qwen_harness.py` |
| ARC frame -> local 729 reservoir | Implemented | `arc_reservoir_agent.py` |
| Local reservoir -> cognitive bridge | Implemented locally | `arc_reservoir_agent.py` |
| Local bridge -> Modal Qwen harness | Not implemented | `SOFTWARE_MAP.md`, source references |
| TPH probe -> 729 reservoir | Implemented standalone | `poc_tph_forward.py` |
| Epoch-2 probe -> 729 reservoir | Implemented standalone | `modal_epoch2_brain_forward.py` |
| TPH -> Epoch-2 | Not implemented | no shared assembly path |
| TPH/Epoch-2 -> live ARC frames | Not implemented | probes use byte/probe input |
| TPH/Epoch-2 -> Qwen | Not implemented | no feature prefix/head connection |
| 729 reservoir -> Qwen prefix | Not implemented as a model input | current Qwen path uses local signals/text |
| Qwen LoRA text trainer -> live Qwen | Not implemented | separate training script |
| Stitched native head -> live policy | Not implemented | diagnostic wrapper only |
| 400-tree model -> hybrid | Not implemented | standalone 100-feature model |

---

## 6. The model we should build next

Before training, define one concrete assembly contract. The recommended first assembly is:

```text
ARC board/frame
    │
    ├── TPH board encoder
    ├── Epoch-2 board encoder
    │
    ├── 729-d TPH representation
    ├── 729-d Epoch-2 representation
    │
    ├── shared temporal reservoir
    ├── bridge/causal memory
    │
    └── action controller
          ├── action-type logits
          └── ACTION6 coordinate outputs
```

Qwen should initially be a **slow deliberative controller**, not the only model. The fast model-line path should be allowed to produce a compact structured state that Qwen can read.

The model should not be called assembled until these objects exist as code:

```text
ARCBoardEncoder
ModelLineFeatureProjector
TemporalReservoirState
CognitiveMemoryState
ActionDecisionHead
ModelLinePolicy
```

The first implementation should expose a single `HybridState` contract, for example:

```python
@dataclass
class HybridState:
    tph_729: Tensor
    epoch2_729: Tensor
    reservoir_729: Tensor
    bridge_features: Tensor
    recent_actions: list[int]
    last_board_hash: str
```

The exact fields can change, but the fields must be explicit and provenance-labeled.

---

## 7. Training diagram

The eventual training diagram should be:

```text
ARC transition batch
   │
   ├── board/frame encoder loss
   ├── state/next-state world-model loss
   ├── action-type behavior-cloning loss
   ├── coordinate loss for ACTION6
   ├── memory/consistency loss
   └── optional live reward/score objective
```

The model must be able to run with one or more branches disabled for controlled comparisons:

```text
raw board only
TPH only
Epoch-2 only
TPH + Epoch-2
+ reservoir
+ bridge
+ Qwen controller
```

This is not the beginning of the model; it is how we later test whether the assembled model works.

---

## 8. What we should not claim yet

We should not currently claim:

- TPH and Epoch-2 are jointly trained;
- the 729-d vectors are semantically aligned;
- the reservoir is connected to Qwen;
- the cognitive bridge is active in the live Qwen path;
- the stitched head is a trained production head;
- the RLE text trainer is the hybrid model;
- the 400-tree model is part of the current ARC agent.

We can claim that the repository contains the real ingredients, the live Qwen/ARC lane, local reservoir lane, TPH/Epoch-2 probe lanes, and a text-training baseline.

## 9. Immediate next design debate

The next debate should choose the actual model boundary:

1. **Qwen-as-controller:** Qwen receives projected TPH/Epoch-2/reservoir summaries.
2. **Fast-head-first:** a dedicated action head consumes the model-line state; Qwen is optional deliberation.
3. **Dual-policy:** fast model-line policy handles ordinary steps; Qwen deliberates only on uncertainty/change/failure.

The recommendation is **dual-policy**, because it preserves the fast non-transformer path and gives Qwen a well-defined slow-control role.

**Source of truth:** this file plus the source files listed above. The map is intentionally a connection inventory, not a claim that all lanes are already assembled.
