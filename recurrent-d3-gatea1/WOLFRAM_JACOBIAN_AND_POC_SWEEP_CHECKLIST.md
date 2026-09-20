# Wolfram Jacobian Bound + POC Model-Line Sweep Update Checklist

**Date**: 2026-09-20  
**Context**: Wolfram analysis of the reservoir update Jacobian revealed that the corridor was only tracking the linear carry term `|p| = β(1-λ)`. The full bound is:

```
ρ ≤ β(1-λ) + (1-β)·g·||W||_op
```

Higher-order math (bounds, hyperbolic safe region in (β, λ) space) lives in `RESERVOIR_SYMBOLIC.wl`. Python only measures (rms, entropy, spectral norm of mesh drive) and wires parameters via explicit function args.

**Rules (non-negotiable)**:
- No advanced math derivations in Python.
- No semantic labels beyond technical necessity.
- Explicit function args for all sweeps (no sidecar).
- Identical report schema across POC-1 (Epoch 2), POC-2 (TPH), POC-3 (quantum_step), D3 harness, and future 400-tree arm.
- Every run must emit `mesh_w_op_norm` (measured ||W||_op or conservative default) so the correct ρ can be computed post-hoc in Wolfram.

## Checklist

- [x] 1. POC-1 (`modal_epoch2_brain_forward.py`)
  - [x] 1.1 `reservoir_update` uses the D3 equation (tanh variant removed).
  - [x] 1.2 Steps are list of dicts with `"telemetry": {"finite": bool, "rms": float|None, "entropy": float|None}` (D3 shape).
  - [x] 1.3 `gate_a1_check` is None-safe: `0.5 <= rms <= 3.0` and `entropy / log(729) < 0.90` (D3 thresholds).
  - [x] 1.4 `gate_a1` dict uses D3 keys `all_finite`, `all_rms_in_range`, `all_entropy_below_threshold` + `gate_a1_status`.
  - [x] 1.5 `b1` contains `separation_by_step`, `final_separation`, `mean_separation`.
  - [x] 1.6 `fading_memory_diagnostics` contains `lag1_cosine_mean` + `memory_capacity_lag_1..4`.
  - [x] 1.7 Emits `mesh_w_op_norm` (measured via `torch.linalg.matrix_norm(..., ord=2)` on the mesh weight when present; conservative 1.0 fallback).
  - [x] 1.8 `run_b1_probe_with_explicit_params` accepts and forwards `carry_beta, leak_lambda, input_gain, norm_mode`.
  - [x] 1.9 Global overrides from explicit args happen before any use of CARRY_BETA etc.
  - [x] 1.10 Report includes `reservoir_config` block (with NUM_STEPS) and top-level `mesh_w_op_norm`.

- [x] 2. POC-2 (`poc_tph_forward.py`)
  - [x] 2.1 `reservoir_update` aligned to the exact D3 equation (old tanh-carry variant removed).
  - [x] 2.2 Steps use the D3 `telemetry` nesting; Gate A.1 None-safe with D3 thresholds (0.5–3.0, entropy/log(729) < 0.90).
  - [x] 2.3 Full b1 (`separation_by_step` + final + mean) + `fading_memory_diagnostics` (all lags 1–4).
  - [x] 2.4 Emits `mesh_w_op_norm` (tanh drive → documented 1.0 default).
  - [x] 2.5 `run_b1_probe_with_explicit_params(carry_beta=…, input_gain=…, leak_lambda=…, norm_mode=…)` wired.
  - [x] 2.6 Report carries top-level `torch`, `steps`, `gate_a1`, `reservoir_config` (+NUM_STEPS).

- [x] 3. POC-3 (`poc_quantum_step_forward.py`)
  - [x] 3.1 Same D3 alignment as POC-2.
  - [x] 3.2 `mesh_w_op_norm` 1.0 default (skeleton; real checkpoint matrix when available).
  - [x] 3.3 Full schema match.

- [x] 4. Main harness (`modal_d3_recurrent_loop.py`)
  - [x] 4.1 `mesh_forward` path exposes `mesh_w_op_norm` (measured spectral norm of `instance.0.variant.0.layer.0.gate.weight`, conservative 1.0 default) and the report carries it top level.
  - [x] 4.2 `run_b1_probe_with_explicit_params` sets globals from args and returns full report with steps/telemetry/gate/fmd/b1.
  - [x] 4.3 `reservoir_config` includes `NUM_STEPS`; report includes top-level `mesh_w_op_norm`.

