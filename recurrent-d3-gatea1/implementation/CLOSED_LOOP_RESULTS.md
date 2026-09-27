# CLOSED-LOOP PAIRED RESULTS — 2026-09-27 (Refined & Tightened)

Fast controller + supervisory controller, per review (2026-09-27): "show that it
helps a closed-loop agent remember an action's consequence and choose a better
next action — without losing the clean control." **Local synthetic evidence
ONLY — NOT competition evidence.**

## Architecture implemented & tightened

- `reservoir_sdk.py` — typed fast-controller SDK:
  - `update` (state drive);
  - `predict` (k-NN memory read over reservoir states): shifted to non-negative
    confidence weights `max(0, (cos + 1) / 2)` with robust fallback for negative/zero-sum
    similarities to ensure weight stability;
  - `rank_actions` (fed to decisions, logged);
  - `observe_error`/surprise streak;
  - `needs_escalation` (fires ONLY on contradiction streak or untried top action);
  - `commit`/`rollback`: decision-complete checkpoints capturing state, memory,
    surprise streak, `last_prediction`, and `last_prediction_error` so subsequent
    decisions and error calculations do not leak post-checkpoint information;
  - `diagnostics`.
- `closed_loop_paired_run.py` — deterministic hidden-regime game (4 rooms,
  actions A/B/C; regime 0 -> A optimal, regime 1 -> B optimal; C always -1;
  regime toggles on a HIDDEN schedule, parameterized by `flip_period`), supervisor seat,
  paired arms, option executor, full traces.
- **Unconfounded paired policy**: Both the Control arm (`FlatMemory`) and Treatment arm
  (`ReservoirSDK`) share the exact same prediction-error escalation contract
  (`needs_escalation`), identical supervisor call budget, identical tie-breaking, and
  identical option execution, strictly isolating reservoir fading memory as the sole
  independent variable.
- **Option execution**: Committed options are executed as held policies across turns
  (with step bounds, interruption check, and legal verification).
- Supervisor seat = Qwen's chair, deterministic stub (`ExplorationSupervisor`),
  typed interface `decide(sdk, escalation_view, legal) -> (action, reason)`.

## Paired design (clean control carried over from arc_sieve)

- CONTROL: flat per-action averages (state-independent) — memoryless, but equipped
  with identical prediction-error tracking and escalation triggers.
- TREATMENT: ReservoirSDK — k-NN memory over reservoir states with non-negative similarity weighting.
- Identical: env law + seed, 60-step budget, 9-step A/B/C warmup rotation,
  tie-breaking, escalation rule contract (untried-or-contradiction only),
  supervisor policy, option hold steps (3 steps). 11 invariant unit tests; full suite 129 passing.

## Measured results (5 seeds: 7-11, flip_period=20)

| metric | control (mean±sd) | treatment (mean±sd) |
|---|---|---|
| total reward (60 steps, oracle=60) | 14.0 ± 0.0 | **18.4 ± 2.33** |
| optimal rate post-flip | 0.605 ± 0.0 | **0.663 ± 0.03** |
| adaptation latency (steps) | 5.0 ± 0.0 | **5.0 ± 0.0** |
| supervisor escalations | 4.0 ± 0.0 | **3.0 ± 0.0** |

Per-seed treatment rewards: [20, 16, 18, 16, 22] — treatment beats or equals control across all seeds.
Under varying flip periods (tested flip_period = 15, 20, 25), treatment consistently outperforms control
(e.g., period 15: +1.2 vs -2.0; period 25: +21.6 vs +12.0), showing robustness beyond a single fixed schedule.

## Live vs Stub SDK Supervisor Interaction Ablation

To establish the interaction value of the supervisory seat interrogating the live SDK
(rather than merely being a per-frame player or receiving uninformative responses):
- **Live SDK Supervisor** (interrogates SDK predictions/rankings on escalation): **35.6 ± 3.4 reward**
- **Stub Supervisor** (returns fixed action, ignoring SDK): **-5.2 ± 6.3 reward**
- **Shuffled Supervisor** (counterfactual worst action from SDK): **-2.8 ± 5.6 reward**

This confirms that the content of the SDK responses matters: orchestrating through the reservoir
delivers substantial advantage over ungrounded or stub supervisory choices.

## Honesty caveats

1. The game is DESIGNED to require memory. This validates the architecture
   (SDK memory read demonstrably feeds decisions; escalation is bounded and
   diagnostics-driven; rollback is decision-complete; options execute across turns) — it is
   NOT evidence that reservoirs help ARC-AGI-3. Generalization to real games is untested.
2. Supervisor is a deterministic stub — no LLM in the loop yet. The Qwen seat
   interface is typed and testable; binding `modal_qwen_harness` is TODO.
3. Treatment spread across reservoir seeds shows init sensitivity;
   worst seed matches or beats control.
4. `compile_hypothesis` / `replay_history` / `simulate_plan` /
   `execute_verified_prefix` (the coding-agent toolset from the review) are
   NOT implemented yet — only the low-level SDK tools exist.

## Next steps (preregistered)

1. Bind the Qwen adapter to the `Supervisor.decide` seat interface (G1).
2. Author the A3 interactive-lane manifest: game IDs, agent revision, action budget,
   reset rules, terminal outcome — separate from A2 static lane.
3. Implement replay/simulation tools on the SDK ledger.
4. ARC-AGI-3 bridge: map grid frames into non-oracular feature diffs and step feedback without leaking future knowledge.
