# Implementation Plan

## [Overview]

Build a strict, reproducible reservoir-assisted symbolic ARC solver that separates task parsing, exact-grid evaluation, symbolic operator search, reservoir trace features, learned candidate ranking, and held-out evaluation without using Qwen or cherry-picked game results.

The existing repository already contains useful ingredients—`arc_geometry.py` for grid/object perception, `arc_reservoir_agent.py` for a 729-dimensional temporal reservoir, `arc_transition_data.py` for streaming transition traces, and historical TPH/VLIW evidence—but no strict classic-ARC task harness, typed operator DSL, exact evaluator, bounded symbolic search, or reservoir-ranking experiment. The first implementation will target classic/synthetic integer-grid task JSON. ARC-AGI-3 interactive gameplay will be a later adapter, not the initial benchmark, because game-specific heuristics and action budgets contaminate solver evaluation.

The experimental thesis is deliberately limited: test whether a fixed reservoir state improves candidate-program search efficiency or held-out exact-grid accuracy over a transparent no-reservoir symbolic search baseline. Every candidate, seed, config, split, output grid, rejection, and failure must be logged. Test tasks remain untouched during development and hyperparameter selection.

## [Types]

### Planned task types

New modules will define immutable, serializable dataclasses:

- `Grid = tuple[tuple[int, ...], ...]`
- `TaskId = str`
- `TaskExample`
  - `input_grid: Grid`
  - `output_grid: Grid`
  - `example_id: str`
- `ArcTask`
  - `task_id: TaskId`
  - `train_examples: tuple[TaskExample, ...]`
  - `test_inputs: tuple[Grid, ...]`
  - `metadata: dict[str, object]`
- `SplitManifest`
  - `split_name: Literal["train", "validation", "test"]`
  - `task_ids: tuple[TaskId, ...]`
  - `family_ids: tuple[str, ...]`
  - `generator_version: str`
  - `seed: int`
- `ProgramStep`
  - `operator: str`
  - `arguments: tuple[object, ...]`
- `Program`
  - `steps: tuple[ProgramStep, ...]`
  - `source: Literal["baseline", "search", "oracle"]`
  - `seed: int`
- `CandidateResult`
  - `program: Program`
  - `valid_examples: int`
  - `rejected_examples: int`
  - `train_exact_match: bool`
  - `score: float`
  - `failure_category: str | None`
- `Prediction`
  - `task_id: TaskId`
  - `test_index: int`
  - `output_grid: Grid | None`
  - `program: Program | None`
  - `status: Literal["solved", "failed", "error", "budget_exhausted"]`
- `ReservoirConfig`
  - `reservoir_size: int = 256`
  - `spectral_scale: float = 1.0`
  - `leak: float = 0.35`
  - `input_scale: float = 0.60`
  - `trace_window: int = 32`
  - `observation_lag: int = 0`
  - `normalization: Literal["rms", "standard", "none"]`
  - `seed: int`
- `RankerConfig`
  - `hidden_size: int = 128`
  - `dropout: float = 0.0`
  - `epochs: int = 20`
  - `batch_size: int = 64`
  - `learning_rate: float = 1e-3`
  - `seed: int`
- `EvaluationReport`
  - exact grid accuracy
  - task solve rate
  - candidate counts
  - runtime
  - split identity
  - config identity
  - seed identity
  - failure-category counts

### Planned operator types

The first operator vocabulary will be typed and explicit:

- `Objects(grid, connectivity)`
- `FilterColor(objects, color)`
- `Largest(objects)`
- `BoundingBox(object)`
- `Translate(object, dx, dy)`
- `Rotate90(object)`, `Rotate180(object)`, `Rotate270(object)`
- `ReflectHorizontal(object)`, `ReflectVertical(object)`, `ReflectDiagonal(object)`
- `Recolor(object, source_color, target_color)`
- `Crop(object)`
- `Overlay(base, overlay)`
- `Tile(object, rows, cols)`
- `CountAndPlace(objects)`
- `FillBetween(object)`

Each operator will declare input/output types and will reject invalid arguments rather than silently coercing them.

### Reservoir trace types

The reservoir will consume a sequence of task/candidate trace tokens, not raw game text:

- encoded input grid summary,
- extracted object features,
- relational graph features,
- train-pair residual/error features,
- candidate-program prefix features,
- verifier features.

The trace record will include the current reservoir state, previous states at configured lags, and the current candidate prefix. `observation_lag` will be a fixed experimental option, not a value selected after inspecting test outcomes.

## [Files]