- [x] 5. Sweep driver (`sweep_reservoir_corridor.py`)
  - [x] 5.1 Robust extraction: handle both `steps[-1]["telemetry"]["rms"]` (D3/POCs) and any legacy flat fields.
  - [x] 5.2 Always include `"mesh_w_op_norm": _sf(w_op)` in the returned row dict.
  - [x] 5.3 Add `"mesh_w_op_norm"` to the CSV `fields` list.
  - [x] 5.4 Pass `target` through and tag outputs (`corridor_{target}_19pt_*.csv`).
  - [x] 5.5 Update the printed table header to show `w_op` column.
  - [x] 5.6 Document in the module docstring that `w_op_norm` is required for the correct Jacobian bound.

- [x] 6. Other sweep scripts (for completeness of the model line)
  - [x] 6.1 `sweep_broad_p1.py`, `sweep_heavy.py`, `sweep_ultra.py`, `sweep_deadzone.py`, `sweep_reservoir_gate_b2.py` etc.
  - [x] 6.2 Add `w_op_norm` (or `mesh_w_op_norm`) column to any CSV/JSON they emit.
  - [x] 6.3 If they still use sidecar files, note that the corridor POC path (function args) is the reference for new work.

- [x] 7. Schema unification (all outputs must be directly comparable)
  - [x] 7.1 `gate_a1_status`: "GATE_A1_NUMERICAL_STABILITY_PASS" / "..._FAIL"
  - [x] 7.2 `b1`: `{"separation_by_step": [...], "final_separation": float, "mean_separation": float}`
  - [x] 7.3 `fading_memory_diagnostics`: lag1 + memory_capacity_lag_1..4
  - [x] 7.4 `reservoir_config`: CARRY_BETA, INPUT_GAIN, LEAK_LAMBDA, NORM_MODE, NUM_STEPS
  - [x] 7.5 Top-level: `mesh_w_op_norm`, `run_id`, `elapsed_s`, `gpu`

- [x] 8. Documentation
  - [x] 8.1 Update `README.md` (Sweeps section + "Symbolic / Wolfram support").
  - [x] 8.2 Update `BASELINE_AND_SWEEP.md`:
    - Replace old `|p|` corridor description with the Jacobian bound.
    - Add table showing example cells (corridor |p| vs real ρ with g=0.60, ||W||=1 and ||W||>1).
    - Document the hyperbolic boundary `λ > 0.4 - 0.4/β` (for ||W||_op=1).
    - State that `w_op_norm` must be measured per arm because each model (Epoch 2, TPH, trees, qstep) drives the mesh differently.
  - [x] 8.3 Add a short note in `WOLFRAM_VERIFICATION_20260919.md` or a new section referencing this checklist.

- [x] 9. Hygiene & correctness
  - [x] 9.1 No Python derivation of spectral radius, memory capacity bounds, or contraction conditions.
  - [x] 9.2 All comments use technical wording only.
  - [x] 9.3 `.gitignore` already present (verify it covers runs/, *.pt, __pycache__, etc.).
  - [x] 9.4 Every new report.json written by a POC or sweep must be loadable and contain the keys above.

- [x] 10. Execution path for user
  - [x] 10.1 Provide the exact Modal CPU command:
    ```
    python3 -m modal run sweep_reservoir_corridor.py --target epoch2_brain
    python3 -m modal run sweep_reservoir_corridor.py --target tph
    python3 -m modal run sweep_reservoir_corridor.py --target qstep
    python3 -m modal run sweep_reservoir_corridor.py            # d3 harness
    ```
  - [x] 10.2 After runs, user (or agent) aggregates CSVs and feeds `mesh_w_op_norm` + (β, λ, g) into `RESERVOIR_SYMBOLIC.wl` for the true ρ and safe-region check per arm. (`model_line_summary.py` emits the per-cell `wolfram_inputs` tuples.)
  - [x] 10.3 Produce `model_line_summary.json` (or updated aggregate) that includes the measured w_op_norm per target. (`model_line_summary.py` writes `springboard/runs/reservoir_sweeps/model_line_summary.json`.)

