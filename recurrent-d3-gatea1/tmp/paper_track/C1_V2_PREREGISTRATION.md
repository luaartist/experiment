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

## AMENDMENT 1 — 2026-09-23, BEFORE the first C1-v2 launch

**Provenance:** this file was frozen at commit `7e9acde` ("…frozen BEFORE
runner edits"). No C1-v2 arm run had started when this amendment was written.
Per the firewall rule above, every superseded passage is quoted verbatim
below in a new commit.

**Smoke-test exclusion:** instrument verification runs exist in
`brain_integration_trials/` around this date (e.g. batch
`20260923_064244_batch25`: compile check + cd82 at 0.05× budget, 9 actions)
— sub-threshold single-game checks of the wiring fix, **excluded from arm
data**. Only the three full 25-game batches launched after this commit are
C1-v2 arms.

### Superseded: Budget bullet (old text, verbatim)

> - **Budget:** `--no-steps-from-baseline --steps 60` — flat 60, the same
>   budget as v1, so **the metric is the only thing that changes** between v1
>   and v2. The full-completion budget (human baseline 171..1843 actions,
>   reachable via `--steps-from-baseline` / `--baseline-fraction`) is recorded
>   here as future arm **C1-full** and is out of scope for v2.

**Replacement (frozen):** budget = **2× that game's own human baseline** —
`--steps-from-baseline --baseline-fraction 2.0 --steps 342` (`--steps` is
the floor; with the minimum baseline at 171 the floor never binds). Totals
**34,270 actions per arm** across the 25 games (= 2 × 17,135 human-sum);
per-game range 342 (cd82) … 3,686 (wa30); ~46 min/arm, ~2.3 h for all
three arms. C1-full is hereby promoted from "future arm" into v2 itself.

**Why (author decision, 2026-09-23):** v1's flat 60 was diagnosed as a
*structural* floor: 60 < 171 (smallest human baseline) in **every**
metadata.json, so `levels_completed = 0` everywhere was forced by budget,
not by agent quality. A gate whose dependent variable is pinned to 0 cannot
discriminate. 2× human gives every arm headroom to full completion while
keeping budgets human-anchored and identical across arms.

### Superseded: Instrument-change bullet (old text, verbatim)

> - **Instrument change:** the only code change permitted before these runs
>   is the addition of `--agent null` (random valid actions, per-game stable
>   seed `crc32(game_name) % 2**32` — Python's `hash()` is process-salted and
>   is therefore not used). The reservoir code paths stay bit-identical to v1.

**Replacement (frozen):** exactly two code changes are permitted before
launch, both now on record: (1) `--agent null` as quoted above — unchanged;
(2) **budget wiring fix** in `arc_batch_runner.py`: the reservoir loop
called `run_game(arc, g, args.steps, …)` — the flat `--steps` — and never
called `_steps_for()`, so `--steps-from-baseline` (documented default-on)
and `--baseline-fraction` were silently ignored for every non-qwen arm.
That is the mechanism by which v1 ran flat 60. The loop now calls
`_steps_for(g, args)` and logs `steps_budget` / `human_baseline_total` per
CSV row. **This change is policy-inert:** reservoir dynamics, action
selection, seeds, telemetry, and scoring are untouched — only the loop's
step budget varies, via flags.

### Superseded: three-way instrument-check expectation (old text, verbatim)

> A `null` (random-action) batch runs alongside both arms at the same budget.
> Expected per the docstring: `levels_completed = 0` everywhere, confirming
> the v1 floor was budget, not agent quality. The null column enters the
> paper's methods table (null / reservoir / reservoir_profile); it never
> enters the gate.

**Replacement (frozen):** the `levels_completed = 0` prediction applied only
under flat 60 — the floor proof is arithmetic (60 < 171 everywhere) and is
already on record from v1; it does not need re-running. At 2× budget the
null arm is now expected to complete **some** levels on easy games (a random
walk given a human-scale budget) — that is its new role: behavioral floor
column of the methods table, still **never entering the gate**.

### Arm-1 invocation resolved

Launch drafts used `--agent qwen --forebrain random --seed 42` for arm 1.
Executed instead: `--agent null`. Reasons: (a) the frozen instrument for the
null column is `--agent null` (argparse help: "C1-v2 floor instrument"),
determinism-validated via crc32 per-game seeds; (b) `modal_qwen_harness.py`
contains **zero** occurrences of `qutrit_total_reward` — the frozen primary
metric — so a qwen-path arm could not join the three-way comparison;
(c) `--forebrain/--seed/--model/--gpu` are qwen-path-only flags. Intents
agree: "null (random forebrain, seeded)" == `--agent null`.

### Frozen launch commands (executed only after this commit is pushed)

```bash
# arm 1 — floor instrument (null / random forebrain, crc32-seeded)
python3 arc_batch_runner.py --steps-from-baseline --baseline-fraction 2.0 \
    --steps 342 --agent null
# arm 2 — reservoir baseline
python3 arc_batch_runner.py --steps-from-baseline --baseline-fraction 2.0 \
    --steps 342 --agent reservoir
# arm 3 — reservoir + frozen neighbor-profile channel
python3 arc_batch_runner.py --steps-from-baseline --baseline-fraction 2.0 \
    --steps 342 --agent reservoir_profile
```

Run strictly in order (1 → 2 → 3), one process at a time; logs
`/tmp/c1v2_arm{1,2,3}.log`, orchestrator `tmp/c1v2_run_all.sh`. No flags
outside this block may be added at launch time. In particular `--seed`,
`--forebrain`, `--model`, `--gpu` are qwen-path-only and are **not** part of
any of these three arms (see Arm-1 resolution above).

### Future arm — C1-brain (Modal): considered here, deferred past this gate

Modal running is part of this program — as the **next** arm, not as arm 1.
Recorded so the sequencing survives review:

- **The frozen primary does not exist on the Modal path.**
  `qutrit_total_reward` is computed only in the local
  `arc_reservoir_agent.run_game` and emitted by the local runner rows;
  `grep -c qutrit_total_reward modal_qwen_harness.py` = 0, and the qwen
  row path emits rhae/deliberations/causal-audit but no qutrit column.
  A Modal batch is therefore blind to *this* gate: it can neither pass
  nor fail it — only a future, separately-frozen gate can host it.
- **Why arm 1 is local `--agent null`, not `--agent qwen --forebrain
  random`.** The qwen branch opens `harness_app.run()` and boots the
  Modal container before the first action is drawn — GPU spin-up for a
  policy that never consults the model — while giving exactly the floor
  the local crc32-seeded null gives for free (determinism
  smoke-verified across processes).
- **What the local three-way proves.** Arms 2/3 hold everything
  constant (seeds, tasks, 2× budgets, harness, telemetry) and vary only
  the frozen profile channel; arm 1 prices the budget floor. One
  variable, one gate. The local arms run the recurrent stack in full
  (reservoir, spectral scanner, band tuner, cognitive bridge); only the
  Qwen forebrain is held out.
- **Sequencing to the full brain.** Once this gate resolves on the
  local arms, the identical per-game budgets re-run as `--agent qwen
  --forebrain qwen` on Modal, exercising the forebrain stack
  (Qwen deliberations plus the time-series / TPH / epoch /
  quantum-mesh components scoped for the brain model). Verdict columns
  for that arm are the ones the qwen row already records —
  `rhae_score`, `levels_completed`, `actions_taken`, causal-audit
  counts — compared at matched budget against these local arms.
  Optional non-gating pre-check, any time: a Modal `--forebrain random
  --seed 42` smoke batch (rhae/levels only).

### Unchanged and re-affirmed

Primary metric `qutrit_total_reward`; gate PASS iff mean(profile arm) >
mean(baseline arm) over the 25 games; identical games/order/seeds; A2 =
open anomaly (explain, do not count, do not report as support); A1 =
must be explained before any dynamics metric is trusted (quiescence scan
still pending, scheduled after launch).

## Frozen design

- **Arms:** `reservoir` (baseline) vs `reservoir_profile` (treatment);
  identical games, identical order (sorted `ENV_DIR`), identical reservoir
  seed (42; `W_prof` drawn after `W_spatial`, so the baseline arm is
  bit-identical to v1 — validated by T5).
- **Instrument change (as amended; old text quoted in AMENDMENT 1):**
  permitted pre-launch code changes are (1) `--agent null` (random valid
  actions, per-game stable seed `crc32(game_name) % 2**32` — Python's
  `hash()` is process-salted and is therefore not used) and (2) the budget
  wiring fix (`arc_batch_runner.py` calls `_steps_for()` instead of the
  flat `args.steps`; policy-inert). Reservoir dynamics, selection, seeds
  and telemetry remain bit-identical to v1.
- **Budget (amended — superseded flat-60 text quoted in AMENDMENT 1):**
  `--steps-from-baseline --baseline-fraction 2.0 --steps 342` — per-game
  budget = 2× that game's human baseline; total **34,270 actions per arm**
  (range 342 cd82 … 3,686 wa30).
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
At 2× budget the null arm is expected to complete some levels on easy games
(random walk, human-scale budget); under the superseded flat-60 budget it
was expected at zero everywhere — old text and rationale quoted in
**AMENDMENT 1**. The null column enters the paper's methods table
(null / reservoir / reservoir_profile); it never enters the gate.

## Out of scope

C2, C3, C4 (Arm A, Φ′) are independent of this pre-registration. Xu &
Miikkulainen (23/172 = 13.37%) remains reference-only.