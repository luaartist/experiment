# DynaLLM / DynoFlux Configuration Review

**Source:** `/home/ai-concepts/workspace/DynaLLM/`  
**Config reviewed:** `DynaLLM/data/quantum_cores.ini`  
**Review status:** existing standalone model family; no claim that it is currently connected to ARC, TPH, Epoch-2, or the particle ledger  
**Second requested path:** `Dynolux_AI_Implemntation/AI_Development/TransoremerlessAI` was not present under `/home/ai-concepts/workspace`; the actual related paths found were `DynaLLM` and `MuonAnomalyStudy/quantum_research/00_Quantom_Prototypes`.

## 1. The important architecture split

The DynaLLM directory contains both:

```text
a traditional transformer model
and
a separate transformerless DynamicFlux experiment
```

They must not be conflated.

### Traditional DynaLLM model

`dynallm_full_model.py` explicitly defines:

- `TransformerBlock`
- multi-head self-attention;
- 20 transformer layers;
- 1,536-dimensional model width;
- optional quantum projection layers;
- token generation.

The docstring says:

> “Full 733M parameter transformer model for text generation.”

Therefore a checkpoint loaded through `DynaLLMFullInterface` is not automatically evidence for a transformerless solver.

### Transformerless DynoFlux-style model

`QUANTUM_TRANSFORMERLESS_ARCHITECTURE.md` describes a separate architecture using:

- DynamicFlux state evolution;
- bidirectional forward/backward paths;
- 5D quantum-inspired state;
- tesseract memory;
- neural legacy history;
- F-stop/aperture control.

`complete_dynamicflux_core.py` contains `DynaLLMWithDynamicFlux`, which converts token representations into a 5D state, processes it with DynamicFlux blocks, applies entanglement-like mixing, and collapses the result back into a token representation.

This is the more relevant non-transformer lane for the current track, but it needs its own checkpoint/config provenance before it can be treated as the model under test.

## 2. `quantum_cores.ini`

The actual config is:

```ini
[DEFAULT]
aperture = 2.8
threshold = 50.0
dimensions = 5
learning_rate = 0.001
weight_morphing = true
bidirectional = true

[automation]
enable_scripting = true
decision_interval = 100
morphing_interval = 500
legacy_size = 1000
```

### Meaning in the architecture

| Setting | Current meaning | Required provenance |
|---|---|---|
| `aperture` | F-stop/aperture-like exploration/stability parameter | record value in every run manifest |
| `threshold` | flux/alert threshold | record units and trigger semantics |
| `dimensions` | 5D state width | verify actual tensor shape |
| `learning_rate` | training/adaptation rate | record optimizer and schedule |
| `weight_morphing` | allows model/state morphing | define what is morphed and how it is restored |
| `bidirectional` | forward/backward processing switch | record actual code path and direction |
| `enable_scripting` | automation/controller hook | record script/config hash |
| `decision_interval` | decision cadence | record event timestamps |
| `morphing_interval` | state/model morph cadence | record parent/target checkpoint |
| `legacy_size` | history/legacy memory size | record actual retained rows/events |

The file is a useful control surface, but it is not by itself evidence that every setting is connected to every model.

## 3. Data movement and file memory

`dynamic_file_processor.py` contains a `DynamicFileDigester` and a `DynaLLMFileInterface`.

The file interface constructs a 5×512 state from:

- file-purpose hash;
- emotional/context features;
- graph/visualization data;
- hidden-aspect feature;
- temporal/morphing coordinate.

It stores the state in an in-memory mapping keyed by file hash. This is a real prototype of file-to-state memory, but it is not yet a durable event ledger.

The file processor also has:

- `save_memories()`;
- `load_memories()`;
- file hash identity;
- interaction history;
- memory timestamps.

Those are useful ingredients for the particle ledger, but the current implementation does not record enough state-transition provenance for byte-level replay.

## 4. Training and GPU behavior

`train_quantum_accelerated.py` contains a real PyTorch trainer with:

- model/device placement;
- optimizer;
- quantum-inspired learning-rate factor;
- loss-based aperture adjustment;
- quantum-inspired gradient boost;
- gradient clipping;
- epoch training;
- state tracking.

