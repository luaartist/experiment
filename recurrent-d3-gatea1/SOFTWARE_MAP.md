# SOFTWARE MAP — how this system is supposed to work

Grounding doc. Every file, every signal, every move budget. If code stops making
sense, this is the reference.

## 1. The one-paragraph version

An offline ARC-AGI-3 game (`arc_agi`/`arcengine`) is driven step-by-step. Each
step the game returns a 64x64 int8 frame. A cheap local "hindbrain" (729-d leaky
reservoir + 31-tone phase) turns frames into scalars and holds a commitment for
N steps. When the hold expires, the "forebrain" (Qwen on a Modal A100 GPU, via
vLLM) receives a **somatic card** that now includes the **full 64x64 board as
hex text** plus targeting signals, and answers with one JSON move. The move is
parsed, clamped, executed, and the loop repeats until steps run out or the game
is won/over.

## 2. File map

| File | Role | Runs where |
| --- | --- | --- |
| `modal_qwen_harness.py` | **The agent.** Image + volume, reservoir, card, prompt, parse, game loop, `modal run` entrypoint | Modal A100 GPU |
| `arc_qwen_server.py` | **Deployed GPU LLM server** (`QwenServe.generate`), used by the notebook | Modal A100 GPU |
| `arc_game_book.ipynb` | Interactive book: render board, step moves, call `QwenServe` on Modal | local kernel + Modal GPU |
| `modal_qwen_preflight.py` | CPU-only dry run of the exact container loop (no GPU cost) | local |
| `arc_spatial_orphans.py` | `frame_to_image`, `find_spatial_orphans`, `extract_360_peripherals`, `peripheral_energy`, `OrphanTarget` | shared |
| `arc_reservoir_agent.py` | Original reservoir agent + richer reservoir params (mounted for parity) | local / container |
| `PLAN_MODAL_NOTEBOOK.md` | Plan for the notebook + GPU server | doc |
| `brain_integration_trials/<ts>_<game>_<tag>/` | `trial_log.json`, `metrics.csv`, `errors.txt`, `README.md` | artifacts |

## 3. Flow

```mermaid
flowchart TD
  subgraph LOCAL["local (free)"]
    NB["arc_game_book.ipynb\nrender board + step()"] 
    PF["modal_qwen_preflight.py\ncpu dry-run"]
  end

  subgraph MODAL["Modal A100 (GPU)"]
    H["modal_qwen_harness.py\nArcQwenRunner.run_game"]
    S["arc_qwen_server.py\nQwenServe.generate"]
    V["vLLM Qwen2.5-7B-Instruct\nmax_model_len=8192\nboard = 4043 tokens"]
    G["arcengine offline game\ncd82 / tn36 / ls20 / su15"]
    R["hindbrain: 729-d reservoir\n+ 31-tone phase + holds"]
  end

  NB -- "deploy once" --> S
  S --> V
  H --> G
  H --> R
  R -->|"board + signals"| H
  H -- "prompt (card+board)" --> V
  V -- "JSON action" --> H
  H -- "step(action,x,y)" --> G
  G -- "frame 64x64 int8" --> R
```

## 4. One deliberation, in order

1. `env.step(...)` returns `obs` (`FrameDataRaw.frame` = list of 64x64 int8 layers).
2. Reservoir update: `drive = INPUT_GAIN*(W_in @ frame_to_drive) + EFFERENCE_GAIN*(W_action @ onehot)`, `state = reservoir_update(state, drive)`.
3. Signals:
   - `phase = phase_degree(state)` (0..30), `energy = ||state||`
   - `board = board_as_text(obs.frame, side=64)` — **full lossless board, hex, 0=empty**
   - `orphan_target = find_spatial_orphans(frame_history, state_history)` (needs >=3 frames)
   - `peripheral = peripheral_energy(extract_360_peripherals(image, brightest_cell, heading_dir, r=4))`
   - `agency_surprise = mean|image-prev|`, `board_changed = any |image-prev| > 1e-4`

## 5. The move budget (why it felt like "microseconds")

Two different clocks. Do not mix them:

