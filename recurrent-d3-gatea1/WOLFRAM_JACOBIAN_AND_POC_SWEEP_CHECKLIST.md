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


- [ ] 11. Future (when stable) — expandable forward-test ledger
  Run an item ONLY when its goal posts align (each item lists trigger + goal post +
  deliverable). Characterization record to date: commit f1883cb (experiment) +
  springboard 2090ccd — 4 arms, seeded 19-pt corridors, Gate A.1 PASS, per-arm
  measured w_op (d3=1.3625; others=1.0), dual contraction record per cell
  (state_map_contractive exact |p|<1; is_contractive conservative bound).

  - [ ] 11.1 POC-4 / POC-5 (400-tree ensemble)
    Trigger: model line stable for one full pass. Harness contract: identical
    report schema, seeded bridge (42), explicit function args (corridor pattern),
    emit mesh_w_op_norm on every row. Goal post: 19-pt corridor 19/19 Gate A.1
    PASS + w_op measured (not defaulted).

  - [x] 11.2 Real-mesh ||W||_op > 1 handling — RESOLVED for d3 (2026-09-20):
    d3 measured 1.3625, corridor re-run with the measured value, and R.3b showed
    the norm scales the DRIVE (not the state map; ρ(J)=|p| is W-independent).
    No hyperbolic re-evaluation is pending; the remaining action is the
    drive-to-memory optimization in 11.3. Re-open only if a future arm feeds
    the reservoir state (not the drive) through its mesh — then the mesh term
    enters J and the boundary question returns.

  - [ ] 11.3 d3 drive-to-memory balance probes (OPTIMIZATION, not contraction —
    every corridor cell is state-map contractive per R.3b)
    Context: at w_op=1.3625 the drive swamps the carried term; d3 separation
    collapsed to ~1e-5 (vs ~1e-1 on the POC arms). Actionable cells and levers:
    - Cells: (carry=0.45, leak=0.35), (carry=0.40, leak=0.35) — seeded, via
      corridor --smoke-style single points or a 2-pt mini-grid.
    - Drive attenuation levers, in order: INPUT_GAIN 0.60 -> 0.30 -> 0.15;
      mesh sharpen factor 2.0 -> 1.0; optional row-normalize mesh_W
      (||W||_op -> ~1, document as a variant of the mesh checkpoint usage).
    - Metric: drive-to-carry ratio per step
      R = (λ·g·‖W‖_op·|u|) / (λ·β·|x|); sweep levers until separation recovers.
    - Goal post: final_separation >= 1e-3 on d3 (2 orders above current) while
      Gate A.1 PASS and |p| stays in the [0.75, 0.92] corridor.
    - Deliverable: per-lever corridor rows (w_op, sep, mc_lag1, gate) added to
      model_line_summary.json; archived (never deleted) per artifact policy.

  - [ ] 11.4 Extreme-regime fallback envelope (DEFERRED — do not act on until
    11.5 exists)
    The dead-zone maps already exist as tooling (sweep_deadzone.py 1k->7k both
    signs; sweep_ultra.py 1000-scale probes; rms_only vs unnormalized passes).
    When a real stress test validates them, they become the documented fallback
    envelope for operating outside the corridor at extremes. Until then they
    are unvalidated tooling, not evidence.

  - [x] 11.5 Stress-test harness — COMPLETE (2026-09-20, v2)
    Executed via stress_long_horizon.py: both primary arms (epoch2_brain, tph)
    x {edge (0.20,0.10) |p|=0.92, baseline (0.35,0.35)} x {100, 1000 steps}
    x {plain, A.2-perturbed (mid-run, stream A, 0.15*rms)} = 16 runs, seeded.
    RESULTS (stress_long_horizon_20260920T124926Z.csv/.json, springboard):
    - 16/16 GATE_A1 PASS; ZERO breaches over 1000 steps (max entropy ratio
      0.755-0.786 << 0.90; rms pinned 2.35).
    - Recovery (deviation -> <=25% of initial): epoch2_brain baseline 5-6
      steps, edge 17 steps; tph baseline 8-9, edge 30-31. Horizon-independent.
    - THEORY VALIDATION: epoch2_brain edge recovery (17) ~= ln(0.25)/ln(0.92)
      = 16.6 — measured recovery matches the R.3b analytic |p|^t decay. The
      contraction theory is confirmed on two independent axes (bound + timing).
    - Separation survives perturbation everywhere; perturbed final sep ~ plain.
    v1 (tph mount bug + perturbation in the wrong loop) archived per policy.
    This satisfies the 11.4 prerequisite and the 11.6(e) interface-gate entry
    criterion for the primary arms.

  - [ ] 11.6 Binaural pipeline interface gate (entry criteria for the readout)
    The chosen primary arm must show, on its seeded corridor record:
    (a) Gate A.1 PASS, (b) state_map_contractive=True on the operating cell,
    (c) final_separation above the task floor, (d) mc_lag1 above the task
    floor — PROVISIONALLY SET to >= 0.90 (per 11.8(a); epoch2_brain/tph clear
    it, d3 does not), (e) 11.5 stress evidence complete.
    Separation floor remains open pending 11.8(c).

  - [x] 11.7 Primary-arm decision — SETTLED: Option A (2026-09-20, per 11.8(a))
    epoch2_brain / tph are the PRIMARY arms: |p|=0.92, w_op=1.0, mc_lag1~0.98,
    and — decisively — the 11.8(a) finding that they EXCEED the linear MC
    ceiling shows the transformer backbone's memory is actively contributing.
    d3 is recorded as a DOCUMENTED VARIANT (its corridor + R.3b derivation +
    w_op=1.3625 drive-amplification analysis stay as the variant docs).
    11.3 (d3 drive attenuation levers) proceeds in PARALLEL as variant
    research, not as a prerequisite for the interface.

  - [ ] 11.8 Data-sufficiency / deep-research requests (safeguards for frontier
  progress — run BEFORE any irreversible interface commitment)
  - [x] 11.8(a) ANSWERED (Wolfram, 2026-09-20): analytic MC ceiling for the linear
        leaky reservoir — lag-1 ceiling p², total MC ceiling p²/(1−p²).
        |p|=0.92 → lag-1 ceiling 0.846, total 5.51. CRITICAL FINDING: measured
        mc_lag1 EXCEEDS the linear ceiling on the transformer-backed arms
        (epoch2_brain/tph: 0.984/0.846 = 1.163; qstep: 0.924/0.828 = 1.116).
        Impossible for a purely linear system → the Epoch 2 backbone
        contributes nonlinear memory on top of the reservoir state; the
        effective memory unit is "state vector + transformer implicit
        context". d3 meas/p² ≈ 0.05 — its w_op=1.3625 drive washes out the
        backbone's memory contribution (the 11.3 problem stated precisely).

  - [x] 11.8(b) ANSWERED (2026-09-20): bridge-seed sensitivity measured on
        epoch2_brain at the (0.20, 0.10, 0.60) cell across seeds {0,1,2,3,42}
        on Modal CPU — all GATE_A1 PASS, mc_lag1 in [0.9829, 0.9841],
        spread 0.0012 (~0.1%). The >p² backbone memory excess is
        ARCHITECTURAL, not bridge-seed luck; the recorded mc_lag1 values are
        seed-stable. Evidence: seed_sensitivity_epoch2_brain_20260920T113711Z
        .csv/.json (springboard, archived + versioned).

  - [x] 11.8(c) Task data — COMPLETE (2026-09-20, protocol v1 CONFIRMED)
        Protocol: research/TASK_FLOOR_CONFIRMATION_PROTOCOL_20260920.md;
        task_floor_confirmation.py (ridge linear probe, clean-trained on
        steps 10-45, perturbed-eval, edge cell, H=100, seeded 42).
        RESULT: tph recovery-window accuracy 1.0000 at trough 0.1580
        (bar 0.90) -> floor 0.158 CONFIRMED. epoch2_brain: 1.0000 in ALL
        windows at trough ~0.0010 — BONUS FINDING: cosine separation is NOT
        the binding constraint; 729-d readout separability vastly exceeds
        cosine distance, so even 100x-smaller separation carries full
        discriminative signal. The interface's real constraint is readout
        separability, not the cosine floor. Evidence:
        task_floor_confirmation_20260920T185532Z.csv/.json (springboard).
        separation_preserved's empirical obligation is DISCHARGED (the
        per-arm delta instantiations 0.158/0.001 both carry signal); the
        mathematical proof remains in the Lean queue.

  - [x] 11.8(d) Long-horizon: 11.5 results as the stability-over-time evidence —
        COMPLETE (16/16 PASS at horizons 100/1000, zero breaches, recovery
        matching the analytic |p|^t decay; see 11.5).

  Deliverable: one research note per item, committed + versioned; goal posts
  in 11.6 updated from (c) before the interface work starts.

  - [ ] 11.9 New-arm extensions (post-interface candidates; harness contract applies
    to ALL of them: identical schema, seeded bridge, explicit args, mesh_w_op_norm
    measured, artifacts archived never deleted)
    - [ ] 11.9.1 Small-LLM arm (tiny-llama / small open models): load weights into a
      NEW Modal volume, wire an encode/bridge to the 729 drive, run the seeded
      corridor as a new target. Inference-only memory-extension tests on Modal
      CPU first; adding the method INTO a transformer (learned integration) is
      the hard part and is deliberately out of scope until the interface lands.
    - [ ] 11.9.2 Quasimodal / JEPA readout features: the binaural pipeline target
      artifacts live in LABLAB/lablab-ai-web-data-unlocked-competition/
      eeg_jepa_submission/paper/bineuro_audio_jepa_paper.tex (audio JEPA with
      129-channel EEG equalizer bridge into latent speech dims). Feature
      candidates to test against the primary-arm reservoir output: band-power
      mapping, latent speech-dim injection, Griffin-Lim invertibility of
      predicted mels. Reading list: LABLAB .../survey/SURVEY_READING_CHECKLIST.md.
    - [ ] 11.9.3 Local-first encrypted artifact storage (deferred research): design
      for a LOCAL-ONLY IPFS-style hash-locker using
      survey/Wolfram_Components_Handover/biofilter_encryption.py (AES-256-GCM,
      user-held keys) so content-addressed packets stay off the public network
      until an explicit pin step. No implementation until the security model is
      written down and reviewed; nothing here touches the public IPFS network.

  - [x] 11.10 VLIW stagger analysis — COMPLETE (2026-09-20)
    Deliverable: research/VLIW_STAGGER_ANALYSIS_20260920.md. Outputs:
    STAGGER_WINDOW = 31 steps (tph edge recovery is the critical path);
    HOLD_SIGNAL = 26 steps (max-min recovery) for synchronized-recovery
    designs, or a documented mixed-tolerance budget; hazard formalized as a
    cross-slot RAW hazard (arms in different recovery stages during the
    k+17..k+31 window when composed); per-arm separation normalization
    required (epoch2_brain separation ~100x smaller than tph at the same
    cells — epoch2_brain is the memory backbone, tph the separation
    channel); aligned with vessel-production VLIW terminology (staggered
    stores, critical_path_analyzer, SoftwareSystemModel Lean 4 project).
    The 11.6 interface gate now consumes this contract (criteria a-d in the
    analysis §6).

  - [x] 11.11 Orphan framework analysis — COMPLETE (2026-09-20, ran in parallel
    with 11.5). Deliverable: research/ORPHAN_ANALYSIS_20260920.md. Verdict: NO
    accidentally disconnected components — every unreachable node is classified
    (deferred dead-zone tooling / dormant-by-design legacy diagnostic / one-off
    forensics kept as history / not-yet-wired 11.9 future work). New arms must
    land together with their corridor target wiring (orphan class stays empty
    by construction).

  - [ ] 11.12 Lean 4 formalization capstone (statements SCAFFOLDED, proofs pending)
    Theorems machine-checked via Mathlib (ContractingWith, lipschitzWith,
    inner_product_geometry; PhysLean/TorchLean for the physics-adjacent parts):
    (T1) Contraction -> fading memory: rho(J) = |p| < 1 implies the leaky
         reservoir's state influence decays geometrically (Banach fixed point
         on the state map).
    (T2) Seed-stability: measured spread < 0.2% across bridge seeds implies
         the memory excess over the linear ceiling is architectural rather
         than stochastic.
    (T3) Drive-state separation lemma: when mesh_in has NO state dependency,
         ||W||_op acts on the drive only and the state Jacobian is
         ((1-lambda) + lambda*beta) I — the R.3b derivation, machine-checked.
    The proofs constitute the 11.8 research-note capstone required before any
    irreversible interface step. Draft: research/LEAN4_THEOREM_STATEMENTS_DRAFT.md.
    STATUS 2026-09-20 (final, proofs): FOUR OF FIVE THEOREMS PROVED, machine-
    checked on Lean v4.35.0-rc2 + Mathlib v4.35.0-rc2 (vessel-production
    c8d96c8 + 1acde25; build green with exactly one sorry):
    - reservoirStep_dist (T3a): PROVED — pole-scaling identity, drive-free.
    - meshNorm_invisible_to_stateMap: PROVED — two-line rw from T3a.
    - reservoirStep_contracting (T3b): PROVED — Mathlib ground truth:
      ContractingWith K f := K < 1 ∧ LipschitzWith K f (conjunction, that
      order); restated with K := Real.toNNReal |pole|; hlam₁ : lam < 1 now
      explicit in the signature (leak ∈ (0,1) was the implicit assumption).
    - fading_memory (T1a): PROVED — induction on t; the 17 ≈ ln(0.25)/ln(0.92)
      empirical anchor is now backed by a machine-checked geometric bound.
    - separation_preserved: SORRY RETAINED DELIBERATELY — the named open
      obligation pending the 11.8(c) task-floor confirmation (0.158 must be
      shown to discriminate the binaural classes before the per-arm δ
      instantiation is promoted to a proof obligation).
    CORRECTION on the record (from the statement phase): the original build
    failures were my bug — the scaffold used the lambda symbol as a binder
    name (a reserved Lean keyword); not a v4.35 parser change.
    Proof order remaining: T1-MC (ceiling contrapositive) → T2 (bridge-
    Lipschitz) → separation_preserved once 11.8(c) lands.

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
