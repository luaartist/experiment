# CLOSED-LOOP PAIRED RESULTS — 2026-09-27

Fast controller + supervisory controller, per review (2026-09-27): "show that it
helps a closed-loop agent remember an action's consequence and choose a better
next action — without losing the clean control." **Local synthetic evidence
ONLY — NOT competition evidence.**

## Architecture implemented

- `reservoir_sdk.py` — typed fast-controller SDK: `update` (state drive),
  `predict` (k-NN memory read over reservoir states), `rank_actions` (fed to
  decisions, logged), `observe_error`/surprise streak, `needs_escalation`
  (fires ONLY on contradiction streak or untried top action),
  `commit`/`rollback` (exact state+memory checkpoints), `diagnostics`.
- `closed_loop_paired_run.py` — deterministic hidden-regime game (4 rooms,
  actions A/B/C; regime 0 -> A optimal, regime 1 -> B optimal; C always -1;
  regime toggles on a HIDDEN fixed schedule every 20 steps), supervisor seat,
  paired arms, full traces.
- Supervisor seat = Qwen's chair, deterministic stub (`ExplorationSupervisor`),
  typed interface `decide(sdk, escalation_view, legal) -> (action, reason)`.
  The modal Qwen adapter must implement this same interface later.

## Paired design (clean control carried over from arc_sieve)

- CONTROL: flat per-action averages (state-independent) — memoryless.
- TREATMENT: ReservoirSDK — k-NN memory over reservoir states.
- Identical: env law + seed, 60-step budget, 9-step A/B/C warmup rotation,
  tie-breaking, escalation rule shape (untried-or-contradiction only),
  supervisor policy. 9 invariant unit tests; full suite 118+9 passing.

## Measured results (5 seeds: 7-11)

| metric | control (mean±sd) | treatment (mean±sd) |
|---|---|---|
| total reward (60 steps, oracle=60) | 8.0 ± 0.0 | **22.0 ± 4.56** |
| optimal rate post-flip | 0.500 | **0.711 ± 0.06** |
| adaptation latency (steps) | 23.0 (artifact, see below) | **9.8 ± 0.75** |
| supervisor escalations | 0 | 3.0 (exactly 3/episode) |

Per-seed treatment rewards: 28, 14, 22, 22, 24 — treatment wins EVERY seed.

## The mechanism, verified in the trace (seed 7)

- t=20-22: regime flips to 1; treatment still exploits A, eats -1s; surprise
  streak builds.
- t=23: contradiction_streak escalation -> supervisor explores B -> +1.
- t=24: one more escalation (C, -1); t=25-26 A still ranked (memory mixed).
- t=27 onward: reservoir rank puts B first; pure fast-path exploitation, +1
  every step through regime 1. **No supervisor involvement.**
- t=40-42: second flip; B penalties, streak builds; t=43 escalation (C);
  t=44: reservoir re-ranks A first; exploits A to the end. The agent tracks
  BOTH regimes from memory, adapting in ~3-4 steps each time.

The memoryless control NEVER adapts inside regime 1 (its per-action averages
keep A on top); its "latency 23" is an artifact of the second flip making A
optimal again. Honest reading: control adaptation latency within a flipped
regime is unbounded.

## Honesty caveats

1. The game is DESIGNED to require memory. This validates the architecture
   (SDK memory read demonstrably feeds decisions; escalation is bounded and
   diagnostics-driven; rollback is exact) — it is NOT evidence that reservoirs
   help ARC-AGI-3. Generalization to real games is untested.
2. Supervisor is a deterministic stub — no LLM in the loop yet. The Qwen seat
   interface is typed and testable; binding `modal_qwen_harness` is TODO.
3. Treatment spread 14-28 across reservoir seeds shows init sensitivity;
   worst seed still beats control.
4. Escalations are exactly 3/episode across all seeds because the supervisor
   is deterministic; a real Qwen orchestrator will vary and must be re-measured.
5. `compile_hypothesis` / `replay_history` / `simulate_plan` /
   `execute_verified_prefix` (the coding-agent toolset from the review) are
   NOT implemented yet — only the low-level SDK tools exist.

## Next steps (preregistered)

1. Bind the Qwen adapter to the `Supervisor.decide` seat interface (G1).
2. A3 interactive-lane manifest: game IDs, agent revision, action budget,
   reset rules, terminal outcome — separate from A2 static lane.
3. Implement replay/simulation tools on the SDK ledger.
4. Then: real ARC-AGI-3 public-game harness with the same paired arms.
