# Experiment: recurrent-d3-gatea1

This directory contains the `modal_d3_recurrent_loop.py` script (D3 multi-step recurrent execution on Modal with TPH + Stitched 729-Head + Quantum Mesh) plus Gate A.1 tests and the new **reservoir fading-memory tuning layer** (Gate A.4 / B.2).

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

**Symbolic (Wolfram) view** (from `RESERVOIR_SYMBOLIC.wl`, run 2026-09-19):
Pole p = (1-λ) + λ·β
H(z) = λ·g_in / (1 - p z^{-1})
Target corridor: |p| ≈ 0.75–0.92 (long memory without violating Gate A.1 RMS/entropy).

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

Edit `active_reservoir_params.json` (or the four constants at the top of the script) then re-run.

Recommended first grid (from symbolic analysis, |p| corridor 0.75-0.92):
CARRY_BETA ∈ {0.06, 0.15, 0.25, 0.35, 0.45, 0.55, 0.65, 0.75}
LEAK_LAMBDA ∈ {0.10, 0.20, 0.35, 0.50, 0.65, 0.80}
INPUT_GAIN ∈ {0.15, 0.40, 0.60, 0.80}
NORM_MODE ∈ {"rms_only", "standard_norm"}

Example sidecar for a point:
```json
{"CARRY_BETA": 0.55, "LEAK_LAMBDA": 0.35, "INPUT_GAIN": 0.60, "NORM_MODE": "rms_only", "INJECTION_POINT": "mesh_direct"}
```

A simple sweep runner skeleton lives in the Perplexity-style directive in the chat history (writes the sidecar then calls modal run in a loop and collects metrics).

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

**Legacy Gate A.1 section preserved below for reference**

(The original volume / checkpoint / strict=False / etc. notes are unchanged; the reservoir layer sits on top of the same numerical guards.)
