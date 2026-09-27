# Thesis 01a — Cognitive Bridge Review Notes

This is a review checkpoint, not a claimed complete implementation.

## Added

- `arc_cognitive_bridge.py`
  - deterministic `combinatorial_tree` policy head;
  - optional `llm_qwen` structured prompt generation;
  - event triggers for initial state, limit cycle, orphan entropy, state
    transitions, and level milestones;
  - explicit hypothesis hold budget (17 steps for orphan-directed ACTION6,
    5 steps for exploratory actions).
- `cognitive_bridge_smoke.py` — passes locally.
- `arc_reservoir_agent.py` integration:
  - semantic-card construction;
  - event-driven hypotheses;
  - hold-state action reuse;
  - hypothesis and trigger telemetry fields.
- `arc_batch_runner.py` hypothesis-count aggregate fields.
- `modal_volume_pack.py` includes bridge and smoke sources.

## Known WIP defects intentionally left for review

1. `run_game()` currently needs `start = time.time()` restored before its loop.
   The real ARC smoke reaches the end-of-run calculation and raises
   `NameError: start is not defined`.
2. `semantic_cards` are accumulated but are not yet copied into the returned
   `trial_log.json` result object; `semantic_card_count` is not currently
   emitted either. The hypothesis list is emitted.
3. `hypothesis` is referenced conditionally in metrics using `locals()`;
   replace this with an explicit `active_hypothesis` variable during the next
   review pass.
4. The `llm_qwen` path only builds a structured prompt and falls back unless a
   caller supplies an adapter. No external SDK/API dependency is installed.
5. The bridge is currently `combinatorial_tree` by default; no Level 1 success
   claim is made by this WIP.

The NumPy reservoir, spatial orphan detector, action sieve, and existing fast
fallback remain unchanged in principle. This commit is intended to make the
cognitive-policy seam reviewable without hiding its remaining runtime issues.

## Resolution status (2026-09-21 — agency loop closes the loop)

Defects 1–3 and 5 are now fixed in this commit:

1. `start = time.time()` is initialized immediately inside `run_game()`.
2. `semantic_cards`, `spectral_telemetry`, `mean_agency_surprise`,
   `mean_spectral_radius`, and `qutrit_total_reward` are emitted in
   `trial_log.json`.
3. `bridge.current_plan` replaces the `locals()` hypothesis lookup.
4. (unchanged) `llm_qwen` still routes through an optional adapter; no external
   SDK installed by design — deterministic `combinatorial_tree` remains the
   non-blocking default.
5. Agency residual `agency_surprise` now backs Level-1 verification: an
   effective action is one that reduces orphan score with `agency_surprise`
   bounded by the contractive self-model (marker for future confirmation,
   not a solved claim).

New module `arc_spectral_agency.py` wires:
- **Efference copy** `d_t = W_frame g_t + W_action a_{t-1}` (reservoir `step()`
  gains an `action_id` argument; `EFFERENCE_GAIN = 0.15`).
- **Agency residual** `eps = || x_t - xhat_{t|t-1} ||`.
- **Koopman / DMD spectral scan** (truncated-SVD reduced operator).
- **5D aperture** f-stop attention (1.4 stuck, 22.0 surprised, 5.6 default).

Verified: `py_compile` passes, scanner smoke passes, and real `ls20`/`tn36`
(20 steps, complex ACTION6) run with `errors == []`. `qutrit_total_reward`
is now non-zero on real games (previously the environment supplied zero signal
until a level solved).
