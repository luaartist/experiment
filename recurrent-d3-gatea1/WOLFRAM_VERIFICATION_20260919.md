# Wolfram Verification Log — 2026-09-19

## 1. Epoch 2 Porter-Thomas (VERIFY_PORTER_THOMAS.wl)

**Location:** `springboard/recovery/epoch2-identity-and-spectral-provenance/VERIFY_PORTER_THOMAS.wl`

**Run command (after activation):**
```bash
cd /home/ai-conceptions/workspace/springboard/recovery/epoch2-identity-and-spectral-provenance
wolframscript -script VERIFY_PORTER_THOMAS.wl
```

**Exact output (captured):**
```
=== Epoch 2 Porter-Thomas Verification (Wolfram) ===
Source: quantum_epoch2_master.pt (290 tensors, 733M params)
Layer: blocks.0.attn.in_proj_weight [4608, 1536]
Procedure: exact copy of phase3_spectral_figures.figure4_porter_thomas

N (eigenvector dim) = 1536
cutoff (80%) = 1228
bulk components = 1886208
outlier components (top 20%) = 473088

Theoretical χ²(1): mean=1, var=2
Total components in test = 2359296
Expected for square matrix of side 1536: 2359296 (but test uses flattened eigvecs after eigh on square)

--- Goodness-of-fit note ---
To run full GoF on actual data arrays (bulkComponents, outlierComponents):
  DistributionFitTest[bulkComponents, ptDist, "CramerVonMises"]
  (bulk should be consistent with χ²(1); outliers should deviate)

=== Symbolic Notes on Epoch 2 Architecture Features ===
quantum_proj per block: Linear(1536 -> 7)
Total quantum_proj tensors across 20 blocks: 40 (weight + bias)
consciousness_dims: [7, 1536] + bias[7]
f_switch_controller: [3, 7] + bias[3]

Interpretation (symbolic):
  - 7D quantum state per token/position (quantum_proj output)
  - consciousness_dims: global 7D modulation/embedding (present in checkpoint, absent from current bridge def)
  - f_switch_controller: learned 3-way switch over the 7D state (active per config.json)

These are first-class in the 290-tensor checkpoint but have no corresponding submodule in SwarmBridgedModel (see EPOCH2_BINDING_AUDIT.md).

=== Lineage Separation (C-45) ===
C03 Quantum Mesh audits (commit 01c14b3) operated on:
  - Quantum_Mesh volume: 4 safetensors shards (~50GB total)
  - 52488 indexed keys of form: instance.*.variant.*.layer.* (mixer/norm/ff/gate)
  - Residual mesh topology (729↔512↔2048)

Epoch 2 checkpoint is orthogonal:
  - 290 tensors, 1536d transformer, 20 blocks, vocab=50000
  - Keys: blocks.N.*, token_embedding, position_embedding, ln_f, output, consciousness_dims, f_switch_controller
  - No overlap with mesh key pattern or shard structure

Conclusion: No conflict. consciousness_dims / f_switch_controller are Epoch2-specific and were never claimed or audited in C03 mesh reports.

=== End of Wolfram Verification ===
```

**Key numbers locked in:**
- N=1536, cutoff_idx=1228 (80%)
- bulk=1,886,208
- outliers=473,088
- 7D quantum state + consciousness_dims + f_switch_controller confirmed as first-class in the 290-tensor checkpoint.

## 2. Leaky Reservoir Symbolic Analysis (RESERVOIR_SYMBOLIC.wl)

**Location:** `experiment/recurrent-d3-gatea1/RESERVOIR_SYMBOLIC.wl`

**Run command:**
```bash
cd /home/ai-conceptions/workspace
wolframscript -script experiment/recurrent-d3-gatea1/RESERVOIR_SYMBOLIC.wl
```

**Output (captured 2026-09-19):**
```
=== Leaky Reservoir Symbolic Analysis ===
Pole magnitude (stability < 1): 0.7725
Transfer function H(z):
TransferFunctionModel[{{{0.21}, {-0.7725 + z}}, {{1}, {z}}}, z, SamplingPeriod -> 1]

For memory capacity: larger |pole| (closer to 1) gives longer fading memory.
Trade-off: too close to 1 + large inputGain can violate Gate A.1 RMS/entropy bounds.
Example pole magnitudes for (carry, leak) pairs:
{{0.906, 0.671, 0.342}, {0.915, 0.7025, 0.405}, {0.935, 0.7725, 0.545}, {0.9650000000000001, 0.8775, 0.755}}

Recommended: keep |pole| in ~0.75-0.92 range for this mesh + sharpen loop.
=== End ===
```

**Algebra (from user synthesis + Wolfram):**
```
driven = mesh_out + β * x_prev + g_in * u_t
x_next = (1 - λ) * x_prev + λ * driven

H(z) = (λ * g_in) / (1 - p * z^{-1})
p = (1 - λ) + λ * β
```

