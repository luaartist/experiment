# Reservoir Fading Memory – Baseline & Sweep (Gate A.4 / B.2)

## Current Patch Status (in modal_d3_recurrent_loop.py)
- `reservoir_update(x_prev, mesh_out, input_vec, carry_beta, input_gain, leak_lambda)` – leaky integrator.
- `apply_reservoir_norm(x, mode, target_rms)` – rms_only (default) or standard_norm or unnormalized.
- `compute_fading_memory_diagnostics(trajectory_history, input_history)` – lag-1 cosine + memory_capacity_lag_{1..4}.
- Config exposed at top level + sidecar loading from `active_reservoir_params.json`.
- Integrated in `_run_one_step` (after mesh, before return).
- Logged in `report['reservoir_config']` and `report['fading_memory_diagnostics']`.
- Written to consolidated `result_b1_streaming_probe.json` (and per-run report.json).

All changes preserve Gate A.1 numerical stability checks (finite, RMS 0.5–3.0, entropy < 0.9 log(729)).

## Safe Baseline (recommended first run)
```json
// experiment/recurrent-d3-gatea1/active_reservoir_params.json
{
  "INJECTION_POINT": "mesh_direct",
  "CARRY_BETA": 0.35,
  "INPUT_GAIN": 0.60,
  "LEAK_LAMBDA": 0.35,
  "NORM_MODE": "rms_only",
  "note": "Safe baseline for Gate A.4 / B.2 fading memory test."
}
```

Run:
```bash
cd /home/ai-conceptions/workspace
python3 -m modal run experiment/recurrent-d3-gatea1/modal_d3_recurrent_loop.py
```

After run, inspect:
- `springboard/runs/recurrent_d3/result_b1_streaming_probe.json`
- Look for `fading_memory_diagnostics.lag1_cosine_mean` (expect improvement vs old 0.06 carry).
- `gate_a1` must be PASS.

## Sweep Runner
```bash
python3 experiment/recurrent-d3-gatea1/sweep_reservoir_gate_b2.py
```

- Edits the grid in the script.
- It writes `active_reservoir_params.json` for each combo, launches Modal, collects results into `springboard/runs/reservoir_sweeps/sweep_matrix_*.json`.
- Keep the grid small on first passes (H100 time).

## Wolfram Symbolic Verification (both tracks)

### Epoch 2 Porter-Thomas (VERIFY_PORTER_THOMAS.wl)
Run (Wolfram now activated):
```
cd /home/ai-conceptions/workspace/springboard/recovery/epoch2-identity-and-spectral-provenance
wolframscript -script VERIFY_PORTER_THOMAS.wl
```
Output confirms:
- N=1536, cutoff=1228, bulk=1 886 208, outliers=473 088
- Theoretical χ²(1): mean=1, var=2
- 7D quantum_proj per block (40 tensors across 20 blocks)
- consciousness_dims [7,1536] + f_switch_controller [3,7] are first-class in the 290-tensor checkpoint but absent from the current bridge definition.
- C-45 lineage separation: no conflict with C03 Quantum Mesh audits.

### Leaky Reservoir (RESERVOIR_SYMBOLIC.wl)
Run:
```
cd /home/ai-conceptions/workspace
wolframscript -script experiment/recurrent-d3-gatea1/RESERVOIR_SYMBOLIC.wl
```

Core discrete update:
```
driven = mesh_out + carry_beta * x_prev + input_gain * u_t
x_next = (1 - leak_lambda) * x_prev + leak_lambda * driven
```

Transfer function (SISO from drive u to state x):
```
H(z) = (λ * g_in) / (1 - p * z^{-1})
p = (1 - λ) + λ * β
```

Stability: |p| < 1
DC gain: H(1) = g_in / (1 - β)
Decay time constant ≈ 1 / (1 - |p|)

Active baseline (β=0.35, λ=0.35, g_in=0.60) → |p| = 0.7725 (inside the recommended 0.75-0.92 corridor).

### Bifurcation / Topology Results (from user-provided analysis)
Topology | ρ | Terminal RMS (t=200) | Regime
---|---|---|---
Random Gaussian | ≤0.95 | 0.0000 | Overdamped Sink
Random Gaussian | 1.05 | 0.0016 | Bifurcation point
Random Gaussian | 1.20 | 0.2484 | Nonlinear attractor
Directed Ring | 1.00 | 0.0634 | Sustained limit cycle
Orthogonal/Unitary | 1.00 | 0.0245 | Edge-of-chaos (ideal fading memory)

### Candidate Sweep Grid (|p| corridor 0.75-0.92)
Poles in Corridor (excerpt):
- |p|=0.9150 → (carry=0.15, leak=0.10)  [Long memory / ultra-slow drift]
- |p|=0.9125 → (carry=0.75, leak=0.35)
- |p|=0.9100 → (carry=0.55, leak=0.20)
- |p|=0.8775 → (carry=0.65, leak=0.35)
- |p|=0.8700 → (carry=0.35, leak=0.20)
- |p|=0.8425 → (carry=0.55, leak=0.35)
- |p|=0.7725 → (carry=0.35, leak=0.35)  [Active baseline]
- |p|=0.7725 → (carry=0.65, leak=0.65)

Recommended operating band: |p| ∈ [0.75, 0.92] while keeping Gate A.1 (finite + 0.5 ≤ RMS ≤ 3.0 + entropy < 0.9 log(729)).

The file `recovery/epoch2-identity-and-spectral-provenance/VERIFY_PORTER_THOMAS.wl` is for the separate Epoch2 PT verification.

## Next Technically Possible Steps (while preserving read-only on Epoch2)
1. Run the safe baseline above on Modal (H100) and record lag-1 / lag-2–4 scores + Gate A.1.
2. Sweep the 4-D grid (or reduced) and identify the region where lag1_cosine_mean rises without breaking finite/RMS/entropy.
3. Use Wolfram Engine (once activated) or Mathematica to derive analytic memory capacity for the exact leaky + mesh + sharpen loop.
4. Add a small local (CPU) harness that replays the reservoir equations on synthetic trajectories to quickly iterate gains before Modal runs.
5. When a good (carry, leak, norm) triple is found, freeze it with a SHA of the sidecar + result and reference it from the main recovery ledger.

## Relation to Epoch2 Forensic Track
This recurrent/reservoir work is completely separate from the Epoch2 binding audit (recovery/epoch2-identity-and-spectral-provenance/). The latter remains strictly read-only; no weights from quantum_epoch2_master.pt are used here.

## Quick Local Sanity (no Modal)
```python
# python -c '
import torch, numpy as np
# paste the three functions (reservoir_update, apply_reservoir_norm, compute_fading_memory_diagnostics) here
# run a 20-step synthetic loop and print diagnostics
print("Local reservoir math test OK if no NaN and lag1 > 0.1")
'
```
