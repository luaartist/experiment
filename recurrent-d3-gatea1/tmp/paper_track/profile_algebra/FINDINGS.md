# FINDINGS — `profile_algebra`

Step 0 + Step 0.5 of the ARC-AGI-3 / automata paper-track workstream.
Status of every claim below is one of **PASS**, **FAIL (falsified)**,
**BLOCKED**, or **OPEN**. Numbers trace to files in `artifacts/`.
Defects found on the way are in `CORRECTIONS.md`.

Terminology note: no group or order is named anywhere in these artifacts. The
library order is derived (`n_profiles`), the radix is swept (13 values), and
the grouping depth is a parameter. That is what allowed the digit hypothesis
to fail.

---

## F1 — The profile map is injective — **PASS**

729 distinct 5-vectors; min pairwise distance `0.03292`; median `3.69985`;
diameter `7.80842`. Every index has a unique identity in the embedding.
`artifacts/s0_fit_20260923_022741Z.json`

---

## F2 — The profile map is a closed-form analytic function — **PASS (coords 0,1) / OPEN (coords 2,3,4)**

The library is not a lookup table. Two of five coordinates are **exact**
single sinusoids of the index, confirmed to machine precision:

| coord | identity | max abs error over all indexes | R² |
|---|---|---|---|
| 0 | `2 * sin(0.021 * d)` | **3.553e-15** | 1.000000000000 |
| 1 | `2 * cos(0.037 * d)` | **1.416e-14** | 1.000000000000 |

Fitted angular frequencies are `21/1000` and `37/1000` exactly.
`artifacts/s0_exactform_20260923_024153Z.json`

The other three are **sums of two to four sinusoids**, jointly reproducing
the table to R² = 0.958–0.99998:

| coord | terms | amplitudes | omegas | final R² |
|---|---|---|---|---|
| 2 | 2 | 1.00889, 0.99962 | 0.033909475, 0.071988979 | 0.99998 |
| 3 | ≥4 | largest 1.10945 | 0.003751, 0.015730, 0.021595, 0.028069 | 0.95727 |
| 4 | 2 | 1.53754, 1.49925 | 0.094106679, 0.047998556 | 0.99998 |

Two structural observations that are *not yet* load-bearing:

- coords 2 and 4 each have a **near-equal-amplitude pair** (≈1.0/1.0 and
  ≈1.5/1.5), the signature of a product of two sinusoids (a beat), which
  would collapse each pair to `2A*sin((w1+w2)d/2)*cos((w1-w2)d/2)`.
- coord 3 is **not closed**. Its dominant term has period `1674.90`, and the
  omega search floor was `0.002` (period 3141), so a longer true term cannot
  be ruled out. Treat coord 3 as unresolved.

Consequence for the paper: the map is evaluable at **any real index**, not
only integers in range. That is the sense in which "the math for every d"
holds — and it is now a number, not a claim.

**Superseded:** an earlier note suggested the frequency ratio
`p0/p1 = 1.76212` was close to `sqrt(pi) = 1.77245` (0.58% off). With the
frequencies closed as exact decimals, that near-match is a coincidence.
Per the bucket discipline it goes to a footnote, not the paper.

---

## F3 — Coords 0 and 1 are linearly redundant — **PASS, action clear**

Both are single pure sinusoids of the index, so each is exactly spanned by
one `(sin, cos)` pair. A linear readout absorbs them into its first basis
functions and gains no structure. **Drop coords 0 and 1 from the feature
vector.** Arm B runs on coords 2, 3, 4 plus the variable
quantum/interaction fields.

---

## F4 — The index algebra and the profile table are disconnected — **FAIL (falsified)**

Two independent falsifications, both pre-registered as success criteria.

### F4a — the shipped coupling kernel is not recoverable from profile geometry

`beta(i,j) = cos^2((pi/2) * |i-j| / (radix-1))` versus
`k(i,j) = cos^2((pi/2) * ||Phi(i)-Phi(j)|| / diameter)`:

- Pearson `r = -0.00177`, Spearman `-0.00256`
- mean abs difference `0.37721`, max abs difference `0.99994`
- profile distance vs index distance: Spearman `0.06429`, Pearson `0.07974`,
  with **132491 of 265356 pairs rank-inverted** (≈ half — coin-flip)
