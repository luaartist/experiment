# Corrections log — `profile_algebra`

Per project Rule 1: defects are recorded, not silently fixed. Each entry is a
bug found in a Step-0 script or an assertion made in planning that the data
contradicted, with the fix and the consequence.

All stamps are UTC. Scripts live beside this file; outputs are in `artifacts/`.

---

## C-1 — absolute tolerance mislabelled variable fields as constant

**Where:** `s0_constant_sweep.py`, first run `20260923_022743Z`.
**Defect:** `is_const = span <= 1e-12 or span <= 1e-9*scale`. The absolute
branch short-circuits for fields whose magnitude is ~1e-39.
**Effect:** `interaction_coefficients/gravitational` and its copy inside
`mathematical_properties.json` were reported CONSTANT. Both are genuinely
variable: `5.84079e-39` at index 729 to `8.67504e-39` at index 1, n=729.
**Fix:** constancy is now a relative test only; the absolute branch is gone.
**Consequence:** the corrected sweep reports **0 constant field paths out of
54**. Every field path carries index-dependent information. An earlier verbal
claim that the boson-similarity block looked constant was also wrong —
photon 5 unique values, weak_boson 3, gluon 6, higgs 7, spread 0.13–0.29.
**Severity:** high — it produced a false "these features carry no signal"
conclusion that would have dropped 5 usable fields from the feature vector.

---

## C-2 — matching pursuit never updated its residual

**Where:** `s0_refine.py`, first run `20260923_022907Z`.
**Defect:** the residual was computed once before the greedy loop and never
recomputed, and the per-round score was a single-column normalised
correlation rather than the 2-column cos/sin block.
**Effect:** every coordinate re-selected the same period at k=2 and k=3
(e.g. `T=[299.0, 299.0, 299.0]`). All k>1 numbers from that run are void.
**Fix:** residual recomputed from the current model each round; selection now
maximises the drop in residual norm from the cos/sin block.
**Consequence:** the corrected fits are what the findings rest on.
**Severity:** high — invalidated half of that report.

---

## C-3 — digit-determinism test was vacuous

**Where:** `s0_refine.py`, first run.
**Defect:** grouping depth was derived from the library size,
`ceil(log(n)/log(B))`, which for every radix tested yields at least one unique
digit tuple per index.
**Effect:** within-group variance was zero by construction, so eta-squared was
**1.000 for every field at every radix** — a test that cannot fail.
**Fix:** depth is now fixed by the caller and each result carries a `vacuous`
flag (`n_groups >= 0.9 * n_indexes`), so near-unique grouping can never be
read as a positive.
**Severity:** high — a false positive for the entire digit hypothesis.

---

## C-4 — permutation null ignored contiguity

**Where:** `s0_null_baseline.py`, run `20260923_023049Z`.
**Defect:** the null permuted values across indices, which destroys
contiguity. Radix-B depth-d digit grouping is identical to grouping by
`i mod B^d`, which lands contiguously for some radices and with stride for
others. On a smooth curve, contiguous grouping explains variance for free.
**Effect:** 8 of 98 tests cleared the p95 null, e.g. coord_0 at radix 7
depth 3 with eta=0.8114 and p=0.000.
**Fix:** `s0_contiguity_control.py` compares each digit eta-squared against a
contiguous-block control of the same group count, over every offset.
**Consequence:** **98 of 98 tests are matched or beaten by the control.
Zero survive.** The 8 "significant" results were group geometry, not
algebra.
**Severity:** high — this was the decisive test and it needed the control.

---

## C-5 — scalar period optimisation trapped in a local minimum

**Where:** `s0_exact_form.py`, first run `20260923_024045Z`.
**Defect:** `minimize_scalar(method="bounded")` was applied to an objective
that is highly multimodal in omega. No grid pass.
**Effect:** it reported `R2 = 3e-5` for coord0, a coordinate that is *exactly*
a single sinusoid. Six of the seven recovered periods in that run were
spurious local minima.
**Fix:** coarse grid pass over omega (step 5e-4) to select the basin, then
bounded refinement inside the basin.
**Consequence:** the exact form of coords 0 and 1 was closed (see FINDINGS).
**Severity:** high — without this the derivation would have been missed.

---

## C-6 — exact-form identity check shifted by one index

**Where:** `s0_exact_form.py`, first run.
**Defect:** candidates were tested against the zero-based offset `n = id-1`
rather than the index `d` itself.
**Effect:** `2*sin(0.021*d)` reported max error `4.200e-02` over the library
— exactly one index step at d=1 — and the identity was wrongly rejected.
**Fix:** test against the 1-based index.
**Consequence:** corrected max errors are `3.553e-15` (coord0) and
`1.416e-14` (coord1). **Both identities are exact to machine precision.**
**Severity:** high — a correct derivation was discarded by an off-by-one.

---