This is a training prototype, not merely a visualizer. However, its 729-state and GUT-derived terms are currently training heuristics unless the corresponding state variables are measured and validated against the model output.

`quantum_state_sync.py` and `complete_dynamicflux_core.py` provide additional state/training integration points, but the full transformer checkpoint and the transformerless path must be kept separate.

## 5. What is real

The DynaLLM/DynoFlux family contains source-backed implementations of:

- a 5D DynamicFlux state representation;
- bidirectional forward/backward paths;
- configurable aperture/threshold;
- weight-morphing flags;
- neural legacy/history size;
- file hash-to-state memory;
- training loops with GPU support;
- quantum-inspired gradient and aperture adjustments;
- model state synchronization scaffolding;
- a separate traditional transformer baseline.

## 6. What is not yet proven

The current source does not yet prove:

- that the full DynaLLM checkpoint is transformerless;
- that the transformerless path has a trained ARC-capable checkpoint;
- that `weight_morphing` is reversible or auditable;
- that `bidirectional` changes the actual model output in the intended way;
- that `quantum_cores.ini` is consumed by every training/inference entrypoint;
- that the file-memory state is persisted as a replayable ledger;
- that the 5D state is the same space as the TPH/Epoch-2 729-d/1536-d states;
- that the particle ledger can restore a prior DynaLLM/DynoFlux state;
- that the config’s `legacy_size` corresponds to a durable database history;
- that the model produces exact ARC grids or structured programs.

## 7. Correct integration with the one track

The one-track relationship should be:

```text
DynaLLM transformer baseline
        └── separate reference lane

DynoFlux transformerless state model
        ├── 5D state
        ├── bidirectional/morphing config
        ├── file-memory/history
        └── particle ledger events

TPH / Epoch-2
        ├── model latents/checkpoints
        └── same ledger event schema

plank mesh / movement prototypes
        ├── point/state mapping
        ├── alternate transformations
        └── error/integrity events

ARC
        └── structured action/program adapter
```

The ledger must record the model kind:

```text
model_kind = transformer | dynoflux_transformerless | tph | epoch2 | movement_bridge
```

Otherwise a later run could accidentally mix a transformer checkpoint and a transformerless state in the same experiment.

## 8. TODO list

### P0 — Separate model identity

- [ ] Add `model_kind` to every checkpoint/config manifest.
- [ ] Identify the exact checkpoint loaded by `DynaLLMFullInterface`.
- [ ] Identify the exact transformerless checkpoint path.
- [ ] Prevent a transformer checkpoint from being labeled DynoFlux.

### P1 — Make the INI authoritative

- [ ] Add a typed config loader for `quantum_cores.ini`.
- [ ] Record the INI file hash in every run.
- [ ] Validate `dimensions` against actual tensors.
- [ ] Make `bidirectional` and `weight_morphing` explicit in the run record.

### P2 — Make morphing reversible

- [ ] Save parent checkpoint/state before morph.
- [ ] Record source and target model digests.
- [ ] Record the morph schedule and interval.
- [ ] Restore the parent state and compare output.

### P3 — Connect the file memory to the ledger

- [ ] Use file hash as source identity.
- [ ] Persist 5×512 state events.
- [ ] Record movement/transform metadata.
- [ ] Keep live and alternate memory rows separate.
- [ ] Export CSV for notebooks.

### P4 — Attach to one non-transformer model

- [ ] Choose DynoFlux transformerless or TPH/Epoch-2 first.
- [ ] Define latent shape and coordinate basis.
- [ ] Feed a ledger event or retrieval state into the next model call.
- [ ] Compare with and without retrieval.

### P5 — Preserve the DynaLLM baseline

- [ ] Keep the 733M transformer as a labeled baseline.
- [ ] Do not use it as evidence for the non-transformer claim.
- [ ] Compare only after the non-transformer path is independently runnable.

## 9. Review conclusion

The config file and source are useful. The key correction is architectural:

```text
DynaLLM = traditional transformer with optional quantum projections
DynoFlux-style core = separate transformerless DynamicFlux experiment
```

That is not a reason to discard either. It means the experiment must load the correct model and label it correctly. The `quantum_cores.ini` settings, bidirectional path, morphing, legacy memory, and file-state mapping should become explicit fields in the particle-ledger manifest, not hidden defaults.