### New implementation files to create after approval

- `/home/ai-concepts/workspace/experiment/recurrent-d3-gatea1/implementation/arc_task_schema.py`
  - grid/task/program/result dataclasses and validation.
- `/home/ai-concepts/workspace/experiment/recurrent-d3-gatea1/implementation/arc_task_loader.py`
  - strict classic-ARC JSON loading, split enforcement, metadata hashing.
- `/home/ai-concepts/workspace/experiment/recurrent-d3-gatea1/implementation/arc_exact_eval.py`
  - exact grid comparison and output serialization.
- `/home/ai-concepts/workspace/experiment/recurrent-d3-gatea1/implementation/arc_baselines.py`
  - identity, color-map, crop/bbox, reflection/rotation, connected-component baselines.
- `/home/ai-concepts/workspace/experiment/recurrent-d3-gatea1/arc_operators.py`
  - typed symbolic operator registry.
- `/home/ai-concepts/workspace/experiment/recurrent-d3-gatea1/arc_program_search.py`
  - bounded beam/DFS search and verifier pruning.
- `/home/ai-concepts/workspace/experiment/recurrent-d3-gatea1/arc_reservoir_features.py`
  - fixed reservoir state/lag trace extraction.
- `/home/ai-concepts/workspace/experiment/recurrent-d3-gatea1/arc_ranker.py`
  - linear/MLP next-operator and candidate-validity ranker.
- `/home/ai-concepts/workspace/experiment/recurrent-d3-gatea1/arc_generators.py`
  - versioned synthetic rule-family generators and composition splits.
- `/home/ai-concepts/workspace/experiment/recurrent-d3-gatea1/arc_experiment.py`
  - preregistered experiment runner and manifest generation.
- `/home/ai-concepts/workspace/experiment/recurrent-d3-gatea1/arc_sieve.py`
  - trace-to-candidate ranking/sieve service.
- `/home/ai-concepts/workspace/experiment/recurrent-d3-gatea1/arc_sieve_cli.py`
  - dry-run, data-audit, baseline, search, and ablation commands.

### New tests to create

- `/home/ai-concepts/workspace/experiment/recurrent-d3-gatea1/implementation/tests/test_arc_phase1.py`
- `/home/ai-concepts/workspace/experiment/recurrent-d3-gatea1/implementation/tests/test_arc_phase1.py`
- `/home/ai-concepts/workspace/experiment/recurrent-d3-gatea1/test_arc_operators.py`
- `/home/ai-concepts/workspace/experiment/recurrent-d3-gatea1/test_arc_baselines.py`
- `/home/ai-concepts/workspace/experiment/recurrent-d3-gatea1/test_arc_search.py`
- `/home/ai-concepts/workspace/experiment/recurrent-d3-gatea1/test_arc_reservoir_features.py`
- `/home/ai-concepts/workspace/experiment/recurrent-d3-gatea1/test_arc_ranker.py`
- `/home/ai-concepts/workspace/experiment/recurrent-d3-gatea1/test_arc_generators.py`
- `/home/ai-concepts/workspace/experiment/recurrent-d3-gatea1/test_arc_experiment.py`

### Existing files to reuse by reference

- `/home/ai-concepts/workspace/experiment/recurrent-d3-gatea1/arc_geometry.py`
  - existing NumPy object extraction and structural perception.
- `/home/ai-concepts/workspace/experiment/recurrent-d3-gatea1/arc_reservoir_agent.py`
  - existing 729-dimensional reservoir equation and game-loop integration.
- `/home/ai-conceptions/workspace/experiment/recurrent-d3-gatea1/arc_transition_data.py`
  - existing parquet streaming and multi-frame encoding.
- `/home/ai-conceptions/workspace/experiment/recurrent-d3-gatea1/arc_cognitive_bridge.py`
  - existing delayed deliberation/bridge concept; not the first classic-ARC solver controller.
- `/home/ai-concepts/workspace/experiment/recurrent-d3-gatea1/arc_profile_features.py`
  - existing feature/field extraction patterns; adapt only after schema is fixed.
- `/home/ai-concepts/workspace/experiment/recurrent-d3-gatea1/arc_batch_runner.py`
  - existing batch/experiment conventions; do not reuse game scoring as ARC exact scoring.
- `/home/ai-concepts/workspace/experiment/recurrent-d3-gatea1/test_reservoir_local.py`
  - existing reservoir numerical smoke patterns.
- `/home/ai-concepts/workspace/experiment/recurrent-d3-gatea1/test_gatea1.py`
  - existing test style and report assertion patterns.