**Active baseline (active_reservoir_params.json):**
- β (CARRY_BETA) = 0.35
- λ (LEAK_LAMBDA) = 0.35
- g_in (INPUT_GAIN) = 0.60
- |p| = 0.7725 (inside the safe corridor)

**Stability & Memory:**
- |p| < 1 required for asymptotic stability.
- τ_decay ≈ 1 / (1 - |p|)
- DC gain H(1) = g_in / (1 - β)
- As |p| → 1^-, memory span → ∞ but risk of violating Gate A.1 (RMS/entropy).

## 3. Bifurcation / Topology Summary (user-provided analysis)

| Topology          | Spectral Radius ρ | Terminal RMS (t=200) | Dynamical Regime                  |
|-------------------|-------------------|----------------------|-----------------------------------|
| Random Gaussian   | ≤ 0.95            | 0.0000               | Overdamped Sink                   |
| Random Gaussian   | 1.05              | 0.0016               | Bifurcation Point                 |
| Random Gaussian   | 1.20              | 0.2484               | Nonlinear Attractor Basin         |
| Directed Ring     | 1.00              | 0.0634               | Sustained Limit Cycle             |
| Orthogonal/Unitary| 1.00              | 0.0245               | Edge-of-Chaos (ideal fading memory) |

## 4. Candidate Sweep Grid (|p| corridor 0.75–0.92)

Poles in Corridor (excerpt from user message):
- |p| = 0.9150 → (carry=0.15, leak=0.10)   [Long Memory / Ultra-slow Drift]
- |p| = 0.9125 → (carry=0.75, leak=0.35)
- |p| = 0.9100 → (carry=0.55, leak=0.20)
- |p| = 0.9060 → (carry=0.06, leak=0.10)
- |p| = 0.8900 → (carry=0.45, leak=0.20)
- |p| = 0.8775 → (carry=0.65, leak=0.35)
- |p| = 0.8750 → (carry=0.75, leak=0.50)
- |p| = 0.8700 → (carry=0.35, leak=0.20)
- |p| = 0.8500 → (carry=0.25, leak=0.20)
- |p| = 0.8425 → (carry=0.55, leak=0.35)
- |p| = 0.8375 → (carry=0.75, leak=0.65)
- |p| = 0.8300 → (carry=0.15, leak=0.20)
- |p| = 0.8250 → (carry=0.65, leak=0.50)
- |p| = 0.8120 → (carry=0.06, leak=0.20)
- |p| = 0.8075 → (carry=0.45, leak=0.35)
- |p| = 0.8000 → (carry=0.75, leak=0.80)
- |p| = 0.7750 → (carry=0.55, leak=0.50)
- |p| = 0.7725 → (carry=0.35, leak=0.35)   [Active Baseline]
- |p| = 0.7725 → (carry=0.65, leak=0.65)

## 5. Execution Protocol (from user)

Run safe baseline:
```bash
cd /home/ai-conceptions/workspace/experiment/recurrent-d3-gatea1
python3 -m modal run modal_d3_recurrent_loop.py
```

Check in `result_b1_streaming_probe.json` (or the per-run report):
- `fading_memory_diagnostics.lag1_cosine_mean` < 0.999 (state not locked)
- `fading_memory_diagnostics.memory_capacity_lag_1` > 0.05 (non-zero memory)
- `b1.final_separation` > 0.001 (A vs B divergence)
- `gate_a1_status` == "GATE_A1_NUMERICAL_STABILITY_PASS"

## 6. Local Synthetic Baseline (captured 2026-09-19)

```
=== Safe baseline (0.35 / 0.60 / 0.35 / rms_only) ===
{
  "diag": { "lag1_cosine_mean": 0.9860984861850739 },
  "finite": true,
  "rms_ok": true,
  "last_rms": 2.3499999046325684
}

=== Old overdamped (0.06 / 0.15 / 0.10 / standard_norm) ===
{
  "diag": { "lag1_cosine_mean": 0.9961566150188446 },
  "finite": true,
  "rms_ok": true,
  "last_rms": 0.9993138909339905
}
```

High lag1 + finite + RMS in band is the target before full Modal runs.

## Status
- Wolfram Engine activated and both scripts executed.
- All symbolic + numeric evidence captured.
- Patch + sweep tooling + docs complete.
- Ready for user to launch the Modal baseline and sweep.

## Update 2026-09-20 — Jacobian bound & model-line POC sweep checklist

The Wolfram Jacobian analysis showed the corridor was tracking only the linear
carry term. The full sufficient bound is

```
ρ ≤ β(1-λ) + (1-β)·g·||W||_op
```

and is owned by `RESERVOIR_SYMBOLIC.wl`; Python measures
(β, λ, g, mesh_w_op_norm) per arm and never derives bounds. The integration
plan (POC-1/2/3 schema unification, corridor sweep with explicit function
args, per-arm `mesh_w_op_norm` on every report/CSV row, docs) is tracked in
`WOLFRAM_JACOBIAN_AND_POC_SWEEP_CHECKLIST.md` — that file is the single
source of truth for this pass.