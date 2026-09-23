# C1-v2 pre-registration — FROZEN BEFORE ANY NEW RUN

This file's git commit is the timestamp proof that the metric, gate, and
budget below were fixed **before** the C1-v2 runs existed. HARKing firewall,
per author decision of 20260923. After the first C1-v2 run is launched,
changes to this file require a new commit that quotes the old text; results
never land here — results land in `profile_algebra/FINDINGS.md`.

## Why v2 exists (v1 on record, unchanged)

- **C1-v1: FAIL 20260923.** Δ = 0.0 vs 0.0 on `levels_completed`
  (strict `> 0` required). Artifact:
  `profile_algebra/artifacts/c1_compare_20260923_044134Z.json`;
  full record: `profile_algebra/FINDINGS.md`, section “C1 result”.
- **The floor is structural, not behavioural.** The runner's own docstring
  (`arc_batch_runner.py`): *“Each game's action budget is sized from its own
  human baseline in metadata.json (--steps-from-baseline, on by default):
  humans need 171..1843 actions per game, so a flat 60-step run cannot leave
  level 1.”* `levels_completed = 0` in all six batches ever run because
  60 steps is a fraction of one level for every game — for a random agent,
  a null agent, the reservoir, or an LLM alike. Author diagnosis: Fork 1
  (“null completes levels → reservoir uniquely stuck”) does not stand; the
  null run below validates the floor mechanistically for the methods
  section but is **not** the fork decision.

## Frozen design

- **Arms:** `reservoir` (baseline) vs `reservoir_profile` (treatment);
  identical games, identical order (sorted `ENV_DIR`), identical reservoir
  seed (42; `W_prof` drawn after `W_spatial`, so the baseline arm is
  bit-identical to v1 — validated by T5).
- **Instrument change:** the only code change permitted before these runs
  is the addition of `--agent null` (random valid actions, per-game stable
  seed `crc32(game_name) % 2**32` — Python's `hash()` is process-salted and
  is therefore not used). The reservoir code paths stay bit-identical to v1.
- **Budget:** `--no-steps-from-baseline --steps 60` — flat 60, the same
  budget as v1, so **the metric is the only thing that changes** between v1
  and v2. The full-completion budget (human baseline 171..1843 actions,
  reachable via `--steps-from-baseline` / `--baseline-fraction`) is recorded
  here as future arm **C1-full** and is out of scope for v2.
- **Games:** the same 25 public ARC-AGI-3 games.

## Primary metric (frozen)

**`qutrit_total_reward`** — continuous; observed range 2.8–7.1 across both
v1 arms at flat 60; semantically meaningful at sub-level timescales (reward
signal accumulated even when no level completes). Non-degenerate exactly
where `levels_completed`, `win_levels`, `success_proxy`, and `total_reward`
are floored at zero.

## Gate (frozen)

**PASS iff mean(`qutrit_total_reward` | reservoir_profile, 25 games) >
mean(`qutrit_total_reward` | reservoir, 25 games).**
Strict inequality, matching v1's `Δ > 0` form. Deterministic runs; one
paired comparison over 25 games; no seed ensemble, no re-runs, no metric
switching after the fact.

## Secondary / descriptive (frozen)

- **`escape_count`** — supporting metric; if used as a gate anywhere it is
  only via **Wilcoxon signed-rank p < 0.05** over the 25 paired games.
- Descriptive only, never gating: `sieve_count`, `orphan_count`,
  `mean_agency_surprise` (surprise's uniform upward shift under the profile
  channel remains anomaly A2, open, direction uninterpreted).

## Candidate-metric survey (basis for the choices above, from v1 runs)

| metric | observed range | type | role |
|---|---|---|---|
| `qutrit_total_reward` | 2.8–7.1 | continuous | **primary** |
| `escape_count` | varies | count | secondary (Wilcoxon p<0.05) |
| `mean_agency_surprise` | varies | continuous | descriptive (A2 open) |
| `sieve_count` | varies | count | descriptive |
| `orphan_count` | varies | count | descriptive |
| `levels_completed`, `win_levels`, `success_proxy`, `total_reward` | 0 everywhere | floored | excluded by construction |

## Three-way instrument check (reported, not gating)

A `null` (random-action) batch runs alongside both arms at the same budget.
Expected per the docstring: `levels_completed = 0` everywhere, confirming
the v1 floor was budget, not agent quality. The null column enters the
paper's methods table (null / reservoir / reservoir_profile); it never
enters the gate.

## Out of scope

C2, C3, C4 (Arm A, Φ′) are independent of this pre-registration. Xu &
Miikkulainen (23/172 = 13.37%) remains reference-only.