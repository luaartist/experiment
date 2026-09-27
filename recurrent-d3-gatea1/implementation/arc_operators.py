"""Small typed symbolic operator vocabulary for strict ARC search."""
from __future__ import annotations

from collections import Counter, deque
from dataclasses import dataclass
from numbers import Integral
from typing import Any, TypeAlias

from arc_task_schema import Grid, ProgramStep, validate_grid

@dataclass(frozen=True)
class ObjectValue:
    color: int
    cells: tuple[tuple[int, int], ...]
    canvas_shape: tuple[int, int]
    background: int

    def to_grid(self) -> Grid:
        h, w = self.canvas_shape
        out = [[self.background for _ in range(w)] for _ in range(h)]
        for r, c in self.cells:
            if 0 <= r < h and 0 <= c < w:
                out[r][c] = self.color
        return tuple(tuple(row) for row in out)


@dataclass(frozen=True)
class ObjectSet:
    objects: tuple[ObjectValue, ...]
    background: int
    canvas_shape: tuple[int, int]

    def to_grid(self) -> Grid:
        h, w = self.canvas_shape
        out = [[self.background for _ in range(w)] for _ in range(h)]
        for obj in self.objects:
            for r, c in obj.cells:
                if 0 <= r < h and 0 <= c < w:
                    out[r][c] = obj.color
        return tuple(tuple(row) for row in out)


Value: TypeAlias = Grid | ObjectValue | ObjectSet


@dataclass(frozen=True)
class OperatorContext:
    background: int


@dataclass(frozen=True)
class OperatorSpec:
    name: str
    input_kind: str
    output_kind: str
    arity: int = 1


def _grid(value: Value) -> Grid:
    if isinstance(value, tuple) and value and isinstance(value[0], tuple):
        return validate_grid(value)
    if isinstance(value, ObjectValue):
        return value.to_grid()
    if isinstance(value, ObjectSet):
        return value.to_grid()
    raise TypeError(f"expected grid-like value, got {type(value).__name__}")


def _background(grid: Grid) -> int:
    return Counter(v for row in grid for v in row).most_common(1)[0][0]


def _objects(grid: Grid) -> ObjectSet:
    bg = _background(grid)
    h, w = len(grid), len(grid[0])
    seen: set[tuple[int, int]] = set()
    objects: list[ObjectValue] = []
    for r in range(h):
        for c in range(w):
            if (r, c) in seen or grid[r][c] == bg:
                continue
            color = grid[r][c]
            queue = deque([(r, c)])
            seen.add((r, c))
            cells: list[tuple[int, int]] = []
            while queue:
                y, x = queue.popleft()
                cells.append((y, x))
                for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    ny, nx = y + dy, x + dx
                    if 0 <= ny < h and 0 <= nx < w and (ny, nx) not in seen and grid[ny][nx] == color:
                        seen.add((ny, nx))
                        queue.append((ny, nx))
            objects.append(ObjectValue(int(color), tuple(sorted(cells)), (h, w), bg))
    return ObjectSet(tuple(sorted(objects, key=lambda o: (-len(o.cells), o.cells))), bg, (h, w))


def _largest(value: Value) -> Value:
    if not isinstance(value, ObjectSet) or not value.objects:
        raise ValueError("largest requires a non-empty object set")
    return value.objects[0]


def _filter_color(value: Value, color: int) -> Value:
    if not isinstance(value, ObjectSet):
        raise TypeError("filter_color requires object set")
    return ObjectSet(tuple(o for o in value.objects if o.color == int(color)), value.background, value.canvas_shape)


def _crop(value: Value) -> Value:
    grid = _grid(value)
    bg = _background(grid)
    points = [(r, c) for r, row in enumerate(grid) for c, v in enumerate(row) if v != bg]
    if not points:
        return grid
    y0, x0 = min(r for r, _ in points), min(c for _, c in points)
    y1, x1 = max(r for r, _ in points), max(c for _, c in points)
    return tuple(row[x0:x1 + 1] for row in grid[y0:y1 + 1])


