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
