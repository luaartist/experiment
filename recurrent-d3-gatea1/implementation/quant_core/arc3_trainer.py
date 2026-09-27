"""ARC-3 mutagen trainer: 5-stage culling, gank export, activation view.

This is the ARC-3 counterpart of
``validation_direct/00_MUTAGEN_GANK_CHALLENGE_1/train_mutagen_real_hbn.py``. That
script trained on real HBN CCD EEG epochs and culled 2,187 candidate forests down
to 22 elite trees through five named stages, then exported the survivors as pure
Python ``if/else`` code instead of a pickle. The stage names, the cull
percentages and the "n_final = 22" endpoint are reproduced here verbatim, but the
*data* is ARC-3 game frames and the *labels* come from the game itself.

What the labels are (and are not)
---------------------------------
ARC-AGI-3 exposes no dense reward in the local offline wrapper. The only
unambiguous progress signals on a frame are ``levels_completed`` and
``win_levels``. So each observed board is labelled

    y = 1  if the state that followed the action advanced levels or won a level
    y = 0  otherwise

That is a genuine but *coarse* supervision signal: it marks progress, not
correct play. A model trained on it is a progress detector, not a solver, and
nothing in this module should ever be described as one.

Stage pipeline (identical names/percentages to the EEG original)
---------------------------------------------------------------
1. ``stage_1_mass_generation``   fit ``n_forests`` RandomForests, keep all
2. ``stage_2_coherence_flood``   keep top 30% by train agreement
3. ``stage_3_error_correction``  rerank on the held-out split, keep top 50%
4. ``stage_4_mutation_flood``    jitter the features, keep top 60% that hold up
5. ``stage_5_final_selection``   keep ``min(elite_trees, survivors)`` = 22

Then the gank: :func:`export_forest_python` writes the survivors as readable
Python, and :func:`correlation_report` measures how the *vendored EEG* trees and
the *mesh cells* respond to the same boards, so "which parts activate when
interfacing with a game" is a number rather than an assumption.

Nothing here runs on a laptop. It is executed on Modal through
``adapters/modal_arc3_trainer.py``.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

import numpy as np

from .arc3_features import GameFrame, bridge_vector, game_frame_from_response
from .backbone import (
    MESH_CELLS,
    TREE_COUNT,
    array_digest,
    feature_chain,
    latents_from_compact,
    load_gate_tensors,
)
from .ledger import Ledger, sha256_bytes

# Culling percentages, quoted from the EEG original (train_mutagen_real_hbn.py).
COHERENCE_FLOOD_TOP = 0.30
ERROR_CORRECTION_TOP = 0.50
MUTATION_FLOOD_TOP = 0.60
ELITE_TREES_FINAL = 22


@dataclass(frozen=True)
class TrainerConfig:
    """Host-agnostic trainer settings. No Modal or Kaggle paths in here."""

    max_games: int = 3
    episodes_per_game: int = 1
    max_actions: int = 40
    seed: int = 1234
    n_forests: int = 8
    trees_per_forest: int = 5
    elite_trees: int = ELITE_TREES_FINAL
    val_fraction: float = 0.25
    mutation_epsilons: tuple[float, ...] = (0.02, 0.05, 0.10)
    out_dir: Path = Path("/out/arc3_trainer")
    environments_dir: Path = Path("/sandbox/environment_files")
    use_synthetic_gates: bool = False
    mesh_dir: Path = Path("/mesh")
    node_id: str = "arc3-trainer"

    def resolve(self) -> "TrainerConfig":
        return TrainerConfig(
            max_games=int(self.max_games),
            episodes_per_game=int(self.episodes_per_game),
            max_actions=int(self.max_actions),
            seed=int(self.seed),
            n_forests=int(self.n_forests),
            trees_per_forest=int(self.trees_per_forest),
            elite_trees=int(self.elite_trees),
            val_fraction=float(self.val_fraction),
            mutation_epsilons=tuple(float(e) for e in self.mutation_epsilons),
            out_dir=Path(self.out_dir),
            environments_dir=Path(self.environments_dir),
            use_synthetic_gates=bool(self.use_synthetic_gates),
            mesh_dir=Path(self.mesh_dir),
            node_id=str(self.node_id),
        )


@dataclass
class BoardEvent:
    """One observed board, reduced to the bond plus the label the game implies."""

    game_id: str
    episode: int
    step: int
    action_id: int
    bridge: np.ndarray
    progress: int
    changed: float
    label: int
    levels_completed: int
    win_levels: int
    state_code: int
    trees22: list[float] = field(default_factory=list)
    compact44: list[float] = field(default_factory=list)
    tesseract16: list[float] = field(default_factory=list)
    coords6: list[float] = field(default_factory=list)
    vertex: int = 0
    syndrome: str = ""

    def as_ledger_payload(self) -> dict[str, Any]:
        """The exact per-event memory written to the append-only ledger."""
        return {
            "game_id": self.game_id,
            "episode": self.episode,
            "step": self.step,
            "action_id": self.action_id,
            "bridge_digest": sha256_bytes(self.bridge.tobytes()),
            "bridge_values": [round(float(v), 6) for v in self.bridge.tolist()],
            "trees22": [round(float(v), 6) for v in self.trees22],
            "tesseract16": [round(float(v), 6) for v in self.tesseract16],
            "coords6": [round(float(v), 6) for v in self.coords6],
            "compact44": [round(float(v), 6) for v in self.compact44],
            "vertex": int(self.vertex),
            "syndrome": self.syndrome,
            "changed": round(float(self.changed), 6),
            "label": int(self.label),
            "levels_completed": int(self.levels_completed),
            "win_levels": int(self.win_levels),
            "state_code": int(self.state_code),
        }


def discover_games(environments_dir: Path) -> list[str]:
    """List offline game ids (``ls20-9607627b``) from a Kaggle environment_files tree.

    A game is usable when its directory holds both a ``metadata.json`` and a
    ``*.py``; anything else would fail at load time inside the container, so it is
    filtered out here rather than mid-episode.
    """
    root = Path(environments_dir)
    if not root.is_dir():
        return []
    found: list[str] = []
    for metadata in sorted(root.glob("*/*/metadata.json")):
        game_dir = metadata.parent
        if not list(game_dir.glob("*.py")):
            continue
        try:
            payload = json.loads(metadata.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        game_id = payload.get("game_id")
        if game_id:
            found.append(str(game_id))
    return sorted(set(found))


def choose_action(
    available: Sequence[int], step: int, rng: np.random.Generator
) -> int:
    """Deterministic-per-seed exploration policy over the *legal* actions.

    Only actions the frame advertises as available are ever played; when the
    frame advertises none, ACTION1 is tried and the frame reader reports the
    failure instead of the policy inventing an illegal move.
    """
    legal = [int(a) for a in available if 0 < int(a) <= 7 and int(a) != 6]

    if not legal:
        return 1
    if step % 5 == 0 and 1 in legal:
        return 1
    return int(legal[int(rng.integers(0, len(legal)))])



def progress_score(frame: GameFrame) -> int:
    """Monotone progress counter: levels completed, wins weighted higher."""
    return int(frame.levels_completed) + 2 * int(frame.win_levels)


def run_episode(
    wrapper: Any,
    game_id: str,
    episode: int,
    config: TrainerConfig,
    pipeline: Any,
) -> list[BoardEvent]:
    """Play one offline episode and return one :class:`BoardEvent` per step.

    The label is assigned to the action that *caused* the advance: we record the
    board before acting, then compare progress after the step, so
    ``y = 1`` means "taking this action from this board advanced the game".
    """
    from arcengine import GameAction  # local import: only needed on a real host

    rng = np.random.default_rng(config.seed + episode)
    response = wrapper.reset()
    events: list[BoardEvent] = []
    if response is None:
        return events

    previous: GameFrame | None = None
    for step in range(int(config.max_actions)):
        frame = game_frame_from_response(response)
        action_id = choose_action(frame.available_actions, step, rng)
        before = progress_score(frame)

        chain = feature_chain(
            bridge_vector(frame, previous, last_action_id=action_id, frames_seen=step),
            pipeline,
            index=step,
        )
        current_grid = frame.current
        prev_grid = previous.current if previous is not None else None
        if current_grid is not None and prev_grid is not None and current_grid.shape == prev_grid.shape:
            changed = float(np.count_nonzero(current_grid != prev_grid) / max(1, current_grid.size))
        else:
            changed = 1.0

        try:
            next_response = wrapper.step(GameAction.from_id(action_id))
        except Exception:  # a game may reject an action id; record it, do not retry
            events.append(
                BoardEvent(
                    game_id=game_id, episode=episode, step=step, action_id=action_id,
                    bridge=np.asarray(chain["padded"], dtype=np.float64),
                    progress=before, changed=changed, label=0,
                    levels_completed=frame.levels_completed, win_levels=frame.win_levels,
                    state_code=frame.state_code,
                    trees22=[float(v) for v in chain["trees"].tolist()],
                    compact44=[float(v) for v in chain["compact"].tolist()],
                    tesseract16=[float(v) for v in chain["tesseract16"].tolist()],
                    coords6=[float(v) for v in chain["coords6"].tolist()],
                    vertex=int(chain["stage"]["vertex"]),
                    syndrome=str(chain["stage"]["syndrome"]),
                )
            )
            break

        if next_response is None:
            break
        after_frame = game_frame_from_response(next_response)
        after = progress_score(after_frame)
        events.append(
            BoardEvent(
                game_id=game_id, episode=episode, step=step, action_id=action_id,
                bridge=np.asarray(chain["padded"], dtype=np.float64),
                progress=after, changed=changed, label=int(after > before),
                levels_completed=frame.levels_completed, win_levels=frame.win_levels,
                state_code=frame.state_code,
                trees22=[float(v) for v in chain["trees"].tolist()],
                compact44=[float(v) for v in chain["compact"].tolist()],
                tesseract16=[float(v) for v in chain["tesseract16"].tolist()],
                coords6=[float(v) for v in chain["coords6"].tolist()],
                vertex=int(chain["stage"]["vertex"]),
                syndrome=str(chain["stage"]["syndrome"]),
            )
        )
        previous = frame
        response = next_response
        if getattr(next_response, "full_reset", False):
            break
    return events


# -- the five culling stages -------------------------------------------------
# Each stage keeps a fraction of the surviving forests, exactly as the EEG
# original did. Scores are *agreement with the progress label* on either the
# training split (stage 2) or the held-out split (stages 3-4). We use balanced
# accuracy: random play on a game produces very few positive labels, so plain
# accuracy would let a forest that always answers 0 look perfect.


def _score(forest: Any, X: np.ndarray, y: np.ndarray) -> float:
    """Balanced accuracy of one forest; 0.0 when only one class is present."""
    predictions = np.asarray(forest.predict(X), dtype=np.int64).ravel()
    positives = int(np.count_nonzero(y == 1))
    negatives = int(np.count_nonzero(y == 0))
    if positives == 0 or negatives == 0:
        return 0.0
    tpr = float(np.mean(predictions[y == 1] == 1))
    tnr = float(np.mean(predictions[y == 0] == 0))
    return 0.5 * (tpr + tnr)


@dataclass
class ForestRecord:
    """One candidate forest and the scores it earned in each stage."""

    index: int
    forest: Any
    train_score: float = 0.0
    val_score: float = 0.0
    mutation_score: float = 0.0
    stage_reached: int = 0

    def as_dict(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "train_score": round(self.train_score, 6),
            "val_score": round(self.val_score, 6),
            "mutation_score": round(self.mutation_score, 6),
            "stage_reached": self.stage_reached,
        }


def _keep_top(records: list[ForestRecord], attribute: str, top_percent: float) -> list[ForestRecord]:
    """Keep ``top_percent`` of ``records`` by ``attribute`` (ties broken by index)."""
    if not records:
        return []
    keep = max(1, int(round(len(records) * float(top_percent))))
    ordered = sorted(records, key=lambda r: (-float(getattr(r, attribute)), r.index))
    return ordered[:keep]


def stage_1_mass_generation(
    X: np.ndarray, y: np.ndarray, config: TrainerConfig
) -> list[ForestRecord]:
    """Fit ``n_forests`` independent RandomForests, each with its own seed."""
    from sklearn.ensemble import RandomForestClassifier  # lazy: heavy import

    records: list[ForestRecord] = []
    for index in range(int(config.n_forests)):
        forest = RandomForestClassifier(
            n_estimators=int(config.trees_per_forest),
            max_depth=12,
            min_samples_leaf=2,
            class_weight="balanced",
            random_state=int(config.seed) + index,
            n_jobs=1,
        )
        forest.fit(X, y)
        record = ForestRecord(index=index, forest=forest, stage_reached=1)
        record.train_score = _score(forest, X, y)
        records.append(record)
    return records


def stage_2_coherence_flood(
    records: list[ForestRecord], X: np.ndarray, y: np.ndarray
) -> list[ForestRecord]:
    """Keep the top 30% by agreement with the label on the training split."""
    survivors = _keep_top(records, "train_score", COHERENCE_FLOOD_TOP)
    for record in survivors:
        record.stage_reached = 2
    return survivors


def stage_3_error_correction(
    records: list[ForestRecord], X_val: np.ndarray, y_val: np.ndarray
) -> list[ForestRecord]:
    """Rerank on the held-out split and keep the top 50%."""
    for record in records:
        record.val_score = _score(record.forest, X_val, y_val)
    survivors = _keep_top(records, "val_score", ERROR_CORRECTION_TOP)
    for record in survivors:
        record.stage_reached = 3
    return survivors


def stage_4_mutation_flood(
    records: list[ForestRecord],
    X_val: np.ndarray,
    y_val: np.ndarray,
    config: TrainerConfig,
) -> list[ForestRecord]:
    """Jitter the held-out features and keep the top 60% that hold up.

    A forest that collapses the moment its inputs move is not a stable detector,
    which is the same reason the EEG pipeline ran a mutation flood at all.
    """
    rng = np.random.default_rng(int(config.seed) + 991)
    scale = float(np.std(X_val)) if X_val.size else 0.0
    for record in records:
        worst = record.val_score
        for epsilon in config.mutation_epsilons:
            if scale <= 0.0:
                mutated = X_val
            else:
                mutated = X_val + rng.normal(0.0, epsilon * scale, X_val.shape)
            worst = min(worst, _score(record.forest, mutated, y_val))
        record.mutation_score = worst
    survivors = _keep_top(records, "mutation_score", MUTATION_FLOOD_TOP)
    for record in survivors:
        record.stage_reached = 4
    return survivors


def stage_5_final_selection(
    records: list[ForestRecord], config: TrainerConfig
) -> list[ForestRecord]:
    """Final cut to ``min(elite_trees, survivors)`` — the 22-tree endpoint."""
    n_final = min(int(config.elite_trees), len(records))
    ordered = sorted(records, key=lambda r: (-r.mutation_score, -r.val_score, r.index))
    survivors = ordered[:n_final]
    for record in survivors:
        record.stage_reached = 5
    return survivors


# -- the gank: pure-Python export, deliberately not a pickle --------------------


def _emit_tree(node: int, tree: Any, indent: str) -> list[str]:
    """Emit one sklearn decision node as nested ``if/else`` on ``x[i] <= t``."""
    left = int(tree.children_left[node])
    right = int(tree.children_right[node])
    if left == -1 and right == -1:  # leaf
        classes = np.asarray(tree.value[node]).ravel()
        # value holds per-class counts; a forest predicts the argmax class
        leaf = int(np.argmax(classes)) if classes.size else 0
        return [f"{indent}return {leaf}\n"]
    feature = int(tree.feature[node])
    threshold = float(tree.threshold[node])
    head = f"{indent}if x[{feature}] <= {threshold:.8g}:\n"
    body = _emit_tree(left, tree, indent + "    ")
    body += [f"{indent}else:\n"]
    body += _emit_tree(right, tree, indent + "    ")
    return [head] + body


def export_forest_python(
    records: list[ForestRecord], out_path: Path, config: TrainerConfig
) -> dict[str, Any]:
    """Write the surviving forests as readable Python (THE GANK, no pickle).

    Every constituent decision tree of every surviving forest becomes a
    ``tree_<forest>_<tree>`` function over a plain 132-column list, and
    ``predict(x)`` averages them. The output is importable with numpy only, so it
    can run inside a Kaggle notebook with no scikit-learn present.
    """
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = [
        '"""ARC-3 mutagen gank: elite forests exported as pure Python.',
        "",
        f"Generated by quant_core.arc3_trainer (seed {int(config.seed)}).",
        "Label semantics: y=1 means the action advanced levels_completed or",
        "win_levels. This is a progress detector, NOT an ARC solver.",
        "",
        "Input contract: x is a sequence of 132 floats (see quant_core.arc3_features).",
        '"""',
        "import numpy as np",
        "",
        "",
    ]
    function_names: list[str] = []
    for record in records:
        for tree_index, estimator in enumerate(record.forest.estimators_):
            name = f"elite_{record.index:03d}_tree_{tree_index:03d}"
            function_names.append(name)
            lines.append(f"def {name}(x):")
            lines.extend(_emit_tree(0, estimator.tree_, "    "))
            lines.append("")
            lines.append("")

    lines.append("def predict(x):")
    lines.append('    """Mean vote across every exported tree."""')
    lines.append("    predictions = [")
    for name in function_names:
        lines.append(f"        {name}(x),")
    lines.append("    ]")
    lines.append("    return float(np.mean(predictions))")
    lines.append("")

    source = "\n".join(lines)
    out_path.write_text(source, encoding="utf-8")
    return {
        "path": str(out_path),
        "sha256": sha256_bytes(source.encode("utf-8")),
        "forests": len(records),
        "trees": len(function_names),
        "pickle_used": False,
    }