| Clock | Measured | Meaning |
| --- | --- | --- |
| **Step** | ~1.35 s each (40 steps in 54 s incl. vLLM init) | one game action, usually a hold tick |
| **Deliberation** | one vLLM call (~2.5-3.5 s) | one actual *decision* by Qwen |

The commitment hold (`DEFAULT_HOLD = 17`) means the forebrain wakes once every
~18 steps. That is why 20-60 step runs produced only 2-4 deliberations. The
*thinking* was starved, not the GPU.

### Budget math (9 h competition window)

- Wall-clock ceiling: 9 h = 32,400 s -> ~24,000 steps at 1.35 s/step.
- With hold=17: ~1,300 deliberations max.
- With hold=5: ~4,800 deliberations.
- With hold=2: ~12,000 deliberations.
- Adaptive early-release (already coded): a click that changes nothing wakes the
  forebrain after ~3 steps instead of 18 -> **up to 6x more decisions when blind**.

So the lever is the **hold**, not the GPU. The GPU is already fast enough.

## 6. Games measured so far

| Game | available_actions | win_levels | Notes |
| --- | --- | --- | --- |
| `tn36` | `[6]` | 7 | click-only; center click DOES change board (verified in preflight) |
| `cd82` | `[6]` | 6 | clicks at (32,32)/(55,63) produced **no** board change -> blind loop |
| `ls20` | `[1,2,3,4]` | 7 | directional only, no ACTION6 |
| `su15` | `[6,7]` | 9 | click + ACTION7 |

## 7. What is verified vs. not

**Verified working:** offline game load (cd82/tn36/ls20/su15), vLLM on A100 with
`max_model_len=8192` and full-board tokens, persistent volume (no re-download,
weights load ~9 s), JSON contract (`parse_failures: 0` across every run),
adaptive hold logic (preflight), 32x32/64x64 board encoding (4043 tokens at 64).

**Not yet verified end-to-end:** `QwenServe.generate` smoke test (last attempt hit
a `NotFoundError` because the deployed app had gone to `stopped` state after the
crashed first attempt; re-deploy succeeded, one clean call still pending), and
the first run with the **full board** in the card (this is the next real run).

## 8. Next moves (in order)

1. Smoke-test `QwenServe.generate.remote("Say hello in one word.")` once.
2. Run `cd82` 60 steps with the full board in the card (A100, 8192).
3. Read the ledger: did `board_changed` ever go true? did clicks move off-center?
4. If still blind -> shorten hold for click-games (`--hold` flag) and re-run.

## 9. Reviewing the forebrain (new)

Every deliberation is now a **full transcript** in `trial_log.json` -> `hypotheses[]`:

```json
{
  "step": 18, "atmr_31_degree": 11,
  "reasoning": "...",            // the thoughts
  "raw_response": "...",         // full untruncated model output
  "chosen": {"action": 6, "x": 55, "y": 63, "hold": 3},
  "card_seen": { ... },          // the ENTIRE card incl. the board it looked at
  "board_changed_after": false,  // did that move do anything?
  "agency_surprise_after": 0.0,
  "parse_ok": true
}
```

- **Live:** `modal run modal_qwen_harness.py --game cd82 --steps 100 --hold 3`
  streams `⚡ DELIBERATION n ... / 🧠 thoughts ... / ↳ outcome ...` to stdout;
  Ctrl-C stops the test and tweaks can be made between runs.
- **Afterwards:** the ledger (`--out .../trial.json`) holds every thought, every
  card, every outcome, and the per-step `trial_log` with board_changed.
- **Decision density:** `--hold N` caps the commitment hold (default 17).
  `--hold 3` gives ~4x more decisions; adaptive early-release adds more when
  clicks land on dead tiles.

## 10. Run phases: preflight -> GPU warm-up -> scored run -> QoS

`modal run` now has four phases, all optional after the first:

```
modal run modal_qwen_harness.py \
  --game cd82 --steps 100 --hold 3 \
  --warmup 20 --feedback \
  --out brain_integration_trials/<ts>_cd82_full_board/trial.json
```

1. **CPU preflight** (always on unless `--skip-preflight`): scripted forebrain
   validates the exact container loop; aborts before GPU cost if broken.
