"""Audit strict ARC tasks and run deterministic baselines without training."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from arc_baselines import run_baselines
from arc_exact_eval import prediction_json, score_predictions
from arc_task_loader import load_split, task_manifest_hash


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--data-root", required=True)
    p.add_argument("--split", choices=("train", "validation", "test"), default="train")
    p.add_argument("--baseline", action="store_true")
    args = p.parse_args()
    tasks = load_split(args.data_root, args.split)
    report = {"split": args.split, "task_count": len(tasks), "manifest_hash": task_manifest_hash(tasks)}
    if args.baseline:
        predictions = [pred for task in tasks for pred in run_baselines(task)]
        report["baseline_summary"] = score_predictions(predictions)
        report["predictions"] = [prediction_json(pred) for pred in predictions]
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
