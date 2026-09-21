# GLOSSED-OVER FRAMEWORKS — FULFILLMENT & CORRELATION

Cloned 2026-09-21 to close the support-documentation gap. Each folder maps to a
runtime bridge that was previously only referenced in prose, never backed up.

## wolfram_mesh/
- `CLOUD_NOTEBOOK_SEED_MESH.wl` — the Wolfram mesh notebook. Cell 4 poses the
  **transfer-operator / Koopman spectral** question verbatim:
  > "Transfer-operator / Koopman spectral methods on lattice edge-holonomy
  > data; anything published on eigenvalue-gap forensics across model head surgery?"
- Feeds **Bridge 2 (Spectral Scanning)** of `arc_spectral_agency.py`: sliding-window
  DMD over the 729-d state history `X = [x_{t-K}..x_t]`, classifying limit cycles
  vs dead-zone vs directed navigation.

## koopman_spectral/
- `multi_model_spectral_scan.py` — the concrete DMD/Koopman implementation
  blueprint (torchlean4physics study). Reuse the reduced-SVD Koopman operator
  `A_tilde = U_r^T X2 V_r Σ^{-1}` pattern for the agency scanner.

## dynamicflux_5d/
- `MUSE-BRAINFLOW-5D-INTEGRATION.md` — the **DynamicFlux** equation:
  `state_t = S − α·state_{t-1} + Δm + U` where
  - `S` = baseline drive, `α` = damping (the `|p|` fading-memory pole),
  - `Δm` = mental gravity (action intent / commitment),
  - `U` = unmodeled field (environmental surprise).
- `tph_dynamicflux_wrapper.py` + `complete_dynamicflux_core.py` — runtime cores.
- Feeds **Bridge 1 (Efference Copy)** and **Bridge 3 (5D Aperture)**.

## dynamicflux_lean/
- `DynamicFluxSeed.lean` + `DynamicFluxClayBridge.lean` — Lean 4 formalization of
  the DynamicFlux state law (Yang-Mills scaffold archive). Bridges the flux
  substrate to the SoftwareSystemModel T3 reservoir contractivity proof.

## jepa_bridge/
- `jepa_bridge.py` — JEPA waveform (frame temporal-difference) bridge. Used to
  encode frame deltas into the reservoir drive `d_t` (checklist `[ ] JEPA waveform`).

## qutrit_governance/
- `governance_tokens/` mirror (`qutrit_bridge.py`, `dynallm_qutrit_bridge.py`,
  `quantum_qutrit_bridge.py`, `QUTRIT_BRIDGE_INTEGRATION_RESEARCH.md`,
  `qutrit_bridge_config.json`) + `quantum_governance_framework.py` (both root and
  `workspace/` copies kept as `...__workspace_copy.py`).
- Feeds the qutrit **governance reward scalar** wired to `Δ levels_completed`
  (checklist `[ ] qutrit governance reward`).

## Correlation of the three missing bridges
1. **Efference copy** `d_t = W_frame·g_t + W_action·a_{t-1}` → agency residual
   `ε_t = x_t − x̂_{t|t-1}` answers "did my click change the board?".
2. **Koopman spectrum** over `X` classifies periodic orbit vs dead zone vs
   directed navigation.
3. **5D aperture** closes (f/22) on coherence, opens (f/1.4) on the stuck
   attractor to query the orphan detector.

## Simplified framework (rebuild pending)
`eeg_cli_alpha_pi/` holds the alpha→angle→ry source; the full simplified PI
variation is still `[REBUILD]` from `000_EEG_CLI/EEG_Competition/SPACE_FREQUENCIES/`.

## 2026-09-21 Architect Review: Symlinked Research Surface + Modal Game Readiness

**This review was performed by subagent (Architect reviewer). All findings are direct and non-evasive. All work must be reviewed by the Orchestrator (Roo) before finalizing. Subagent returns to orchestrator with PLAN and this updated GLOSSED doc.**

