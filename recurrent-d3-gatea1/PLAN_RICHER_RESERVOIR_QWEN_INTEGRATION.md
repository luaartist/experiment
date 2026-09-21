# PLAN: Integrate Richer FadingMemoryReservoir into modal_qwen_harness.py

**This planning document was created by subagent. All work must be reviewed and approved by the Orchestrator (Roo) before any code changes. Subagent must return to orchestrator with this document and summary.**

---

## 1. DESCRIPTION

### Why
The current `modal_qwen_harness.py` implements a minimal linear leaky integrator for the 729-d reservoir state passed (indirectly via proprioception) to the Qwen forebrain:

```python
# experiment/recurrent-d3-gatea1/modal_qwen_harness.py:96
CARRY = 0.92           # pole / leak factor
DRIVE_GAIN = 0.08      # input gain
...
# experiment/recurrent-d3-gatea1/modal_qwen_harness.py:415
state = CARRY * state + DRIVE_GAIN * drive
```

Production code in `arc_reservoir_agent.py` and `modal_d3_recurrent_loop.py` uses a richer `FadingMemoryReservoir` (or equivalent `reservoir_update` + `apply_reservoir_norm` + `compute_fading_memory_diagnostics`) with:
- Independent `CARRY_BETA`, `LEAK_LAMBDA`, `INPUT_GAIN`
- `tanh` nonlinearity
- Explicit efference copy
- `history` tracking
- Soft RMS normalization guard
- Fading-memory diagnostics (lag-1 cosine, memory capacity proxies)

The Qwen harness already maintains `state_history` (for `find_spatial_orphans` and `phase_velocity`) and feeds a `somatic_card` (via `build_somatic_card`) containing `reservoir_energy`, `phase_velocity`, `agency_surprise`, `consonance`, `peripheral_cues`, and `recommended_orphan_click`. The richer dynamics will produce stronger, more tunable fading-memory signals in exactly these fields.

### What
Replace the inline simple update (and its duplicate in preflight) with the richer formulation while preserving:
- The existing `state_history` list contract consumed by `arc_spatial_orphans.find_spatial_orphans`.
- The somatic card interface (no schema change required; richer values simply flow through).
- Preflight compatibility (pure helpers must remain importable and executable on CPU).
- Fixed-seed `W_in`/`W_action` construction for reproducibility.

### How it benefits Qwen
- Tunable memory length (via `LEAK_LAMBDA` + `CARRY_BETA`) → more informative `phase_velocity` and `agency_surprise`.
- `tanh` + efference + norm guard → bounded, structured `reservoir_energy` and phase that Qwen can reason over reliably.
- Diagnostics (optional) can be surfaced in the card or trial_log for post-run analysis.
- Qwen receives a somatic card whose interoceptive signals are now aligned with the validated D3/ARC reservoir body.

Scope is **planning only**. No code changes, no runs, no edits to source.

---

## 2. DETAILED TASK LIST (with exact paths, functions, lines, parameters)

**Task ordering is strict; later tasks depend on earlier ones.**

### Task 1: Align constants and add richer reservoir parameters (no behavior change yet)
- **File**: [`experiment/recurrent-d3-gatea1/modal_qwen_harness.py`](experiment/recurrent-d3-gatea1/modal_qwen_harness.py:94)
- **Location**: Lines 94-99 (after `RES_DIM` / `FRAME_DIM`).
- **Exact change**:
  - Deprecate/rename or keep `CARRY`/`DRIVE_GAIN` for backward import compatibility in preflight.
  - Add production-aligned defaults:
    ```python
    CARRY_BETA   = 0.35   # recurrent carry (was CARRY=0.92 in simple form)
    LEAK_LAMBDA  = 0.35   # independent leak (new)
    INPUT_GAIN   = 0.60   # drive gain (was DRIVE_GAIN=0.08)
    EFFERENCE_GAIN = 0.15 # already present at line 98
    ```
- **Also update**:
  - [`experiment/recurrent-d3-gatea1/modal_qwen_preflight.py`](experiment/recurrent-d3-gatea1/modal_qwen_preflight.py:23) — the import list must continue to export the old names (or provide aliases) so preflight does not break.
