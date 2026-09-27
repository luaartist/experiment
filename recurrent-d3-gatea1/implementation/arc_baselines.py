"""Deterministic classic-ARC baselines with explicit provenance."""
from __future__ import annotations

from collections import Counter
from typing import Callable

from arc_task_schema import ArcTask, Grid, Prediction, Program, ProgramStep, validate_grid

GridFn = Callable[[Grid], Grid]


def identity(grid: Grid) -> Grid:
    return validate_grid(grid)


def infer_color_map(task: ArcTask) -> dict[int, int]:
    mapping: dict[int, int] = {}
    for ex in task.train_examples:
        for source, target in zip(ex.input_grid, ex.output_grid):
            for a, b in zip(source, target):
                old = mapping.setdefault(a, b)
                if old != b:
                    raise ValueError(f"non-functional global color map for {a}: {old} != {b}")
    return mapping


def color_map(grid: Grid, mapping: dict[int, int]) -> Grid:
    return tuple(tuple(mapping.get(v, v) for v in row) for row in grid)


def _background(grid: Grid) -> int:
    counts = Counter(v for row in grid for v in row)
    return counts.most_common(1)[0][0]


def crop_bbox(grid: Grid) -> Grid:
    bg = _background(grid)
    points = [(r, c) for r, row in enumerate(grid) for c, v in enumerate(row) if v != bg]
    if not points:
        return grid
    y0, x0 = min(r for r, _ in points), min(c for _, c in points)
    y1, x1 = max(r for r, _ in points), max(c for _, c in points)
    return tuple(row[x0:x1 + 1] for row in grid[y0:y1 + 1])


def rotate90(grid: Grid) -> Grid:
    return tuple(tuple(grid[len(grid) - 1 - c][r] for c in range(len(grid))) for r in range(len(grid[0])))


def rotate180(grid: Grid) -> Grid:
    return tuple(tuple(reversed(row)) for row in reversed(grid))


def rotate270(grid: Grid) -> Grid:
    return tuple(tuple(grid[c][len(grid[0]) - 1 - r] for c in range(len(grid))) for r in range(len(grid[0])))


def reflect_vertical(grid: Grid) -> Grid:
    return tuple(tuple(reversed(row)) for row in grid)


def reflect_horizontal(grid: Grid) -> Grid:
    return tuple(grid)


def run_baselines(task: ArcTask, names: tuple[str, ...] = ("identity", "color_map", "crop", "rotate90", "rotate180", "rotate270", "reflect_vertical")) -> list[Prediction]:
    color_mapping = infer_color_map(task) if "color_map" in names else None
    funcs: dict[str, tuple[GridFn, Program]] = {
        "identity": (identity, Program((ProgramStep("identity"),), "baseline", 0)),
        "color_map": (lambda g: color_map(g, color_mapping or {}), Program((ProgramStep("color_map"),), "baseline", 0)),
        "crop": (crop_bbox, Program((ProgramStep("crop_bbox"),), "baseline", 0)),
        "rotate90": (rotate90, Program((ProgramStep("rotate90"),), "baseline", 0)),
        "rotate180": (rotate180, Program((ProgramStep("rotate180"),), "baseline", 0)),
        "rotate270": (rotate270, Program((ProgramStep("rotate270"),), "baseline", 0)),
        "reflect_vertical": (reflect_vertical, Program((ProgramStep("reflect_vertical"),), "baseline", 0)),
    }
    unknown = set(names) - set(funcs)
    if unknown:
        raise ValueError(f"unknown baselines: {sorted(unknown)}")
    predictions: list[Prediction] = []
    for name in names:
        fn, program = funcs[name]
        for i, grid in enumerate(task.test_inputs):
            try:
                out = fn(grid)
                status = "solved"
                category = None
            except Exception as exc:
                out = None
                status = "error"
                category = type(exc).__name__
            predictions.append(Prediction(task.task_id, i, out, program, status, category))
    return predictions