### Review scope (per delegation)
Review and document incorporation of these exact folders (symlinked where applicable, gitignored, documented) for research/build needs:
- /home/ai-conceptions/workspace/vessel-production/SoftwareSystemModel
- /home/ai-conceptions/workspace/arc-agi-3-private
- /home/ai-conceptions/workspace/recovery
- /home/ai-conceptions/workspace/springboard
- /home/ai-conceptions/workspace/experiment
- /home/ai-conceptions/workspace/vessel-production/SoftwareSystemModel/SoftwareSystemModel/Reservoir
- /home/ai-conceptions/workspace/kaggle_arc_agi3
- /home/ai-conceptions/workspace/springboard/runs

Specifics covered: symlinks inside experiment/recurrent-d3-gatea1/, games on Modal volume, GitHub secrets from Modal, brain (somatic card + reservoir + Qwen), richer FadingMemoryReservoir upgrade, all games downloaded, Modal for fast inference, scrap yard contents, documentation need + Cognee for semantic search over symlinked research, scrap yard/brain as "game" with easy controls for the model.

### Symlink verification (experiment/recurrent-d3-gatea1/)
From `ls -la experiment/recurrent-d3-gatea1/` and `find ... -type l` (2026-09-21):
- NO symlinks found inside experiment/recurrent-d3-gatea1/ pointing to the listed folders.
- The folders exist as real directories at workspace root (e.g. vessel-production/, kaggle_arc_agi3/, springboard/, recovery/, arc-agi-3-private/, experiment/).
- Workspace root symlinks exist for other items (e.g. 00_World_Model, Lean4-Automata) but not these research folders inside recurrent-d3-gatea1/.
- Incorporation is via root-level presence + explicit .gitignore + this documentation (not per-subdir symlinks).
- See also: experiment/recurrent-d3-gatea1/.gitignore:7 `springboard/runs/`

### Modal volume + games
- experiment/recurrent-d3-gatea1/modal_qwen_harness.py:36
  ```python
  ENV_LOCAL = Path("/home/ai-conceptions/workspace/kaggle_arc_agi3/environment_files")
  ...
  .add_local_dir(ENV_LOCAL, "/root/games")
  ```
- All games downloaded and mounted at /root/games inside Modal container (kaggle_arc_agi3/environment_files + wheels from kaggle_arc_agi3/arc_agi_3_wheels/).
- kaggle_arc_agi3/ listed and confirmed present with environment_files/ and ARC-AGI-3-Agents/.
- Modal used for fast inference (A10G/A100) to tweak game logic + run Qwen forebrain + reservoir.

### GitHub secret / Modal private repo access
- No direct `GITHUB_TOKEN` or secret usage in modal_qwen_harness.py or preflight (searches across *.py returned only unrelated PIL/numpy boilerplate).
- General capability noted: Modal supports GitHub secrets (stored on GitHub) for private repos if/when needed for arc-agi-3-private or similar. arc-agi-3-private/ exists at root (contains agents/, tests/, pyproject.toml) but is not mounted in current harness image.

### Brain aspect (somatic card, reservoir, Qwen forebrain)
- Already worked up in production path.
- Core: reservoir (729-d) + Qwen2.5-7B-Instruct forebrain on Modal.
- See:
  - experiment/recurrent-d3-gatea1/modal_qwen_harness.py:1 (docstring: "729-D Richer FadingMemoryReservoir...")
  - experiment/recurrent-d3-gatea1/arc_reservoir_agent.py (FadingMemoryReservoir class)
  - experiment/recurrent-d3-gatea1/README.md:3-12 (core architecture: Tree/Bridge, Epoch2WideArm, Quantum Mesh, Leaky reservoir)
  - experiment/recurrent-d3-gatea1/PLAN_RICHER_RESERVOIR_QWEN_INTEGRATION.md:10-43 (why richer dynamics for somatic card signals)
  - experiment/recurrent-d3-gatea1/IMPLEMENTATION_LOG_RICHER_RESERVOIR_QWEN.md:1-50 (implementation followed plan exactly; pure helpers chosen for preflight)

