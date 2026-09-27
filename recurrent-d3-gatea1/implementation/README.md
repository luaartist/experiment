# Reservoir-Assisted ARC Solver Implementation Workspace

This folder is the documentation and evidence workspace for the planned reservoir-assisted ARC solver. It is intentionally separate from the current Qwen/game-agent lane and from the TPH/156/1667 reproducibility lane.

## Current status

- Planning and evidence organization only.
- No solver implementation has been added yet.
- No Qwen model is used by this project.
- No game score is treated as an ARC exact-match result.
- The first target is strict classic/synthetic integer-grid ARC task solving.
- The first comparison is no-reservoir symbolic search versus reservoir-guided search.

## Read in this order

1. [`../implementation_plan.md`](../implementation_plan.md) — full implementation plan.
2. [`tasks.md`](tasks.md) — work breakdown and dependencies.
3. [`checklist.md`](checklist.md) — preregistration and anti-cherry-picking controls.
4. [`walkthrough.md`](walkthrough.md) — end-to-end conceptual and execution walkthrough.
5. [`research_index.md`](research_index.md) — linked research and source evidence.
6. [`schemas.md`](schemas.md) — planned data/program schemas.
7. [`experiments.md`](experiments.md) — preregistered experiment matrix.
8. [`glossary.md`](glossary.md) — terminology.
9. [`limitations.md`](limitations.md) — claims this project will not make.

## Evidence directories

- `reference/research/` — symlinks to source research documents.
- `reference/code/` — symlinks to existing ARC/reservoir implementation sources.
- `reference/experiments/` — reserved for linked historical trial artifacts.
- `notes/` — local examination notes; no source-of-truth code belongs here.

## Non-negotiable rules

- Exact grid match is the only task success metric.
- Train, validation, test, and synthetic family splits are explicit.
- Test tasks are never used to choose operators, hyperparameters, or checkpoints.
- Every task, seed, config, candidate, verifier result, prediction, and failure is logged.
- Baselines and reservoir-guided search receive the same task and node budgets.
- Failed runs are reported, not discarded.
- A reservoir is a fixed dynamical state layer; the first learned component is a small ranker.
- Game-playing metrics are not evidence of classic-ARC compositional reasoning.


## One-track policy

The track registry includes ARC strict solving, the 729-d game reservoir, TPH, Epoch-2, Qwen, IBM, EEG, Go Red, Sniper, and the paper framework. Unfinished or historically separate components remain visible with `status` and `deliberately_not_current` flags. No notebook should hide them or turn a smoke result into a solver result.
