# C1-v2 termination forensics — why games die at ~10% of budget

Date: 2026-09-23. Status: **post-gate diagnostic record** (C1-v2 gate FAIL is
committed separately in `profile_algebra/artifacts/c1v2_compare_20260923_083648Z.json`).
Data: three committed arms `20260923_082352` (null), `_082451` (reservoir),
`_082603` (profile), 25 games each, budgets verified 34,270/arm (H5 dead).

## 1. Outcome counts (aggregates.csv, all 75 games)

| arm | GAME_OVER | NOT_FINISHED (budget exhausted) |
|---|---|---|
| null | 24 | 1 (ft09) |
| reservoir | 23 | 2 (ft09, lp85) |
| profile | 22 | 3 (ft09, lp85, sb26) |

levels_completed = 0 everywhere; primary means: null 12.1634 >
reservoir 11.2977 > profile 8.4835 → frozen gate
`mean(profile) > mean(baseline)` **FAIL** (Δ −2.8142).

## 2. Environment kill paths (read from source, not inferred)

- `arcengine/base_game.py` `lose()` (`@final`, line 301): sets
  `GameState.GAME_OVER` — **takes no reason argument** (permanent
  blind spot without patching site-packages).
- Kill conditions live in per-game `step()` under the live `ENV_DIR =
  /home/ai-conceptions/workspace/kaggle_arc_agi3/environment_files`.
  Proven example — `cd82/fb555c5d/cd82.py:608-611`:
  `def step(self): ... pioabixlyc(self.iewrsdwok - self._action_count);
  if self._action_count >= self.iewrsdwok: self.lose()` — an
  **environment-side action deadline** on the obfuscated per-game limit
  (`iewrsdwok`), checked every step; `_action_count` increments at
  `base_game.py:279`. `ft09/0d8bbf25/ft09.py:2410` is ft09's single
  lose site. (Earlier draft cited `games/bombcase.py:70` and a
  "runs out of retries" branch — **retracted**: neither exists in the
  live env or arcengine.)
- **No retries/attempt mechanism exists in the env or engine**:
  zero-hit grep for `retr*|attempt*` across all 25 live game files;
  `attempt_number`: zero hits in `base_game.py`; arcengine-wide `attempt`
  = 2 hits, both sprite-move **docstrings** (lines 344/369), not a
  mechanism. Only `_action_count` exists.
- `handle_reset` (base_game:305): `_action_count == 0` or WIN →
  `full_reset()` (zeroes `_action_count` at **line 321**; re-verified
  2026-09-23 — an earlier draft said 315, wrong); else `level_reset()`
  (does **not** zero `_action_count`; re-verified — lines 326-330
  touch levels/state only). An env branch at **line 311**
  (`ONLY_RESET_LEVELS == "true"`, non-WIN) forces `level_reset()`
  unconditionally — **inert in the v2 arms** (the launcher never sets
  that variable).
- Our `resets_used` never observes any of this (0 for all 75 games);
  `board_changes_current_level` has **no writer anywhere in the local
  agent** (runner reads `.get(..., 0)` → permanently 0). Both CSV columns
  are dead instrumentation, not measured zeros.

## 3. Hypothesis verdicts (user's H-list + forensic probes)

| H | Verdict | Evidence |
|---|---|---|
| H5 budget miscalc | **DEAD** | per-game budget prints correct (748×2.0=1496 …), no "RHae disabled" marker, budget sums 34,270/arm, no step-60 spike (min termination 30) |
| H1 invalid action at step 1–5 | **DEAD** | min termination step = 30 |
| H4 API errors | **DEAD** | `errors: []` in all 75 trial logs |
| H2 stuck-loop KILLS | **REFUTED (inverted)** | stuck/park is the *survival* lane — see §4 |
| H3 retry exhaustion | **REFUTED (source-level)** | zero `retr*`/`attempt*` hits across all 25 live game files — the mechanism does not exist |
| **H6 env action deadline (NEW)** | **PRIME for the 15 identical-count games** | `cd82.py:610-611`: `_action_count >= iewrsdwok → lose()`; a deterministic per-game counter kill explains cross-arm bit-identical `actions_taken` exactly |
| H1-late (valid multi-set → eventually bad pick) | **PLAUSIBLE (same fix family as hazard games)** | multi-`lose()`-site games — su15 ×3 (su15.py:1069/1071/1081), bp35 ×5 (bp35.py:4091/4168/4187/4237/4478), `grep -rn`-verified — can kill before the deadline; candidates for the 10 policy-dependent games; see §4 |

