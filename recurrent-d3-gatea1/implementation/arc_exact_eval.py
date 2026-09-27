"""Exact ARC output-grid evaluation and failure accounting."""
from __future__ import annotations

from collections import Counter
from typing import Iterable

from arc_task_schema import Prediction, grid_to_json, validate_grid


def exact_grid_match(prediction, target) -> bool:
    try:
        return tuple(tuple(int(x) for x in row) for row in prediction) == tuple(tuple(int(x) for x in row) for row in target)
    except (TypeError, ValueError):
        return False


def validate_prediction_shape(prediction, target_shape: tuple[int, int]) -> None:
    grid = validate_grid(prediction, "prediction")
    if (len(grid), len(grid[0])) != target_shape:
        raise ValueError(f"prediction shape {(len(grid), len(grid[0]))} != target shape {target_shape}")


def score_predictions(predictions: Iterable[Prediction]) -> dict:
    rows = list(predictions)
    counts = Counter(row.status for row in rows)
    failures = Counter(row.failure_category or "unspecified" for row in rows if row.status != "solved")
    return {
        "total_predictions": len(rows),
        "solved": counts.get("solved", 0),
        "failed": counts.get("failed", 0),
        "errors": counts.get("error", 0),
        "budget_exhausted": counts.get("budget_exhausted", 0),
        "exact_grid_accuracy": counts.get("solved", 0) / len(rows) if rows else 0.0,
        "failure_categories": dict(sorted(failures.items())),
    }


def prediction_json(prediction: Prediction) -> dict:
    return {
        "task_id": prediction.task_id,
        "test_index": prediction.test_index,
        "output_grid": grid_to_json(prediction.output_grid) if prediction.output_grid is not None else None,
        "program": prediction.program.signature() if prediction.program is not None else None,
        "status": prediction.status,
        "failure_category": prediction.failure_category,
    }
