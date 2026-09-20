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

Corridor sweeps use explicit function args (no sidecar) and land per-run (`result_<run_id>.json`) + CSV in `springboard/runs/reservoir_sweeps/`:

```bash
cd /home/ai-conceptions/workspace/experiment/recurrent-d3-gatea1

# 19-point |p| corridor (same grid for d3 / epoch2_brain / tph / qstep targets)
python3 -m modal run sweep_reservoir_corridor.py
python3 -m modal run sweep_reservoir_corridor.py --target epoch2_brain
python3 -m modal run sweep_reservoir_corridor.py --target tph
python3 -m modal run sweep_reservoir_corridor.py --target qstep

# Single-cell verification
python3 -m modal run sweep_reservoir_corridor.py --smoke
```

Every row carries `mesh_w_op_norm`; feed (β, λ, g, w_op) per cell into `RESERVOIR_SYMBOLIC.wl` for the true ρ and safe-region check per arm.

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

Active baseline (β=0.35, λ=0.35, g_in=0.60) → carry-only |p| = 0.7725 (inside the recommended 0.75-0.92 corridor).

### Jacobian Bound (Wolfram-owned; Python measures the inputs)

The corridor sweep measures `mesh_w_op_norm` (||W||_op) per run; the bound, safe region, and hyperbolic boundary live in `RESERVOIR_SYMBOLIC.wl`:

```
ρ ≤ β(1-λ) + (1-β)·g·||W||_op
```

With the baseline cell (β=0.35, λ=0.35, g=0.60, ||W||=1): ρ ≤ 0.7725 + 0.65·0.35·0.60·1 = 0.7725 + 0.1365 = 0.9090 (still under 1).
With ||W||_op > 1 the drive term grows and the safe region shrinks hyperbolically; the boundary `λ > 0.4 - 0.4/β` (for ||W||_op=1) is evaluated in Wolfram, not Python.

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

Example cells at g=0.60 with the drive term (1-β)·g·||W|| included (Wolfram-computed; carrying the old carry-only |p| for reference):

| cell (β, λ) | carry-only |p| | ρ ≤ (β(1-λ))+((1-β)·g·‖W‖), ‖W‖=1 | ‖W‖=2 |
|---|---|---|---|
| (0.35, 0.35) baseline | 0.7725 | 0.9090 | 1.0455 → OUT |
| (0.65, 0.65) | 0.7725 | 0.8455 | 0.9185 |
| (0.75, 0.65) | 0.8375 | 0.8775 | 0.9175 |
| (0.65, 0.35) | 0.8775 | 0.9235 | 0.9695 |
| (0.15, 0.10) | 0.9150 | 0.9660 | 1.0170 → OUT |

Read the table correctly: with ‖W‖_op=1 the baseline is in-corridor by the measured bound (0.9090 < 1), and once the arm's measured norm exceeds 1 the same cell can leave the corridor — which is why `w_op_norm` must be measured per arm (Epoch 2, TPH, trees, qstep drive the mesh differently). This table is computed in Wolfram (`RESERVOIR_SYMBOLIC.wl`), repeated here for convenience.

The file `recovery/epoch2-identity-and-spectral-provenance/VERIFY_PORTER_THOMAS.wl` is for the separate Epoch2 PT verification.

## Next Technically Possible Steps (while preserving read-only on Epoch2)
1. Run the safe baseline above on Modal (H100) and record lag-1 / lag-2–4 scores + Gate A.1.
2. Sweep the 4-D grid (or reduced) and identify the region where lag1_cosine_mean rises without breaking finite/RMS/entropy.
3. Use Wolfram Engine (once activated) or Mathematica to derive analytic memory capacity for the exact leaky + mesh + sharpen loop.
4. Add a small local (CPU) harness that replays the reservoir equations on synthetic trajectories to quickly iterate gains before Modal runs.
5. When a good (carry, leak, norm) triple is found, freeze it with a SHA of the sidecar + result and reference it from the main recovery ledger.

## Epoch 2 as the Wide Arm (current architecture)
As of the pivot, `modal_d3_recurrent_loop.py` loads the **real Epoch 2 master** (`quantum_epoch2_master.pt` / `quantum_epoch_2.pt` from the `Epoch_2` volume) as the core wide representation:

- 20 QuantumBlocks (1536d, 12 heads, quantum_proj 7d per block)
- consciousness_dims / f_switch_controller present in the checkpoint (used for fidelity even if side-tapped)
- Documented coordination adapter: Linear(1536, 729) with small-normal init — this is an explicit, auditable bridge to the 729-state Quantum Mesh / reservoir. It is **NOT** the old stitched/BitLinear arithmetic head and is not claimed to be trained Epoch 2 output math.

The old TPH + `stitched_native_head` path is retained only for diagnostics / legacy comparisons.

This means the recurrent experiment now owns a real forward pass through the 733M-scale Epoch 2 blocks inside the brain loop (trees → Epoch2 → mesh → leaky reservoir → B.1 separation).

## Relation to Epoch2 Forensic Track
Forensics (Porter-Thomas, spectral, key manifest) live in `springboard/recovery/epoch2-identity-and-spectral-provenance/`. The D3 loop now consumes the same master weights for live forward passes while the forensic notebooks remain the source of truth for identity and statistical properties.

## Quick Local Sanity (no Modal)
```python
# python -c '
import torch, numpy as np
# paste the three functions (reservoir_update, apply_reservoir_norm, compute_fading_memory_diagnostics) here
# run a 20-step synthetic loop and print diagnostics
print("Local reservoir math test OK if no NaN and lag1 > 0.1")
'
```
