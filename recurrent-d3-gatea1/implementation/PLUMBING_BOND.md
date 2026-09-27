# Plumbing Bond Contract (EEG ↔ elite trees ↔ gates ↔ mesh)

Status: **bonding smoke VERIFIED ON MODAL (2026-09-25).**
TPH merger probe: **VERIFIED ON MODAL (2026-09-25)** — see § "TPH × ARC-3
merger probe" below. Nothing here is an ARC solver; both runs are documented as
measurements (progress-detector training + lane-emphasis measurement).

Evidence (all on Modal, nothing local):

- `modal run adapters/modal_plumbing.py::run_tests` → `"passed": true`,
  **24/24 tests** (strict ARC + quant_core + bond tests).
- `modal run adapters/modal_plumbing.py::run_plumbing --execute` →
  `"status": "completed"`, **`"bond_all_ok": true`**, 8 pkl files, real gates
  from `Quantum_Mesh` (`latent_size: 512`, `synthetic: false`,
  index digest `089cffbe22cc88b5638fe1b0aad1dc30a8e7efd9098c0a9d90793d87cc23042b`),
  numpy-vs-torch drive match within 1e-5 at every file.
- Artifacts in `Quantum_PT/plumbing_bond/`: `plumbing_report.json`,
  `plumbing_ledger.jsonl` (11 parent-chained events), `mesh_state_last.npz`.
- Run: https://modal.com/apps/wallacelebrun/main/ap-LCNTx4AdY5KOmemNAWcCKw

Still **not** a benchmark, solver score, or ARC result — this is the bonding
smoke only. Lessons from the failed Modal runs (env-conditioned volumes,
`MESH_CELLS` vs `PLANE_CELLS`, missing `arc_*.py` shipping) are recorded in
the code comments and in this file's run log below.

## The one pipe that bonds everything

| Bond | Transition | Contract (shape / check) | Where memory lives |
|---|---|---|---|
| A | `.pkl` file → raw bytes | `sha256(raw)` recorded per file | ledger event |
| B | 129 EEG channels → padded132 | lossless pad; refuses >132 (never drops a column) | digest `padded132` |
| C | padded132 → 22 elite trees | tree indices ≤ 126 < 132; all 22 finite | `trees22` list **persisted verbatim** |
| D | padded132 → tesseract16 + syndrome + coords6 | `QuantPipeline.process_point`; 16/6-dim asserted | `tesseract16`, `coords6`, `syndrome`, `vertex` |
| E | compact44 → latents | `(3, L)`, `L ≥ 44` enforced, deterministic roll offsets `(0,7,14)` | `compact44` **persisted verbatim** |
| F | latents → drive | numpy mirror (`einsum → +bias → tanh → (3,27,27)`) vs authoritative torch `QuantumMeshGateProjection`; `max_abs_diff ≤ 1e-5` else the run **aborts** | `drive_digest` + diff |
| G | drive → mesh steps | `step_plank_mesh` × N; state checksum chain; exactly 2187 cell records; `cells_digest` per step | ledger event `mesh_steps` |
| H | mesh state → volume | `mesh_state_last.npz` (flux, phase, regulator, safe_periods, step) + `sha256` | output volume; ledger `mesh_state_persisted` |

Dimension constants live in one place: `quant_core/backbone.py`
(`PADDED_EEG_DIM=132, TREE_COUNT=22, TESSERACT_DIM=16, COMPACT_DIM=44,
MESH_SHAPE=(3,27,27), MESH_CELLS=2187`). Every bond asserts, so a mismatch
fails loudly instead of silently shrinking a feature.

## Why features cannot get lost

1. **Nothing is dropped**: pad refuses overflow; compact→latent refuses
   `L < 44`; latents are a deterministic carrier of the compact 44 (roll offsets
   documented above), and the compact vector itself is written into every
   `pkl_bond_chain` ledger event.
2. **Cross-check, not assumption**: the numpy drive is computed independently of
   the torch projection; bond F fails the run on any `>1e-5` divergence.
