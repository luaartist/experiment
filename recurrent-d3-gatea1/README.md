# Experiment: recurrent-d3-gatea1

This directory contains the `modal_d3_recurrent_loop.py` script (D3 multi-step recurrent execution on Modal with **real Epoch 2 (Model_5 / quantum_epoch2_master.pt) as the wide arm** + Quantum Mesh + leaky reservoir) plus Gate A.1 tests and the reservoir fading-memory tuning layer (Gate A.4 / B.2).

**Core architecture (as of this pivot):**
- Tree/Bridge (400-tree ensemble → 729 drive)
- Epoch2WideArm: real 20-block 1536d QuantumEnhancedTransformer forward (blocks, ln_f, quantum_proj side taps) + documented 1536→729 coordination adapter (small-normal bridge, **NOT** the old stitched/BitLinear arithmetic head)
- Quantum Mesh (instance.0.variant.0.layer.0.*) for 729-state coordination
- Leaky reservoir (Gate A.4/B.2) with rms_only norm, lag-k diagnostics, B.1 byte-stream separation probe

The old TPH + stitched_native_head path is now diagnostic/legacy only. Real Epoch 2 math is the owned wide arm for the brain concept.

## Reservoir Fading-Memory Upgrade (current focus)

**Diagnosis (root causes of poor memory):**
- Overdamped sink: `carry_beta=0.06`, `alpha=0.04`, drive=0.15 → prior state contributes <6% per step.
- Aggressive per-sample `(mean=0, std=1)` normalization on `head_pooled` erases amplitude/directional history.
- Split injection points, no independent leak control, no lag-k telemetry.
- Matches classical reservoir theory: memory length grows as effective spectral radius approaches the stable side of the edge of chaos.

**Tunable parameters** (top of `modal_d3_recurrent_loop.py`, overridable via `active_reservoir_params.json` sidecar):

```json
{
  "INJECTION_POINT": "mesh_direct",
  "CARRY_BETA": 0.35,
  "INPUT_GAIN": 0.60,
  "LEAK_LAMBDA": 0.35,
  "NORM_MODE": "rms_only",
  "note": "Safe baseline..."
}
```

Core functions added:
- `reservoir_update(x_prev, mesh_out, input_vec, carry_beta, input_gain, leak_lambda)` — unified leaky form.
- `apply_reservoir_norm(x, mode, target_rms)` — `rms_only` (or `unnormalized`) to preserve variance.
- `compute_fading_memory_diagnostics(trajectory_history, input_history)` — lag-1 cosine + proxy memory capacity (lags 1-4).

**Symbolic (Wolfram) view** (from `RESERVOIR_SYMBOLIC.wl` — higher math lives there, not in Python):
Jacobian bound  ρ ≤ β(1-λ) + (1-β)·g·||W||_op, measured per arm via `mesh_w_op_norm` reported on every run. The old carry-only pole p = (1-λ) + λ·β is the mesh-independent part of the full bound.

Current baseline (0.35, 0.35) → |p| = 0.7725 (inside corridor).
Example poles from the run:
- (carry=0.15, leak=0.10) → 0.915 (long memory / ultra-slow drift)
- (carry=0.35, leak=0.35) → 0.7725 (active baseline)
- (carry=0.75, leak=0.80) → 0.8000
- (carry=0.65, leak=0.65) → 0.7725

Recommended grid (19 points in the corridor) is listed in the chat history / symbolic output.

**Local baseline results** (math simulation of the update rule):
- New (0.35/0.60/0.35/rms_only): lag1_cosine_mean ≈ 0.986, finite=true, rms_ok=true, last_rms≈2.35
- Old overdamped (0.06/0.15/0.10/standard_norm): lag1≈0.996 but rms collapsed to ~1.0 (too damped)

High lag-1 while staying in the 0.5–3.0 RMS band + rising memory_capacity_lag_k is the goal.

## Gate A.1 (still enforced)

- All finite
- 0.5 ≤ RMS ≤ 3.0
- Entropy ratio < 0.90
- Atomic `report.json` + consolidated outputs under `springboard/runs/recurrent_d3/`

## How to run

```bash
cd /home/ai-conceptions/workspace/experiment/recurrent-d3-gatea1

# 1. Baseline (uses active sidecar or script defaults)
python3 -m modal run modal_d3_recurrent_loop.py

# 2. Inspect
cat springboard/runs/recurrent_d3/<run_id>/report.json | python3 -m json.tool | grep -E 'reservoir_config|fading_memory|final_separation|gate_a1'
# or the consolidated:
cat springboard/runs/recurrent_d3/result_b1_streaming_probe.json | python3 -m json.tool
```

Key fields to watch:
- `reservoir_config`
- `fading_memory_diagnostics.lag1_cosine_mean` (target rising but <0.999)
- `fading_memory_diagnostics.memory_capacity_lag_*` (target >0.05)
- `b1.final_separation` / `mean_separation`
- `gate_a1_status` == "GATE_A1_NUMERICAL_STABILITY_PASS"

## Sweeps

Corridor sweep (explicit function args, no sidecar): `sweep_reservoir_corridor.py`.

```bash
cd /home/ai-conceptions/workspace/experiment/recurrent-d3-gatea1

# 19-point |p| corridor on the D3 harness (RMS/devices as configured)
python3 -m modal run sweep_reservoir_corridor.py

# One-point verification at CARRY_BETA=0.50
python3 -m modal run sweep_reservoir_corridor.py --smoke

# Other targets (same grid + schema: POC-1 epoch2_brain, POC-2 tph, POC-3 qstep)
python3 -m modal run sweep_reservoir_corridor.py --target epoch2_brain
python3 -m modal run sweep_reservoir_corridor.py --target tph
python3 -m modal run sweep_reservoir_corridor.py --target qstep
```