## 4. The two structural discoveries

**4a. Survival = singleton park.** The six NOT_FINISHED rows end with
60 consecutive identical actions (tail entropy ≈ 0), and — decisively —
`ft09` **full-sequence** entropy is 0.0 over all 416 steps for *all three
policies including the iid random null arm* (`1/8^416`-impossible ⇒ the
env's `available_actions` collapsed to a singleton, `ACTION6`). Tail rows:
`reward 0.0`, `state NOT_FINISHED`, `is_periodic_attractor 0`. Parked
games never die because there is nothing to get wrong — **refined under
H6**: a `count >= limit` kill fires regardless of policy, so in-budget
survival of all six parked rows implies their per-game deadline exceeds
our 2× budget (`ft09` limit > 416). The "nothing to get wrong" phrasing
is retired in favour of the deadline math.

**4b. Death = engaged multi-choice play.** GAME_OVER tails are *diverse*:
run@last median 3 (40/69 have run < 4), tail entropy median 1.54 (max
2.77), last action spread ACTION1–6 (e.g. reservoir cd82 dies at step 99
amid `ACTION6, ACTION2, ACTION2 → GAME_OVER`). Separation test
`GO_max=60 / NF_min=5 → OVERLAP` — the earlier card-window run-lengths
(`STOP×8`, `LEFT×20`) came from `semantic_cards.recent_actions` (short
commit windows, reservoir/profile only) and do not describe executed-tail
behavior; both records are reconcilable (full-seq vs tail-60 vs card
window) and are recorded here so neither is re-quoted out of context.

Cross-arm: 15/25 games have bit-identical `actions_taken` across all three
arms, and the positive controls (`ft09`×3, `lp85`×2, `sb26`) are
env-scheduled identically → termination is largely **environment-structured,
not policy-structured** for the parked subset; the other 10 games are
policy-dependent.

## 5. What follows for the fix (evidence-graded)

1. **The proposed stuck-loop escape hatch, as specified, is
   counter-indicated by this data:** park-on-repeat is the survival lane;
   forcing diversity out of a singleton valid set either no-ops (if sampled
   from `available_actions`) or injects invalid actions (if sampled
   blindly) → potentially *more* deaths, not fewer.
2. **Instrument first (C1-v3 = diagnostics-only run):** add per-step
   `valid_count = len(fd.available_actions)`, board-hash delta (revives
   `board_changes_current_level`), the public `fd.full_reset` reset
   observer, and `env._action_count` (private-but-reachable; the
   per-game limit itself is obfuscated and varies per game — infer it
   post-hoc from the death step). Reason strings stay unreachable
   (`lose()` takes none). Logging-only changes, expected to leave every
   action and final_state **bit-identical** to the committed v2 arms
   (determinism already proven across the 0706xx/0823xx re-run pair).
   Any deviation = the instrument perturbed behavior = invalid run.
3. **Then one fix arm (C1-v4), chosen by v3 evidence:** H3-family fix is
   the user's own "switch strategy after K no-progress attempts"; the
   semantic layer (Qwen names the primitive) remains the real solution to
   levels_completed = 0, behind the diagnosis.

## 6. Repro

```bash
python3 tmp/paper_track/c1v2_compare.py <…>   # gate artifact (committed)
# probes: /tmp/probe4b_sep.txt (separation), /tmp/probe5_tail.txt (singleton
# proof + tail rows) — transcripts here survive re-derivation from the three
# committed metrics.csv trees via the scripts quoted in chat 2026-09-23.
```