## C-7 — auxiliary profile JSONs carry no index field

**Where:** `s0_refine.py`, first run.
**Defect:** `raw_field()` read `j["flavor_id"]`, which exists only in
`mathematical_properties.json`. `quantum_numbers.json` and
`interaction_coefficients.json` do not have it.
**Effect:** `KeyError: 'flavor_id'`, run aborted.
**Fix:** fall back to the directory name.
**Severity:** low — immediate crash, no silent corruption.

---

## C-8 — the pole was treated as `carry`, and a passed smoke test was read as a verified property

**Where:** FINDINGS.md B1 first draft (the 38 / 4.3 / 2.8 / 1.9 context-window
table); the original `active_reservoir_params.json` note ("closes the
verification gate"); the proposed sidecar fix (`CARRY_BETA = 0.92`).
**Defect:** the context-window table computed `ln(0.05)/ln(carry)` — treating
`carry` as if it were the pole. The runtime update is
`driven = mesh_out + carry*x_prev; x_next = (1-leak)*x_prev + leak*driven`,
so the pole is `p = (1-leak) + leak*carry`. `carry` is an input; `p` is an
output. Confirmed by three independent sources: `modal_d3_recurrent_loop.py`
runtime update, `sweep_reservoir_corridor.py:5` (docstring), and
`sweep_reservoir_corridor.py:131` (the sweep's own per-row computation).
**Effect:** three wrong numbers in one table (live config reported as needing
4.3 steps when it needs 15.57; "38" for p=0.92 when the truth is 35.93), and
a proposed fix that would have set `p(0.92, 0.10) = 0.9920` — **outside the
Wolfram-verified corridor [0.7725, 0.9200]**, destroying the very property it
was meant to protect. Separately, the sidecar note "closes the verification
gate" conflated *the smoke test passed* (`sweep_reservoir_corridor.py:14`,
`--smoke # 1-pt verification at carry=0.50`) with *the property is verified
at this value*.
**Fix:** `pole_audit/b1_pole_audit.py` derives `p` from `(carry, leak)` for
every configuration in the tree and checks each against the corridor; the
FINDINGS table was rewritten with derived poles; the sidecar note now states
the formula, the derived pole (0.8250), and its provenance as a smoke-test
plumbing config, superseding the old note (backup:
`active_reservoir_params.json.bak.20260923_0254Z`).
**Consequence:** the corridor endpoints fall out of the formula exactly —
`p(0.35, 0.35) = 0.7725` and `p(0.20, 0.10) = 0.9200`, both floating-point
identities — which is the independent check that the formula is right. The
live config is **inside** the corridor at `p = 0.8250`, so F2 is validly
instantiated there; the paper text's `(0.20, 0.10)` is exactly the corridor
upper bound. The proposed fix is rejected and recorded as rejected.
**Severity:** high — the "fix" would have silently left the verified regime,
and the original defect was aliasing of a derived quantity, the precise
failure mode `METHOD_TRY_D_BEFORE_THE_NUMBER.md` exists to catch.

---

## C-9 (20260923) — the phantom `errors=7` anomaly was my reconstruction, not the data

**Defect:** during the C1 comparison I reported, from hand-tokenized CSV
rows, that the baseline arm had `errors=1` on all seven GAME_OVER rows
(7 vs 0 between arms) and that profile sc25 was GAME_OVER. Both wrong.
**Verification:** both files' mtimes (00:35:07, 00:36:51) predate every
analysis pass — nothing rewrote them; four independent `csv.DictReader`
reads agree `errors = 0` in both arms; the actions delta closes exactly
(bp35 32→30, sc25 53→60, net +5); sc25's profile row is
`NOT_FINISHED / 60 actions / fatal=0 / escape=6` against baseline
`GAME_OVER / 53 / fatal=1 / escape=1`. The real between-arm difference in
that column family is `fatal_signatures 7→6`, not errors.
Also settled in the same pass: the two aggregates files carry different
column orders — benign. The writer builds `fieldnames` from a **set**
comprehension (`list({k for r in rows for k in r})`), so header order is
`PYTHONHASHSEED`-dependent per process while `csv.DictWriter` aligns values
by key. No misalignment exists.
**Fix:** every C1 number recorded in FINDINGS derives from `DictReader`
reads and the `c1_compare.py` artifact
(`artifacts/c1_compare_20260923_044134Z.json`) only. Hand-tokenization of
CSV rows is hereby not a permitted source for recorded numbers — read
through the script or don't record it.
**Consequence:** none on the gate verdict (C1's FAIL rests on
`levels_completed`, confirmed zero by every method). The anomaly list loses
one phantom entry and gains sc25's real story — survival to budget under
the profile arm.
**Severity:** low on data, high on method — it was a live anomaly claim
about the instrument, produced by the analyst, one message away from
becoming a paper footnote.
