# FRAMEWORKS FULFILLMENT CHECKLIST

Master inventory of every framework/part the **ARC-AGI-3 agent** draws on, and its
**fulfillment status**: located, cloned to scrap yard, and whether support
documentation is present. This is the working map to close the "glossed-over"
gaps so no theoretical part is orphaned from the runtime.

Status legend:
- `[LOCATED]` source found on disk (path listed).
- `[CLONED]` source copied into `scrap_yard/` (permanent backing).
- `[DOC]` a support/correlation README exists in `scrap_yard/` or `research/`.
- `[MISSING]` not yet located — **YOU CAN HELP SEARCH THIS ONE**.
- `[REBUILD]` source is partial and needs reconstruction.
- `[WIP]` implemented but known-open defects logged.

---

## A. Runtime & execution

| # | Framework / Part | Status | Location |
|---|---|---|---|
| A1 | ARC-AGI-3 offline arcade (arc_agi + arcengine) | `[LOCATED]` | `kaggle_arc_agi3/`, wheels in `arc_agi_3_wheels/` |
| A2 | 729-d leaky reservoir agent | `[LOCATED]` (runtime) | `arc_reservoir_agent.py` |
| A3 | ReservoirPy 0.4.2 optional backend | `[INSTALLED][CLONED]` | `reservoirpy_compat_smoke.py` |
| A4 | Modal volume packaging | `[LOCATED]` | `modal_volume_pack.py` → `dist/modal_volume_*.tar.gz` |
| A5 | Spatial orphan detector | `[LOCATED]` | `arc_spatial_orphans.py` |
| A6 | Cognitive bridge (thesis_01a) | `[WIP][LOCATED]` | `arc_cognitive_bridge.py` |
| A7 | Agency / efference copy + Koopman scanner | `[TODO — NOT YET CREATED]` | `arc_spectral_agency.py` (blueprint in review) |

## B. Scheduler / hardware

| # | Framework / Part | Status | Location |
|---|---|---|---|
| B1 | VLIW backbone engine | `[LOCATED][CLONED]` | `scrap_yard/vliw_framework/backbone/` |
| B2 | Stagger controller (WINDOW 31, HOLD 26) | `[LOCATED][CLONED]` | `scrap_yard/vliw_framework/optimization_modular/` |
| B3 | Pipelined kernel + kernel builder | `[LOCATED][CLONED]` | `scrap_yard/vliw_framework/optimization_modular/` |
| B4 | Orphan detection (graph scanner) | `[LOCATED][CLONED]` | `scrap_yard/vliw_framework/orphan_detection/` |

## C. Formal proof (Lean 4)

| # | Framework / Part | Status | Location |
|---|---|---|---|
| C1 | SoftwareSystemModel contracts | `[LOCATED][CLONED]` | `scrap_yard/software_system_model_contracts/` |
| C2 | DynamicFlux Lean proofs | `[LOCATED][NOT-CLONED]` ⚠ | `Yang-Mills-Lean-4-Scaffold-Archive/src/DynamicFlux*.lean` |

## D. Theory / Wolfram

| # | Framework / Part | Status | Location |
|---|---|---|---|
| D1 | Mesh notebook (Koopman Cell 4) | `[LOCATED][NOT-CLONED]` ⚠ | `quantum4d-foundations/wolfram/CLOUD_NOTEBOOK_SEED_MESH.wl` |
| D2 | Seed/geometry/mnemonic notebooks | `[LOCATED][NOT-CLONED]` ⚠ | `quantum4d-foundations/wolfram/CLOUD_NOTEBOOK_SEED*.wl` |
| D3 | DMD / Koopman spectral scan impl | `[LOCATED][NOT-CLONED]` ⚠ | `torchlean4physics_128_study/scripts/multi_model_spectral_scan.py` |

## E. Continuous / flux substrates

| # | Framework / Part | Status | Location |
|---|---|---|---|
| E1 | DynamicFlux 5D (S − α·state + Δm + U) | `[LOCATED][NOT-CLONED]` ⚠ | `claude-dev/point-cloud-ml/MUSE-BRAINFLOW-5D-INTEGRATION.md` |
| E2 | DynamicFlux runtime implementations | `[LOCATED][NOT-CLONED]` ⚠ | `01_Weights_TPH/TPH/tph_dynamicflux_wrapper.py`, `dynallm-48gb-*/complete_dynamicflux_core.py` |
| E3 | Quantum governance framework | `[LOCATED][NOT-CLONED]` ⚠ | `quantum_governance_framework.py` (root) |

## F. Quantum / qutrit / JEPA bridges

| # | Framework / Part | Status | Location |
|---|---|---|---|
| F1 | JEPA bridge (waveform) | `[LOCATED][NOT-CLONED]` ⚠ | `eeg_jepa_submission/jepa_bridge.py` |
| F2 | qutrit governance bridge + reward | `[LOCATED][NOT-CLONED]` ⚠ | `vessel-production/Prologue/05_Scripts/governance_tokens/` |
| F3 | quantum-viz mesh (safe/stop/control) | `[CLONED]` ✓ | `scrap_yard/quantum_viz/` |

## G. Simplified framework (PI / alpha angle — rebuild)

| # | Framework / Part | Status | Location |
|---|---|---|---|
| G1 | EEG CLI alpha/angle/π source | `[PARTIAL-CLONED][REBUILD]` | `scrap_yard/eeg_cli_alpha_pi/` |
| G2 | Full `000_EEG_CLI` simplified PI variation | `[REBUILD][PARTIAL]` ⚠ | `000_EEG_CLI/EEG_Competition/SPACE_FREQUENCIES/` |
| G3 | qutrit bridges inside EEG prototypes | `[LOCATED][NOT-CLONED]` ⚠ | `000_EEG_CLI/.../Quantum_Prototypes/quantum_qutrit_bridge_enhanced.py` |

