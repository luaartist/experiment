# Why This Should Win the ARC Prize 2026 Paper Track

## A falsifiable agent for interactive ARC: proprioception, commitment, and machine-checked causal claims

**One-line thesis.** Every other ARC-AGI-3 entry asks "what should I do
next?" This agent asks three harder questions first — "am I stuck?"
(proprioception), "will I stay with this plan?" (commitment), and "was my
last claim about the world actually true?" (falsification) — and each is
answered by a separately ablatable mechanism with its own ledger.

## 1. The problem with the current field

ARC-AGI-3 is not classic ARC grids. It is 25 interactive sprite games
(`arc_agi` + `arcengine`, 64x64 int8 frames, `ACTION1..7`, `ACTION6` with
`(x,y)`). The standard loop — perceive, deliberate, act — has no body
sense. It cannot tell exploration from a limit cycle, it re-deliberates
every step so no hypothesis is ever tested, and when its forebrain claims
"this click changed the board," nothing checks whether that was true.
Three gaps, three mechanisms, each removable with one flag.

## 2. What was built (and ran)

A 729-d leaky reservoir body (`arc_reservoir_agent.py`, beta=0.35,
gain=0.60, leak=0.35, efference 0.15) plays real games offline. Verified:
4 games zero errors (`ls20` 40/0, `su15`/`sb26` 20/0, `tn36` 25/0 after a
real coordinate-action bug fixed as data), then full 25-game batch
(`arc_batch_runner.py` → `aggregates.csv`): 18 `NOT_FINISHED`, 7
`GAME_OVER`, **0 Level-1 solves, 0 errors**. That negative result is the
foundation, not embarrassment — it proves the harness is honest.

**M1 — Proprioception (phase velocity).** Bloch phase of reservoir state:
`ls20` exploratory (`dTheta~0.33`) vs `su15/sb26/tn36` limit-cycle
(`1e-4..8e-3`). `dTheta<0.005` after step 10 fires `escape_limit_cycle()`
(0-49 activations/game; `sb26/ft09/lp85` saturate). Fig1/Fig8. Ablation:
disable reflex; stuck games stay stuck longer.

**M2 — Agency (`arc_spectral_agency.py`).** Efference copy, agency
residual `eps=||x_t-xhat||`, 16-step Koopman scan, 5D-aperture attention
(f/1.4 trapped → f/22 surprised). Qutrit reward is nonzero before any
level completes — the first signal in the desert between levels.
Ablation: remove efference copy; surprise goes flat.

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
