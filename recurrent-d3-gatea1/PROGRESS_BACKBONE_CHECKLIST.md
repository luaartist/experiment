# PROGRESS_BACKBONE_CHECKLIST

Master checklist for the **recurrent-d3-gatea1** experiment. This document tracks
what is real, verified, and committed vs. what is aspirational. Anything in
`[ ]` is not yet done; anything in `[x]` has been validated by an actual run
this session.

## Competition context (ARC-AGI-3) — corrected understanding

ARC-AGI-3 is **not** classic ARC grids. It is an agent-based game environment:

- Package: `arc_agi` (wrapper) + `arcengine` (2D sprite game engine), installed
  locally at `~/.local/lib/python3.12/site-packages/`.
- 25 local games live under
  `/home/ai-conceptions/workspace/kaggle_arc_agi3/environment_files/<id>/<hash>/`
  each with `metadata.json` + `<id>.py`.
- Frames: `64x64` `int8`, values are sprite/color indices (observed `0..12`).
- `FrameDataRaw` fields: `frame` (list of ndarray), `state`
  (`NOT_PLAYED/NOT_FINISHED/WIN/GAME_OVER`), `levels_completed`, `win_levels`,
  `available_actions` (subset of `[1..7]`), `guid`, `full_reset`.
- Actions: `GameAction.RESET(0), ACTION1..ACTION7`. `ACTION6` is complex `(x,y)`.
- Offline load (`OPERATION_MODE=offline`) confirmed working:
  `Arcade(operation_mode=OFFLINE, environments_dir=...)` → `arc.make('ls20')`
  → `LocalEnvironmentWrapper` → `.reset()` / `.step(action, data, reasoning)`.

Wheel source: `/home/ai-conceptions/workspace/kaggle_arc_agi3/arc_agi_3_wheels/`
(`arc_agi-0.9.8`, `arcengine-0.9.3`, numpy 2.4.4, pydantic 2.13.2, etc.).

## Reservoir model-line (D3 + epoch2_brain/tph/qstep POCs)

- [x] Baseline frozen: `(0.35/0.60/0.35)`, `rms_only` norm.
- [x] Sidecar packaging verified (`sidecar_loaded=True`).
- [x] 5 sweep scripts committed: broad_p1 (35pt), heavy (48pt), ultra (40pt),
      deadzone (96pt/pass), aggregate.
- [x] CPU-only 19pt `|p|` corridor: 19/19 PASS on all 4 arms, `mesh_w_op_norm`
      measured (d3 1.3625, others 1.0).
- [x] Launcher gate made `None`-safe (fixes `0.5 <= None` crash).
- [x] `model_line_summary.py` with `lambda_boundary` + `is_contractive` +
      `state_map_contractive`.
- [x] R.3/R.3b Wolfram exact derivation: mesh drive-driven, `rho(J)=|p|`.
- [x] 11.8a MC ceiling corrected → `lagCosine=1` for pure decay.
- [x] 11.8b seed spread 0.0012.
- [x] 11.5 stress 16/16 PASS horizons 100/1000; recovery 17 ≈ ln(0.25)/ln(0.92)=16.6.
- [x] 11.10 VLIW stagger: WINDOW 31, HOLD 26, floor 0.158.
- [x] Lean T3 (`T3DriveStateSeparation.lean`) builds clean, zero `sorry`.
- [x] 11.8c floor CONFIRMED 100% probe accuracy.
- [x] `binaural_interface.py` smoke PASS (stub arms, ridge readout).
- [x] **REAL ARC-AGI-3 offline env integration verified** (25 games load).

## Arc / brain integration (11.6 +)

- [x] `arc-agi-3-private` + `ARC-AGI-3-Agents` cloned; wheels present.
- [x] Offline `Arcade` → env → frame flow confirmed (64x64 int8).
- [x] Correct identification that prior `arc-agi_training_challenges.json`
      assumption was WRONG (classic-ARC). Fixed.