- best squash exponent over {0.25, 0.5, 1, 2, 4, 8}: `r = 0.01954`
- shipped kernel rank 3, profile distance rank 729; unrelated objects

**The "identity-embedding special case" derivation is dead.** Your beta is
positional arithmetic on the index; the profile table carries no positional
geometry. `artifacts/s0_kernel_20260923_022745Z.json`

### F4b — the table is not structured by the index digits

- fixed-depth digit grouping (radix 9, depth 2 — the library's own structure)
  explains `eta² = 0.0000–0.1129` of the coordinates
- permutation null floor is `(G-1)/(n-1)`; median observed/floor ratio
  0.245, and the 8 tests above p95 are all at depth 3
- **contiguity control: 98 of 98 tests matched or beaten. Zero survive.**

The mechanism is now understood and it is not algebra: base-B depth-d digit
grouping equals grouping by `i mod B^d`, which lands contiguously for some
radices and with stride for others. On a smooth curve, contiguous grouping
explains variance for free. `artifacts/s0_contiguity_20260923_023217Z.json`,
`artifacts/s0_null_20260923_023049Z.json`

This is the paper's setup, stated as fact: **the library has an algebra and a
geometry that do not speak to each other.** The bridge is the contribution.

---

# Blockers — must clear before C1 is meaningful

Found by reading the repo, not by running the library. Each one would have
silently corrupted a number in the paper.

## B1 — the reservoir pole is inconsistent across four files — **CLOSED 20260923**

The fading-memory claim is instantiated at a pole `p`. Four different values
are in play:

| source | value | note |
|---|---|---|
| `active_reservoir_params.json` (the runtime sidecar) | `CARRY_BETA: 0.50` | **what is actually loaded** |
| `backups/.../modal_qwen_harness.py` | `CARRY_BETA = 0.35` | labelled production default |
| `backups/.../modal_qwen_harness.py` | `CARRY = 0.92` | labelled *legacy*, kept for compat |
| `file_level_fasification_to_reduction_to_practice.md` | `carry=0.20, leak=0.10, pole p=0.92` | paper-facing text |

`file_level_fasification...md` also states the rest of the sidecar as
`leak=0.10`, while the live sidecar says `LEAK_LAMBDA: 0.35`. The paper text
and the runtime config disagree on two of three parameters.

**CORRECTION 20260923 (CORRECTIONS C-8):** the first version of this section
treated `carry` as if it were the pole. It is not, and that is the same
aliasing error B1 is about. The runtime update

```
driven = mesh_out + carry * x_prev
x_next = (1 - leak) * x_prev + leak * driven
```

gives `p = (1 - leak) + leak * carry`, confirmed independently by the sweep
docstring (`sweep_reservoir_corridor.py:5`) and by the sweep's own per-row
computation (`:131`). Resolved:

| config | carry | leak | pole | in corridor | steps to 5% |
|---|---|---|---|---|---|
| live sidecar | 0.50 | 0.35 | **0.8250** | yes | 15.57 |
| paper text | 0.20 | 0.10 | **0.9200** | yes (upper bound) | 35.93 |
| agent / POC default | 0.35 | 0.35 | 0.7725 | yes (lower bound) | 11.61 |
| epoch2 brain | 0.75 | 0.65 | 0.8375 | yes | 16.89 |
| proposed "fix" (carry=0.92) | 0.92 | 0.10 | **0.9920** | **NO** | 372.97 |

The corridor endpoints fall out of the formula exactly —
`p(0.35,0.35) = 0.7725` and `p(0.20,0.10) = 0.9200`, both to floating-point
identity. That is the independent check that the formula is right.

Two consequences:

- **The live config is inside the corridor.** `p = 0.8250`, i.e. 15.57 steps
  to a 5% threshold. Not the 35.9 steps `p = 0.92` buys, and not the "38"
  steps the planning text states — that number is wrong too (35.93 → 36).
- **The proposed fix is rejected.** Setting `carry = 0.92` yields
  `p = 0.9920`, outside the corridor, and would destroy the property it was
  intended to protect.

Root cause: `(0.50, 0.35)` is the **smoke-test plumbing point**
(`sweep_reservoir_corridor.py:14`). The note reading "closes the verification
gate" meant the smoke test passed; it was then read as the property being
verified at that value.

**Status 20260923 — B1 substantially closed.** Which parameter is `p` is
resolved: `p = (1-leak) + leak*carry`, confirmed by three independent sources
and audited by `pole_audit/b1_pole_audit.py` (artifact
`b1_pole_audit_20260923_033057Z.json`). Every live configuration is inside
the corridor, so **F2 is validly instantiated**: `p = 0.8250` for the sidecar,
`p = 0.7725` for `arc_reservoir_agent.py` (whose tanh makes this a bound on
the Jacobian — the contraction only helps). Context-window numbers are 15.57,
11.61, and 35.93 steps respectively; **none is 38**.

**Alignment decision (20260923, by the author):** the formula is the object,
not any of its outputs. The main text states the formula and the live config
(β=0.50, λ=0.35 → p_eff=0.825, 16-step window); the legacy values
(0.20, 0.10 → 0.92) go to the appendix as the formally-verified reference
point; the agent's in-process defaults (0.35, 0.35 → 0.7725) are recorded
wherever the agent itself is named. **No shared runtime file changes value**
— the sidecar stays at 0.8250 (sweeps rewrite it anyway) and the agent stays
at 0.7725 (it runs verbatim on the testbed). The disagreement was a tuning
choice within the corridor, not a configuration error.

F2 = **PASS, qualified**: T1a is general in p ∈ [0,1); the corridor verifies
spectral-radius tracking on [0.7725, 0.92]; the live config sits inside it.
The `sorry` named `separation_preserved` goes in the paper's
threats-to-validity — empirically supported by springboard 11.8(c), not yet
discharged. **B1 closed**; the paper text, the sidecar, and the harness now
agree on the function even though they instantiate different points of it.

## B2 — the C1 harness variant does not exist — **CLOSED 20260923**

Built and validated:

- `arc_profile_features.py` — shared interface; every numeric constant read
  from `profile_feature_coefficients_v1.json` (B3), `K=39`,
  `PROFILE_DIM=78`, frame `id` chosen by the hand identities (hand err
  2.4e-11 for `id` vs 7.4e-2 for `id_minus_min`; both frames' multi-term
  fit residuals tie at 4.077e-01 — the fit alone cannot pick a frame, which
  is why Step 0 needed the exact literals as the discriminator).
- `s1_build_coefficients.py` — emits the versioned file from the exactform
  and constants artifacts; refuses misaligned field sweeps and mixed frames.
  Active set: coords 2,3,4 + 36 of 54 variable fields (18 dropped: Φ itself
  plus exact duplicates).
- `arc_reservoir_agent.py` — opt-in `prof_dim`/`prof` channel; `W_prof` drawn
  *after* `W_spatial`, so `prof_dim=0` leaves the rng stream untouched and
  the baseline arm is bit-identical to pre-B2 code.
- `arc_batch_runner.py:219` — `--agent reservoir_profile` sets module state
  before `run_game` and writes `profile_provenance.json` (coeff version,
  frame, k, dim) into the batch dir.

Validation: `b2_validate_features.py` → **11/11 PASS** — T3 enforces every
coord's declared `max_abs_err_vs_library` against the live library, T5
baseline bit-identity, T6 pure add-on, T7 channel live (max|dx| = 0.586).
End-to-end smoke: both arms green on ar25, provenance written.

**Instrument note (20260923):** the C1 claim text says “172 feasible tasks”
(Xu & Miikkulainen's NCA training-task funnel), but `arc_batch_runner.py`
measures the 25 ARC-AGI-3 *interactive games* — those are different
instruments, and their NCA paper ships no public code, so the 172-task
harness does not exist in this repo. C1 is therefore running as the
25-game ablation (identical seeds/tasks/harness, one CSV diff). Whether the
172-task version gets built is a separate scope decision, recorded here so
the claim text and the instrument cannot silently drift apart.

## B3 — the profile-feature interface must not hardcode a fit — **CLOSED 20260923**

Coords 0 and 1 are now *exact*, but coords 2, 3, 4 are fitted to R² of
0.99998 / 0.95727 / 0.99998. A fitted coefficient put into a shipped module
becomes an unlabelled approximation.

Resolved: `profile_feature_coefficients_v1.json` (versioned; provenance =
both source artifact paths + library path) carries literal forms for coords
0/1 (`max_abs_err_literal` 3.6e-15 / 1.4e-14) and multi-term fits for
2/3/4 with `max_abs_err_vs_library` recorded per coord. The interface
`arc_profile_features.py` hardcodes **zero numeric constants** — it asserts
the layout against the file — and `b2_validate_features.py` T3 *enforces*
each coord's declared residual against the live library, so a drifted
library or an edited coefficient file fails the gate instead of shipping as
an invisible approximation.

---

# Gates — falsifiable core

| gate | claim | pass condition | status |
|---|---|---|---|
| **C1** | profile features beat the no-profile reservoir baseline (claim text: 172 feasible tasks; instrument: 25-game harness — see instrument note under B2) | `delta acc > 0`, identical seeds/tasks/harness | **FAIL 20260923** — Δ = 0.0 vs 0.0 on a systemic floor; full result under “C1 result” below |
| **C2** | equivariant correction recovers the shipped kernel | Pearson `r ≥ 0.95` on rerun of `s0_kernel_recovery.py`, from baseline `-0.00177` | OPEN |
| **C3** | corrected map re-establishes digit structure | `≥ 1/98` survive the contiguity control, specifically radix 9 depth 2 | OPEN (baseline 0/98) |
| **C4** | three published case studies | `3aa6fb7a` solved at noise=0; `28e73c20` completes; `00d62c1b` still fails | OPEN, gated on C2 and C3 |

Editorial consequence, fixed in advance: if C2 and C3 fail, the paper is C1
plus F1–F4 and is still honest and submittable. If they pass, it is the full
D claim. Either way the submission is decided by two numbers, not by a
deadline.

---

# C1 result — first execution 20260923: FAIL on a systemic floor

Both arms ran clean (25/25 games, EXIT=0, `errors = 0` on both sides):

- baseline `brain_integration_trials/20260923_043615_batch25/aggregates.csv`
- profile `brain_integration_trials/20260923_043401_batch25/aggregates.csv`
  (`profile_provenance.json`: coeff v1, frame `id`, k=39, dim=78)
- diff artifact `artifacts/c1_compare_20260923_044134Z.json`
  (verdict FAIL, RC=1)

| metric | baseline | profile | delta |
|---|---|---|---|
| **levels_completed (primary)** | 0 | 0 | **0** |
| win_levels (game-intrinsic ceiling) | 183 | 183 | 0 |
| success_proxy | 0 | 0 | 0 |
| actions_taken | 1405 | 1410 | +5 |
| errors | 0 | 0 | 0 |
| fatal_signatures | 7 | 6 | −1 |

**Verdict: FAIL.** The pre-registered condition is strict Δ > 0 and the
observed Δ is exactly 0.

**The floor is systemic, not incidental.** `levels_completed = 0` in all six
batch runs the repo has ever produced (20260920_233751, 20260921_001659, and
today's four). No local agent has ever completed a level on this harness at
the default budget. The primary therefore has zero variance in both arms:
these data cannot distinguish "profile features do not help" from "profile
features help in ways a never-non-zero metric cannot see". That is an
instrument failure sitting on top of the gate failure, and the two must not
be conflated: no evidence of effect ≠ evidence of no effect.

**The channel is causally live** — this is not a wiring bug. Identical game
sets, but trajectories diverge: the +5 actions decomposes exactly (bp35
32→30, sc25 53→60), and sc25 is the substantive story — under the profile
arm it **survives to the full 60-action budget instead of GAME_OVER at 53**
(fatal_signatures 7→6, escape 1→6), verified row-by-row. Per-game
escape/orphan counts, mean_phase_velocity and mean_agency_surprise all
shift; surprise rises on every game from a baseline spread of 0.37–1.37 to
a tight profile band 1.66–1.87.

**Anomalies held open before any rerun:**
- **A1** — profile sb26 `mean_spectral_radius = 58.41` vs baseline 1.48;
  every other game stays ~1.0–1.9. One-game numerical outlier under the
  profile channel; must be explained before trusting dynamics metrics.
- **A2** — `mean_agency_surprise` shifts uniformly upward on all 25 games.
  Direction uninterpreted: worse self-model vs changed normalization are
  both live hypotheses; check the metric's semantics before calling it harm.
- **A3** (closed, benign) — column order differs between the two files
  because the writer builds `fieldnames` from a set comprehension
  (`PYTHONHASHSEED`-dependent per process); `csv.DictWriter` aligns by key,
  so no data misalignment exists. Verified: both files' mtimes predate all
  analysis, and the actions arithmetic closes exactly (−2 + 7 = +5).

**The fork, to be decided by the author before any rerun:**
1. *Letter of the pre-registration* — “If Δacc ≤ 0, Arm B fails and drops
   from the paper.” Applied strictly: Arm B drops.
2. *Instrument-failure reading* — the primary was never non-zero for any arm
   ever run, so the gate never had discriminative power. Re-instrument and
   pre-register C1-v2's primary **before** the next run (e.g. survival /
   progress-per-budget at higher `--baseline-fraction`, or an explicit
   level-progress proxy), keeping this FAIL on the record either way.

Choosing (2) after seeing a FAIL is post-hoc *unless* the new gate is frozen
first. The FAIL above stands as written regardless of which fork is taken.

---

# Artifact index

| file | produced by | what it settles |
|---|---|---|
| `s0_fit_20260923_022741Z.json` | `s0_fit_profile_algebra.py` | F1; radix sweep; smooth-but-scrambled embedding |
| `s0_constants_20260923_023003Z.json/.md` | `s0_constant_sweep.py` | 0 constant of 54 field paths (corrected) |
| `s0_kernel_20260923_022745Z.json/.md` | `s0_kernel_recovery.py` | F4a, kernel not recoverable |
| `s0_refine_20260923_023003Z.json` | `s0_refine.py` | harmonic fits, digit eta² (pre-control) |
| `s0_null_20260923_023049Z.json` | `s0_null_baseline.py` | permutation null; 8/98 (later killed) |
| `s0_contiguity_20260923_023217Z.json` | `s0_contiguity_control.py` | F4b, 0/98 survive |
| `s0_exactform_20260923_024153Z.json` | `s0_exact_form.py` | F2, exact closed form for coords 0,1 |
| `profile_feature_coefficients_v1.json` | `s1_build_coefficients.py` | B3, the frozen feature contract (frame `id`, k=39, dim=78) |
| `c1_compare_20260923_044134Z.json` | `c1_compare.py` | C1 verdict: FAIL, Δ=0.0 on systemic floor |

Run all of them: `bash run_all.sh`

## C1-v2 three-way (2026-09-23, artifact c1v2_compare_20260923_083648Z.json)

Launch: tmp/c1v2_run_all.sh, arms sequential after prereg commits 7e9acde -> 208235b -> 16e6083 pushed. Batches: null 20260923_082352, baseline 20260923_082451, profile 20260923_082603. Smoke batch 20260923_064244 excluded per prereg.

Fairness: identical 25-game sets, zero errors all arms, identical per-game steps_budget (34270 total per arm, exact match to prereg arithmetic). Profile provenance present.

PRIMARY GATE (frozen): mean profile (8.4835) greater than mean baseline (11.2977) = false -> FAIL. Delta = -2.8142 (strict greater-than required). Means: null 12.1634 / baseline 11.2977 / profile 8.4835. The null column ranks highest: under GAME_OVER-dominated runs the primary metric currently scores random above both reservoir arms. Recorded as-is; no metric change post-hoc (firewall).

SECONDARY (escape_count, Wilcoxon profile over baseline): statistic 237.5, p = 0.0001547276944083094, gate condition met (pass). Direction profile greater than baseline, consistent with the A3 escape-as-satisfied reading. A2 (mean_agency_surprise direction) stays open and uninterpreted.

States across 75 games: GAME_OVER 24 null / 23 baseline / 22 profile; NOT_FINISHED 1 / 2 / 3; levels completed 0 everywhere (all three arms, 2x budget). Budget was not the binding constraint: only 1 / 2 / 3 of 25 games per arm exhausted budget; arms used 3384 / 3651 / 3820 of 34270 actions (about 10 percent). The prereg-amendment expectation that 2x budget lifts the levels floor is falsified: the GAME_OVER wall persists at roughly the v1 rate (22-24 of 25).

Observations for next work (not gate changes): (1) GAME_OVER termination, not budget, caps every arm - diagnose the termination cause before any budget-only rerun. (2) Null above both reservoir arms on the primary puts metric validity for policy discrimination in question for the methods section; the frozen C1 verdict stands, any metric redesign belongs to a new prereg. (3) Offline packet router (tmp/paper_track/offline_packet_router.py) proven 9 of 9 same session: prefix address lookup (6-hex prefix to index, full hash as proof), byte-detect new-version address, multi-packet slice, exploit-before-explore, Kubo never contacted.