3. **Append-only ledger with parent chain**: `plumbing_ledger.jsonl` grows
   across runs (`event_id`/`parent_event_id`), so memory survives restarts.
4. **Mesh state checkpoint**: after each run the full 2187-cell state is saved
   with a sha256, so the next run can resume the same physical state.
5. **Provenance**: every vendored file (elite forest, plank mesh core/models)
   carries sha256 in `quant_core/vendor/VENDOR.md`.

## Data / gate sources (mounted on Modal, quote verbatim)

| Mount | Env var | Contents |
|---|---|---|
| `/eeg` | `QUANT_VOL_EEG` | the **entire** `.pkl` corpus (`EEG_PKL_FILES/processed/*.pkl`, 295 files) |
| `/mesh` | `QUANT_VOL_MESH` | Model_4 `model.safetensors.index.json` + shards (gate tensors; e.g. `Quantum_Mesh`) |
| `/out` | `QUANT_VOL_OUT` | ledger + `plumbing_report.json` + `mesh_state_last.npz` (e.g. `Quantum_PT`) |

`--use-synthetic-gates` substitutes deterministic stand-in gates and flags
`synthetic: true` everywhere — a rehearsal mode, never a claim.

## How to run (Modal only)

```bash
cd implementation
export QUANT_VOL_EEG=<your_eeg_volume> QUANT_VOL_MESH=Quantum_Mesh QUANT_VOL_OUT=Quantum_PT

modal run adapters/modal_plumbing.py::run_tests                 # 24 unit tests, in-container
modal run adapters/modal_plumbing.py::run_plumbing              # dry run: prints config, runs nothing
modal run adapters/modal_plumbing.py::run_plumbing --execute    # 8 pkl files × 5 mesh steps (rehearsal)
modal run adapters/modal_plumbing.py::run_plumbing --execute --max-pkl-files 295 --mesh-steps 20
```

## Claim ladder

- **Now**: `implemented_unvalidated` — code written, statically reviewed,
  zero bytes executed locally.
- **After `run_tests` passes on Modal**: unit-tested (Modal).
- **After an `--execute` run with `bond_all_ok=true`**: bonding smoke
  (Modal) — still not a benchmark or solver result.
- **Never**: this pipeline alone does not make an ARC score; the mesh manifest
  keeps `authoritative_full_inference: false`.

## Next pipe fittings

1. Game-board vectors (from `arc_reservoir_features.encode_grid_features`) feed
   the same `feature_chain` — the chain is vector-agnostic; this is the
   ARC-3 activation view (which cells light up per board state).
2. Resume semantics: `mesh_state_last.npz` → `PlankMeshState` restore loop.
3. 295-file full run → correlation report: which channels × which trees ×
   which mesh cells co-activate (the mesh/node correlation the 000_EEG_CLI
   brain_region_correlation_processor computed for EEG-only).

## TPH × ARC-3 merger probe (2026-09-25, VERIFIED ON MODAL)

The missing run the user asked for: "what does the TPH do when trained with
ARC AGI data" — answered as a measurement, in the user's words, brought back
as data without assuming an AGI attempt.

**The two runs being merged (nothing deleted, nothing rewritten):**

| Run | App | What it holds |
|---|---|---|
| 156-clone Ray run | `quimb-ray-virtualized-test` (source: `vessel-production/.../iter_006/modal_quimb_ray_test.py` + `qubit_clone_ray_cluster.py`) | 156 clones × 5 steps = 780 rows on Modal, each a REAL TPH head from the TPH_1667 volume → 5D lanes ['alu','valu','load','store','flow'] → Qiskit transpile → fidelity. Untouched: orchestration stays in iter_006. |
| ARC-3 board runs | `quant-arc3-trainer` (`adapters/modal_arc3_trainer.py`) | real offline ARC-3 frames → 64-value channel vector → full bond (trees22, compact44, tesseract16, mesh drive). Untouched. |

**The merger (new code, additive only):**