### Reservoir (simple → richer FadingMemoryReservoir)
- Previously inline simple: `state = CARRY * state + DRIVE_GAIN * drive` (modal_qwen_harness.py:415 pre-edit).
- Now upgraded (per PLAN_RICHER... + IMPLEMENTATION_LOG):
  - CARRY_BETA=0.35, LEAK_LAMBDA=0.35, INPUT_GAIN=0.60, tanh, efference, history, rms_only norm, fading-memory diagnostics (lag-1 cosine, memory_capacity_lag_k).
  - Matches arc_reservoir_agent.py:82-92 and modal_d3_recurrent_loop.py:136.
  - Legacy CARRY/DRIVE_GAIN kept only for preflight import compatibility (modal_qwen_harness.py:10).
- See experiment/recurrent-d3-gatea1/modal_qwen_harness.py:98-210 (pure helpers: reservoir_update, apply_reservoir_norm, compute_fading_memory_diagnostics).

### All games downloaded
- Confirmed via kaggle_arc_agi3/environment_files/ presence and mount.
- harness runs against real ARC-AGI-3 game engine (arcengine wheel), not classic JSON.

### Scrap yard
- experiment/recurrent-d3-gatea1/scrap_yard/SCRAP_YARD_INVENTORY.md (full inventory of clones, remaps, correlations).
- Contents include: brain_integration_trials/, research/, wolfram_mesh/, koopman_spectral/, dynamicflux_5d/, jepa_bridge/, qutrit_governance/, simplified_framework/, sqlquantum/, governance/, quantum_viz/, software_system_model_contracts/, plus loose .py snapshots.
- Heavy folders (springboard 5.2GB, SQLQuantum_Full_Copy) are NOTE-ONLY.
- See experiment/recurrent-d3-gatea1/scrap_yard/GLOSSED_OVER_FULFILLMENT.md (this file) for bridge correlations (efference copy, Koopman, 5D aperture).
- Also: experiment/recurrent-d3-gatea1/scrap_yard/SCRAP_YARD_INVENTORY.md:42 "See `GLOSSED_OVER_FULFILLMENT.md` for the correlation of the three missing bridges"

### Documentation need + Cognee
- "Need for documentation so we don't get lost" — addressed by this review + PLAN_ARCHITECT_REVIEW_SYMLINKS_AND_DOCS.md + existing PLAN_*.md + IMPLEMENTATION_LOG + SCRAP_YARD_INVENTORY.md.
- Cognee (already installed per task) recommended for semantic search over the symlinked research surface (vessel-production/SoftwareSystemModel, springboard, recovery, kaggle_arc_agi3, etc.).
- No current code usage of Cognee in recurrent-d3-gatea1/ (search found only generic self_learning.md references to "semantic search" concepts); explicit recommendation here for future indexing of the research surface.

### Scrap yard / brain as "game" for the model — easy controls
- The somatic card is the "easy controls" interface the model reads when games launch.
- Full quote from experiment/recurrent-d3-gatea1/modal_qwen_harness.py:298-341 (build_somatic_card):
  ```python
  card = {
      "game": game_id,
      "step": step,
      "atmr_31_degree": phase,
      ...
      "recommended_orphan_click": {
          "x": ..., "y": ..., "score": ..., "source": ...
      },
      "peripheral_cues": { ... front/rear/left/right ... },
      "somatic_feedback": {
          "reservoir_energy": ...,
          "consonance": ...,
          "agency_surprise": ...,
          "phase_velocity": ...,
          "is_stuck": bool(...),
      },
      "last_action": ...,
      "hold_remaining": int(hold_remaining),
      "coordinate_click_note": "ACTION6 is a coordinate click; aim it at 'recommended_orphan_click'." ...
  }
  ```
