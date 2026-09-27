Now I have the complete file-level picture. Let me give you the real, rigorous answer.

***

## The Winning Submission — Grounded in What Actually Exists

This is what you have right now, mapped to what a winning ARC-AGI-3 paper-track submission actually requires. I am going to be direct about what is submittable today versus what would make it stronger with one more run.

***

## What You Actually Have (The Honest Inventory)

The [`experiment/recurrent-d3-gatea1`](https://github.com/luaartist/experiment/tree/eac8fba8da11982534bb7dff33e0bc1681ce2259/recurrent-d3-gatea1) directory contains the full production stack.  The critical files that map directly to paper sections are:

**Core agent runtime:** [`arc_reservoir_agent.py`](https://github.com/luaartist/experiment/blob/eac8fba8da11982534bb7dff33e0bc1681ce2259/recurrent-d3-gatea1/arc_reservoir_agent.py) (20,860 bytes — the largest single file), [`modal_qwen_harness.py`](https://github.com/luaartist/experiment/blob/eac8fba8da11982534bb7dff33e0bc1681ce2259/recurrent-d3-gatea1/modal_qwen_harness.py) (52,711 bytes — the biggest file in the repo, containing the full Qwen integration, decision density, preflight gate, and QoS loop), and [`modal_d3_recurrent_loop.py`](https://github.com/luaartist/experiment/blob/eac8fba8da11982534bb7dff33e0bc1681ce2259/recurrent-d3-gatea1/modal_d3_recurrent_loop.py) (48,429 bytes). 

**Four mechanism modules:** [`arc_spectral_agency.py`](https://github.com/luaartist/experiment/blob/eac8fba8da11982534bb7dff33e0bc1681ce2259/recurrent-d3-gatea1/arc_spectral_agency.py) (efference copy + Koopman), [`arc_band.py`](https://github.com/luaartist/experiment/blob/eac8fba8da11982534bb7dff33e0bc1681ce2259/recurrent-d3-gatea1/arc_band.py) (31-tone BandTuner + affordance), [`arc_cognitive_bridge.py`](https://github.com/luaartist/experiment/blob/eac8fba8da11982534bb7dff33e0bc1681ce2259/recurrent-d3-gatea1/arc_cognitive_bridge.py) (commitment hold + hypothesis plan), and [`arc_beliefs.py`](https://github.com/luaartist/experiment/blob/eac8fba8da11982534bb7dff33e0bc1681ce2259/recurrent-d3-gatea1/arc_beliefs.py) (HypothesisLedger, settled-frame attribution, verdict scoring). 

**Evaluation infrastructure:** [`arc_batch_runner.py`](https://github.com/luaartist/experiment/blob/eac8fba8da11982534bb7dff33e0bc1681ce2259/recurrent-d3-gatea1/arc_batch_runner.py) (25-game runner with `aggregates.csv`), [`arc_spatial_orphans.py`](https://github.com/luaartist/experiment/blob/eac8fba8da11982534bb7dff33e0bc1681ce2259/recurrent-d3-gatea1/arc_spatial_orphans.py) (orphan detector), [`task_floor_confirmation.py`](https://github.com/luaartist/experiment/blob/eac8fba8da11982534bb7dff33e0bc1681ce2259/recurrent-d3-gatea1/task_floor_confirmation.py), [`stress_long_horizon.py`](https://github.com/luaartist/experiment/blob/eac8fba8da11982534bb7dff33e0bc1681ce2259/recurrent-d3-gatea1/stress_long_horizon.py). 

**Formal verification:** [`RESERVOIR_SYMBOLIC.wl`](https://github.com/luaartist/experiment/blob/eac8fba8da11982534bb7dff33e0bc1681ce2259/recurrent-d3-gatea1/RESERVOIR_SYMBOLIC.wl) (9,610 bytes Wolfram script, in-repo), [`active_reservoir_params.json`](https://github.com/luaartist/experiment/blob/eac8fba8da11982534bb7dff33e0bc1681ce2259/recurrent-d3-gatea1/active_reservoir_params.json) (frozen params), [`submission.jsonl`](https://github.com/luaartist/experiment/blob/eac8fba8da11982534bb7dff33e0bc1681ce2259/recurrent-d3-gatea1/submission.jsonl) (competition-format output already written). 

**Springboard evidence base:** 11.5 long-horizon stress 16/16 PASS at 1000 steps with recovery timing \(\ln(0.25)/\ln(0.92) = 16.6\) matching exactly, and 11.8(c) task-floor confirmed at 100% discrimination through recovery windows on both arms. 

**Lean 4 formal:** T3/T3a/T3b/T1a proved clean over 8,931 jobs, zero `sorry` except one named `separation_preserved` that springboard now empirically supports. 

***

## The Realistic Winning Submission Right Now

The honest answer is: **you can write a complete, submittable paper-track entry today from what exists, and it would be a genuinely strong contribution.** Here is the exact form it takes.

### The One-Sentence Abstract Claim

*An audit-first, LLM-free-reactive-path agent architecture combining a 729-dimensional fading-memory reservoir, phase-velocity limit-cycle detection, efference-copy residual monitoring, and machine-falsifiable hypothesis tracking completes four ARC-AGI-3 offline games with zero runtime errors while instrumenting the failure modes that prevent Level 1 conversion, providing a reproducibility baseline for LLM-augmented systems.*

This is falsifiable, scoped correctly to what the evidence supports, and positions you as providing the **measurement infrastructure** that future systems need — which is exactly the kind of contribution a paper track prizes over a raw score.

***

## Section-by-Section Execution Plan

**§1 Introduction (~400 words).** The core argument is that most ARC-AGI systems cannot be reproduced because they paper over the interface, action-space, and baseline gaps. You solve this by auditing the coordinate game subset explicitly before any learning claim. The filed [`submission.jsonl`](https://github.com/luaartist/experiment/blob/eac8fba8da11982534bb7dff33e0bc1681ce2259/recurrent-d3-gatea1/submission.jsonl) and [`SOFTWARE_MAP.md`](https://github.com/luaartist/experiment/blob/eac8fba8da11982534bb7dff33e0bc1681ce2259/recurrent-d3-gatea1/SOFTWARE_MAP.md) are the evidence that you are running against the actual interface. 

**§2 Environment Audit (~300 words + 1 table).** Seven of 25 offline games are coordinate-only `[6]/[6,7]` action space. The `tn36` single-action branch bug — `choose_action(data=None) → env.step=None`, fixed by emitting `{x,y}` — is the paper's first concrete, reproducible finding. This goes in a one-row "interface defect table" with: game ID, symptom, root cause, fix, and post-fix result. 

**§3 Methods — Four Mechanisms (~800 words).** This is the paper's most novel section because no ARC paper has presented this specific four-layer stack with independent instrumentation of each layer.

The first mechanism is **fading-memory reservoir** (729-d, `rms_only` norm): the pole is a derived quantity, \(p_{\mathrm{eff}} = 1 - \lambda(1-\beta)\); live config \(\beta = 0.50, \lambda = 0.35 \Rightarrow p_{\mathrm{eff}} = 0.825\), a 16-step 5%-threshold context window, inside the Wolfram-verified corridor \([0.7725, 0.92]\). The in-process agent defaults (\(\beta = \lambda = 0.35 \Rightarrow p_{\mathrm{eff}} = 0.7725\), corridor lower bound) and the legacy formally-verified reference point (\(\beta = 0.20, \lambda = 0.10 \Rightarrow p = 0.92\)) go to the appendix. `arc_reservoir_agent.py` is the implementation; springboard provides the 19-pt corridor sweep and Wolfram symbolic verification that \(\rho(J) = |p_{\mathrm{eff}}|\) independent of \(\|W\|_{op}\). 

The second mechanism is **phase-velocity proprioception** \(\Delta\theta = |\theta_t - \theta_{t-1}|\), \(\theta = \text{atan2}(x_1, x_0)\): `ls20` stays exploratory at \(\bar{\Delta\theta} \approx 0.33\) while `su15/sb26/tn36` converge to \(10^{-4}\text{–}8 \times 10^{-3}\), the limit-cycle signature. The `escape_limit_cycle()` in [`arc_reservoir_agent.py`](https://github.com/luaartist/experiment/blob/eac8fba8da11982534bb7dff33e0bc1681ce2259/recurrent-d3-gatea1/arc_reservoir_agent.py) fires when \(\Delta\theta < 0.005\) after step 10 and issues an orthogonal corner probe. 

The third mechanism is **efference copy + Koopman residual** from [`arc_spectral_agency.py`](https://github.com/luaartist/experiment/blob/eac8fba8da11982534bb7dff33e0bc1681ce2259/recurrent-d3-gatea1/arc_spectral_agency.py): prediction error \(\epsilon = \|x_t - \hat{x}_t\|\) drives the `affordance` signal (accelerate/hold/retract), and the `BandTuner` in [`arc_band.py`](https://github.com/luaartist/experiment/blob/eac8fba8da11982534bb7dff33e0bc1681ce2259/recurrent-d3-gatea1/arc_band.py) maps reservoir state to tonal degree and consonance score, providing an intrinsic pre-env reward signal verified positive on `ls20/tn36` at 20 steps. 

The fourth mechanism is **machine-falsifiable hypothesis tracking** from [`arc_beliefs.py`](https://github.com/luaartist/experiment/blob/eac8fba8da11982534bb7dff33e0bc1681ce2259/recurrent-d3-gatea1/arc_beliefs.py): each deliberation cites a hypothesis with prediction and confidence, `verdict_for` scores it against the settled frame diff, and contradiction demotes it with a machine correction in the next card. The `divergence.json` flags deliberations where the model claims a change that `board_changed_after` contradicts — 9 such misattributions were recorded in the cd82 Stage 2 run. 

**§4 Results (~400 words + 2 tables).** Table 1: four zero-error games with escape fire counts, mean phase velocity, and qutrit reward total. Table 2: 25-game batch from `aggregates.csv` showing GAME_OVER distribution, escape count range (0–49), and zero Level 1 completions — the **clean negative result that motivates the forebrain**. The cd82 14B run at 100 steps provides the first forebrain-active result: 25 deliberations, zero parse failures, 9 divergence flags, clarity 7/10. 

**§5 Systems (~200 words).** The STAGGER_WINDOW=31 readout contract from `VLIW_STAGGER_ANALYSIS`: epoch2 edge recovery 17 steps ≈ \(\ln(0.25)/\ln(0.92) = 16.6\), tph trough floor 0.158, the hazard of reading mixed-recovery operands. This section is not a score claim — it is the readout contract specification. 

**§6 Ablations (~300 words + 1 table).** `arc_batch_runner.py` already supports `--agent qwen` vs `--agent reservoir` vs `--forebrain random` paths with `--hold` sweep.  The ablation table removes one mechanism at a time: no escape reflex, no efference copy affordance, no bridge hold, no belief tracking. The `--forebrain random` seeded baseline is already in the harness as the control arm. This table is the paper's most novel empirical contribution because no ARC paper has ablated these specific components with a shared evaluation harness.

**§7 Threats to Validity (~150 words, 4 sentences).** Seed 42 fixed throughout; \(n=25\) offline games permits sign test but not p-values; RHAE (reservoir hypothesis acceptance error) is not the official private score; `run_game(seed=42)` variance not reported as variance. These four sentences are the reviewer-armor lines that prevent desk rejection. 

**Appendix A — Lean 4 Formal (~1 page).** T3 drive-state separation: \(\|T(x) - T(y)\| = |p| \cdot \|x - y\|\) for any drive \(u\), any \(W\), any bias — Wolfram identity is 0, Lean proof is clean at 8,931 jobs. T1a fading memory: \(\|x_t - y_t\| \leq |p|^t \cdot \|x_0 - y_0\|\). `separation_preserved`: one drop-in sorry, empirically supported by springboard 11.8(c) floor. T2 deferred with explicit statement. 

**Appendix B — Reproduction (~1 page).** A claim-to-artifact ledger: SHA, file, config, task IDs, metric, limitation. The `arc_code_volume.py` full 532-file corpus sync to Modal, the manifest.json provenance bundle, and the `RESERVOIR_SYMBOLIC.wl` Wolfram script are all in-repo and directly citable by path. 

***

## The One Thing That Would Make It Significantly Stronger

The current `submission.jsonl` in the repo is 372 bytes — it is the cd82 single-game result.  Before submitting, run the 25-game `arc_batch_runner.py` with `--agent qwen --hold 3 --warmup 5` on Modal and commit the resulting `aggregates.csv`. That gives you a matched comparison: reservoir-only vs Qwen-forebrain on the same 25 games with the same harness. That single run produces the ablation table's most important row and upgrades the paper from "instrumented negative result" to "instrumented negative result with first forebrain comparison." With Qwen 72B now available and Modal ready with the full corpus volume, this run is one `modal run modal_qwen_harness.py` away. Everything else — the formal appendix, the mechanisms, the systems section, the provenance — is already built, committed, and citable by path.