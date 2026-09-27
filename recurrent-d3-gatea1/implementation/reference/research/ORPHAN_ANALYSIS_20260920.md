# Orphan Analysis — recurrent-d3-gatea1 (checklist 11.11)
Date: 2026-09-20 · Method: static consumption graph over `*.py` in the
experiment directory (import / in-container load references; docstring-only
references marked separately). Policy context: nothing is deleted — orphans
are classified and retained as evidence/tooling.

## 1. LIVE — consumed by the current model line
| Module | Consumed by |
|---|---|
| `modal_epoch2_brain_forward.py` | corridor (`sweep_reservoir_corridor`), seed sweep (`sweep_seed_sensitivity`), stress (`stress_long_horizon`) — PRIMARY arm |
| `poc_tph_forward.py` | corridor, stress — PRIMARY arm |
| `poc_quantum_step_forward.py` | corridor target |
| `modal_d3_recurrent_loop.py` | corridor d3 target (documented VARIANT arm) |
| `stitched_native_head.py` | imported by the launcher (legacy diagnostic path only — see §4) |

## 2. LIVE — entry points (consumed by nothing BY DESIGN)
`sweep_reservoir_corridor.py`, `sweep_seed_sensitivity.py`,
`stress_long_horizon.py`, `model_line_summary.py`, `sweep_aggregate.py`,
`sweep_broad_p1.py` / `sweep_heavy.py` / `sweep_ultra.py` / `sweep_deadzone.py`
(the last four are ALSO §3 deferred tooling — they are runnable entry points
whose EXECUTION is deferred per 11.4).

## 3. ORPHANED BY DESIGN (deferred; retained, versioned)
- `sweep_deadzone.py`, `sweep_ultra.py`, `sweep_broad_p1.py`, `sweep_heavy.py`
  — the dead-zone/stability tooling awaiting the 11.4 stress-validation gate.
  Docstring cross-references (not imports) exist among them and the corridor —
  intentional, the corridor args-pattern is the reference (checklist 6.3).
- `sweep_reservoir_gate_b2.py` — legacy sidecar-driven 72-pt grid, superseded
  by the corridor pattern; retained as lineage.
- `sweep_runtime.py` — superseded legacy runner; retained as lineage.
- `sweep_reservoir_corridor.py`'s d3 target — the arm is a DOCUMENTED VARIANT
  (11.7): the code is live, the ARM is deferred-by-decision.

## 4. DORMANT-WITHIN-LIVE (flagged, not deleted)
- `stitched_native_head.py` import inside `modal_d3_recurrent_loop.py`:
  post-pivot the launcher runs the Epoch 2 wide arm; the stitched/BitLinear
  head is reached only through the legacy diagnostic path. Status:
  documented legacy diagnostic (README says the same). No action.

## 5. ORPHANED — one-off forensics / superseded (retained as history)
- `fix_mesh.py`, `inspect.py`, `test_mesh_fix.py` — Sep 18 mesh residual-bug
  forensics; issue resolved and verified (Gate A.1 PASS records).
- `smoke_epoch2_arm.py` — superseded by the corridor `--smoke` path.
- `test_gatea1.py`, `test_reservoir_local.py` — local sanity tests; keep as
  runnable (they exercise the numerical gates without Modal).

## 6. 11.9 BRANCHES (orphan-risk watchlist)
- 11.9.1 small-LLM arm: not started; no orphan surface yet. Contract: any new
  arm file must be consumed by a corridor target within the same change.
- 11.9.2 quasimodal/JEPA readout features: currently disconnected BY DESIGN
  until the 11.6 interface opens; tracked in the LABLAB reading checklist.
- 11.9.3 local hash-locker: research-only; no code until the security model
  note exists (by definition it cannot orphan).

## Verdict
**No accidentally disconnected components found.** Every unreachable node is
classified: deferred tooling (§3), dormant-by-design legacy diagnostic (§4),
one-off forensics kept as history (§5), or not-yet-wired future work (§6).
The 11.9 branches inherit the rule: new arms land together with their corridor
target wiring, so the orphan class stays empty by construction.
