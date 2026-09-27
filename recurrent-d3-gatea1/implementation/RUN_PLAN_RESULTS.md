# RUN PLAN RESULTS — 2026-09-27

Per `checklist.md` + `experiments.md` + `competition_policy` (full-corpus Modal only).
Local runs below are **debugging, NOT competition evidence**.

## Level 0 — unit tests (local)
- Command: `cd implementation && python3 -m pytest tests/ -q`
- Prior full run: **111 passed** (65s).
- Session re-run (subset): `test_arc_phase1 + test_arc_search + test_arc_reservoir_ranker + test_brain_paper_monitor` → **12 passed**.
- Go: `go build` clean, `bin/orchestrator` 8.5MB, `go vet` no findings (binary verified).

## Level 1 — go_gate baseline entry point (local smoke)
- Binary `/tmp/gate_smoke_bin` on port 8471, audit `/tmp/gate_plan_audit.jsonl`.
- `GET /health` → `status: online, regulator_state: false, total_ticks: 0, trip_count: 0`.
- `POST /v1/tick` (plan-smoke, step_loss 0.05) → `current_flux: 6.5, regulator_halt: false`.
- Audit JSONL: 1 entry, SHA256 hash recorded, `vliw_slots_cnt: 0`.
- Verdict: **PASS** — single baseline entry point live, insulation + hashing work.

## Level 2 — quant smoke (local, host-agnostic core)
- Command: `python3 -m quant_core.run --node model-001 --points ../729_FLAVOR_MATHEMATICAL_PROFILES/complete_evolution/evolution_data.json --out /tmp/quant_smoke_plan --max-points 22`
- Result: `points_processed: 20, round_trip_error_max: 1.1e-16, distinct_syndromes: 12, total_input_bytes: 640, total_quantum_bytes: 1280`.
- Verdict: **PASS** — deterministic, host-agnostic (same core Modal + Kaggle adapters call).

## Level 3 — synthetic ARC fixture (LOCAL DEBUG ONLY)
- 4 synthetic recolor tasks (syn-a/b/c/id), `SearchConfig(max_depth=1, max_nodes=512)`, `ReservoirConfig(size=64, seed=7)`.
- Results:
  - syn-a: solved=True nodes=31 win=recolor([1,2]) ranker_top1_hit=True baselines_solved=7
  - syn-b: solved=True nodes=51 win=recolor([3,4]) ranker_top1_hit=True baselines_solved=7
  - syn-c: solved=True nodes=71 win=recolor([5,6]) ranker_top1_hit=True baselines_solved=7
  - syn-id: solved=True nodes=1 win=(empty) ranker_top1_hit=True baselines_solved=7
- ⚠️ HONESTY CAVEATS (do not omit):
  1. `ranker_top1_hit=True` is **in-sample re-ranking** (fit + scored on same candidate list). NOT generalization. Per checklist, ranker must train on disjoint families.
  2. `baselines_solved=7` because the color_map baseline infers the global map — expected on recolor toys, not a solver result.
  3. Node counts grow with color index (31/51/71) — search enumerates filter_color/recolor pools in order; reservoir did NOT reorder search here (ranker applied post-hoc).
  4. **Missing vs experiments.md**: arms 2-vs-3 with identical budgets + frozen families + held-out split NOT yet run. `arc_sieve` (ranker ordering → verifier → pruning) is still `todo` in registry.
- Verdict: **DEBUG PASS, EVIDENCE VALUE ZERO** — harness ends connect; no claim beyond that.

## Level 4 — Modal full-corpus competition runs (TODO)
- `adapters/modal_app.py` dry-run only until VOL_DATA_NAME/VOL_MODEL_NAME/GPU configured.
- Required: corpus_manifest.json, model_manifest.json, kaggle_submission.json (none exist yet).
- Kaggle mirror `adapters/kaggle_entry.py` offline-clean, untested end-to-end.

## Next runs (in order)
1. Implement `arc_sieve` minimal: search → reservoir trace → ranker order → verifier, log nodes-saved vs no-reservoir arm on frozen synthetic families.
2. Freeze family manifests + seeds (A2/A3) before any held-out number.
3. Configure Modal volumes → dry-run → full-corpus run → manifests.
4. Update track_registry.json statuses only with artifact paths as evidence.
