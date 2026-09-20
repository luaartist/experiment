#!/usr/bin/env python3
"""
ARC-AGI-3 Test Harness using Binaural Reservoir + Private Clone
Loads a task from the symlinked competition data, runs the binaural interface
as a fading-memory buffer, and outputs a minimal submission.jsonl.
"""

import json
from pathlib import Path
import numpy as np

from binaural_interface import BinauralInterface

# Path to the private/symlinked ARC data
ARC_ROOT = Path("/home/ai-conceptions/workspace/vessel-production/arc-agi-3-competition")
TRAIN_PATH = ARC_ROOT / "arc-agi_training_challenges.json"
SAMPLE_SUB_PATH = Path("/home/ai-conceptions/Downloads/arc3-sample-submission-random-agent.ipynb")

def load_arc_task(task_id: str = "007bbfa2"):
    """Load a single ARC task (training set)."""
    if not TRAIN_PATH.exists():
        print("Training challenges not found — using synthetic task.")
        return {"train": [{"input": np.random.randint(0,10,(5,5)).tolist(), "output": np.random.randint(0,10,(3,3)).tolist()}]}
    with open(TRAIN_PATH) as f:
        data = json.load(f)
    return data.get(task_id, {"train": []})

def reservoir_memory_adapter(grid: list) -> np.ndarray:
    """Convert ARC grid to 729-d drive vector (simple flattening + padding)."""
    flat = np.array(grid).flatten().astype(np.float32)
    if len(flat) < 729:
        flat = np.pad(flat, (0, 729 - len(flat)), constant_values=0.0)
    return flat[:729]

def run_on_task(task_id: str = "007bbfa2"):
    iface = BinauralInterface(seed=42)
    task = load_arc_task(task_id)
    reports = []

    for example in task.get("train", []):
        input_grid = example.get("input", [[0]])
        output_grid = example.get("output", [[0]])
        drive = reservoir_memory_adapter(input_grid)
        # Run one step per example (in real use this would be a full trajectory)
        report = iface.step(drive, drive, perturb=False)
        reports.append(report)

    # Dummy submission (random agent style)
    submission = {
        "task_id": task_id,
        "test_output": np.random.randint(0, 10, (5,5)).tolist(),
        "reservoir_final_separation": float(np.mean(np.abs(iface.state.left - iface.state.right))) if iface.state is not None else 0.0,
        "memory_stability": len(reports),
    }

    out_path = Path("submission.jsonl")
    with open(out_path, "w") as f:
        f.write(json.dumps(submission) + "\n")

    print(f"Processed task {task_id}")
    print(f"Final separation: {submission['reservoir_final_separation']:.4f}")
    print(f"Submission written to {out_path}")
    return submission

if __name__ == "__main__":
    print("ARC-AGI-3 + Binaural Reservoir Test")
    print("Using private clone at arc-agi-3-private and symlinked competition folder.")
    run_on_task("007bbfa2")
    print("\nNext steps: integrate JEPA waveform input, qutrit governance reward, Supabase point cloud, and full ARC evaluation loop.")
