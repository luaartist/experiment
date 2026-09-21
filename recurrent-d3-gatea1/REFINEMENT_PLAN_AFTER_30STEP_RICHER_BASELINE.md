# REFINEMENT PLAN — After 30-step Richer Reservoir Baseline (tn36)

**Date:** 2026-09-21 UTC  
**Baseline run:** `experiment/recurrent-d3-gatea1/brain_integration_trials/20260921_022758_tn36_richer_30step_preflight/trial.json`  
**Metrics:** `.../metrics.csv`  
**Sidecar used:** `active_reservoir_params.json` (CARRY_BETA=0.50, INPUT_GAIN=0.60, LEAK_LAMBDA=0.35, rms_only)

## Baseline Findings (Richer Dynamics)

### Positive
- Energy grows strongly and stays high: 2.338 → 10.720 (4.6×, mean 9.477). Good interoceptive signal for the forebrain.
- State history contract intact (729-d copies, 30-step window).
- Orphans detected on 28/30 steps; somatic card correctly populates `recommended_orphan_click`, `reservoir_energy`, `phase_velocity`, `agency_surprise`.
- No NaN / inf / explosion.

### Problems Observed
- **Extreme ACTION6 lock-in**: 30/30 actions were ACTION6 in the last 15+ steps. The agent never tried directional moves after the first hold.
- **High "is_stuck" rate**: 18/20 late steps (step>10) had `phase_velocity < 0.005`. The richer reservoir damps phase velocity faster than the legacy simple integrator.
- **Orphan clustering**: Almost all high-score orphans were on the y=1 row (x=42–60). The detector is working but the spatial signal is narrow in this game.
- **Hold behavior**: Holds are being used (last few: 1,0,2,1,0), but the forebrain (scripted preflight) keeps re-selecting the same orphan area.

### Root Causes (current code)
1. `is_stuck` threshold (0.005) + richer damping → almost always true after step 10.
2. Prompt + resolve_action logic heavily favors the current `recommended_orphan_click` when ACTION6 is available.
3. No strong exploration signal when `is_stuck` is true (the card says "try a fundamentally different action" but the scripted preflight and resolve_action don't force it hard enough).
4. Orphan detector + spatial readout may be biased toward the bottom row in tn36-style games.

## Refinement Priorities (with full paths)

### Tier 1 — Quick Wins (local only, zero Modal cost)
1. **Raise or make adaptive the is_stuck threshold**
   - File: `experiment/recurrent-d3-gatea1/modal_qwen_harness.py` (build_somatic_card and the STUCK_THRESHOLD constant)
   - Also mirrored in preflight.
   - Proposal: 0.005 → 0.001 or make it relative to recent phase_velocity std.

2. **Force exploration when is_stuck**
   - In `resolve_action` and the preflight scripted_forebrain.
   - When `somatic_feedback.is_stuck` and ACTION6 is available, occasionally pick a random or anti-recent coordinate instead of the top orphan.
   - Add a small "exploration" field to the somatic card.

3. **Sidecar param sweep (local)**
   - Edit `active_reservoir_params.json`
   - Try: CARRY_BETA=0.35 + LEAK_LAMBDA=0.50 (more phase motion)
   - Or INPUT_GAIN=0.40 (less aggressive energy growth)
   - Re-run tn36 --steps 20 and compare stuck rate + action diversity.

### Tier 2 — Stronger Signals to Qwen
4. **Add explicit "stuck mode" and "exploration needed" fields to the somatic card**
   - `somatic_feedback.stuck_mode: bool`
   - `somatic_feedback.recent_action_repetition: int` (how many times the last N actions were the same)
   - File: `build_somatic_card` + prompt update in `modal_qwen_harness.py`

5. **Surface short-term memory diagnostics in the card**
   - Optionally call `compute_fading_memory_diagnostics` (already implemented) and put lag-1 / memory_capacity_lag_2 into the card when available.
   - This gives Qwen a direct "how much history am I carrying?" signal.

### Tier 3 — Modal Validation
6. After local tuning, run the first real richer Modal job:
   ```
   MODAL_GPU=A10G python -m modal run experiment/recurrent-d3-gatea1/modal_qwen_harness.py --game tn36 --steps 25 --out brain_integration_trials/$(date +%Y%m%d_%H%M%S)_tn36_richer_tuned/trial.json
   ```
   - Compare Qwen reasoning quality vs the legacy qwen runs.

## Success Criteria for Next Iteration
- ACTION6 rate drops below ~70% in 30-step runs (more directional exploration).
- is_stuck triggers drop below 50% of late steps without losing energy growth.
- At least one run shows the agent successfully using a directional action after a long hold.
- First tuned richer Modal artifact exists with Qwen explicitly mentioning "stuck" or "trying something different".

## Immediate Recommended Action
Run a quick local sidecar sweep + threshold tweak on tn36 --steps 20, then decide whether to lock parameters before the first Modal richer run.

All paths are relative to `/home/ai-conceptions/workspace`.

---
**This document was created after the 30-step richer baseline run. Refinement work should be planned and delegated with the same strict return-to-orchestrator discipline.**