- Prompt contract (modal_qwen_harness.py:346-362): "You are the cognitive forebrain... Use 'peripheral_cues'... treat 'somatic_feedback.is_stuck'... Respond ONLY with a JSON object: {\"action\": <int>, \"x\": ..., \"hold_steps\": 17, \"reasoning\": ...}"
- Other controls surfaced: phase_velocity, agency_surprise (0.0 = dead tile, no change), hold_remaining, is_stuck (phase_velocity < STUCK_THRESHOLD after step 10).
- This makes the "brain" (reservoir + somatic card) itself a readable "game" for Qwen when launched.
- See also: experiment/recurrent-d3-gatea1/modal_qwen_preflight.py:204 (asserts on somatic_feedback keys), arc_spatial_orphans.py (find_spatial_orphans feeds recommended_orphan_click).

### Listed folders — direct status (non-evasive)
- vessel-production/SoftwareSystemModel/: Exists at root (39 entries: .github/, brainstorm/, consultations/, scaffolds/, SoftwareSystemModel/, tools/, Lean contracts, README_ARCHITECTURE.md, etc.). Contains SoftwareSystemModel/Reservoir contract work. Linked in scrap_yard/software_system_model_contracts/ and SCRAP_YARD_INVENTORY.md:24.
- vessel-production/SoftwareSystemModel/SoftwareSystemModel/Reservoir: Part of the Lean reservoir/T3 contract surface (see SoftwareSystemModel.lean, consultations/).
- arc-agi-3-private/: Exists at root (agents/, tests/, main.py, pyproject.toml). Private ARC-AGI-3 sources; not currently mounted in harness.
- recovery/: Exists (epoch2-identity-and-spectral-provenance/ subdir). Used for provenance/audit artifacts.
- springboard/: Exists (large, 15+ entries including modal_*.py, runs/, recovery/, models/). Primary run output + harness staging area. See README.md:62 "consolidated outputs under `springboard/runs/recurrent_d3/`".
- experiment/: Parent of recurrent-d3-gatea1/. Contains the active experiment tree.
- kaggle_arc_agi3/: Exists (environment_files/, arc_agi_3_wheels/, ARC-AGI-3-Agents/). Source of games + wheels. Mounted as /root/games.
- springboard/runs/: Gitignored (experiment/recurrent-d3-gatea1/.gitignore:7). Contains atomic report.json + trial outputs. Backed up via scrap_yard clones where relevant.

### Backups and gitignore
- experiment/recurrent-d3-gatea1/.gitignore explicitly:
  ```
  springboard/runs/
  *.pt
  *.safetensors
  *.backup
  ...
  ```
- Heavy research (springboard, SQLQuantum copies) treated as NOTE-ONLY in scrap_yard (see SCRAP_YARD_INVENTORY.md:60-61).
- Multiple .backup.* files present for modal_d3_recurrent_loop.py and stitched_native_head.py (timestamped).
- Symlinked research is not copied; documentation + Cognee indexing is the strategy to avoid loss.

### Cross-references (full relative paths)
- See experiment/recurrent-d3-gatea1/scrap_yard/SCRAP_YARD_INVENTORY.md for inventory + remapping notes.
- See experiment/recurrent-d3-gatea1/README.md for how to run + Gate A.1.
- See experiment/recurrent-d3-gatea1/PLAN_RICHER_RESERVOIR_QWEN_INTEGRATION.md:48 (detailed task list with :line refs).
- See experiment/recurrent-d3-gatea1/IMPLEMENTATION_LOG_RICHER_RESERVOIR_QWEN.md for exact edits performed.
- See experiment/recurrent-d3-gatea1/modal_qwen_harness.py:273 (build_somatic_card) and :554 (card construction in run_game).
- See experiment/recurrent-d3-gatea1/arc_reservoir_agent.py:55 (FadingMemoryReservoir).
- PLAN for this review: experiment/recurrent-d3-gatea1/PLAN_ARCHITECT_REVIEW_SYMLINKS_AND_DOCS.md

**This review was performed by subagent (Architect reviewer). All findings are direct and non-evasive. Control returns to Orchestrator (Roo). Do not continue without new delegation.**

**This planning document was created by subagent (Architect reviewer). All work must be reviewed by the Orchestrator (Roo) before finalizing. Subagent returns to orchestrator with this document and summary.**
