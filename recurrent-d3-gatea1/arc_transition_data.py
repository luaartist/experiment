"""Streaming loader and compact text encoding for ARC-AGI-3 transition traces."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Iterator

import pyarrow.parquet as pq

COLUMNS = (
    "state", "game_id", "level_id", "action_id", "action_args",
    "next_state", "level_done", "frame_idx", "origin", "transformation", "player",
)
ACTION_NAMES = {
    -1: "INVALID", 0: "RESET", 1: "ACTION1_UP", 2: "ACTION2_DOWN",
    3: "ACTION3_LEFT", 4: "ACTION4_RIGHT", 5: "ACTION5_INTERACT",
    6: "ACTION6_CLICK", 7: "ACTION7_UNDO",
}
SPLIT_FILES = {
    "hhazard": "hhazard-*.parquet",
    "prior_games": "prior_games-*.parquet",
    "rollouts": "rollouts-*.parquet",
    "rollouts_positive": "rollouts_positive-*.parquet",
    "rollouts_novelty_gen": "rollouts_novelty_gen-*.parquet",
    "arc_static": "arc_static-*.parquet",
}


def _rle_grid(grid: list[list[int]]) -> str:
    rows: list[str] = []
    for row in grid:
        runs: list[list[int]] = []
        for value in row:
            if runs and runs[-1][0] == value:
                runs[-1][1] += 1
            else:
                runs.append([int(value), 1])
        rows.append(",".join(f"{value}x{count}" for value, count in runs))
    return "/".join(rows)


def encode_frames(value: object, max_frames: int = 4) -> dict[str, object]:
    frames = list(value or [])
    total = len(frames)
    selected = frames[:max_frames]
    encoded = [_rle_grid(frame) for frame in selected]
    return {
        "text": ";".join(encoded),
        "frame_count": total,
        "encoded_frame_count": len(encoded),
        "truncated": total > len(encoded),
    }


def _action_text(action_id: int, action_args: object) -> str:
    name = ACTION_NAMES.get(int(action_id), f"ACTION_{int(action_id)}")
    args = action_args if isinstance(action_args, dict) else {}
    x, y = args.get("x", -1), args.get("y", -1)
    if int(action_id) == 6 and int(x) >= 0 and int(y) >= 0:
        return f"{name}(x={int(x)},y={int(y)})"
    return name


def iter_rows(split: str, data_root: str | Path, max_frames: int = 4) -> Iterator[dict]:
    if split not in SPLIT_FILES:
        raise ValueError(f"unknown split {split!r}; choose from {sorted(SPLIT_FILES)}")
    root = Path(data_root)
    paths = sorted(root.glob(SPLIT_FILES[split]))
    if not paths:
        raise FileNotFoundError(f"no parquet files for {split} under {root}")
    for path in paths:
        parquet = pq.ParquetFile(path)
        for batch in parquet.iter_batches(batch_size=128, columns=list(COLUMNS)):
            for row in batch.to_pylist():
                row["source_file"] = path.name
                row["max_frames"] = max_frames
                yield row


def policy_example(row: dict) -> dict:
    state = encode_frames(row["state"], int(row["max_frames"]))
    action = _action_text(int(row["action_id"]), row["action_args"])
    prompt = (
        "ARC-AGI-3 transition policy. Predict the recorded next action.\n"
        f"game={row['game_id']} level={row['level_id']} frame={row['frame_idx']} "
        f"origin={row['origin']} player={row['player']} done={bool(row['level_done'])}\n"
        f"state_frames={state['frame_count']} state={state['text']}\naction:"
    )
    return {
        "prompt": prompt,
        "target": " " + action,
        "task": "policy",
        "metadata": {
            "game_id": row["game_id"], "level_id": int(row["level_id"]),
            "frame_idx": int(row["frame_idx"]), "action_id": int(row["action_id"]),
            "action": action, "source_file": row["source_file"],
            "state_frame_count": state["frame_count"],
            "encoded_frame_count": state["encoded_frame_count"],
            "state_truncated": bool(state["truncated"]),
        },
    }


def world_model_example(row: dict) -> dict:
    state = encode_frames(row["state"], int(row["max_frames"]))
    next_state = encode_frames(row["next_state"], int(row["max_frames"]))
    action = _action_text(int(row["action_id"]), row["action_args"])
    prompt = (
        "ARC-AGI-3 world model. Predict the next frame stack after the recorded action.\n"
        f"game={row['game_id']} level={row['level_id']} frame={row['frame_idx']} "
        f"origin={row['origin']} player={row['player']} done={bool(row['level_done'])}\n"
        f"state_frames={state['frame_count']} state={state['text']}\n"
        f"action={action}\nnext_state_frames={next_state['frame_count']} next_state:"
    )
    return {
        "prompt": prompt,
        "target": " " + next_state["text"],
        "task": "world_model",
        "metadata": {
            "game_id": row["game_id"], "level_id": int(row["level_id"]),
            "frame_idx": int(row["frame_idx"]), "action_id": int(row["action_id"]),
            "action": action, "source_file": row["source_file"],
            "state_frame_count": state["frame_count"],
            "next_state_frame_count": next_state["frame_count"],
            "state_truncated": bool(state["truncated"]),
            "next_state_truncated": bool(next_state["truncated"]),
        },
    }


def build_examples(split: str, data_root: str | Path, task: str, max_examples: int,
                    max_frames: int = 4) -> list[dict]:
    if max_examples < 1:
        raise ValueError("max_examples must be positive")
    builder = policy_example if task == "policy" else world_model_example
    if task not in {"policy", "world_model"}:
        raise ValueError("task must be policy or world_model")
    examples = []
    for row in iter_rows(split, data_root, max_frames=max_frames):
        examples.append(builder(row))
        if len(examples) >= max_examples:
            break
    if not examples:
        raise RuntimeError(f"no examples found for split={split}")
    return examples