- `/home/ai-concepts/workspace/experiment/recurrent-d3-gatea1/IMPLEMENTATION_LOG_RICHER_RESERVOIR_QWEN.md`
  - historical richer-reservoir integration notes.
- `/home/ai-concepts/workspace/experiment/recurrent-d3-gatea1/research/TPH_156_1667_REPRODUCIBILITY_PAPER.md`
  - TPH/156/1667 reproducibility context, kept separate from ARC solver claims.

### Documentation/reference files

- `/home/ai-concepts/workspace/experiment/recurrent-d3-gatea1/implementation/README.md`
- `/home/ai-concepts/workspace/experiment/recurrent-d3-gatea1/implementation/tasks.md`
- `/home/ai-concepts/workspace/experiment/recurrent-d3-gatea1/implementation/checklist.md`
- `/home/ai-concepts/workspace/experiment/recurrent-d3-gatea1/implementation/walkthrough.md`
- `/home/ai-concepts/workspace/experiment/recurrent-d3-gatea1/implementation/research_index.md`
- `/home/ai-concepts/workspace/experiment/recurrent-d3-gatea1/implementation/schemas.md`
- `/home/ai-concepts/workspace/experiment/recurrent-d3-gatea1/implementation/experiments.md`
- `/home/ai-concepts/workspace/experiment/recurrent-d3-gatea1/implementation/glossary.md`
- `/home/ai-concepts/workspace/experiment/recurrent-d3-gatea1/implementation/limitations.md`
- `/home/ai-concepts/workspace/experiment/recurrent-d3-gatea1/implementation/reference/`
  - symlinked research and source evidence.

No existing files will be deleted or moved. Existing dirty files remain untouched.

## [Functions]

### `arc_task_schema.py`

- `validate_grid(grid: object, name: str) -> Grid`
  - validates rectangular, non-empty integer color grids.
- `grid_to_json(grid: Grid) -> list[list[int]]`
- `grid_hash(grid: Grid) -> str`
- `validate_task(task: ArcTask) -> None`
  - ensures train examples and test inputs have valid shapes and IDs.
- `serialize_task_metadata(task: ArcTask) -> dict`

### `arc_task_loader.py`

- `load_task_file(path: str | Path) -> ArcTask`
- `load_split(root: str | Path, split: str) -> tuple[ArcTask, ...]`
  - refuses to load test outputs into the search path.
- `build_split_manifest(...) -> SplitManifest`
- `assert_disjoint_task_ids(...) -> None`

### `arc_exact_eval.py`

- `exact_grid_match(prediction: Grid, target: Grid) -> bool`
- `validate_prediction_shape(prediction: Grid, target_shape: tuple[int, int]) -> None`
- `score_predictions(...) -> EvaluationReport`
- `failure_category(...) -> str`
  - malformed output, wrong shape, verifier failure, budget exhausted, runtime error.

### `arc_baselines.py`

- `identity(grid, context) -> Grid`
- `global_color_map(grid, context) -> Grid`
- `crop_to_bbox(grid, context) -> Grid`
- `rotate_grid(grid, context) -> Grid`
- `reflect_grid(grid, context) -> Grid`
- `connected_component_transform(grid, context) -> Grid`
- `run_baselines(task, baseline_names) -> list[Prediction]`

All baselines are deterministic and logged with their arguments.

### `arc_operators.py`

- `apply_operator(operator: ProgramStep, value: object, context: OperatorContext) -> object`
- `operator_signature(program: Program) -> str`
- `validate_program(program: Program) -> None`
- `enumerate_prefixes(max_depth: int) -> Iterator[Program]`
- `operator_registry() -> tuple[OperatorSpec, ...]`

### `arc_program_search.py`

- `verify_program(program, task) -> CandidateResult`
- `search_symbolic(task, config, scorer=None, reservoir=None) -> SearchReport`
- `beam_search(task, beam_width, max_depth, max_nodes) -> SearchReport`
- `rank_candidates(task, prefixes, config) -> list[CandidateResult]`
- `deduplicate_programs(programs) -> tuple[Program, ...]`

The no-reservoir baseline uses the same search budget as the reservoir-guided run.

### `arc_reservoir_features.py`