- `quant_core/vendor/tph_surgery/` — verbatim copies of `folder_surgery.py`
  + `vliw_5d_router.py` (md5-verified, recorded in `vendor/VENDOR.md`).
  The SAME SVD function the Ray run calls on checkpoints is called on boards.
- `quant_core/tph_probe.py` — one TPH_1667 head (provenance hashed) + every
  board → checkpoint lanes vs board lanes, cosine/L1, winners, drive digest,
  route bundle type. Time series in `tph_probe_ledger.jsonl`.
- `adapters/modal_tph_probe.py` — 4 mounts (`/eeg /mesh /out /tph`), the
  user-confirmed 1667 library (not the old 156-only set).

**Verified evidence (all on Modal):**

- `modal run adapters/modal_tph_probe.py::run_tph_probe` (dry) →
  TPH head readable: `tph_model_k8s_20250804_193056.pth` (18,097,639 bytes,
  sha256 `ef1a641c…`, `token_embedding.weight` [1000, 256]); 25 games
  discoverable; 4 volumes mounted.
- `... --execute --max-games 2 --episodes-per-game 1 --max-actions 20` →
  `status: completed`, 40 events, artifacts in `Quantum_PT/tph_probe/`.
- `...::run_tph_probe_tests --execute` → **55/55 pass** (includes the full
  pre-existing suite, so nothing regressed).

**First data (the chart the user asked for — numbers first, diagram next):**

Checkpoint lanes (real head): store 0.2093, flow 0.2082, load 0.1944,
alu 0.1944, valu 0.1937 — winner: **store**.

| game | events | cosine mean ± std | dominant board lane | lane wins | same-winner frac |
|---|---|---|---|---|---|
| ar25-0c556536 | 20 | 0.9464 ± 0.0052 | load (20/20) | load 20 | 0.0 |
| bp35-0a0ad940 | 20 | 0.9984 ± 0.0001 | load (20/20) | load 20 | 0.0 |

Reading: the SVD lens sorts boards stably (bp35 std 0.0001) and differently per
game (ar25 0.946 vs bp35 0.998) — the lens carries board information. Game state
moves the lens but never flips the `load` winner on these 40 boards, and the
checkpoint's own winner (`store`) never matches the boards'. That is the honest
form of "something correlates on the board": measurable, game-dependent, and
not a solver claim.

**Bigger time series (same checkpoint, 5 games × 2 episodes × 40 actions =
400 events, VERIFIED ON MODAL 2026-09-25):**

| game | events | cosine mean ± std | dominant board lane | lane wins |
|---|---|---|---|---|
| ar25-0c556536 | 80 | 0.9217 ± 0.0165 | store (80/80) | store 80 |
| bp35-0a0ad940 | 80 | 0.9905 ± 0.0174 | store (46/80) | store 46, load 18, valu 16 |
| cd82-fb555c5d | 80 | 0.9222 ± 0.0132 | store (80/80) | store 80 |
| cn04-2fe56bfb | 80 | 0.9213 ± 0.0131 | store (80/80) | store 80 |
| dc22-fdcac232 | 80 | 0.9257 ± 0.0106 | store (80/80) | store 80 |

Overall cosine: mean 0.9363, std 0.0307, range 0.9074–0.9996.

