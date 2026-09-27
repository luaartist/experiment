"""Byte monitor: run the mover, the baseline, the joins and the fade comparison.

One entry point, four measurements, one report. It exists so the user's chain

    "have the quant prototypes handle actually moving the byte data that is
     changed -> then examine faded memory side by side"

is a single Modal call rather than four manual steps, and so the four results land
in one ledger that can be joined afterwards.

Order of operations (each stage's output feeds the next where it can):

    1. byte mover      — diff a real .pth against a synthetic mutation of itself,
                         push the CHANGED bytes through the prototypes, record
                         hops/digests (``moved_events``)
    2. baseline        — build (write-once) or verify the unaltered library
                         fingerprint; report which models are byte-changed vs the
                         original structure (``byte_report``)
    3. board probe     — reuse ``tph_probe`` to get board lanes + labels, then
                         join games x clones x byte status through the
                         SQLQuantumEngine (``join_report``)
    4. faded memory    — raw vs reservoir vs exponential fade on the same series,
                         scored identically (``fade_report``)

Nothing here modifies the model library, and nothing is deleted. Modal-only
execution via ``adapters/modal_byte_monitor.py``.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

import numpy as np

from .baseline_registry import RegistryConfig, build_registry, verify_registry
from .byte_mover import diff_bytes, move_through_stack, synthetic_mutation
from .faded_memory import FadeConfig, build_fade_report
from .ledger import Ledger, sha256_bytes
from .sql_joins import JoinConfig, build_join_report
from .stack import QuantPipeline


@dataclass(frozen=True)
class MonitorConfig:
    """Host-agnostic settings for the whole monitor."""

    tph_dir: Path = Path("/tph/PTH_Models")
    out_dir: Path = Path("/out/byte_monitor")
    mesh_dir: Path = Path("/mesh")
    environments_dir: Path = Path("/sandbox/environment_files")
    checkpoint_name: str = ""
    max_files: int = 0
    build_baseline: bool = False
    force_baseline: bool = False
    move_files: int = 2
    cluster_clones: int = 8
    max_games: int = 3
    episodes_per_game: int = 1
    max_actions: int = 40
    max_events: int = 2000
    seed: int = 1234
    node_id: str = "byte-monitor"

    def resolve(self) -> "MonitorConfig":
        return MonitorConfig(
            tph_dir=Path(self.tph_dir),
            out_dir=Path(self.out_dir),
            mesh_dir=Path(self.mesh_dir),
            environments_dir=Path(self.environments_dir),
            checkpoint_name=str(self.checkpoint_name),
            max_files=int(self.max_files),
            build_baseline=bool(self.build_baseline),
            force_baseline=bool(self.force_baseline),
            move_files=int(self.move_files),
            cluster_clones=int(self.cluster_clones),
            max_games=int(self.max_games),
            episodes_per_game=int(self.episodes_per_game),
            max_actions=int(self.max_actions),
            max_events=int(self.max_events),
            seed=int(self.seed),
            node_id=str(self.node_id),
        )


def move_changed_bytes(
    config: MonitorConfig, pipeline: QuantPipeline, ledger: Ledger
) -> list[dict[str, Any]]:
    """Diff real files against synthetic mutations and move the changed bytes.

    The mutation is the *self-test*: the library itself must stay pristine, so the
    only honest way to exercise the changed-byte path today is to mutate a copy in
    memory. Every row is tagged ``mutation: synthetic_self_test`` so no reader can
    mistake it for a real model edit.
    """
    files = sorted(Path(config.tph_dir).glob("*.pth"))
    if config.checkpoint_name:
        files = [p for p in files if p.name == config.checkpoint_name] or files[:1]
    files = files[: max(1, int(config.move_files))]
    rows: list[dict[str, Any]] = []
    for index, path in enumerate(files):
        baseline = path.read_bytes()
        mutated = synthetic_mutation(baseline)
        payload = diff_bytes(baseline, mutated)
        moved = move_through_stack(payload, pipeline, index=index)
        row = {
            "source_name": path.name,
            "mutation": "synthetic_self_test",
            "file_nbytes": len(baseline),
            "changed_count": payload.changed_count,
            "changed_fraction": payload.changed_fraction,
            "syndrome": moved["syndrome"],
            "vertex": moved["vertex"],
            "round_trip_error": moved["round_trip_error"],
            "moved_ok": moved["moved_ok"],
            "quantum_bytes": moved["quantum_bytes"],
            "hops": moved["hops"],
            "coords5d": moved["coords5d"],
        }
        ledger.append("moved_bytes", row)
        rows.append(row)
    return rows


def _clone_rows_from_cluster_rows(cluster_rows: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """Normalise Ray-cluster rows into the join table's shape.

    Accepts either the raw ``clones.db`` rows (``priorities`` as a dict) or the
    already-flattened shape, so the join works with what the Ray run can hand over
    without rewriting that run's output format.
    """
    normalised: list[dict[str, Any]] = []
    for row in cluster_rows:
        priorities = row.get("priorities") or {}
        normalised.append(
            {
                "clone_id": int(row.get("clone_id", 0) or 0),
                "tph_source": str(row.get("tph_source", "")),
                "probs_hash": str(row.get("probs_hash", "")),
                "gate_seq_hash": str(row.get("gate_seq_hash", "")),
                "fid": float(row.get("fid", 0.0) or 0.0),
                "step": int(row.get("step", 0) or 0),
                "alu": float(priorities.get("alu", row.get("alu", 0.0)) or 0.0),
                "valu": float(priorities.get("valu", row.get("valu", 0.0)) or 0.0),
                "load": float(priorities.get("load", row.get("load", 0.0)) or 0.0),
                "store": float(priorities.get("store", row.get("store", 0.0)) or 0.0),
                "flow": float(priorities.get("flow", row.get("flow", 0.0)) or 0.0),
            }
        )
    return normalised


def reconstruct_clone_rows(
    config: MonitorConfig, ledger: Ledger
) -> list[dict[str, Any]]:
    """Durably "pull clones": recompute each checkpoint's lanes via the SVD lens.

    The Ray run's clones are ephemeral actors — there is nothing to pull after the
    container stops, which is exactly the gap the user pointed at. This function
    closes it the only honest way available: it re-runs the *same* vendored SVD
    function on real checkpoints from the library, so the clone table is
    reproducible from the volume alone, at any time, without the cluster.

    These rows are the durable equivalent of clone rows, not the Ray run's actor
    rows, and the report says so in ``cluster_rows.source``.
    """
    from .tph_probe import svd_priorities, load_checkpoint_head  # noqa: F401 (guard)

    files = sorted(Path(config.tph_dir).glob("*.pth"))
    if config.checkpoint_name:
        files = [p for p in files if p.name == config.checkpoint_name] or files[:1]
    limit = int(config.cluster_clones)
    if limit > 0:
        files = files[:limit]
    rows: list[dict[str, Any]] = []
    for clone_id, path in enumerate(files):
        try:
            head = load_checkpoint_head(config.tph_dir, path.name)
            lanes = svd_priorities(head["embedding"].numpy())
        except Exception as exc:
            ledger.append(
                "clone_reconstruct_failed",
                {"name": path.name, "error": f"{type(exc).__name__}: {exc}"},
            )
            continue
        lane_vector = ",".join(f"{lanes[lane]:.6f}" for lane in ("alu", "valu", "load", "store", "flow"))
        row = {
            "clone_id": clone_id,
            "tph_source": path.name,
            "probs_hash": sha256_bytes(lane_vector.encode())[:16],
            "gate_seq_hash": sha256_bytes(head["file_sha256"].encode())[:16],
            "fid": 1.0,  # no circuit is run here; recorded as a constant and flagged
            "step": 0,
            "alu": lanes["alu"],
            "valu": lanes["valu"],
            "load": lanes["load"],
            "store": lanes["store"],
            "flow": lanes["flow"],
        }
        ledger.append(
            "clone_reconstructed",
            {
                "clone_id": row["clone_id"],
                "tph_source": row["tph_source"],
                "probs_hash": row["probs_hash"],
                "lanes": {k: round(v, 6) for k, v in lanes.items()},
                "fid_note": "constant 1.0: no circuit executed in this stage",
            },
        )
        rows.append(row)
    return rows


def probe_boards(
    config: MonitorConfig, ledger: Ledger
) -> dict[str, Any]:
    """Run the existing TPH probe to get board lanes + labels for the joins."""
    from .tph_probe import ProbeConfig, run_tph_probe

    probe_report = run_tph_probe(
        ProbeConfig(
            checkpoint_name=config.checkpoint_name,
            max_events=int(config.max_events),
            out_dir=Path(config.out_dir) / "probe",
            environments_dir=config.environments_dir,
            tph_dir=config.tph_dir,
            mesh_dir=config.mesh_dir,
            max_games=int(config.max_games),
            episodes_per_game=int(config.episodes_per_game),
            max_actions=int(config.max_actions),
            seed=int(config.seed),
            node_id=config.node_id,
        ).resolve()
    )
    ledger.append(
        "probe_summary",
        {
            "status": probe_report.get("status"),
            "events": probe_report.get("events"),
            "checkpoint": probe_report.get("checkpoint", {}).get("name"),
        },
    )
    return probe_report


def run_byte_monitor(config: MonitorConfig) -> dict[str, Any]:
    """Run all four measurements and write one combined report."""
    config = config.resolve()
    out_dir = Path(config.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    ledger = Ledger(out_dir / "byte_monitor_ledger.jsonl")

    pipeline = QuantPipeline(node_id=config.node_id, seed=config.seed)
    if not pipeline.initialize():
        raise RuntimeError("quant pipeline failed to initialize")

    registry_config = RegistryConfig(
        tph_dir=config.tph_dir,
        out_dir=out_dir,
        max_files=config.max_files,
        force=config.force_baseline,
        node_id=config.node_id,
    )

    stage_errors: dict[str, str] = {}
    moved_rows: list[dict[str, Any]] = []
    byte_report: dict[str, Any]
    cluster_rows: list[dict[str, Any]] = []
    probe_report: dict[str, Any] = {}
    fade_report: dict[str, Any] = {}
    join_report: dict[str, Any] = {}

    try:
        moved_rows = move_changed_bytes(config, pipeline, ledger)
    except Exception as exc:  # a missing library must not lose the other stages
        stage_errors["byte_mover"] = f"{type(exc).__name__}: {exc}"

    try:
        if config.build_baseline:
            registry = build_registry(registry_config, ledger)
            byte_report = {
                "status": "built",
                "file_count": registry["file_count"],
                "complete_library": registry["complete_library"],
                "max_files_applied": registry["max_files_applied"],
            }
        else:
            byte_report = verify_registry(registry_config, ledger)
    except Exception as exc:
        stage_errors["baseline"] = f"{type(exc).__name__}: {exc}"
        byte_report = {"status": "error", "detail": stage_errors["baseline"]}

    try:
        probe_report = probe_boards(config, ledger)
    except Exception as exc:
        stage_errors["probe"] = f"{type(exc).__name__}: {exc}"

    # The Ray run's actors are ephemeral, so "pull clones" is done durably here:
    # recompute each checkpoint's lanes with the SAME SVD lens the Ray run uses.
    cluster_rows = reconstruct_clone_rows(config, ledger)
    if not cluster_rows:
        stage_errors["cluster_rows"] = "no checkpoints available to reconstruct clones from"

    probe_events = probe_report.get("probe_events", []) or []
    if cluster_rows and probe_events:
        try:
            join_report = build_join_report(
                JoinConfig(db_path=":memory:", out_dir=out_dir),
                clone_rows=cluster_rows,
                probe_rows=probe_events,
                byte_status_rows=(
                    byte_report.get("files")
                    or byte_report.get("changed_files")
                    or []
                ),
                moved_rows=moved_rows,
            )
        except Exception as exc:
            stage_errors["joins"] = f"{type(exc).__name__}: {exc}"

    if probe_events:
        try:
            # All three fade methods consume the same five-lane series, so the only
            # thing that differs between them is memory. Anything else would not be
            # a like-for-like comparison.
            lanes_matrix = np.asarray(
                [
                    [
                        float(event["board_lanes"].get(lane, 0.0))
                        for lane in ("alu", "valu", "load", "store", "flow")
                    ]
                    for event in probe_events
                ],
                dtype=np.float64,
            )
            labels = np.asarray(
                [int(event.get("label", 0)) for event in probe_events], dtype=np.int64
            )
            fade_report = build_fade_report(
                lanes_matrix, lanes_matrix, labels,
                FadeConfig(out_dir=out_dir, seed=config.seed),
            )
        except Exception as exc:
            stage_errors["faded_memory"] = f"{type(exc).__name__}: {exc}"


    report = {
        "status": "completed" if not stage_errors else "completed_with_stage_errors",
        "config": {
            "tph_dir": str(config.tph_dir),
            "out_dir": str(config.out_dir),
            "max_files": config.max_files,
            "move_files": config.move_files,
            "build_baseline": config.build_baseline,
            "max_games": config.max_games,
            "max_events": config.max_events,
        },
        "stage_errors": stage_errors,
        "byte_mover": {
            "payloads": len(moved_rows),
            "all_moved_ok": bool(moved_rows) and all(row["moved_ok"] for row in moved_rows),
            "rows": [
                {
                    k: row[k]
                    for k in (
                        "source_name", "mutation", "changed_count", "changed_fraction",
                        "syndrome", "vertex", "round_trip_error", "moved_ok",
                    )
                }
                for row in moved_rows
            ],
        },
        "baseline": byte_report,
        "cluster_rows": {
            "count": len(cluster_rows),
            "source": "reconstructed_from_library_with_the_same_svd_lens",
            "sample": cluster_rows[:3],
        },
        "probe": {
            "status": probe_report.get("status"),
            "events": probe_report.get("events"),
            "checkpoint": probe_report.get("checkpoint", {}).get("name"),
        },
        "joins": join_report,
        "faded_memory": fade_report,
        "ledger": {"path": str(out_dir / "byte_monitor_ledger.jsonl"), "events": ledger.count},
        "claim": (
            "four measurements over real files and real boards: byte movement through the "
            "prototypes, an unaltered structural baseline, cross-table joins, and a like-for-"
            "like fade comparison. None of these is an ARC solver or a score."
        ),
    }
    ledger.append("run_end", {"status": report["status"], "stage_errors": stage_errors})
    report["ledger"]["events"] = ledger.count
    (out_dir / "byte_monitor_report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True, default=str), encoding="utf-8"
    )
    return report