## H. Simplified framework, IPFS, self-learning, ring-zero (second sweep)

| # | Framework / Part | Status | Location |
|---|---|---|---|
| H1 | Simplified engines (marker + advanced + monitor chunks) | `[CLONED]` ✓ | `scrap_yard/simplified_framework/` |
| H2 | IPFS hash locker (offline encrypted versioning + hash tracking) | `[CLONED]` ✓ | `scrap_yard/ipfs_hash_locker/` |
| H3 | Self-learning engine + context-bleeding analysis | `[CLONED]` ✓ | `scrap_yard/self_learning/` |
| H4 | Grok chat→code bleed + autonomous file writing | `[CLONED]` ✓ | `scrap_yard/grok_chat_bleed/` |
| H5 | Ring-zero actuation / CUDA liberation | `[CLONED]` ✓ | `scrap_yard/ring_zero_actuation/` |
| H6 | DynoFlux_Backups full_workspace_backup_new | `[NOTE-ONLY]` ⚠ | `DynoFlux_AI_Implementation/Backups/.../full_workspace_backup_new/` (Self_Learning_AI 317MB) |
| H7 | DynaLLM (jepa-heavy, awareness, GPU) | `[NOTE-ONLY]` ⚠ | `/home/ai-conceptions/workspace/DynaLLM/` |
| H8 | tribev2 extraction (tree→pt model, weights) | `[NOTE-ONLY]` ⚠ | `LABLAB/.../7/tribev2_repo copy/` (weights + 1.7MB ipynb) |
| H9 | SoftwareSystemModel (workspace root — brainstorm) | `[NOTE-ONLY]` ⚠ | `/home/ai-conceptions/workspace/SoftwareSystemModel/brainstorm/` |

See `research/PROVENANCE_DECISIONS_20260921.md` for the full copy-vs-note map and
correlation of each to the agent runtime (IPFS↔hash-lock, ring-zero↔.pt tree model,
bleeding↔API-less framing).

## I. SQLQuantum + governance lineage (third sweep)

| # | Framework / Part | Status | Location |
|---|---|---|---|
| I1 | SQLQuantum prototypes (dynoflux_sqlite, 16_SQL_Quantum_Big_Data, IBM evidence, sqlquantum_prototype.py) | `[CLONED]` ✓ | `scrap_yard/sqlquantum/` |
| I2 | Governance lineage (Quantum_System_Checkup, symbolic_governance, DUO protocol, token_reward_mapping, validate_governance) | `[CLONED]` ✓ | `scrap_yard/governance/` |
| I3 | springboard (5.2 GB) | `[NOTE-ONLY]` ⚠ | `/home/ai-conceptions/workspace/springboard/` |
| I4 | SQLQuantum_Full_Copy (12 GB) | `[NOTE-ONLY]` ⚠ | `MyCSharpApp/00_Quarantine/01_Database_Implementations/SQLQuantum_Full_Copy/` |
| I5 | Bioligically_Virtual_SQLQuantum_3_state_Version (4.2 MB) | `[NOTE-ONLY]` ⚠ | `HuggingFace_Conversion/mesh/Bioligically_Virtual_SQLQuantum_3_state_Version/` |
| I6 | MCP_SQLQuantum_Server (640 KB) | `[NOTE-ONLY]` ⚠ | `HuggingFace_Conversion/mesh/14_Quantum_HTML_Visualizations/MCP_SQLQuantum_Server/` |

---

## Immediate fulfillment plan (next push)

1. **Clone the ⚠ glossed-over sources into `scrap_yard/`** so support docs persist:
   - `wolfram_mesh/` ← `CLOUD_NOTEBOOK_SEED_MESH.wl` (+ seed/geometry/mnemonic)
   - `koopman_spectral/` ← `multi_model_spectral_scan.py`
   - `dynamicflux_5d/` ← `MUSE-BRAINFLOW-5D-INTEGRATION.md` + `tph_dynamicflux_wrapper.py` + `complete_dynamicflux_core.py`
   - `dynamicflux_lean/` ← `DynamicFluxSeed.lean` + `DynamicFluxClayBridge.lean`
   - `jepa_bridge/` ← `jepa_bridge.py`
   - `qutrit_governance/` ← `governance_tokens/` + `quantum_governance_framework.py`
   - `simplified_pi_variation/` ← remaining `000_EEG_CLI` source
2. **Create `arc_spectral_agency.py`** (efference copy + agency residual + Koopman + 5D aperture) wiring A7.
3. **Rebuild the simplified PI variation** (G2) as a side-car board to correlate with the model line.
4. **Leave `[MISSING]` rows blank** — list anything you know that is still absent.

## YOU CAN HELP LOCATE

- Any Koopman/DMD source beyond `multi_model_spectral_scan.py`.
- The canonical "simplified framework + alpha" rebuild spec (exact entry script).
- Confirm the "Cell 4" transfer-operator spectral question is in `CLOUD_NOTEBOOK_SEED_MESH.wl`.
- Any Tribev2 / triune governance idea files (referenced earlier, not yet located).
- The canonical `quantum_governance_framework.py` (root vs `workspace/` copy — which is source-of-truth).

(Last updated: 2026-09-21 — path audit against live filesystem.)