def _translate(value: Value, dy: int, dx: int) -> Value:
    grid = _grid(value)
    h, w = len(grid), len(grid[0])
    bg = _background(grid)
    out = [[bg for _ in range(w)] for _ in range(h)]
    for r, row in enumerate(grid):
        for c, v in enumerate(row):
            if v != bg:
                y, x = r + int(dy), c + int(dx)
                if 0 <= y < h and 0 <= x < w:
                    out[y][x] = v
    return tuple(tuple(row) for row in out)


def _rotate(value: Value, quarter: int) -> Value:
    grid = _grid(value)
    if quarter % 4 == 0:
        return grid
    if quarter % 4 == 1:
        return tuple(tuple(grid[len(grid) - 1 - c][r] for c in range(len(grid))) for r in range(len(grid[0])))
    if quarter % 4 == 2:
        return tuple(tuple(reversed(row)) for row in reversed(grid))
    return tuple(tuple(grid[c][len(grid[0]) - 1 - r] for c in range(len(grid))) for r in range(len(grid[0])))


def _reflect(value: Value, axis: str) -> Value:
    grid = _grid(value)
    if axis == "vertical":
        return tuple(tuple(reversed(row)) for row in grid)
    if axis == "horizontal":
        return tuple(grid)
    raise ValueError(f"unknown reflection axis {axis!r}")


def _recolor(value: Value, source: int, target: int) -> Value:
    if isinstance(value, ObjectValue):
        if value.color != int(source):
            return value
        return ObjectValue(int(target), value.cells, value.canvas_shape, value.background)
    if isinstance(value, ObjectSet):
        return ObjectSet(tuple(ObjectValue(target if o.color == source else o.color, o.cells, o.canvas_shape, o.background) for o in value.objects), value.background, value.canvas_shape)
    return tuple(tuple(int(target) if v == int(source) else v for v in row) for row in _grid(value))


def _materialize(value: Value) -> Grid:
    return _grid(value)


SPECS = (
    OperatorSpec("objects", "grid", "object_set"),
    OperatorSpec("largest", "object_set", "object"),
    OperatorSpec("filter_color", "object_set", "object_set"),
    OperatorSpec("materialize", "any", "grid"),
    OperatorSpec("crop", "any", "grid"),
    OperatorSpec("translate", "grid_or_object", "grid_or_object"),
    OperatorSpec("rotate90", "any", "grid_or_object"),
    OperatorSpec("rotate180", "any", "grid_or_object"),
    OperatorSpec("rotate270", "any", "grid_or_object"),
    OperatorSpec("reflect_vertical", "any", "grid_or_object"),
    OperatorSpec("reflect_horizontal", "any", "grid_or_object"),
    OperatorSpec("recolor", "any", "grid_or_object"),
)
SPEC_BY_NAME = {spec.name: spec for spec in SPECS}


def apply_operator(step: ProgramStep, value: Value) -> Value:
    if step.operator not in SPEC_BY_NAME:
        raise ValueError(f"unknown operator {step.operator}")
    args = step.arguments
    if step.operator == "objects":
        return _objects(_grid(value))
    if step.operator == "largest":
        return _largest(value)
    if step.operator == "filter_color":
        if len(args) != 1:
            raise ValueError("filter_color requires one color")
        return _filter_color(value, int(args[0]))
    if step.operator == "materialize":
        return _materialize(value)
    if step.operator == "crop":
        return _crop(value)
    if step.operator == "translate":
        if len(args) != 2:
            raise ValueError("translate requires dy and dx")
        return _translate(value, int(args[0]), int(args[1]))
    if step.operator in {"rotate90", "rotate180", "rotate270"}:
        quarter = {"rotate90": 1, "rotate180": 2, "rotate270": 3}[step.operator]
        return _rotate(value, quarter)
    if step.operator == "reflect_vertical":
        return _reflect(value, "vertical")
    if step.operator == "reflect_horizontal":
        return _reflect(value, "horizontal")
    if step.operator == "recolor":
        if len(args) != 2:
            raise ValueError("recolor requires source and target")
        return _recolor(value, int(args[0]), int(args[1]))
    raise ValueError(f"operator dispatch missing for {step.operator}")