2. **GPU warm-up pass** (`--warmup N`, optional `--warmup-game G`): Qwen plays
   N steps with live deliberations *before the scored run* -- a prepass of the
   game to come. Warms both the model's understanding and the vLLM container
   (same runner, no re-init). Stored in the ledger under `warmup` (boards
   dropped, transcripts kept).
3. **Scored run**: the real `--steps` run.
4. **QoS pass** (`--feedback`): after warm-up and again after the scored run,
   Qwen critiques the interface it was given:
   `{"clarity_1_10", "confusing", "helpful", "suggestions",
   "request_extra_warmup_steps", "ready"}` -> printed live and stored in the
   ledger under `qos_feedback`. `request_extra_warmup_steps` is the groundwork
   for later letting the forebrain *ask* for more warm-ups.

## 11. Wiring audit (what is and is NOT wired)

| Component | Status |
| --- | --- |
| Offline game env (cd82/tn36/ls20/su15/...) | **wired** (image mounts `/root/games`) |
| Full 64x64 board in card | **wired** (`board_as_text`, A100 8192 ctx) |
| Orphan detector + 360-degree peripherals | **wired** (`arc_spatial_orphans`) |
| Candidate probes (unvisited salient cells) | **wired** (`top_probes`) |
| Adaptive hold + early release | **wired** (`--hold`, unreactive counter) |
| Deliberation transcripts (thoughts/card/outcome) | **wired** (live + ledger) |
| CPU preflight gate inside `modal run` | **wired** |
| GPU warm-up pre-pass + QoS feedback | **wired** (`--warmup`, `--feedback`) |
| **BandTuner (real 31-tone consonance + affordance)** | **NOW wired** (was a phase proxy; falls back to proxy if module missing) |
| **AgencySpectralScanner (efference self-model)** | **NOW wired** (adds `somatic_feedback.spectral_agency`; frame-delta `board_changed` remains the hold/agency signal) |
| **QwenServe.get_feedback** | **NOW wired** (notebook QoS parity; shares `_FEEDBACK_SYSTEM` with the harness) |
| Persistent volumes | **wired** (`arc-qwen-hf-cache` weights; `arc-project-code` full corpus at `/root/lib`) |
| `arc_cognitive_bridge` (should_deliberate/deliberate) | **intentionally NOT wired**: its heuristic brain is replaced by the LLM forebrain + hold cadence |
| `arc_reservoir_agent.py` full agent loop | **not wired into the Modal harness** (superseded by `modal_qwen_harness`; its helpers ARE the production-aligned source) |
| `arc_batch_runner.py` | **not yet wired** to `--hold/--warmup/--feedback` (runs the old flag set) |
| `modal_d3_recurrent_loop.py`, `modal_epoch2_brain_forward.py` | standalone experiments, not wired |
| `binaural_interface.py`, `brain_layer.py` | not wired (research sidecars) |
| Kaggle `submission.jsonl` writer for Qwen runs | **not wired** (only reservoir-agent trials emit it today) |
| **Per-click mappable board diff (`last_move_effect`)** | **NOW wired**: card reports changed cells [x,y,old,new], count, and `correlates_with_last_click`; transcript stores it per deliberation as `board_effect` |
| **Qwen direct `experience` response** | **NOW wired**: every deliberation JSON must include `experience` ("what changed / did it correlate") -- stored in the transcript next to the computed diff |
| **Qwen2.5-14B-Instruct** | **NOW default** (was 7B); GPU default A100-80GB; weights pre-saved on the `arc-qwen-hf-cache` volume via `modal run arc_weights_fetch.py` |


   - `candidate_probes = top_probes(obs, visited)` — brightest unvisited cells
4. Card (`build_somatic_card`) = game/step/phase/available_actions/levels + **board** + recommended_orphan_click + peripheral_cues + somatic_feedback + candidate_probes.
5. `build_prompt(card)` -> ChatML; sent to vLLM (`QwenServe.generate` from notebook, or in-process in the harness).
6. `parse_hypothesis` -> `resolve_action` (clamps x,y to 0..63; falls back to orphan click on parse failure).
7. Commitment hold starts at `hold_steps` (default 17, clamped 1..64).