- `initialize_reservoir(config) -> ReservoirState`
- `reset_reservoir(config) -> ReservoirState`
- `update_reservoir(state, input_features, config) -> ReservoirState`
- `encode_grid_features(grid) -> np.ndarray`
- `encode_object_graph(objects) -> np.ndarray`
- `encode_pair_residuals(task) -> np.ndarray`
- `encode_candidate_prefix(program) -> np.ndarray`
- `build_reservoir_trace(task, candidate, config) -> TraceSequence`
- `extract_lagged_states(trace, lag) -> np.ndarray`

The 729-dimensional game reservoir may be compared against a smaller 256-node task reservoir; the task solver must not silently use game-specific 64×64 assumptions for classic ARC.

### `arc_ranker.py`

- `fit_ranker(dataset, config) -> RankerArtifact`
- `score_candidates(model, features) -> np.ndarray`
- `rank_next_operators(model, trace, operator_ids) -> list[tuple[str, float]]`
- `save_ranker(artifact, path)`
- `load_ranker(path) -> RankerArtifact`

The ranker is the only learned component in the first experiment. The operator semantics and verifier remain deterministic.

### `arc_generators.py`

- `generate_family(family_id, count, seed) -> tuple[ArcTask, ...]`
- `generate_composition(operator_sequence, count, seed) -> tuple[ArcTask, ...]`
- `family_ids() -> tuple[str, ...]`
- `make_rule_family_split(...) -> SplitManifest`

### `arc_experiment.py`

- `preregister_experiment(config) -> dict`
- `run_baseline_arm(...) -> EvaluationReport`
- `run_symbolic_search_arm(...) -> EvaluationReport`
- `run_reservoir_guided_arm(...) -> EvaluationReport`
- `compare_arms(...) -> AblationReport`
- `write_reproducibility_report(...) -> Path`

### `arc_sieve.py`

- `sieve_candidates(task, candidates, reservoir, ranker, config) -> SieveReport`
- `record_candidate_decision(...) -> CandidateDecision`
- `summarize_sieve(...) -> dict`

### `arc_sieve_cli.py`

- `main() -> int`
  - `audit`: validate data and print schema/split statistics only.
  - `baseline`: run deterministic baselines.
  - `search`: run no-reservoir search.
  - `reservoir`: run reservoir-guided search.
  - `ablation`: run all preregistered arms.
  - No command may silently train or evaluate against test data outside the configured split.

## [Classes]

### New classes

- `GridTaskLoader`
  - validates task files and split boundaries.
- `SymbolicOperator`
  - holds name, type signature, implementation, and argument schema.
- `ProgramVerifier`
  - applies programs to train examples and returns exact-match evidence.
- `BoundedProgramSearch`
  - owns node budget, beam width, deduplication, and failure records.
- `ReservoirTraceEncoder`
  - converts task/candidate features to fixed-size temporal vectors.
- `CandidateRanker`
  - linear or shallow MLP ranker over reservoir traces.
- `TaskFamilyGenerator`
  - creates versioned synthetic rule families and compositions.
- `ARCExperimentRunner`
  - runs preregistered baseline/search/reservoir arms and writes reports.
- `SieveController`
  - coordinates candidate generation, reservoir ranking, verification, and logging.

### Existing classes to reuse

- `FadingMemoryReservoir` from `arc_reservoir_agent.py`
  - reuse equation semantics only; do not couple classic-ARC search directly to the game environment.
- `ArcCognitiveBridge` from `arc_cognitive_bridge.py`
  - optional later adapter, not the first symbolic solver.
- `BandTracker` and `perceive` from `arc_geometry.py`
  - reuse only where compatible with classic grid inputs.
- `GameObject` from `arc_geometry.py`
  - reuse as an input to the object feature adapter, not as the canonical task type.

No existing class will be removed.

## [Dependencies]

- Python 3.11+ existing project runtime.
- `numpy` already used by ARC geometry and reservoir code.
- `dataclasses`, `pathlib`, `json`, `hashlib`, `itertools`, and `typing` from the standard library.
- `pytest` for tests; use the repository’s existing test style if already available.
- `pyarrow` only for the existing parquet transition loader; not required for classic JSON tasks.
- No Qwen dependency in the ARC solver path.
- No new reservoir package is required for the first implementation. A future ReservoirPy comparison may use `requirements-optional.txt` but must be an explicit ablation.

Configuration files:

- `configs/arc_solver.yaml` or JSON-equivalent tracked config for operator vocabulary, splits, reservoir size, lags, search budget, and ranker settings.
- `configs/arc_experiments.yaml` for the preregistered baseline/search/reservoir arms.
- `artifacts/arc_solver/<run_id>/` for reports, candidate logs, predictions, and manifests.
- Never store the IBM secret or unrelated model weights in the ARC solver dataset directory.

