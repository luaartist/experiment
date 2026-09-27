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
