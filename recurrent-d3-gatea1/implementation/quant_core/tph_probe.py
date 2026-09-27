"""TPH probe: what a real 1667 checkpoint's 5D priorities do on ARC-3 boards.

This is the first merger step between two runs that already exist on Modal:

  * the 156-clone Ray run (app ``quimb-ray-virtualized-test``,
    ``modal_quimb_ray_test.py`` + ``qubit_clone_ray_cluster.py``): each clone
    loads a *real* .pth from the TPH_1667 volume, runs head surgery
    (``extract_vliw_priorities_via_svd``) to get five routing lanes
    ['alu','valu','load','store','flow'], then transpiles and scores fidelity;
  * the ARC-3 board runs (app ``quant-arc3-trainer``): real offline game frames
    reduced to a 64-value channel vector on the same 132-column bridge the EEG
    bond uses.

The probe asks one question and records one time series per event:

    "When this board's vector is treated the way a TPH checkpoint matrix is
     treated, which of the five lanes does the *same SVD function* emphasize,
     and does that emphasis move as the board changes?"

Implementation (no network, no Ray, no Quimb needed — torch/numpy only):

  1. Load one real .pth head from the mounted TPH_1667 volume
     (``/tph/PTH_Models``), exactly the way ``TPHVolumeHead.__init__`` does:
     torch.load, model_state_dict, prefer token_embedding.weight, else the
     first 2-D float tensor. The mapping bytes are hashed and recorded.
  2. Run the *vendored, verbatim* ``extract_vliw_priorities_via_svd`` on that
     head -> five checkpoint lanes (the "what the checkpoint is").
  3. For each board vector, run the *same function* on a board-derived matrix
     (the 64-vector folded into rows, see :func:`board_matrix`) -> five board
     lanes (the "what the board asks for").
  4. Record per event: checkpoint lanes, board lanes, cosine + L1 distance,
     the winning lane on each side, and the full bond (trees22, compact44,
     tesseract16, mesh drive digest). The ledger keeps the time series; the
     report aggregates per-lane statistics and the per-game lane winners.

What this is and is not
-----------------------
This is a *measurement of lane emphasis*, not training, not a solver, and not
a claim that boards and checkpoints share semantics. Its value is exactly what
the user asked for: "see what the TPH does when trained with ARC AGI data" —
i.e. whether the same SVD lens that sorts checkpoints also sorts boards in a
stable, game-dependent way. If lane emphasis is consistent within a game and
different across games, the TPH lens carries board information and the merger
has something to work with; if it is noise, that is also recorded.

Runs on Modal only, via ``adapters/modal_tph_probe.py``.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

import numpy as np

from .arc3_features import CHANNEL_DIM
from .ledger import Ledger, sha256_bytes

# The five routing lanes, in the exact order the Ray run prints them.
TPH_LANES = ("alu", "valu", "load", "store", "flow")
BOARD_MATRIX_ROWS = 8  # 8 rows x 8 cols = 64 = CHANNEL_DIM, no padding, no loss
BOARD_MATRIX_COLS = 8


@dataclass(frozen=True)
class ProbeConfig:
    """Host-agnostic probe settings. No Modal or Kaggle paths in here."""

    checkpoint_name: str = ""  # empty = first .pth found, recorded in the report
    max_events: int = 2000
    out_dir: Path = Path("/out/tph_probe")
    environments_dir: Path = Path("/sandbox/environment_files")
    tph_dir: Path = Path("/tph/PTH_Models")
    mesh_dir: Path = Path("/mesh")
    max_games: int = 3
    episodes_per_game: int = 1
    max_actions: int = 40
    seed: int = 1234
    node_id: str = "tph-probe"

    def resolve(self) -> "ProbeConfig":
        return ProbeConfig(
            checkpoint_name=str(self.checkpoint_name),
            max_events=int(self.max_events),
            out_dir=Path(self.out_dir),
            environments_dir=Path(self.environments_dir),
            tph_dir=Path(self.tph_dir),
            mesh_dir=Path(self.mesh_dir),
            max_games=int(self.max_games),
            episodes_per_game=int(self.episodes_per_game),
            max_actions=int(self.max_actions),
            seed=int(self.seed),
            node_id=str(self.node_id),
        )


def board_matrix(vector: Sequence[float]) -> np.ndarray:
    """Fold the 64-value channel vector into an 8x8 matrix, losslessly.

    8x8 = 64 = CHANNEL_DIM exactly, so every board feature becomes one matrix
    entry and the SVD sees the whole board state. The fold order is the slot
    order documented in arc3_features (grid, delta, scalars).
    """
    vec = np.asarray(vector, dtype=np.float64).ravel()
    if vec.shape != (CHANNEL_DIM,):
        raise AssertionError(f"board vector {vec.shape}, expected ({CHANNEL_DIM},)")
    return vec.reshape(BOARD_MATRIX_ROWS, BOARD_MATRIX_COLS)


def svd_priorities(matrix: np.ndarray) -> dict[str, float]:
    """The *vendored verbatim* SVD lens applied to any 2-D float matrix."""
    from .vendor.tph_surgery import extract_vliw_priorities_via_svd

    tensor = np.asarray(matrix, dtype=np.float64)
    if tensor.ndim != 2:
        raise AssertionError(f"priority matrix must be 2-D, got {tensor.shape}")
    import torch  # lazy: only needed on a real host

    result = extract_vliw_priorities_via_svd(
        torch.as_tensor(tensor, dtype=torch.float32), list(TPH_LANES), device="cpu"
    )
    lanes = {lane: float(result[lane]) for lane in TPH_LANES}
    total = sum(lanes.values())
    if not 0.99 <= total <= 1.01:
        raise AssertionError(f"lane priorities sum to {total}, expected ~1.0")
    return lanes


def lane_distances(checkpoint: dict[str, float], board: dict[str, float]) -> dict[str, Any]:
    """Cosine similarity, L1 distance, and the winning lane on each side."""
    keys = list(TPH_LANES)
    a = np.array([checkpoint[k] for k in keys], dtype=np.float64)
    b = np.array([board[k] for k in keys], dtype=np.float64)
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    cosine = float(np.dot(a, b) / denom) if denom > 0 else 0.0
    return {
        "cosine": round(cosine, 6),
        "l1": round(float(np.sum(np.abs(a - b))), 6),
        "checkpoint_winner": keys[int(np.argmax(a))],
        "board_winner": keys[int(np.argmax(b))],
        "same_winner": bool(np.argmax(a) == np.argmax(b)),
    }


def load_checkpoint_head(tph_dir: Path, checkpoint_name: str = "") -> dict[str, Any]:
    """Load one real .pth head the way ``TPHVolumeHead.__init__`` does.

    Returns the embedding tensor plus its provenance. Refuses to invent weights:
    no mapping bytes on disk means no probe, not a synthetic stand-in.
    """
    import torch  # lazy: only needed on a real host

    root = Path(tph_dir)
    if checkpoint_name:
        candidates = [root / checkpoint_name]
    else:
        candidates = sorted(root.glob("*.pth"))
    if not candidates or not candidates[0].exists():
        raise FileNotFoundError(
            f"no .pth checkpoint at {candidates[0] if candidates else root} "
            "(mount the TPH_1667 volume at /tph)"
        )
    path = candidates[0]
    raw = path.read_bytes()
    try:
        ckpt = torch.load(str(path), map_location="cpu", weights_only=True)
    except Exception:
        ckpt = torch.load(str(path), map_location="cpu", weights_only=False)
    sd = ckpt.get("model_state_dict", ckpt) if isinstance(ckpt, dict) else ckpt
    mapping_key = ""
    emb = None
    if isinstance(sd, dict):
        for key in ("token_embedding.weight", "embedding.weight"):
            if key in sd:
                emb, mapping_key = sd[key], key
                break
        if emb is None:
            for key, value in sd.items():
                if (
                    hasattr(value, "dim")
                    and value.dim() == 2
                    and value.dtype.is_floating_point
                ):
                    emb, mapping_key = value, str(key)
                    break
    if emb is None:
        raise RuntimeError(
            f"FALSIFICATION GATE: {path.name} has no 2-D embedding tensor "
            "mappable to the 5D routing matrix (same gate the Ray run uses)."
        )
    emb = emb.detach().to("cpu").to(torch.float32)
    return {
        "path": str(path),
        "name": path.name,
        "file_bytes": len(raw),
        "file_sha256": sha256_bytes(raw),
        "mapping_key": mapping_key,
        "embedding_shape": [int(v) for v in emb.shape],
        "embedding": emb,
    }


def run_tph_probe(config: ProbeConfig) -> dict[str, Any]:
    """Play offline ARC-3 games, probe every board, write the time series."""
    from .arc3_trainer import TrainerConfig, collect_events
    from .backbone import (
        array_digest,
        gate_project_numpy,
        latents_from_compact,
        load_gate_tensors,
        synthetic_gate_tensors,
    )
    from .stack import QuantPipeline

    config = config.resolve()
    out_dir = Path(config.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    ledger = Ledger(out_dir / "tph_probe_ledger.jsonl")

    pipeline = QuantPipeline(node_id=config.node_id, seed=config.seed)
    if not pipeline.initialize():
        raise RuntimeError("quant pipeline failed to initialize")

    head = load_checkpoint_head(config.tph_dir, config.checkpoint_name)
    checkpoint_lanes = svd_priorities(head["embedding"].numpy())
    try:
        gates = load_gate_tensors(config.mesh_dir)
    except FileNotFoundError:
        gates = synthetic_gate_tensors()
    router = None
    try:
        from .vendor.tph_surgery import BundleAware5DRouter

        router = BundleAware5DRouter()
    except Exception:
        router = None

    ledger.append(
        "probe_start",
        {
            "checkpoint": {
                k: head[k]
                for k in ("name", "file_bytes", "file_sha256", "mapping_key", "embedding_shape")
            },
            "checkpoint_lanes": {k: round(v, 6) for k, v in checkpoint_lanes.items()},
            "gates": {k: gates[k] for k in ("latent_size", "model_digest", "synthetic")},
            "config": {
                "max_games": config.max_games,
                "episodes_per_game": config.episodes_per_game,
                "max_actions": config.max_actions,
                "seed": config.seed,
            },
        },
    )

    trainer_config = TrainerConfig(
        max_games=config.max_games,
        episodes_per_game=config.episodes_per_game,
        max_actions=config.max_actions,
        seed=config.seed,
        out_dir=out_dir,
        environments_dir=config.environments_dir,
        node_id=config.node_id,
    ).resolve()
    events, games = collect_events(trainer_config, pipeline, ledger)
    events = events[: int(config.max_events)]

    probed: list[dict[str, Any]] = []
    per_game: dict[str, dict[str, Any]] = {}
    for event in events:
        vector = np.asarray(event.bridge[:CHANNEL_DIM], dtype=np.float64)
        board_lanes = svd_priorities(board_matrix(vector))
        distances = lane_distances(checkpoint_lanes, board_lanes)
        drive = gate_project_numpy(
            latents_from_compact(
                np.asarray(event.compact44, dtype=np.float64), int(gates["latent_size"])
            ),
            gates["weights"],
            gates["biases"],
        )
        route_bundle = None
        if router is not None:
            try:
                route = router.route_and_pack(
                    {k: int(v * 10) for k, v in board_lanes.items()}
                )
                route_bundle = (
                    route.get("bundle_type") if isinstance(route, dict) else str(route)
                )
            except Exception:
                route_bundle = None
        payload = {
            "game_id": event.game_id,
            "episode": event.episode,
            "step": event.step,
            "action_id": event.action_id,
            "label": int(event.label),
            "board_lanes": {k: round(v, 6) for k, v in board_lanes.items()},
            "distances": distances,
            "drive_digest": array_digest(drive),
            "drive_mean_abs": round(float(np.mean(np.abs(drive))), 6),
            "route_bundle_type": None if route_bundle is None else str(route_bundle),
        }
        ledger.append("tph_probe_event", payload)
        probed.append(payload)
        slot = per_game.setdefault(
            event.game_id,
            {"events": 0, "cosines": [], "same_winner": 0,
             "lane_wins": {k: 0 for k in TPH_LANES}},
        )
        slot["events"] += 1
        slot["cosines"].append(distances["cosine"])
        slot["same_winner"] += int(distances["same_winner"])
        slot["lane_wins"][distances["board_winner"]] += 1

    games_summary = {}
    for game_id, slot in per_game.items():
        cosines = np.asarray(slot["cosines"], dtype=np.float64)
        games_summary[game_id] = {
            "events": slot["events"],
            "cosine_mean": round(float(cosines.mean()), 6),
            "cosine_std": round(float(cosines.std()), 6),
            "cosine_min": round(float(cosines.min()), 6),
            "cosine_max": round(float(cosines.max()), 6),
            "same_winner_fraction": round(slot["same_winner"] / max(1, slot["events"]), 6),
            "lane_wins": slot["lane_wins"],
            "dominant_board_lane": max(slot["lane_wins"], key=lambda k: slot["lane_wins"][k]),
        }

    all_cosines = np.asarray([p["distances"]["cosine"] for p in probed], dtype=np.float64)
    report = {
        "status": "completed",
        "claim": (
            "implemented_unvalidated; becomes verified only when a Modal run reports "
            "status=completed. A lane-emphasis measurement, not training, not a solver."
        ),
        "checkpoint": {
            k: head[k]
            for k in ("name", "file_bytes", "file_sha256", "mapping_key", "embedding_shape")
        },
        "checkpoint_lanes": {k: round(v, 6) for k, v in checkpoint_lanes.items()},
        "games": {"selected": games, "count": len(games)},
        "events": len(probed),
        "cosine_overall": (
            {
                "mean": round(float(all_cosines.mean()), 6),
                "std": round(float(all_cosines.std()), 6),
                "min": round(float(all_cosines.min()), 6),
                "max": round(float(all_cosines.max()), 6),
            }
            if probed
            else None
        ),
        "games_summary": games_summary,
        "probe_events": probed,
        "ledger": {"path": str(out_dir / "tph_probe_ledger.jsonl"), "events": ledger.count},
    }
    ledger.append(
        "probe_end", {"status": "completed", "events": len(probed), "games": len(games)}
    )
    report["ledger"]["events"] = ledger.count
    (out_dir / "tph_probe_report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True), encoding="utf-8"
    )
    return report