Reading: with 10× more boards the winner *moved* — four games sit on `store`
(the checkpoint's own winner), while bp35 alone splits across three lanes.
That is exactly the game-dependent behaviour a merger needs: the same SVD lens
that sorts checkpoints separates games from each other (bp35 mean 0.9905 vs
ar25 0.9217), and within bp35 the lane flips as play proceeds. The time series
in `Quantum_PT/tph_probe/tph_probe_ledger.jsonl` now holds 400+ probed boards
for the next step (correlating lane flips with action choices = the
probability-prior table the user described).

## Byte monitor over the real library (2026-09-25, VERIFIED ON MODAL)

Four measurements over real files and real boards, coordinated by
`quant_core/byte_monitor.py` and dispatched from
`adapters/modal_byte_monitor.py` (`run_byte_tests`, `run_byte_monitor`).

**Sanctioned test dispatch:** `modal run adapters/modal_byte_monitor.py::run_byte_tests --execute`
→ **83/83 pass in-container** (6.670 s). App run:
`modal.com/apps/wallacelebrun/main/ap-UHLl9w3CtBa9UGfDL8uQPX`.

**Dry run:** `/tph/PTH_Models` visible with **1,667 `.pth` files**, 25 games
discoverable, volumes `/eeg /mesh /out /tph` mounted.

**Execute run 1 (`--execute --build-baseline`) — `status: completed`,
zero stage errors:**

- **Baseline registry — built, write-once:** 1,667 files fingerprinted,
  `complete_library: true`. The registry now lives at
  `Quantum_PT/byte_monitor/` and refuses to be silently rewritten; the library
  itself was never written to.
- **Byte mover — real checkpoints through the prototypes:** 2 payloads moved
  (`tph_model_k8s_20250804_193056.pth`, `..._193057.pth`), 4 changed bytes each
  (`synthetic_self_test`, flagged in the ledger), `moved_ok: true`,
  round-trip error 1.1e-16, distinct syndromes `357c3ccc…` / `10e96026…`,
  distinct tesseract vertices 2 / 12. Per-hop digests recorded for every hop
  (changed payload → bridge classical→quantum → quantum→classical → tesseract16).
- **SQL-Quantum joins:** 8 clones reconstructed durably from the library with
  the same SVD lens the Ray run uses; `game_clone_agreement` ranks all 8 per
  game — bp35 boards match clone 0 at lane L1 **0.0367**, ar25 at 0.3039,
  cd82 at 0.3105 (board-mean lanes: store 0.3065, load 0.2492, flow 0.1490,
  valu 0.1492, alu 0.1461 on ar25). `byte_status_by_clone` is null on this run
  because a *build* produces no changed files; the qjoin path is exercised on
  the verify run.
- **Faded memory — side-by-side, degenerate on this sample:** 120 events, but
  `positive_labels: 0` (random play rarely triggers an advancing action — the
  documented label property), so balanced-accuracy gain is uncomputable on run 1
  and is reported as `null` rather than invented. Retention / half-life / lag-1
  autocorrelation are still measured: raw retention 1.0 (autocorr 0.9474),
  reservoir α 0.10/0.35/0.60/0.85 → half-lives 6.58/1.61/0.76/0.37 steps,
  exponential_lane α 0.10/0.35/0.60/0.85 → half-lives 0.30/0.66/1.36/4.27
  steps. The half-life ordering is consistent with the two update rules.

**Execute run 2 (verify, 800 events) and run 3 (verify, qjoin fix) — both
`status: completed`, zero stage errors. Artifacts pulled from
`Quantum_PT/byte_monitor/` into `byte_monitor_outputs_20260925/`:**

- **Baseline registry — verified, library untouched:** 1,667 checked, **1,667
  unchanged**, 0 payload/structure/size changed, 0 new, 0 missing,
  `library_untouched: true`. The write-once registry built in run 1 held
  exactly; the 1,667-file library is bit-identical to its baseline.
- **SQL-Quantum qjoin — real rows, real answer:** the entanglement join ran on
  the real library rows: `rows_returned_by_qjoin: 8`, status counts
  `{unchanged: 8}`, `changed_examples: []`, `clones_without_byte_status: 0`.
  Answer to "which clones ran a byte-changed model": **none of the 8
  reconstructed clones** — consistent with the unaltered library. The
  changed-model path itself is unit-tested with synthetic changed rows
  (`test_qjoin_ties_a_changed_model_to_its_clone`).
- **Byte mover — deterministic across runs:** same two real checkpoints,
  same 4-byte synthetic mutations, same syndromes `357c3ccc…` (vertex 2) and
  `10e96026…` (vertex 12), same round-trip error 0.0 in aggregation
  (`max_round_trip_error: 0.0` on both). Byte movement through the prototypes
  is reproducible, not random.
- **Board probe:** 800 events over 5 games (2 episodes × 80 actions),
  checkpoint `tph_model_k8s_20250804_193056.pth`, `status: completed`.
  `game_clone_agreement` ranks all 8 clones per game (best L1 0.2992 on the
  first game's board mean).
- **Faded memory — still degenerate by data, honestly reported:** 800 events,
  `positive_labels: 0` — random play on these games produced no advancing
  action at all, so progress balanced-accuracy gain is `null` for every method
  rather than invented. Retention / half-life / lag-1 autocorrelation remain
  measured for all three methods. Getting both classes needs a non-random
  policy or a different label source; the report's claim says exactly that.

## The active system: every component wired into one loop (2026-09-26)

`quant_core/active_system.py` — the system the user asked for: all pieces
running simultaneously, per step, with the result slots defined and filling.

**The wiring (all verbatim-behavior sources, slimmed to the essential machinery):**

| Component | Source | Active per step as |
|---|---|---|
| DSP features (5: shannon, spectral, sample, θ/β, alpha_peak) | `simplified_monitor_pure.py` | input encoding |
| 729-node toroidal mesh, 26 neighbors, chain injection ×3, κ=−6847.56, coupling 0.729 | `scrap_yard/eeg_cli_alpha_pi/quantum_mesh_launcher_729.py` | the substrate |
| DynamicFlux tick `G'(t) = S − αG + ΔM + U − F` (barrier 50, F-stop, 3-period safe recovery) | `DynamicFluxSystem/DynamicFluxConsole/Program.cs` (the DLL's algorithm) | state evolution |
| Observer + SQL coordination (buffer → collapse at epochs) | `quantum_flow_trainer_sql.py` | measurement discipline |
| Byte delta → quantum bridge → secure error correction → tesseract16 | `quant_core` (QuantPipeline + byte mover) | integrity layer |
| Reservoir carry (leak 0.35, carry 0.50, gain 0.60) | `arc_reservoir_agent.py` / `active_reservoir_params.json` | working memory |
| Ridge readout + balanced accuracy | `arc_ranker.py` pattern | **the result slot** |

**ARC enters through** `ArcStepSource` / `arc_frame_to_signal` / `step_with_label`:
boards become signals (row-major scan), labels flow to the readout monitor.

**The result slots (where reservoir-computing success is supposed to show):**

- `result_report()["readout"]["balanced_accuracy"]` — fitted ridge readout,
  first-half train / second-half score, compared to chance 0.5. Verdict string
  states exactly why when it is null (single-class stream).
- `memory_capacity()` — Jaeger delay-line MC (squared correlation of a ridge
  readout predicting u(t−k), summed over k), reported against the theory bound
  N=729. First measured value on a synthetic board drive: MC = 8.82 with
  per-delay correlations 0.83–0.93 at 10 delays.
- `echo_state_check()` — two different initial states driven by identical
  inputs; reports the gap sequence and whether the echo state property holds.

**Verified locally (109/109 tests, including 26 new):** the loop runs — a
10 Hz alpha-band signal lands in `alpha_peak_freq = 10.0`; 30 steps move
~1.2M changed bytes through the quant stack with round-trip error 1.1e-16;
the flux climbs 5.0 → 19.51 with alert 45.2 (below the F-stop trigger); the
observer collapses at epochs 8/16/24; ARC labels reach the result slot
(60 synthetic boards, 12 positive labels → balanced accuracy 0.458 with the
verdict "computable: compare against 0.5").

**TODO options recorded in the code at every decision point:**
- adapter: A) bridge vector as signal, B) board deltas, C) 2-D FFT features
- readout: A) fit at observer collapses, B) online RLS, C) quadratic features
- memory capacity: A) per-lane MC, B) quadratic readout features
- echo state: report the first step where the gap drops below tolerance

Nothing here is a solver claim. The system runs, every layer ticks, the
results land in the slots, and the next question (real ARC labels, real
checkpoint weights in the mesh, tuned ΔM/U/alert mappings) is empirical.





