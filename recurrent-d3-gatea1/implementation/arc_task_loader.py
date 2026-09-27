"""Strict classic-ARC JSON task loader with test-output leakage rejection."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from arc_task_schema import ArcTask, Grid, SplitManifest, TaskExample, grid_hash, validate_grid


def _read_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return data


def load_task_file(path: str | Path, task_id: str | None = None) -> ArcTask:
    path = Path(path)
    data = _read_json(path)
    train_raw = data.get("train")
    test_raw = data.get("test")
    if not isinstance(train_raw, list) or not train_raw:
        raise ValueError(f"{path}: train must be a non-empty list")
    if not isinstance(test_raw, list) or not test_raw:
        raise ValueError(f"{path}: test must be a non-empty list")
    train: list[TaskExample] = []
    for i, row in enumerate(train_raw):
        if not isinstance(row, dict) or "input" not in row or "output" not in row:
            raise ValueError(f"{path}: train[{i}] requires input and output")
        train.append(TaskExample(
            input_grid=validate_grid(row["input"], f"train[{i}].input"),
            output_grid=validate_grid(row["output"], f"train[{i}].output"),
            example_id=f"train-{i}",
        ))
    test_inputs: list[Grid] = []
    for i, row in enumerate(test_raw):
        if not isinstance(row, dict) or "input" not in row:
            raise ValueError(f"{path}: test[{i}] requires input")
        if "output" in row:
            raise ValueError(f"{path}: test[{i}] contains output; refusing test leakage")
        test_inputs.append(validate_grid(row["input"], f"test[{i}].input"))
    metadata = data.get("metadata", {})
    if not isinstance(metadata, dict):
        metadata = {"value": metadata}
    metadata = dict(metadata)
    metadata.setdefault("source_path", str(path))
    return ArcTask(
        task_id=task_id or path.stem,
        train_examples=tuple(train),
        test_inputs=tuple(test_inputs),
        metadata=metadata,
    )


def load_split(root: str | Path, split: str) -> tuple[ArcTask, ...]:
    if split not in {"train", "validation", "test"}:
        raise ValueError("split must be train, validation, or test")
    directory = Path(root) / split
    paths = sorted(directory.glob("*.json"))
    if not paths:
        raise FileNotFoundError(f"no JSON tasks under {directory}")
    return tuple(load_task_file(path) for path in paths)


def task_manifest_hash(tasks: tuple[ArcTask, ...]) -> str:
    rows = []
    for task in tasks:
        rows.append({
            "task_id": task.task_id,
            "train": [(grid_hash(x.input_grid), grid_hash(x.output_grid)) for x in task.train_examples],
            "test": [grid_hash(x) for x in task.test_inputs],
        })
    payload = json.dumps(rows, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(payload).hexdigest()


def build_split_manifest(split: str, tasks: tuple[ArcTask, ...], *, generator_version: str, seed: int) -> SplitManifest:
    families = tuple(sorted({str(t.metadata.get("family_id", t.task_id)) for t in tasks}))
    return SplitManifest(split, tuple(t.task_id for t in tasks), families, generator_version, seed)


def assert_disjoint_task_ids(*groups: tuple[ArcTask, ...]) -> None:
    seen: dict[str, str] = {}
    for i, tasks in enumerate(groups):
        for task in tasks:
            if task.task_id in seen and seen[task.task_id] != str(i):
                raise ValueError(f"task_id {task.task_id} appears in multiple splits")
            seen[task.task_id] = str(i)
