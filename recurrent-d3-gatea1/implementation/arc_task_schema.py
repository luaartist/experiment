"""Immutable schemas for strict ARC task and program data."""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
from numbers import Integral
from pathlib import Path
from typing import Any, Literal, Sequence

Grid = tuple[tuple[int, ...], ...]


def validate_grid(value: Any, name: str = "grid") -> Grid:
    if not isinstance(value, (list, tuple)):
        raise ValueError(f"{name} must be a list or tuple")
    if not value:
        raise ValueError(f"{name} must not be empty")
    rows: list[tuple[int, ...]] = []
    width: int | None = None
    for r, row in enumerate(value):
        if not isinstance(row, (list, tuple)) or not row:
            raise ValueError(f"{name}[{r}] must be a non-empty row")
        if width is None:
            width = len(row)
        elif len(row) != width:
            raise ValueError(f"{name} is ragged at row {r}")
        out: list[int] = []
        for c, cell in enumerate(row):
            if isinstance(cell, bool) or not isinstance(cell, Integral):
                raise ValueError(f"{name}[{r}][{c}] is not an integer")
            out.append(int(cell))
        rows.append(tuple(out))
    return tuple(rows)


def grid_to_json(grid: Grid) -> list[list[int]]:
    return [list(row) for row in validate_grid(grid)]


def grid_hash(grid: Grid) -> str:
    payload = json.dumps(grid_to_json(grid), separators=(",", ":")).encode()
    return hashlib.sha256(payload).hexdigest()


def exact_grid_signature(grid: Grid) -> tuple[tuple[int, ...], ...]:
    return validate_grid(grid, "grid")


@dataclass(frozen=True)
class TaskExample:
    input_grid: Grid
    output_grid: Grid
    example_id: str

    def __post_init__(self) -> None:
        validate_grid(self.input_grid, "input_grid")
        validate_grid(self.output_grid, "output_grid")
        if not self.example_id:
            raise ValueError("example_id must not be empty")


@dataclass(frozen=True)
class ArcTask:
    task_id: str
    train_examples: tuple[TaskExample, ...]
    test_inputs: tuple[Grid, ...]
    metadata: dict[str, Any]

    def __post_init__(self) -> None:
        if not self.task_id:
            raise ValueError("task_id must not be empty")
        if not self.train_examples:
            raise ValueError("task must contain at least one train example")
        if not self.test_inputs:
            raise ValueError("task must contain at least one test input")
        for i, grid in enumerate(self.test_inputs):
            validate_grid(grid, f"test_inputs[{i}]")


@dataclass(frozen=True)
class ProgramStep:
    operator: str
    arguments: tuple[Any, ...] = ()

    def signature(self) -> str:
        args = json.dumps(self.arguments, sort_keys=True, default=str, separators=(",", ":"))
        return f"{self.operator}({args})"


@dataclass(frozen=True)
class Program:
    steps: tuple[ProgramStep, ...] = ()
    source: Literal["baseline", "search", "oracle"] = "search"
    seed: int = 0

    def signature(self) -> str:
        return "|".join(step.signature() for step in self.steps)


@dataclass(frozen=True)
class CandidateResult:
    program: Program
    valid_examples: int
    rejected_examples: int
    train_exact_match: bool
    score: float
    failure_category: str | None = None


@dataclass(frozen=True)
class Prediction:
    task_id: str
    test_index: int
    output_grid: Grid | None
    program: Program | None
    status: Literal["solved", "failed", "error", "budget_exhausted"]
    failure_category: str | None = None


@dataclass(frozen=True)
class SplitManifest:
    split_name: Literal["train", "validation", "test"]
    task_ids: tuple[str, ...]
    family_ids: tuple[str, ...]
    generator_version: str
    seed: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