- **Dependency**: None (foundational).
- **Verification impact**: Preflight import must still succeed.

### Task 2: Introduce or import richer update primitives (pure functions preferred for preflight compatibility)
- **Options (choose one in implementation; document decision)**:
  A. Import `FadingMemoryReservoir` from [`experiment/recurrent-d3-gatea1/arc_reservoir_agent.py`](experiment/recurrent-d3-gatea1/arc_reservoir_agent.py:55) and adapt its `.step(drive, action_id)` + `.history`.
  B. Copy/adapt the pure helpers from [`experiment/recurrent-d3-gatea1/modal_d3_recurrent_loop.py`](experiment/recurrent-d3-gatea1/modal_d3_recurrent_loop.py:127):
     - `def reservoir_update(x_prev, mesh_out, input_vec=None, carry_beta=CARRY_BETA, input_gain=INPUT_GAIN, leak_lambda=LEAK_LAMBDA):`
     - `def apply_reservoir_norm(x, mode="rms_only", target_rms=2.35):`
     - `def compute_fading_memory_diagnostics(trajectory_history, input_history):`
- **Exact sites to modify**:
  - [`experiment/recurrent-d3-gatea1/modal_qwen_harness.py`](experiment/recurrent-d3-gatea1/modal_qwen_harness.py:90) — add after the "Pure helpers" comment block.
  - Keep all functions **torch-free** (NumPy only) so they remain importable by preflight.
- **Quote from production (for reference)**:
  ```python
  # modal_d3_recurrent_loop.py:136
  driven = mesh_out + carry_beta * x_prev
  if input_vec is not None:
      driven = driven + input_gain * input_vec
  x_next = (1.0 - leak_lambda) * x_prev + leak_lambda * driven
  ```
  ```python
  # arc_reservoir_agent.py:82
  pre = (CARRY_BETA * self.x + INPUT_GAIN * (self.W_in @ drive) + EFFERENCE_GAIN * (self.W_action @ eff))
  act = np.tanh(pre.astype(np.float64)).astype(np.float32)
  self.x = (1.0 - LEAK_LAMBDA) * self.x + LEAK_LAMBDA * act
  self.history.append(self.x.copy())
  ```
- **Dependency**: Task 1 (needs the new param names).

### Task 3: Refactor state initialization and the per-step update inside `ArcQwenRunner.run_game`
- **File**: [`experiment/recurrent-d3-gatea1/modal_qwen_harness.py`](experiment/recurrent-d3-gatea1/modal_qwen_harness.py:385)
- **Exact function**: `ArcQwenRunner.run_game` (method starting at line 367).
- **Current code to replace (lines 385-415)**:
  ```python
  # Fast 729-d leaky reservoir (fixed seed -> comparable across models)
  state = np.zeros(RES_DIM, dtype=np.float32)
  W_in = rng.standard_normal((RES_DIM, FRAME_DIM)).astype(np.float32)
  W_in /= np.sqrt(FRAME_DIM)
  W_action = rng.standard_normal((RES_DIM, 8)).astype(np.float32) * 0.05

  ...
  for t in range(steps):
      ...
      drive = W_in @ drive_vec + EFFERENCE_GAIN * (W_action @ a_vec)
      state = CARRY * state + DRIVE_GAIN * drive   # <-- replace this line
  ```
- **New behavior**:
  - Instantiate `res = FadingMemoryReservoir(seed=42)` (or maintain `state` + call `reservoir_update` + `apply_reservoir_norm`).
  - In the loop, after computing `drive` (which already includes efference), call the richer step.
  - Continue to append to the **existing** `state_history` list (line 425) exactly as before so `find_spatial_orphans(frame_history, state_history)` (line 443) is unaffected.
  - After richer update, compute `energy = float(np.linalg.norm(state))` (already done at 419) — richer dynamics will change its distribution.
- **Also surface richer signals** (optional but recommended):
  - After update, optionally call `compute_fading_memory_diagnostics` on a rolling window of `state_history` and log into `trial_log` or the somatic card.
- **Dependency**: Tasks 1+2.