Results: `springboard/runs/reservoir_sweeps/corridor_<target>_*.csv` — every row carries `mesh_w_op_norm`, which is the per-arm input the Jacobian bound in `RESERVOIR_SYMBOLIC.wl` consumes.

## Jev / TypeSafe addons integration

`Grok_Research_Tool/typesafe_addons/` (decision_logger, confidence_tracker, fallback_router) now receive:
- The full `reservoir_config` on every run
- Composite memory score (primarily lag-1 cosine) via `add_confidence_score`

Because the addons are tiny and local, they are perfect for:
- Logging every (β, λ, g_in, norm) → memory metric tuple
- Local ensembles / clusters of variant "Jev heads" that score trajectories
- Routing or early-stop decisions based on fading-memory health (no API calls)

See `llaya.md` (in Downloads) for the broader open Laya / calibrated-decision context that inspired treating these addons as locally tunable System-1 scorers.

## Symbolic / Wolfram support

Wolfram is active on this machine. Relevant scripts in the tree or recovery dirs:
- `RESERVOIR_SYMBOLIC.wl` — pole, H(z), decay time constant, bifurcation notes.
- `VERIFY_PORTER_THOMAS.wl` (Epoch 2 provenance, orthogonal to this mesh work).

Run example:
```bash
cd /home/ai-conceptions/workspace
wolframscript -script experiment/recurrent-d3-gatea1/RESERVOIR_SYMBOLIC.wl
```

## Files of interest

- `modal_d3_recurrent_loop.py` — main script + all new reservoir logic
- `active_reservoir_params.json` — live sidecar (git-ignored or ephemeral)
- `test_gatea1.py` — still valid for the numerical gates
- `Grok_Research_Tool/typesafe_addons/` — Jev-style local primitives
- `local_baseline_output.txt` — quick math validation of the update rule

## Quick reference – current safe baseline (as of last local run)

```json
{
  "INJECTION_POINT": "mesh_direct",
  "CARRY_BETA": 0.35,
  "INPUT_GAIN": 0.60,
  "LEAK_LAMBDA": 0.35,
  "NORM_MODE": "rms_only"
}
```

Expected on a clean run: Gate A.1 PASS + lag1_cosine_mean in the 0.98x range with RMS inside band (improved memory vs the old 0.06/0.15 overdamped point).

## Next steps (after baseline Modal run)

1. Run the baseline on Modal, paste the `fading_memory_diagnostics` block + final_separation.
2. Sweep the corridor (start with CARRY_BETA, then LEAK_LAMBDA).
3. Once a cell shows rising lag-k scores while staying Gate-A.1 clean, wire the memory scores deeper into the local Jev addons (or a small Laya checkpoint) for automated scoring / variant spawning.
4. Optional: bring the full Laya SDK locally for even faster calibrated "is this trajectory carrying past-byte information?" checks.

All C03 Quantum Mesh artifacts remain published on the `evidence/mesh-index-schema-20260918` branch (separate workstream).

---

## Qwen Forebrain Agent on Modal (GPU)

End-to-end agent: 729-d leaky reservoir + 31-tone ATMR + spatial orphan targeting + vLLM Qwen2.5-7B-Instruct forebrain that emits strict JSON actions (including coordinate clicks for ACTION6).

**Local preflight first (CPU, scripted forebrain, no GPU spend):**
```bash
cd /home/ai-conceptions/workspace/experiment/recurrent-d3-gatea1
python3 modal_qwen_preflight.py --game tn36 --steps 8
# or
python3 modal_qwen_preflight.py --game ls20 --steps 6
```

**Run on Modal (real Qwen on GPU):**
```bash
cd /home/ai-conceptions/workspace/experiment/recurrent-d3-gatea1

# Default: A10G (good for 7B bf16)
modal run modal_qwen_harness.py --game tn36 --steps 20

# Larger GPU if you want (A100 / L40S / H100 etc.)
MODAL_GPU=A100 modal run modal_qwen_harness.py --game tn36 --steps 20

# Different model or output ledger
modal run modal_qwen_harness.py --game ls20 --steps 30 --model Qwen/Qwen2.5-7B-Instruct \
  --out brain_integration_trials/$(date +%Y%m%d_%H%M%S)_ls20_qwen/trial.json
```

**Weights / cache:**
- Uses persistent Modal Volume `arc-qwen-hf-cache` mounted at `/root/.cache/huggingface`.
- First run downloads ~14 GiB (Qwen2.5-7B). Subsequent runs are fast (no re-download).
- To force a warm-up you can run with a tiny step count once; the volume persists across runs.

**Output:**
- Summary printed to stdout.
- Full ledger (hypotheses + trial_log) written to `brain_integration_trials/<timestamp>_<game>_qwen_modal/trial.json` when `--out` is used.
- The harness also auto-creates a nicely named folder under `brain_integration_trials/` on successful Modal runs (see the log for the exact path).

**Troubleshooting:**
- `Invalid GPU config` or old `modal.parameter` errors → fixed (we now read `MODAL_GPU` env).
- Missing spatial helpers → fixed (imports from `arc_spatial_orphans` are at top level).
- If you see "Downloading safetensors" on every run, check that the volume `arc-qwen-hf-cache` exists and is attached (it is in the `@app.cls`).

**One-command smoke (after preflight passes):**
```bash
MODAL_GPU=A10G modal run modal_qwen_harness.py --game tn36 --steps 4
```

---

**Legacy Gate A.1 section preserved below for reference**

(The original volume / checkpoint / strict=False / etc. notes are unchanged; the reservoir layer sits on top of the same numerical guards.)
