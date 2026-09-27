"""Bounded exact-grid program search with complete candidate records."""
from __future__ import annotations

from dataclasses import dataclass
from itertools import product
from typing import Iterable

from arc_operators import SPECS, apply_operator
from arc_task_schema import ArcTask, CandidateResult, Program, ProgramStep, exact_grid_signature


@dataclass(frozen=True)
class SearchConfig:
    max_depth: int = 2
    max_nodes: int = 256
    operator_names: tuple[str, ...] = tuple(spec.name for spec in SPECS)


@dataclass(frozen=True)
class SearchReport:
    task_id: str
    candidates: tuple[CandidateResult, ...]
    nodes: int
    solved: bool
    budget_exhausted: bool


def _candidate(task: ArcTask, program: Program) -> CandidateResult:
    valid = 0
    rejected = 0
    for ex in task.train_examples:
        try:
            value = ex.input_grid
            for step in program.steps:
                value = apply_operator(step, value)
            from arc_operators import _grid
            if _grid(value) == ex.output_grid:
                valid += 1
            else:
                rejected += 1
        except Exception:
            rejected += 1
    score = valid / max(1, len(task.train_examples))
    return CandidateResult(program, valid, rejected, valid == len(task.train_examples), score, None if valid == len(task.train_examples) else "train_mismatch")


def _steps(config: SearchConfig) -> Iterable[ProgramStep]:
    fixed = [
        ProgramStep("objects"), ProgramStep("largest"), ProgramStep("materialize"),
        ProgramStep("crop"), ProgramStep("rotate90"), ProgramStep("rotate180"),
        ProgramStep("rotate270"), ProgramStep("reflect_vertical"),
        ProgramStep("reflect_horizontal"),
    ]
    names = [n for n in config.operator_names if n in {s.operator for s in fixed}]
    yield from (ProgramStep(n) for n in names)
    for color in range(0, 10):
        yield ProgramStep("filter_color", (color,))
    for source in range(0, 10):
        for target in range(0, 10):
            if source != target:
                yield ProgramStep("recolor", (source, target))
    for dy, dx in product((-1, 0, 1), repeat=2):
        if dy or dx:
            yield ProgramStep("translate", (dy, dx))


def search_symbolic(task: ArcTask, config: SearchConfig | None = None) -> SearchReport:
    config = config or SearchConfig()
    candidates: list[CandidateResult] = []
    seen: set[str] = set()
    nodes = 0
    budget = False
    step_pool = tuple(_steps(config))
    for depth in range(0, config.max_depth + 1):
        for prefix in product(step_pool, repeat=depth):
            if nodes >= config.max_nodes:
                budget = True
                break
            program = Program(tuple(prefix), "search", 0)
            sig = program.signature()
            if sig in seen:
                continue
            seen.add(sig)
            nodes += 1
            result = _candidate(task, program)
            candidates.append(result)
            if result.train_exact_match:
                return SearchReport(task.task_id, tuple(candidates), nodes, True, False)
        if budget:
            break
    return SearchReport(task.task_id, tuple(candidates), nodes, False, budget)