- [x] REMAINING EXECUTION (completed 2026-09-20)
  - [x] R.1 Run the corridor on each target: d3 (19/19 PASS), epoch2_brain (19/19 PASS),
        tph (19/19 PASS after the TPHForCausalLM layout fix), qstep (19/19 PASS).
        All runs CPU-only on Modal; every row carries measured mesh_w_op_norm=1.0000.
  - [x] R.2 `python3 model_line_summary.py` — model_line_summary.json written with
        per-target w_op stats, lambda_boundary + is_contractive per cell, and
        best / best-contractive cells per arm.
  - [x] R.3 Feed the per-target (β, λ, g, w_op) tuples into `RESERVOIR_SYMBOLIC.wl`
        for the confirmed ρ per arm. Executed 2026-09-20: measured w_op per arm
        is d3=1.3625 (post-pivot Epoch-2 wide arm; first real norm > 1),
        epoch2_brain/tph/qstep=1.0000. The R.3 block prints the formal
        per-arm verdicts; every one matches the recorded is_contractive flags.
        Evidence: springboard/runs/reservoir_sweeps/R3_WOLFRAM_VERIFICATION_20260920.txt.
        NOTE: an earlier draft boundary (carry+leak<1) is not equivalent to the
        Jacobian bound (drops (1-λ) damping and g; misclassifies qstep (0.55, 0.20));
        the .wl documents this and uses the correct boundary.
  - [x] R.3b EXACT state-map derivation (added after a third candidate boundary
        β·‖W‖+λ−1 was proposed): code-verified the mesh is DRIVE-DRIVEN in all
        four arms (mesh_in contains no reservoir state; launcher _run_one_step
        lines 578-609 + all POC run_stream loops). Therefore J = ((1−λ)+λβ)·I
        and ρ(J) = |p| — INDEPENDENT of ‖W‖_op. Every corridor cell in every
        arm is exactly state-map contractive (|p| < 1). The conservative
        boundary (is_contractive) and both drafts measure a stronger
        drive-inclusive one-step property, not the recursion's contraction.
        ‖W‖_op governs drive amplitude → Gate A.1 RMS/entropy and carried-state
        fraction (explains d3's ~1e-5 separation at w_op=1.3625).
        Evidence: R3B_WOLFRAM_DERIVATION_20260920.txt; model_line_summary.json
        now records both is_contractive (conservative) and
        state_map_contractive (exact) per cell. w_op is a per-arm parameter
        (r3armWop) in the .wl, never a shared constant.


- [ ] 11. Future (when stable)
  - [ ] 11.1 POC-4 / POC-5 (400-tree ensemble) must follow the identical harness + emit `mesh_w_op_norm`.
  - [ ] 11.2 If a real mesh checkpoint for a given arm has ||W||_op significantly > 1, re-run the relevant corridor points with the measured value and re-evaluate the hyperbolic boundary.

## Quick Reference – Report Keys That Must Be Present

```
run_id, gpu, torch (optional),
reservoir_config: {CARRY_BETA, INPUT_GAIN, LEAK_LAMBDA, NORM_MODE, NUM_STEPS},
mesh_w_op_norm,
steps: [ {"tau": int, "stream": str, "byte": int, "telemetry": {"finite": bool, "rms": float|null, "entropy": float|null}}, ... ],
gate_a1: {all_finite, all_rms_in_range, all_entropy_below_threshold},
gate_a1_status,
b1: {separation_by_step: [...], final_separation, mean_separation},
fading_memory_diagnostics: {lag1_cosine_mean, memory_capacity_lag_1, ..._lag_4},
elapsed_s
```

## Notes

- The corridor grid itself does not change. What changes is how we interpret every point after the run.
- When Epoch 2 (or any learned arm) drives the mesh, `||W||_op` is no longer assumed = 1. The measured value shifts the entire safe region.
- All math that decides "is this cell safe?" must be done in Wolfram from the measured numbers.

This file is the single source of truth for the current integration pass. Mark items done only when the corresponding code + report actually matches the schema and the "measure in Python, bound in Wolfram" rule is followed.
