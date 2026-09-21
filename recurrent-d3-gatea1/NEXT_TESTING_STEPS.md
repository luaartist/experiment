# NEXT TESTING STEPS: Richer FadingMemoryReservoir + Qwen Integration

**Subagent (CODE mode) synthesis from TESTING_LOG_RICHER_RESERVOIR.md + source inspection.**  
**Date:** 2026-09-21 UTC  
**Workspace root:** /home/ai-conceptions/workspace

## Current Status of Richer Reservoir (Preflight Results)
- **All local CPU preflights passed** (modal_qwen_preflight.py):
  - tn36: 8 steps + 25-step inspection → ✅ PREFLIGHT OK
  - ls20: 12 steps (full JSON at /tmp/preflight_richer_ls20.json) → ✅ PREFLIGHT OK
  - bp35: 6 steps (spot) → ✅ PREFLIGHT OK
- **Reservoir energies (richer dynamics: CARRY_BETA=0.50, INPUT_GAIN=0.60, LEAK_LAMBDA=0.35 + tanh + efference from sidecar):**
  - tn36 (8 steps): 2.3383 → 9.3083 (monotonic)
  - ls20 (12 steps): 1.884 → 8.5559
  - tn36 (25 steps): 2.3383 → 10.7081 (diminishing after ~step 10)
  - Higher scale + faster growth vs legacy simple (CARRY=0.92/DRIVE_GAIN=0.08). All finite, no NaN/inf.
- **state_history + drive/state update (verified in modal_qwen_harness.py:521-532):**
  - `drive = INPUT_GAIN * (W_in @ drive_vec) + EFFERENCE_GAIN * (W_action @ a_vec)`
  - `state = reservoir_update(state, drive)` (CARRY_BETA * prev + tanh + LEAK_LAMBDA)
  - `state_history.append(state.copy())`; trim to HISTORY_WINDOW=30
  - Contract: list of 729-d float32. find_spatial_orphans succeeds (orphans from step 2+ in all games).
- **Somatic card + signals (build_somatic_card + asserts):**
  - reservoir_energy, phase_velocity, agency_surprise, is_stuck, recommended_orphan_click, peripheral_cues all populated.
  - 25-step tn36: phase_velocity damps (early peak 0.00726 → late 0.0002-0.005); is_stuck logic (step>10 and pv<0.005) would trigger on multiple late steps.
  - Orphans: 23 non-null in 25-step tn36; used for ACTION6 targeting.
  - No schema changes; richer values flow through.
- **Issues:** None blocking. Phase damping observed (richer slows collapse vs legacy but does not eliminate low-velocity plateaus in tn36-style games). Sidecar loaded correctly.
- **Key note:** No dedicated richer trial artifacts exist yet in `brain_integration_trials/`. (ls confirms only legacy reservoir_agent / prior non-richer Qwen/Modal dirs; no `*_richer_qwen/` or equivalent richer Modal outputs saved.)

**References:** TESTING_LOG_RICHER_RESERVOIR.md (full), modal_qwen_harness.py:145-161 (reservoir_update), 521-532 (drive/state), 554-564 (card), active_reservoir_params.json (sidecar).

## Prioritized Next Actions (Exact Full Commands)
All commands from `/home/ai-conceptions/workspace`. Use `python3`.

1. **Longer local preflights (stuck/phase/energy at scale; zero cost, validate damping)**
   ```
   python3 experiment/recurrent-d3-gatea1/modal_qwen_preflight.py --game tn36 --steps 30
   python3 experiment/recurrent-d3-gatea1/modal_qwen_preflight.py --game ls20 --steps 50 --out /tmp/ls20_50steps_richer.json
   python3 experiment/recurrent-d3-gatea1/modal_qwen_preflight.py --game bp35 --steps 30
   ```
   - Inspect: is_stuck rate after step 10, phase_velocity mean/min after step 10, energy ceiling, orphan count.
   - Post-process example (adapt path):
     ```
     python3 -c '
     import json, numpy as np
     d = json.load(open("/tmp/ls20_50steps_richer.json"))
     energies = [t["reservoir_energy"] for t in d["trial_log"]]
     pvs = [t["phase_velocity"] for t in d["trial_log"]]
     orphans = [t["orphan_click"] for t in d["trial_log"] if t["orphan_click"]]
     print("energy mean/std:", np.mean(energies), np.std(energies))
     print("pv mean/max:", np.mean(pvs), np.max(pvs))
     print("orphan count:", len(orphans))
     stuck = sum(1 for t in d["trial_log"] if t["step"] > 10 and t["phase_velocity"] < 0.005)
     print("stuck-rate (step>10, pv<0.005):", stuck, "/", len(d["trial_log"]))
     '
     ```

2. **Modal smoke test with richer reservoir (first GPU/Qwen validation; capture reasoning)**
   ```
   MODAL_GPU=A10G python -m modal run experiment/recurrent-d3-gatea1/modal_qwen_harness.py --game tn36 --steps 20 --out brain_integration_trials/$(date +%Y%m%d_%H%M%S)_tn36_richer_qwen/trial.json
   ```
   - Or swap `--game ls20`.
   - Watch for: full trial_log with finite reservoir_energy/phase_velocity/agency_surprise, Qwen reasoning referencing somatic_feedback fields, no CUDA/shape errors.
   - Creates first dedicated richer artifact in brain_integration_trials/.

3. **Stuck-rate / limit-cycle regression (local, multi-game)**
   ```
   for g in tn36 ls20 bp35; do python3 experiment/recurrent-d3-gatea1/modal_qwen_preflight.py --game $g --steps 40; done
   ```
   - Metric target: richer should show lower pathological stuck fraction vs legacy overdamped.

4. **Sidecar param sweep (local only; compare curves)**
   - Edit `experiment/recurrent-d3-gatea1/active_reservoir_params.json` (e.g. CARRY_BETA=0.35, INPUT_GAIN=0.30).
   - Re-run: `python3 experiment/recurrent-d3-gatea1/modal_qwen_preflight.py --game tn36 --steps 12`
   - Restore sidecar after.

5. **Compare to prior baselines (if richer Modal run exists)**
   ```
   ls -1 experiment/recurrent-d3-gatea1/brain_integration_trials/ | grep -E 'richer|qwen' || echo "No richer artifacts yet"
   ```
   - Post-process any new trial.json for energy scale delta vs legacy reservoir_agent runs.

## Suggested First Action
**Longer local preflight (tn36 --steps 30)** before any Modal spend. Confirms phase damping / stuck behavior and energy stability at 30+ steps with richer dynamics. Follow immediately with Modal smoke (step 2) to produce the first richer Qwen artifact in brain_integration_trials/.

**Success gates for "next phase":**
- All preflights exit 0 + ✅ PREFLIGHT OK.
- Modal run completes; trial_log has finite richer metrics.
- state_history contract + orphan detection hold.
- First `*_richer_qwen/` artifact saved to brain_integration_trials/.
- Qwen reasoning visibly uses reservoir_energy / phase_velocity / is_stuck.

**Return to orchestrator with clean hand-off document.**
