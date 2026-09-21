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