### Task 4: Update the mirrored logic inside the preflight `run` function (must stay in sync)
- **File**: [`experiment/recurrent-d3-gatea1/modal_qwen_preflight.py`](experiment/recurrent-d3-gatea1/modal_qwen_preflight.py:111)
- **Exact sites**:
  - Lines 111-114 (init, identical to harness):
    ```python
    state = np.zeros(RES_DIM, dtype=np.float32)
    W_in = ...
    W_action = ...
    ```
  - Line 138 (the update):
    ```python
    state = CARRY * state + DRIVE_GAIN * drive
    ```
- **Requirement**: After change, preflight must still pass all its internal asserts (lines 182-193) and the orphan detector test (line 263).
- **Dependency**: Task 3 (or implement in parallel if using shared pure helpers).

### Task 5: Ensure `build_somatic_card` and downstream consumers see richer signals (no schema change)
- **File**: [`experiment/recurrent-d3-gatea1/modal_qwen_harness.py`](experiment/recurrent-d3-gatea1/modal_qwen_harness.py:170)
- **Function**: `build_somatic_card` (already receives `phase_velocity`, `agency_surprise`, `reservoir_energy` etc. computed from the richer `state`).
- **Action**: No structural edit required. After Task 3 the values passed at call site (lines 447-457) will automatically be richer.
- **Optional enhancement** (low priority):
  - Add `fading_memory` dict to the card if `compute_fading_memory_diagnostics` is implemented.
- **Dependency**: Task 3.

### Task 6: Update any documentation / constants references inside the harness file
- **File**: [`experiment/recurrent-d3-gatea1/modal_qwen_harness.py`](experiment/recurrent-d3-gatea1/modal_qwen_harness.py:1) (module docstring) and line 111 (GPU comment).
- **Also**: [`experiment/recurrent-d3-gatea1/modal_qwen_preflight.py`](experiment/recurrent-d3-gatea1/modal_qwen_preflight.py:1) docstring.
- **Exact**: Update comments that mention "CARRY=0.92 / DRIVE_GAIN=0.08" to reference the new tunable set and point to `FadingMemoryReservoir`.
- **Dependency**: Task 1.

### Task 7: Verify preflight remains a faithful CPU mirror (no Modal required)
- **Command (to be run by implementer after edits)**:
  ```bash
  python3 experiment/recurrent-d3-gatea1/modal_qwen_preflight.py --game tn36 --steps 8
  ```
- **Expected**: Same exit code 0, same asserts pass, richer numeric values in `reservoir_energy` / `phase_velocity` but no crashes.
- **Also run with**:
  ```bash
  python3 experiment/recurrent-d3-gatea1/modal_qwen_preflight.py --game ls20 --steps 12 --out /tmp/preflight_richer.json
  ```
- **Dependency**: Tasks 1-4 complete.

### Task 8: Verify full Modal path (after preflight green)
- **Command**:
  ```bash
  MODAL_GPU=A10G python -m modal run experiment/recurrent-d3-gatea1/modal_qwen_harness.py --game tn36 --steps 20
  ```
  (or with `--out ledger.json` via the `main` entrypoint at line 530).
- **Additional flags to test tunability** (future sweep compatibility):
  - The harness currently does **not** accept `carry_beta` etc. as CLI args. Plan may note adding optional `modal.parameter` or env var passthrough later; out of scope for minimal integration.
- **Success criteria**:
  - Run completes without CUDA / shape errors.
  - `trial_log` entries contain finite `reservoir_energy`, `phase_velocity`.
  - `somatic_feedback` in cards sent to Qwen contain the new dynamics.
- **Dependency**: Task 7.

### Task 9: (Optional but recommended) Add a tiny fading-memory diagnostic to the returned result
- **File**: [`experiment/recurrent-d3-gatea1/modal_qwen_harness.py`](experiment/recurrent-d3-gatea1/modal_qwen_harness.py:515) (return dict of `run_game`).
- **Action**: If `compute_fading_memory_diagnostics` is present, compute on final `state_history` and include under `"fading_memory"`.
- **Dependency**: Task 2 + Task 3.

---

## 3. DEPENDENCIES BETWEEN TASKS

