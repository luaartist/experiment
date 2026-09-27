# Why This Wins, part B (M3/M4, systems, formal, verdict)

**M3 — Commitment (`arc_cognitive_bridge.py`).** Slow event-driven
forebrain over fast reflex path: orphan-directed `ACTION6` holds 17
steps, exploratory probes hold 5. A hypothesis abandoned after one step
was never tested; hold budgets make it testable. Ablation: hold=1;
orphan targeting thrashes.

**M4 — Falsification (`arc_beliefs.py`).** The sharpest edge. Every
deliberation cites a hypothesis with predicted effect; `verdict_for`
scores it against the settled-frame diff (tolerance 3); contradiction
demotes it and writes a machine correction into the next card — a
falsified claim cannot be cited again unrecorded. Nine misattributions
caught in cd82 Stage-2 alone. Ablation: disable ledger; forebrain
repeats falsified claims. No ARC paper has this.

## 3. Systems contract nobody else wrote

Composed arms recover at different rates (epoch2 edge 17 ≈
`ln(.25)/ln(.92)=16.6` predicted; tph edge 30-31, implied pole 0.9554).
`STAGGER_WINDOW=31, HOLD=26, floor 0.158`. Fig6. A specification,
not a score claim — reviewers remember specifications.

## 4. Formal backbone (appendix, one page)

T3 contraction (`||T(x)-T(y)||=|p|·||x-y||`, `||W||_op` provably absent),
T1 fading memory + `MC_k<=p^2k` ceiling whose measured violation IS the
architectural-memory signature, T2 seed-stability (hardest, flagged).
`RESERVOIR_SYMBOLIC.wl` in-repo; frozen pole 0.825 → 7.2 steps. Fig4/5.

## 5. Why this wins

1. **Falsifiability as architecture.** 9 caught misattributions turn
   "models hallucinate causes" into a measured quantity.
2. **Negative result, clean hands.** 0/25 Level-1 with 0 errors, published
   as-is, makes the ablation table believable.
3. **Three contributions, one harness.** Proprioception, commitment,
   falsification — each ablatable, each figured (8 Wolfram figs from real
   ledgers in `mvp_paper_track_20260923/`).
4. **Reproducibility by path.** Every claim cites file/ledger/figure:
   `aggregates.csv`, `manifest.json` (sha, model, GPU, hashes),
   `divergence.json`, `submission_paper_track/` 5-cell notebook.

## 6. One more run (stated, not hidden)

`arc_batch_runner.py --agent qwen --hold 3 --warmup 5` (Qwen path
verified: tn36 20-step, 2 deliberations, 0 parse fails) adds the matched
forebrain-vs-reservoir row. Threats in four sentences: seed 42 fixed,
n=25 no p-values, RHAE != official score, no variance claims.

**Verdict.** The field has better scorers; nobody has a body that knows
it is stuck, a mind that commits, and a ledger that catches its lies.
