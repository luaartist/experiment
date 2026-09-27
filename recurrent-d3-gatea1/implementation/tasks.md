# Tasks

Status values: `TODO`, `IN PROGRESS`, `BLOCKED`, `DONE`.

## A. Evidence and preregistration

- [ ] **A1 — Freeze claim**: create a short claim that reservoir-guided search is compared with no-reservoir search.
- [ ] **A2 — Freeze split policy**: task-family and composition-level train/validation/test manifests.
- [ ] **A3 — Freeze seeds**: fixed development seeds and a separate final evaluation seed set.
- [ ] **A4 — Freeze search budget**: max depth, beam width, node count, and operator count.
- [ ] **A5 — Freeze ranker budget**: architecture, epochs, batch size, learning rate, early-stopping rule.
- [ ] **A6 — Record source hashes**: implementation, generator, config, and dataset hashes.

## B. Strict harness

- [ ] **B1 — Grid schema**: validate rectangular non-empty integer grids.
- [ ] **B2 — Task loader**: load classic-ARC JSON without mixing test outputs into search.
- [ ] **B3 — Exact evaluator**: compare every output cell exactly.
- [ ] **B4 — Failure serializer**: persist malformed, wrong-shape, wrong-grid, timeout, and budget failures.
- [ ] **B5 — Run manifest**: persist task IDs, split, seed, config, source hash, and environment.

## C. Baselines and perception

- [ ] **C1 — Identity baseline**.
- [ ] **C2 — Global color-map baseline**.
- [ ] **C3 — Crop/bounding-box baseline**.
- [ ] **C4 — Rotation/reflection baselines**.
- [ ] **C5 — Connected-component baseline**.
- [ ] **C6 — Reuse/adapt `arc_geometry.py`** for object features without importing game-only assumptions.

## D. Symbolic search

- [ ] **D1 — Operator registry** with explicit type signatures.
- [ ] **D2 — Program verifier** over all training examples.
- [ ] **D3 — Bounded beam/DFS search**.
- [ ] **D4 — Candidate deduplication**.
- [ ] **D5 — Candidate log** including rejected programs.
- [ ] **D6 — Failure categories** and counters.

## E. Reservoir and ranker

- [ ] **E1 — Task-specific reservoir** with explicit size/leak/scale/normalization.
- [ ] **E2 — Grid/object/graph feature encoder**.
- [ ] **E3 — Candidate-prefix trace encoder**.
- [ ] **E4 — Observation-lag extractor**; no future-state access.
- [ ] **E5 — Linear ranker baseline**.
- [ ] **E6 — Shallow MLP ranker**.
- [ ] **E7 — Fixed checkpoint format** with source/config/data hashes.

## F. Evaluation and reporting

- [ ] **F1 — Baseline arm**.
- [ ] **F2 — No-reservoir symbolic-search arm**.
- [ ] **F3 — Reservoir-guided search arm**.
- [ ] **F4 — Held-out family evaluation**.
- [ ] **F5 — Held-out composition evaluation**.
- [ ] **F6 — Classic-ARC frozen benchmark evaluation**.
- [ ] **F7 — Reproducibility report** with all failures, not cherry-picked successes.
- [ ] **F8 — Optional ARC-AGI-3 adapter** only after offline evidence exists.

## G. Explicitly deferred

- [ ] **G1 — Qwen integration**.
- [ ] **G2 — TPH/156/1667 integration**.
- [ ] **G3 — EEG inference**.
- [ ] **G4 — IBM hardware solver execution**.


## Current implementation slice

- **DONE — B1**: grid schema and validation.
- **DONE — B2**: classic ARC JSON loader with test-output leakage rejection.
- **DONE — B3**: exact-grid evaluator.
- **DONE — C1–C5**: identity, color-map, crop, rotation, reflection baselines.
- **DONE — validation**: five Phase 1 unit tests pass.
- **TODO — B4**: complete run-manifest integration.
- **TODO — C6**: reuse `arc_geometry.py` object features in the task path.
- **TODO — D1–D6**: operator DSL, verifier, bounded search, and candidate logs.
- **TODO — E1–E7**: task reservoir, trace features, and ranker.
- **TODO — F1–F8**: preregistered baseline/search/reservoir experiments.
- **TODO — IBM ARC integration**: IBM smoke is verified; solver-generated circuit submission remains unimplemented.


## Phase 2 code slice

- **DONE — D1**: core typed operator registry.
- **DONE — D2**: exact verifier for train examples.
- **DONE — D3/D4**: bounded search, deduplication, and node budget.
- **DONE — D5**: candidate records in `SearchReport`.
- **DONE — D6**: explicit train-mismatch and budget status.
- **DONE — E1/E2/E3/E4**: task reservoir, grid/object features, candidate-prefix features, lag extraction.
- **DONE — E5**: deterministic ridge ranker.
- **DONE — validation**: all 10 local ARC tests pass.
- **DONE — ARC sieve (minimal paired form, 2026-09-27)**: `arc_sieve.py` + `arc_sieve_paired_run.py` + frozen split + 7 invariant tests. Control (enumeration order) vs treatment (reservoir ranker) on identical 118-program pools, identical 40-call budget. Held-out: intervention 8/8; utility 3 wins / 0 losses / 1 mutual failure. See `SIEVE_RESULTS.md`. Local synthetic only; multi-seed sweep + mechanism ablation remain TODO.
- **TODO — generators**: add versioned rule-family and composition splits.
- **TODO — experiment arms**: no-reservoir vs reservoir-guided under identical budgets.
- **TODO — IBM ARC integration**: IBM TPH circuit smoke is verified; solver-generated circuit submission is not yet implemented.


## Particle-ledger / time-series lane

- [ ] **P1 — event schema**: immutable event IDs, parentage, phase, model/checkpoint ID, and digests.
- [ ] **P2 — storage**: SQLite/Parquet source of truth plus CSV export.
- [ ] **P3 — byte metrics**: exact file/state/output digests and byte lengths.
- [ ] **P4 — tensor metrics**: norm, delta, cosine, entropy, active units, spectral metrics.
- [ ] **P5 — replay**: restore checkpoint or recurrent state and reproduce a known run.
- [ ] **P6 — retrieval**: feed a retrieved event/state into the next model call.
- [ ] **P7 — causal test**: compare next output with and without retrieval under fixed inputs.
- [ ] **P8 — IBM integration**: submit solver-generated circuits and record backend/job/results.
- [ ] **P9 — paper**: document measured state dynamics and failure cases without particle overclaiming.


## Post-system deliverables

- [ ] **N1 — Modal notebook API**: stable callable interface for audit/baseline/search/reservoir/ablation/trace/submit modes.
- [ ] **N2 — immutable run bundle**: manifests, predictions, candidates, traces, failures, environment, hashes.
- [ ] **N3 — paper-track handoff**: paper reads the same bundle; no reconstructed narrative metrics.
- [ ] **N4 — ARC submission handoff**: export exact output grids and explicit failed records.
- [ ] **N5 — honesty audit**: notebook displays status/evidence/claim level for every component.

## Competition override — full corpus only

- [ ] Implement Modal full-corpus runner.
- [ ] Read and hash the entire competition corpus.
- [ ] Verify zero missing files/tasks/examples.
- [ ] Produce complete model and corpus manifests.
- [ ] Run every competition task/example through the assembled system.
- [ ] Export Kaggle-compatible submission bundle.
- [ ] Do not use local tests, fixtures, slices, or sampled rows as competition evidence.