- [ ] Offline reservoir agent that plays real games end-to-end.
- [ ] JEPA waveform (frame temporal-difference) + gameform (state trajectory).
- [ ] `brain_layer.py` wired to emergent-vector → action choice.
- [ ] qutrit governance reward scalar wired to `levels_completed` delta.
- [ ] Supabase point-cloud for cross-game analogy.

## Backbone / model choice

- [ ] Qwen3-8B (primary brain) evaluation on Modal volume.
      **Qwen2.5-7B-Instruct on Modal is now REAL** (first live run
      `brain_integration_trials/20260921_000724_tn36_qwen_modal/`): vLLM on A10G,
      729-d reservoir + 31-tone ATMR card → JSON action + 17-step hold.
      Weights and vLLM/triton compile caches persist on volume
      `arc-qwen-hf-cache`, so cold starts no longer download (model load 9.4 s).
      Swap the backbone with `--model <hf-id>` (`modal.parameter`).
- [ ] Gemma secondary. (Placeholder until Modal run is real.)

## Scrap yard & Modal volume packaging

- [x] `scrap_yard/` populated with clones (trials, research, core scripts).
- [x] `SCRAP_YARD_INVENTORY.md` inventory.
- [x] **quantum-viz "safe/stop/control" mesh cloned** (`quantum-viz-restored-mesh.html`, 103 functions).
- [x] **EEG alpha/angle/π source cloned** from `000_EEG_CLI` (alpha→2π·alpha→ry).
- [x] Correlation doc (`scrap_yard/quantum_viz/CORRELATION_SAFE_ANGLE_ALPHA.md`).
- [x] Competition branch `competition-first-wave` created.
- [x] `modal_volume_pack.py` producing a real tarball (117 files, 0.3 MB).
- [ ] (deferred) matplotlib Axes3D reinstall — currently broken import, not committing a partial fix.

- [x] `reservoirpy[hyper]==0.4.2` installed and compatibility smoke passes (`reservoirpy_compat_smoke.py`).
- [x] VLIW framework located and cloned to `scrap_yard/vliw_framework/` (28 files):
      backbone engine, modular stagger controller, temporal folder, pipelined
      kernel, orphan scanner, and stagger/dependency evidence.
- [x] VLIW sidecar compileall passes; it does not block the NumPy ARC path.
- [x] `arc_spatial_orphans.py` implements frame-variance / low-state-correlation
      orphan targeting; `arc_reservoir_agent.py` uses it for directed ACTION6
      probes when `Δθ < 0.005`.
- [x] Compartment-11 observed-fatal-action sieve and VLIW slot telemetry added
      (`primary`, `speculative_probe`, `orphan_target`, `recovery_phase`).
- [x] SoftwareSystemModel Lean contract snapshot cloned to
      `scrap_yard/software_system_model_contracts/` (reservoir, sieve, ledger,
      topology, core pipeline).


## Policy

- Nothing deleted; superseded sets → `archive/superseded/`, logs → `archive/logs_*`.

## Next (this run order)

1. Write real offline reservoir agent + smoke on real games. **[DONE]**
2. Modal volume pack script + produce tarball. **[DONE]**
3. Update research notes + commit. **[DONE]**
4. Push `competition-first-wave` to origin. **[DONE — remote tracks `a080423`]**
5. Spatial argmax for ACTION6 (W_spatial 729→64×64 projected click coords). **[DONE]**
6. Phase-velocity intrinsic reward (Δθ = |θ_t − θ_{t−1}|). **[DONE — measured]**
7. Side-car: alpha/angle/π reservoir POC vs model-line on real games.
8. Modal distributed 25-game concurrent evaluation from `dist/` tarball.
9. Qwen3-8B brain on Modal volume (backbone choice).

## Phase-velocity finding (this run)

`mean_phase_velocity` cleanly separates games: `ls20` exploratory (≈0.335),
`su15`/`sb26`/`tn36` converge to a limit cycle (≈0.0006–0.008). A drop in Δθ
signals policy convergence — usable as an intrinsic exploration reward prior to
environment feedback (Δ levels_completed).

(Last updated: 2026-09-20, from a verified filesystem audit.)
