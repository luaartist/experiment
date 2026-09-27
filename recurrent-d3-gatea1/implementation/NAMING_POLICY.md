# Naming Policy — "quant", not "quantum"

Status: active from 2026-09-25. Step 1 of the model-stack plan (rename), recorded
so the history stays legible.

## Rule

1. **Project-owned artifacts use `quant`** — file names, registry keys, directory
   names, identifiers, prose in project documents. Examples: `quant_mesh_prototype`,
   `quant_movement_prototypes`, `QUANT_CORE_REVIEW.md`.
2. **The word "quantum" is reserved for factual statements about real quantum
   hardware or vendors** (e.g. an IBM job id/backend), and for:
   - verbatim quotations of **external** artifacts (`quantum_cores.ini` in DynaLLM,
     `MuonAnomalyStudy/quantum_research/00_Quantom_Prototypes/`, class names like
     `BaseQuantumCore` in review notes);
   - the historical record (`HONESTY_MEMOIR.md`), which must not be rewritten.
3. Claim level is unchanged by renaming: a `quant`-named prototype is still
   "existing_standalone / not current" until it has a measured result.

## Rename log (step 1, 2026-09-25)

Backup: `../backups/implementation_pre_quant_rename_20260925/` (full copy).

| Old | New |
|---|---|
| `notes/QUANTUM_CORE_REVIEW.md` | `notes/QUANT_CORE_REVIEW.md` |
| `notes/QUANTUM_MOVEMENT_PROTOTYPE_REVIEW.md` | `notes/QUANT_MOVEMENT_PROTOTYPE_REVIEW.md` |
| `reference/code/base_quantum_core.py` | `reference/code/base_quant_core.py` |
| `reference/code/big_data_quantum_processor.py` | `reference/code/big_data_quant_processor.py` |
| `reference/code/quantum_algorithm_dispatcher.py` | `reference/code/quant_algorithm_dispatcher.py` |
| `reference/code/quantum_bridge_prototype.py` | `reference/code/quant_bridge_prototype.py` |
| `reference/code/quantum_cores.ini` | `reference/code/quant_cores.ini` |
| `reference/code/quantum_core_system.py` | `reference/code/quant_core_system.py` |
| `reference/code/quantum_qutrit_bridge_enhanced.py` | `reference/code/quant_qutrit_bridge_enhanced.py` |
| `reference/code/quantum_state_sync.py` | `reference/code/quant_state_sync.py` |
| `reference/code/QUANTUM_TRANSFORMERLESS_ARCHITECTURE.md` | `reference/code/QUANT_TRANSFORMERLESS_ARCHITECTURE.md` |
| `reference/code/sqlquantum_prototype.py` | `reference/code/sqlquant_prototype.py` |
| `reference/code/train_quantum_accelerated.py` | `reference/code/train_quant_accelerated.py` |
| `reference/research/AJEPA_RESERVOIR_QUANTUM_INTEGRATION_20260920.md` | `reference/research/AJEPA_RESERVOIR_QUANT_INTEGRATION_20260920.md` |
| `reference/research/QUANTUM_RESERVOIR_COMPATIBILITY.md` | `reference/research/QUANT_RESERVOIR_COMPATIBILITY.md` |

Renamed registry keys: `quantum_mesh_prototype` → `quant_mesh_prototype`,
`quantum_movement_prototypes` → `quant_movement_prototypes`,
`ibm_quantum_hardware` → `ibm_hardware`.
Notebook/doc text updated: `ARC_RESERVOIR_SUBMISSION_BUILD.ipynb` (handoff-doc
names), `ARC_RESERVOIR_MODAL_BUILD.ipynb` ("IBM Quantum validation" → "IBM
hardware validation"), `research_index.md`, `notes/*` as listed in the rename
script log.

## Deliberately NOT renamed (needs a separate decision or is out of scope)

- **External symlink targets** — `MuonAnomalyStudy/quantum_research/00_Quantom_Prototypes/`
  (note the existing "Quantom" typo), `DynaLLM/*quantum*` files. Renaming those
  affects other projects and other active sessions.
- **Modal secret** `ibm-quantum-api` — renaming requires creating a new secret
  before the reference changes.
- **`QUTRIT_NATIVE_CIRCUITS.py`** — "qutrit" is a separate term; not covered by
  the quantum→quant rule yet.
- **`HONESTY_MEMOIR.md`** — historical record; renamed artifacts are traceable
  through this file instead.
- **Parent-level documents** (`TPH_156_TO_1667_LINEAGE.md`, `README*.md`,
  Wolfram notes, etc.) — a project-wide sweep is a separate step.

## Why this ordering (step 1 of 3)

Step 1 (this file): naming. Step 2: every node/checkpoint of the 156→1667
lineage gets its own prototype set (planned namespace: `quant/nodes/<node>/` with
a prototype manifest per node). Step 3: plumbing — every model call raises the
prototype hook to capture triage metrics and byte transfers into the particle
ledger. The `quant` namespace keeps those three steps speakable without the
"quantum" overclaim.