```
Task 1 (constants)
   |
   +--> Task 2 (primitives / import)
           |
           +--> Task 3 (harness run_game update)
           |       |
           |       +--> Task 5 (somatic card — auto)
           |       +--> Task 6 (docs)
           |       +--> Task 9 (optional diagnostics)
           |
           +--> Task 4 (preflight mirror)
                   |
                   +--> Task 7 (preflight verify)
                           |
                           +--> Task 8 (Modal verify)
```

Critical path: 1 → 2 → 3 → 4 → 7 → 8.

---

## 4. HOW TO VERIFY (exact commands)

### Preflight (must pass before any Modal spend)
```bash
python3 experiment/recurrent-d3-gatea1/modal_qwen_preflight.py --game tn36 --steps 8
python3 experiment/recurrent-d3-gatea1/modal_qwen_preflight.py --game ls20 --steps 12
```

### Modal (A10G is default in code; override via env)
```bash
MODAL_GPU=A10G python -m modal run experiment/recurrent-d3-gatea1/modal_qwen_harness.py --game tn36 --steps 20
MODAL_GPU=A10G python -m modal run experiment/recurrent-d3-gatea1/modal_qwen_harness.py --game tn36 --steps 20 --out /tmp/qwen_richer_ledger.json
```

### Post-run sanity (local, after ledger written)
```bash
python3 -c '
import json
data = json.load(open("/tmp/qwen_richer_ledger.json"))
print("steps:", len(data["trial_log"]))
print("sample energy:", data["trial_log"][5]["reservoir_energy"])
print("sample phase_vel:", data["trial_log"][5]["phase_velocity"])
assert all(np.isfinite(t["reservoir_energy"]) for t in data["trial_log"])
print("FINITE OK")
'
```

---

## 5. RISKS AND ROLLBACK NOTES

### Risks
1. **Preflight breakage**: The import of `CARRY`, `DRIVE_GAIN` from harness (modal_qwen_preflight.py:23-27) will fail or produce wrong numbers if aliases are not preserved. Mitigation: keep old names as aliases or re-export.
2. **Signal scale shift**: `reservoir_energy` and `phase_velocity` distributions will change. Qwen may behave differently on the first runs. Mitigation: log both old-style and new-style values during transition if needed.
3. **History contract**: `state_history` must remain a list of 729-d float32 arrays of identical shape. `find_spatial_orphans` (arc_spatial_orphans.py:129) does `np.stack(states)`. Using `FadingMemoryReservoir.history` directly would require copying into the existing list.
4. **Numerical stability**: Production uses `tanh` + `rms_only` norm. Omitting the norm guard could let energy explode for some games.
5. **Reproducibility**: Fixed `seed=42` + identical `W_in` scaling must be kept.
6. **Symlinks/backups**: Context states "Symlinks and backups from previous research are in place." Do not delete or overwrite any `*.bak`, symlinked copies, or `scrap_yard/` artifacts during implementation.

### Rollback
- Keep the original constants (`CARRY`, `DRIVE_GAIN`) in the file (commented or aliased).
- Simple one-line revert of the update expression is sufficient for emergency rollback.
- Git: `git checkout -- experiment/recurrent-d3-gatea1/modal_qwen_harness.py experiment/recurrent-d3-gatea1/modal_qwen_preflight.py`
- No volume or Modal image changes are required for rollback.

---

## 6. OUT-OF-SCOPE (for this integration)
- Adding CLI sweep flags to the Qwen harness (use sidecar or function args pattern from `modal_d3_recurrent_loop.py` later).
- Changing the somatic card JSON schema.
- Porting `spatial_argmax` or `BandTuner` into the Qwen path.
- Any change to `arc_spatial_orphans.py`.

---

**This planning document was created by subagent. All work must be reviewed and approved by the Orchestrator (Roo) before any code changes. Subagent must return to orchestrator with this document and summary.**

---

## NEXT COMMAND (for Orchestrator after approval)

```bash
# After Roo reviews + approves this plan, the implementer (Code mode) should:
cd /home/ai-conceptions/workspace
# then begin Task 1...
```

(Exact next command after approval will be provided by Orchestrator.)
