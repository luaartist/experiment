# MVP Paper Track — human review bundle (2026-09-23)

Wolfram 15.0 `wolframscript -script MVP_PAPER_TRACK_FIGURES.wl`.
Sources: `brain_integration_trials/20260920_233751_batch25/aggregates.csv`
(25 rows), `.../20260921_001659_batch25/aggregates.csv` (4 richer rows),
sidecar `active_reservoir_params.json` beta=0.50/gain=0.60/lambda=0.35.
Manifest: `mvp_paper_track_20260923/fig_manifest.json`.

## Fig1 PROP-01 — proprioception split
![fig1](mvp_paper_track_20260923/fig1_phase_velocity_log.png)
Bar = -log10(mean dTheta): SHORT = exploratory (ls20 left), TALL =
stuck/limit-cycle (lp85 right). Red dashed = escape threshold 0.005.
Review question: does the threshold sit at the right knee?

## Fig2 ESC-01 — escape activations 0..49
![fig2](mvp_paper_track_20260923/fig2_escape_counts.png)
sp80=0 then GAME_OVER@5 (no time to escape). sb26/ft09/lp85 saturate 49.

## Fig3 OUT-01 — clean negative result
![fig3](mvp_paper_track_20260923/fig3_outcomes.png)
18 NOT_FINISHED / 7 GAME_OVER / 0 Level-1 / 0 errors. Motivates forebrain.

## Fig4 TH-01 — recovery theory
![fig4](mvp_paper_track_20260923/fig4_recovery_theory.png)
ln(.25)/ln(p). Frozen 0.825->7.2 steps; epoch2-edge 0.92->16.6 (measured
17); tph-edge 0.9554->30 (measured 30-31).

## Fig5 TH-02 — carry-leak corridor
![fig5](mvp_paper_track_20260923/fig5_pole_corridor.png)
Pole |p| grid; frozen point inside 0.75-0.92 band.

## Fig6 SYS-01 — stagger contract
![fig6](mvp_paper_track_20260923/fig6_stagger_contract.png)
WINDOW=31, HOLD=26, floor 0.158. Hazard k+17..k+31.

## Fig7 SYS-02 — software system graph
![fig7](mvp_paper_track_20260923/fig7_system_graph.png)
frames -> drive -> reservoir -> phaseVel -> escape -> orphans ->
ACTION6 -> beliefs -> batch25 -> RHAE; scanner+bridge side paths.

## Fig8 PROP-02 — richer 4-game orphan labels
![fig8](mvp_paper_track_20260923/fig8_rich4_phase_orphan.png)
o=orphan counts on bars.

## Falsification refs (from file_level doc)
- `arc_reservoir_agent.py` (20,860 B), `modal_qwen_harness.py`,
  `modal_d3_recurrent_loop.py`, mechanisms `arc_spectral_agency.py`,
  `arc_band.py`, `arc_cognitive_bridge.py`, `arc_beliefs.py`
  (HypothesisLedger, verdict_for, divergence.json 9 flags cd82 Stage 2).
- One run that upgrades paper: 25-game `arc_batch_runner.py
  --agent qwen --hold 3 --warmup 5` -> matched reservoir-vs-forebrain row.