# -- activation view: which parts respond to a real board ---------------------


def correlation_report(
    events: Sequence[BoardEvent], mesh_drives: np.ndarray
) -> dict[str, Any]:
    """Measure what actually responds to ARC-3 boards.

    Three separate questions, answered with numbers rather than assertions:

    1. Do the 22 vendored EEG trees *vary* at all on game boards? If a tree
       returns one constant it is inert here and must not be trusted.
    2. Does each EEG tree's response correlate with the game progress label?
    3. Which of the 2,187 mesh cells carry the largest drive magnitude?

    ``correlate`` returns ``None`` for a constant column rather than 0.0, because
    "no variance" and "zero correlation" are different facts.
    """
    if not events:
        return {"events": 0, "note": "no events captured"}

    trees = np.asarray([event.trees22 for event in events], dtype=np.float64)
    if trees.shape[0] != len(events) or trees.shape[1] != TREE_COUNT:
        raise AssertionError(f"trees matrix {trees.shape}, expected ({len(events)}, {TREE_COUNT})")
    labels = np.asarray([event.label for event in events], dtype=np.float64)

    def correlate(column: np.ndarray) -> float | None:
        if column.size < 2 or float(np.std(column)) == 0.0 or float(np.std(labels)) == 0.0:
            return None
        return float(np.corrcoef(column, labels)[0, 1])

    per_tree = []
    for index in range(TREE_COUNT):
        column = trees[:, index]
        unique = int(np.unique(np.round(column, 9)).size)
        per_tree.append(
            {
                "tree": f"elite_tree_{index:03d}",
                "distinct_outputs": unique,
                "inert": unique <= 1,
                "min": round(float(column.min()), 6),
                "max": round(float(column.max()), 6),
                "label_correlation": None if correlate(column) is None else round(correlate(column), 6),
            }
        )

    inert = [entry["tree"] for entry in per_tree if entry["inert"]]
    correlated = sorted(
        (
            (entry["label_correlation"], entry["tree"])
            for entry in per_tree
            if entry["label_correlation"] is not None
        ),
        key=lambda item: -abs(item[0]),
    )

    drives = np.asarray(mesh_drives, dtype=np.float64)
    mesh_summary: dict[str, Any] = {"cells": MESH_CELLS, "available": False}
    if drives.ndim == 4 and drives.shape[1:] == (3, 27, 27):
        magnitude = np.mean(np.abs(drives), axis=0).ravel()
        order = np.argsort(magnitude)[::-1][:25]
        mesh_summary = {
            "cells": MESH_CELLS,
            "available": True,
            "shape": [int(v) for v in drives.shape],
            "max_abs_drive": round(float(np.max(np.abs(drives))), 6),
            "mean_abs_drive": round(float(np.mean(np.abs(drives))), 6),
            "active_cells": int(np.count_nonzero(magnitude > 0.0)),
            "top_cells": [
                {
                    "cell_index": int(cell),
                    "plane": int(cell // 729),
                    "row": int((cell % 729) // 27),
                    "column": int(cell % 27),
                    "mean_abs_drive": round(float(magnitude[cell]), 6),
                }
                for cell in order
            ],
        }
    elif drives.ndim == 3 and drives.shape == (3, 27, 27):
        magnitude = np.abs(drives).ravel()
        order = np.argsort(magnitude)[::-1][:25]
        mesh_summary = {
            "cells": MESH_CELLS,
            "available": True,
            "shape": [int(v) for v in drives.shape],
            "max_abs_drive": round(float(np.max(np.abs(drives))), 6),
            "mean_abs_drive": round(float(np.mean(np.abs(drives))), 6),
            "active_cells": int(np.count_nonzero(magnitude > 0.0)),
            "top_cells": [
                {
                    "cell_index": int(cell),
                    "plane": int(cell // 729),
                    "row": int((cell % 729) // 27),
                    "column": int(cell % 27),
                    "mean_abs_drive": round(float(magnitude[cell]), 6),
                }
                for cell in order
            ],
        }


    return {
        "events": len(events),
        "positive_labels": int(np.count_nonzero(labels == 1)),
        "eeg_trees": {
            "count": TREE_COUNT,
            "inert_trees": inert,
            "inert_count": len(inert),
            "all_responsive": not inert,
            "strongest_label_correlations": [
                {"tree": name, "correlation": round(float(value), 6)}
                for value, name in correlated[:8]
            ],
            "per_tree": per_tree,
        },
        "mesh": mesh_summary,
        "interpretation": (
            "The 22 trees were fitted to EEG amplitudes. Sharing an index space "
            "with game boards makes them computable here, not correct here. Trust "
            "the ARC-3 forests trained by this module; treat the EEG trees as an "
            "input feature block and read the correlation column as evidence."
        ),
    }


def build_matrices(events: Sequence[BoardEvent]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return ``(bridge132, trees22, labels)`` for the collected events."""
    if not events:
        raise ValueError("no board events were captured; refusing to train on nothing")
    bridge = np.asarray([event.bridge for event in events], dtype=np.float64)
    if bridge.shape[1] != 132:
        raise AssertionError(f"bridge matrix {bridge.shape} is not 132 columns wide")
    trees = np.asarray([event.trees22 for event in events], dtype=np.float64)
    labels = np.asarray([event.label for event in events], dtype=np.int64)
    return bridge, trees, labels


def collect_events(
    config: TrainerConfig, pipeline: Any, ledger: Ledger
) -> tuple[list[BoardEvent], list[str]]:
    """Play every selected offline game and append each board to the ledger."""
    from arc_agi import Arcade  # local import: only exists on a real host
    from arc_agi.base import OperationMode

    game_ids = discover_games(config.environments_dir)
    if not game_ids:
        return [], []
    selected = game_ids[: int(config.max_games)]
    events: list[BoardEvent] = []
    for game_id in selected:
        try:
            arcade = Arcade(
                operation_mode=OperationMode.OFFLINE,
                environments_dir=str(config.environments_dir),
                recordings_dir=str(config.out_dir / "recordings"),
            )
            wrapper = arcade.make(game_id, seed=int(config.seed))
        except Exception:
            ledger.append("game_load_failed", {"game_id": game_id})
            continue
        if wrapper is None:
            ledger.append("game_load_failed", {"game_id": game_id})
            continue
        for episode in range(int(config.episodes_per_game)):
            captured = run_episode(wrapper, game_id, episode, config, pipeline)
            for event in captured:
                event.digest = sha256_bytes(event.bridge.tobytes())
                ledger.append("board_event", event.as_ledger_payload())
            events.extend(captured)
        ledger.append("game_complete", {"game_id": game_id, "events": len(events)})
    return events, selected


def run_arc3_training(config: TrainerConfig) -> dict[str, Any]:
    """Full offline ARC-3 mutagen run: play, bond, cull, export, report.

    Every stage count, score and digest lands in the report so a reader can check
    the cull actually happened rather than trusting the label "22 elite trees".
    """
    from .backbone import gate_project_numpy, latents_from_compact, synthetic_gate_tensors
    from .stack import QuantPipeline

    config = config.resolve()
    out_dir = Path(config.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    ledger = Ledger(out_dir / "arc3_ledger.jsonl")

    pipeline = QuantPipeline(node_id=config.node_id, seed=config.seed)
    if not pipeline.initialize():
        raise RuntimeError("quant pipeline failed to initialize")

    gates = (
        synthetic_gate_tensors()
        if config.use_synthetic_gates
        else load_gate_tensors(config.mesh_dir)
    )
    ledger.append(
        "run_start",
        {
            "gates": {k: gates[k] for k in ("latent_size", "model_digest", "synthetic")},
            "config": {
                "max_games": config.max_games,
                "episodes_per_game": config.episodes_per_game,
                "max_actions": config.max_actions,
                "n_forests": config.n_forests,
                "elite_trees": config.elite_trees,
                "seed": config.seed,
            },
        },
    )

    events, games = collect_events(config, pipeline, ledger)
    report_path = out_dir / "arc3_trainer_report.json"
    if not events:
        report = {
            "status": "no_events",
            "games_available": len(discover_games(config.environments_dir)),
            "games_selected": games,
            "environments_dir": str(config.environments_dir),
            "note": "no offline games produced frames; nothing was trained",
        }
        report_path.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
        return report

    # Mesh drive per event: the same gate projection the EEG bond uses.
    compact_matrix = np.asarray([event.compact44 for event in events], dtype=np.float64)
    drives = np.stack(
        [
            gate_project_numpy(
                latents_from_compact(compact_matrix[index], int(gates["latent_size"])),
                gates["weights"],
                gates["biases"],
            )
            for index in range(compact_matrix.shape[0])
        ]
    )
    ledger.append("mesh_drives", {"count": int(drives.shape[0]), "digest": array_digest(drives)})


    bridge, trees, labels = build_matrices(events)
    feature_matrix = np.concatenate([bridge, trees], axis=1)
    rng = np.random.default_rng(int(config.seed) + 7)
    order = rng.permutation(feature_matrix.shape[0])
    split = max(1, int((1.0 - float(config.val_fraction)) * feature_matrix.shape[0]))
    split = min(split, feature_matrix.shape[0] - 1)
    train_idx, val_idx = order[:split], order[split:]

    X_train, y_train = feature_matrix[train_idx], labels[train_idx]
    X_val, y_val = feature_matrix[val_idx], labels[val_idx]

    stage_counts: dict[str, int] = {}
    records = stage_1_mass_generation(X_train, y_train, config)
    stage_counts["stage_1_mass_generation"] = len(records)
    records = stage_2_coherence_flood(records, X_train, y_train)
    stage_counts["stage_2_coherence_flood"] = len(records)
    records = stage_3_error_correction(records, X_val, y_val)
    stage_counts["stage_3_error_correction"] = len(records)
    records = stage_4_mutation_flood(records, X_val, y_val, config)
    stage_counts["stage_4_mutation_flood"] = len(records)
    elite = stage_5_final_selection(records, config)
    stage_counts["stage_5_final_selection"] = len(elite)

    export = export_forest_python(elite, out_dir / "evolved_arc3_forest.py", config)
    activation = correlation_report(events, drives)
    label_balance = {
        "train_positive": int(np.count_nonzero(y_train)),
        "train_total": int(y_train.size),
        "val_positive": int(np.count_nonzero(y_val)),
        "val_total": int(y_val.size),
    }

    report = {
        "status": "completed",
        "claim": (
            "implemented_unvalidated; becomes verified only when a Modal run reports "
            "status=completed. Trains a progress detector, not an ARC solver."
        ),
        "games": {"selected": games, "count": len(games)},
        "events": len(events),
        "feature_matrix": {
            "bridge_columns": int(bridge.shape[1]),
            "eeg_tree_columns": int(trees.shape[1]),
            "total_columns": int(feature_matrix.shape[1]),
        },
        "gates": {k: gates[k] for k in ("latent_size", "model_digest", "synthetic")},
        "label_balance": label_balance,
        "stage_counts": stage_counts,
        "elite_forests": [record.as_dict() for record in elite],
        "gank_export": export,
        "activation": activation,
        "ledger": {"path": str(out_dir / "arc3_ledger.jsonl"), "events": ledger.count},
    }
    ledger.append("run_end", {"status": "completed", "elite": len(elite)})
    report["ledger"]["events"] = ledger.count
    report_path.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    return report








