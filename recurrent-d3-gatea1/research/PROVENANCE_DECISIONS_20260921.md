# PROVENANCE DECISIONS — COPY vs NOTE (2026-09-21 second sweep)

Decision rule: **copy** small, essential, directly-reusable source into
`scrap_yard/`; **note-only** (pointer map) for heavy folders (>1 MB or with
weights/checkpoints/build artifacts) so git stays lean and the source-of-truth
stays authoritative.

## COPIED into scrap_yard/

| Folder | Source | Why copied |
|---|---|---|
| `simplified_framework/` | 3 simplified engines + `simplified_monitor_chunks/` (8 .md) | Simplified PI-variation rebuild spec; Python loop-able JSON→drive |
| `ipfs_hash_locker/` | `ipfs_locker/*.py` + README + implementation_plan + swarm-inference doc + `test_ipfs_modern.py` | Offline IPFS hash-locker: encrypted versioning + hash tracking (provenance.py, hasher.py, hlk.py, crypto.py, ipfs_client.py) |
| `self_learning/` | `self_learning_engine.py`, `self_learning.md`, 2 context-bleeding analyses | Grok chat "self-writing code" loop + bleeding elimination mechanics |
| `grok_chat_bleed/` | `grok_chat_1..3.md`, `AUTONOMOUS_FILE_WRITING.md` | Chat→code bleed evidence; API-less framing routing |
| `ring_zero_actuation/` | `*.c *.cpp *.cu *.h *.sh *.wl *.md Makefile` from `LABLAB/.../6/grok-cli-render` | Ring-zero actuation / CUDA-liberation / hipify lockpick |

## NOTE-ONLY (pointer map — DO NOT copy)

Full paths are authoritative. Read/refactor in place; do not bloat git.

### DynoFlux_Backups / full_workspace_backup_new  (≈400 MB total)
Root: `DynoFlux_AI_Implementation/Backups/Stored_Backups/DynoFlux_Backups/full_workspace_backup_new/`
- `Self_Learning_AI/` — **317 MB** (checkpoints/weights; the self-learning corpus)
- `DynamicFluxSystem/` — 37 MB
- `DynamicFluxPrototype/` — 1.1 MB  (best-provenance small prototype)
- `DynamicFluxAnalysis/` — 236 KB
- `enhanced_frameworks/` — 48 KB
- Also `workspace/Storage_01/DynoFlux_Backups/` (alt mirror) + `DynoFlux_AI_Implementation/Backups/Stored_Backups/DynoFlux_Backups/` (tar.gz archive row).

### DynaLLM (heavy, many modules)
Root: `/home/ai-conceptions/workspace/DynaLLM/`
- Contains `complete_dynamicflux_core.py` (already cloned to `scrap_yard/dynamicflux_5d/`),
  `agent_awareness_bridge.py`, `awareness_core.py`, `adaptive_epoch_manager.py`,
  `continuous_learning.py`, jepa-related training, GPU templates. NOTE-ONLY.

### tribev2 extraction technique
Root: `LABLAB/lablab-ai-web-data-unlocked-competition/7/tribev2_repo copy/`
- `neurogpt_tribe2.md` (47 KB), `double_shim_stream.py` (21 KB),
  `render_quantum_rgb.py`, `test_eeg_injection.py`.
- Heavy: `tribe_demo.ipynb` (1.7 MB), `weights/`, `tribev2/` tree model → pt model.
  NOTE-ONLY for weights/ipynb.

### grok-cli-render (ring zero) — source copied, repo noted
Root: `LABLAB/lablab-ai-web-data-unlocked-competition/6/grok-cli-render/`
- Ring-zero / bare-metal AMD MI300X renderer + hostless mitogen runner.
  `amd_actuator.c`, `liberated_from_cuda.cpp`, `proprietary_nvidia.cu` are the
  ring-zero actuation methods. Small sources COPIED; full .git repo NOTE-ONLY.

### Grok_Research_Tool (chat-code mechanics)
Root: `/home/ai-conceptions/workspace/Grok_Research_Tool/`
- `AUTONOMOUS_FILE_WRITING.md` (COPIED) documents grok api writing code into
  chat/text during a session → the "mend with bleeding aspect" loop.
- Whole tool is huge; NOTE-ONLY.

### SQLQuantum (third sweep) — heavy note-only
- `springboard/` — **5.2 GB** — NOTE-ONLY (umbrella; many replicas).
- `MyCSharpApp/00_Quarantine/01_Database_Implementations/SQLQuantum_Full_Copy/` — **12 GB** — NOTE-ONLY (full database copy).
- `HuggingFace_Conversion/mesh/Bioligically_Virtual_SQLQuantum_3_state_Version/` — 4.2 MB — NOTE-ONLY (3-state virtual SQLQuantum).
- `HuggingFace_Conversion/mesh/14_Quantum_HTML_Visualizations/MCP_SQLQuantum_Server/` — 640 KB — NOTE-ONLY (MCP server).

### SQLQuantum — COPIED (small source)
`scrap_yard/sqlquantum/`:
- `dynoflux_sqlite/` (database.py, dynofluxdatabase.py, dynofluxexplorer.py, dynofluxvisualizer.py, integration.py, from*.py, module_5/9.py, pattern.py) — 116 KB
- `16_SQL_Quantum_Big_Data/QUANTUM_DATABASE_MAPPING_THEORY.md` — 16 KB
- `SQLQuantum_IBM_Evidence/` (sqlquantum_ibm_bridge.py, test_tph_quantum_readiness_v2.py, success report, sha256 + .ots timestamps, ZENODO metadata) — 72 KB
- `sqlquantum_prototype.py`, `QUANTUM_PROTOTYPE_ANALYSIS.md`

### Governance lineage — COPIED (small source)
`scrap_yard/governance/`:
- `Quantum_System_Checkup/` (prototypes: base_quantum_core, quantum_bridge, quantum_security, secure_error_correction, tesseract) + status/repair/analysis mds
- `symbolic_governance.py` (21 KB) + `Symbolic_Governance.md` (14 KB) + `symbolic_governance.log`
- `QUANTUM_GOVERNANCE_DUO_PROTOCOL.md`, `01_token_reward_mapping_v1.wl`, `validate_governance.sh`
- `AGENT005_Governance/` (GOVERNANCE_CHECKPOINTS, DOCUMENTATION_STANDARDS, context_before_compaction)
- `ALL_AGENTS_QUANTUM_PROTOTYPE_INTERNET_RESEARCH_DIRECTIVE_20250609_014500.md`

## Correlation to agent runtime

- **IPFS hash locker** ↔ offline "pack encrypted versioning + hash tracking" for
  the game-frame strip → `quantum-viz-restore` method → offline IPFS formula.
- **Simplified engines** ↔ side-car PI board; JSON→Python loop like the π
  derivation; alphas→angle (already in `eeg_cli_alpha_pi/`).
- **Ring zero actuation** ↔ "activate model only when forwards passed into game
  mechanics" — tree model already converted to a `.pt` model (tribev2 `weights/`);
  swap EEG-derived mechanics for game mechanics.
- **Context bleeding** ↔ API-less framing: route agent/system through the
  self-writing loop and observe emergent output, no engine feedback needed.
