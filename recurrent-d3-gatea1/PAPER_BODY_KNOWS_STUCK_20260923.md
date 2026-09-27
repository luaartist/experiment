# The Body Knows When It Is Stuck

## A falsifiable reservoir agent for ARC-AGI-3: proprioception,
## commitment, and machine-checked causal claims

**Abstract.** We present an embodied agent for ARC-AGI-3 whose novelty is
not a higher score but three perguntas no baseline asks: *am I stuck?*,
*will I stay with this plan?*, and *was my last causal claim true?* A
729-d leaky reservoir body provides proprioception via Bloch phase
velocity; an event-driven cognitive bridge turns reactions into
committed hypotheses with hold budgets; a hypothesis ledger scores every
forebrain claim against settled-frame diffs and retires falsified ones.
Across 25 real games the harness runs clean (18 NOT_FINISHED, 7
GAME_OVER, 0 errors, 0 Level-1 solves — published as-is), escape reflexes
fire 0–49 times per game, and 9 causal misattributions are caught
mechanically. Each mechanism is one-flag ablatable. Eight figures,
rendered in Wolfram from real ledgers, make the system human-reviewable.
# PAPER V2 Section 2: the field has no body sense

ARC-AGI-3 is 25 interactive sprite games (`arc_agi` + `arcengine`,
64x64 int8 frames, `ACTION1..7`, `ACTION6` carrying `(x,y)`). The
standard perceive-deliberate-act loop re-plans every step: no hypothesis
is ever held long enough to be tested, no signal distinguishes
exploration from limit-cycle trapping, and no check verifies whether a
claimed board change actually happened. Score-chasing papers report wins;
none reports the floor with an honest harness. Our contribution is the
floor plus the ladder: a body that feels stuck (M1), a mind that commits
(M3), and a ledger that catches lies (M4), with agency residual (M2) as
the reward signal that exists before any level completes.
# PAPER V2 Section 3: four mechanisms, four ledgers

**M1 proprioception.** `dTheta=|theta_t-theta_{t-1}|`, Bloch phase of the
729-d state. `ls20 ~0.33` exploratory; `su15/sb26/tn36 1e-4..8e-3`
limit-cycle. `escape_limit_cycle()` fires orthogonal probes at
`dTheta<0.005` past step 10 (batch25 range 0..49; sp80=0 then GAME_OVER
at 5). Richer 4-game: orphans 18/7/8/18, escapes 0/8/9/2. Fig1, Fig8.

**M2 agency.** Efference copy `d_t=W_frame g_t + W_action a_{t-1}`
(gain 0.15), residual `eps=||x_t-xhat||`, 16-step truncated-SVD Koopman
scan (periodic vs dead-zone vs navigation), 5D aperture f/1.4-5.6-22.0.
Qutrit reward nonzero pre-level — first desert signal. ls20/tn36 20-step
runs errors empty, qutrit positive.

**M3 commitment.** `ArcCognitiveBridge`: orphan ACTION6 holds 17 steps,
exploratory holds 5; triggers initial/milestone/limit_cycle/
state_transition/orphan_entropy. Qwen forebrain verified on tn36
(2 deliberations, 0 parse fails, center-click hypothesis with 17-hold).

**M4 falsification.** `HypothesisLedger.propose/verify/cite` +
`verdict_for` (tolerance 3) + `observed_delta` with click-distance data.
Contradiction retires the hypothesis and emits a machine correction.
9 flags in cd82 Stage 2. `trials/manifest.json` pins sha, model, GPU,
prompt and key-file hashes.
# PAPER V2 Section 4: contract, formal page, verdict

**Systems contract.** Epoch2 edge recovers in 17 steps
(=ln(.25)/ln(.92)=16.6 predicted); tph edge needs 30-31 (implied pole
0.9554). Composed readout during k+17..k+31 mixes recovery stages:
STAGGER_WINDOW=31, HOLD=26, trough floor 0.158, per-arm normalization.
Fig6. VLIW hazard framing; 11.8c floor confirmed at 100% probe accuracy.

**Formal appendix.** T3 `||T(x)-T(y)||=|p| ||x-y||` with `||W||_op`
absent (R.3b exact; mesh is drive-driven). T1 decay + MC ceiling
`MC_k<=p^2k` whose measured excess is the architectural-memory
signature. T2 seed-stability (spread 0.0012) needs bridge-Lipschitz —
flagged hardest. Frozen pole 0.825, recovery 7.2. Fig4, Fig5.
`RESERVOIR_SYMBOLIC.wl` + Lean scaffold zero-sorry except named
`separation_preserved`.

**Results table.** batch25 25 rows: 0 Level-1, 0 errors; richer 4-game
with orphan/sieve/fatal columns. Qwen path live (A100-80GB, 72B-AWQ,
 manifest eac8fba). One stated upgrade: 25-game qwen-vs-reservoir
matched row via `--agent qwen --hold 3 --warmup 5`.

**Why win.** (1) Falsifiability as architecture — 9 mechanical catches.
(2) Honest floor — 0/25 published. (3) Three contributions, one harness,
each one-flag ablatable. (4) Reproducibility by path — sha, hashes,
ledgers, notebook, 8 Wolfram figs. Threats: seed 42 fixed, n=25 no
p-values, RHAE != official score. The field has better scorers; nobody
has a body that knows it is stuck, a mind that commits, and a ledger
that catches its lies.