## [Testing]

### Unit tests

- Grid validation rejects ragged, empty, non-integer, and inconsistent-shape inputs.
- Exact evaluator accepts only equal shapes and equal cell values.
- Every baseline has deterministic output and known fixtures.
- Every operator rejects invalid arguments and preserves a stable signature.
- Program search respects max depth, beam width, and node budget.
- Duplicate programs are removed without losing source/provenance metadata.
- Reservoir traces have fixed shape and are reproducible for a fixed seed.
- Lag extraction returns the requested state history and never uses future states.
- Ranker training is deterministic under a fixed seed.
- Generators produce disjoint task IDs and family-level splits.
- Test tasks cannot be accessed by train-time search or ranker fitting.

### Protocol tests

- A test task ID cannot occur in train and validation.
- A validation task cannot be used to select hyperparameters.
- A test task cannot be used to select operator vocabulary.
- Every run writes config, source hash, split hash, seed, candidate count, and failure category.
- Every candidate program is retained even if rejected.
- Every prediction is retained even if malformed.
- Runtime exceptions are converted into recorded failures, not silently dropped.
- The no-reservoir and reservoir-guided arms use identical task, split, baseline, and search budgets.

### Validation stages

1. Schema/data audit.
2. Deterministic baselines.
3. Operator unit/property tests.
4. Bounded symbolic search.
5. Reservoir feature reproducibility.
6. Ranker fitting on training families only.
7. Held-out family evaluation.
8. ARC benchmark evaluation under a frozen manifest.
9. Ablation: no reservoir vs reservoir-guided search.
10. Optional ARC-AGI-3 game adapter only after offline solver evidence exists.

## [Implementation Order]

1. Freeze the research claim and preregister the split/seed/config manifest.
2. Implement immutable task/grid/program schemas.
3. Implement strict classic-ARC JSON loading and split enforcement.
4. Implement exact-grid evaluation and complete failure serialization.
5. Add deterministic identity/color/crop/rotation/reflection/connected-component baselines.
6. Extract/reuse compatible object features from `arc_geometry.py`.
7. Implement the typed 20–40 operator vocabulary.
8. Implement bounded symbolic search with full candidate logging.
9. Implement a task-specific reservoir with explicit size, leak, normalization, trace window, and observation lag.
10. Add lagged state extraction and fixed-length candidate/task feature encoding.
11. Train only the linear/MLP ranker on training-family data.
12. Run no-reservoir and reservoir-guided search with identical budgets.
13. Evaluate on held-out rule families and compositions.
14. Run the frozen classic-ARC benchmark split.
15. Produce reproducibility reports and failure-category tables.
16. Only then design an ARC-AGI-3 adapter that maps the solver’s proposed program/action to the live game environment.
17. Keep TPH, IBM, Qwen, EEG, and game-agent work as separate tracks unless a direct interface is implemented and tested.


## [Post-System Deliverables]

### 9. Modal notebook interface

Implement the stable notebook contract in [`implementation/NOTEBOOK_MODAL_CONTRACT.md`](implementation/NOTEBOOK_MODAL_CONTRACT.md). The notebook must call the assembled system through Modal rather than importing local checkpoints or depending on a local GPU.

Required modes: `audit`, `baseline`, `search`, `reservoir`, `ablation`, `trace`, and `submit`.

### 10. Paper/submission handoff

Export one immutable run bundle containing manifests, predictions, candidate logs, traces, failures, environment, source hashes, operator vocabulary, and reservoir configuration. The paper track and ARC submission track must consume the same bundle.

The project history must be preserved in [`implementation/HONESTY_MEMOIR.md`](implementation/HONESTY_MEMOIR.md): source-backed components, unvalidated implementations, historical lanes, hypotheses, and non-claims must remain distinguishable.

These are post-assembly deliverables, not evidence that the complete system already exists.

## [Full-Corpus Competition Override]

Track 1 competition execution is **full-corpus only** and cloud-only.

The competition notebook must not execute or report:

- local tests;
- synthetic fixtures;
- sampled rows;
- first-N slices;
- random development subsets;
- train-only shortcuts;
- AMD/local execution results.

The required competition sequence is:

```text
Modal full-corpus runner
→ complete corpus/model manifests
→ full-corpus execution
→ complete prediction/candidate/failure bundle
→ Kaggle submission artifact
```

See `implementation/FULL_CORPUS_COMPETITION_MODE.md` and `implementation/NOTEBOOK_MODAL_CONTRACT.md`.
