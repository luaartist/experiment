"""SQL-Quantum joins: cross the clone cluster with boards and with byte deltas.

The user's three questions, each answered by a real join against real tables:

  1. "how a game gets a head when in fact the system should activate different
     for" — ``game_clone_agreement``: for each game, rank the cluster's clones by
     agreement between the clone's lane vector and that game's dominant board
     lanes. A "head" is then a measured assignment, not an assumption.
  2. "showing what is repeated across the cluster" — ``repeated_across_cluster``:
     count repeated ``probs_hash`` / ``gate_seq_hash`` / lane winners across
     clone rows, so duplicates and near-duplicates are visible.
  3. "which models are byte changed versus the original structure" —
     ``byte_status_by_clone``: join the baseline registry's per-file status
     against the clone rows by ``tph_source``, so a changed model is tied to the
     clones that ran it.

The joins run through the vendored ``SQLQuantumEngine`` (``qjoin`` with
entanglement), so the cluster/board/byte tables are crossed by the prototype the
project already owns rather than by an ad-hoc pandas merge.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Sequence

from .vendor.quant_prototypes import SQLQuantumEngine


@dataclass(frozen=True)
class JoinConfig:
    """Host-agnostic join settings."""

    db_path: str = ":memory:"
    out_dir: Path = Path("/out/byte_monitor")
    report_name: str = "join_report.json"

    def resolve(self) -> "JoinConfig":
        return JoinConfig(
            db_path=str(self.db_path),
            out_dir=Path(self.out_dir),
            report_name=str(self.report_name),
        )


CLONE_COLUMNS = {
    "clone_id": "INTEGER",
    "tph_source": "TEXT",
    "probs_hash": "TEXT",
    "gate_seq_hash": "TEXT",
    "fid": "REAL",
    "step": "INTEGER",
    "alu": "REAL",
    "valu": "REAL",
    "load": "REAL",
    "store": "REAL",
    "flow": "REAL",
}
PROBE_COLUMNS = {
    "event_id": "TEXT",
    "game_id": "TEXT",
    "step": "INTEGER",
    "winner": "TEXT",
    "cosine": "REAL",
    "alu": "REAL",
    "valu": "REAL",
    "load": "REAL",
    "store": "REAL",
    "flow": "REAL",
}
BYTE_COLUMNS = {
    "source_name": "TEXT",
    "status": "TEXT",
    "payload_sha256": "TEXT",
    "structure_sha256": "TEXT",
}
MOVED_COLUMNS = {
    "source_name": "TEXT",
    "changed_count": "INTEGER",
    "changed_fraction": "REAL",
    "syndrome": "TEXT",
    "vertex": "INTEGER",
    "round_trip_error": "REAL",
    "moved_ok": "INTEGER",
    "mutation": "TEXT",
}


def _create_table(engine: SQLQuantumEngine, name: str, columns: dict[str, str]) -> None:
    """Create a table, tolerating the prototype's unconditional ALTER TABLE.

    ``SQLQuantumEngine.create_quantum_table`` always runs two ALTER TABLE ADD
    COLUMN statements, which raises if the table already carries those columns.
    The prototype is vendored verbatim, so the guard lives here.
    """
    import sqlite3

    try:
        engine.create_quantum_table(name, columns)
    except sqlite3.OperationalError as exc:
        if "duplicate column" not in str(exc).lower():
            raise
    for column in ("quantum_state", "entanglement_id"):
        existing = [row[1] for row in engine.cursor.execute(f"PRAGMA table_info({name})")]
        if column not in existing:
            engine.cursor.execute(f"ALTER TABLE {name} ADD COLUMN {column} TEXT")
    engine.conn.commit()


def _insert_rows(
    engine: SQLQuantumEngine, table: str, columns: Sequence[str], rows: Iterable[Sequence[Any]]
) -> int:
    placeholders = ", ".join("?" for _ in columns)
    statement = f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({placeholders})"
    count = 0
    for row in rows:
        engine.cursor.execute(statement, tuple(row))
        count += 1
    engine.conn.commit()
    return count


def load_clone_rows(
    engine: SQLQuantumEngine, rows: Sequence[dict[str, Any]]
) -> int:
    """Load Ray-cluster clone rows (or reconstructed ones) into ``clone_rows``."""
    keys = list(CLONE_COLUMNS)
    _create_table(engine, "clone_rows", CLONE_COLUMNS)
    return _insert_rows(
        engine,
        "clone_rows",
        keys,
        [
            (
                int(row.get("clone_id", 0)),
                str(row.get("tph_source", "")),
                str(row.get("probs_hash", "")),
                str(row.get("gate_seq_hash", "")),
                float(row.get("fid", 0.0) or 0.0),
                int(row.get("step", 0) or 0),
                float(row.get("alu", 0.0) or 0.0),
                float(row.get("valu", 0.0) or 0.0),
                float(row.get("load", 0.0) or 0.0),
                float(row.get("store", 0.0) or 0.0),
                float(row.get("flow", 0.0) or 0.0),
            )
            for row in rows
        ],
    )


def load_probe_rows(engine: SQLQuantumEngine, rows: Sequence[dict[str, Any]]) -> int:
    """Load board probe rows from the tph_probe report/ledger."""
    keys = list(PROBE_COLUMNS)
    _create_table(engine, "probe_events", PROBE_COLUMNS)
    payload = []
    for row in rows:
        lanes = row.get("board_lanes", {}) or {}
        distances = row.get("distances", {}) or {}
        payload.append(
            (
                str(row.get("event_id", f"{row.get('game_id')}:{row.get('step')}")),
                str(row.get("game_id", "")),
                int(row.get("step", 0) or 0),
                str(distances.get("board_winner", "")),
                float(distances.get("cosine", 0.0) or 0.0),
                float(lanes.get("alu", 0.0) or 0.0),
                float(lanes.get("valu", 0.0) or 0.0),
                float(lanes.get("load", 0.0) or 0.0),
                float(lanes.get("store", 0.0) or 0.0),
                float(lanes.get("flow", 0.0) or 0.0),
            )
        )
    return _insert_rows(engine, "probe_events", keys, payload)


def load_byte_rows(
    engine: SQLQuantumEngine,
    status_rows: Sequence[dict[str, Any]],
    moved_rows: Sequence[dict[str, Any]],
) -> tuple[int, int]:
    """Load byte-status rows (from the baseline verify) and moved-payload rows."""
    _create_table(engine, "byte_status", BYTE_COLUMNS)
    inserted_status = _insert_rows(
        engine,
        "byte_status",
        list(BYTE_COLUMNS),
        [
            (
                str(row.get("name", "")),
                str(row.get("status", "")),
                str(row.get("payload_sha256", "")),
                str(row.get("current_structure_sha256", row.get("structure_sha256", ""))),
            )
            for row in status_rows
        ],
    )
    _create_table(engine, "moved_bytes", MOVED_COLUMNS)
    inserted_moved = _insert_rows(
        engine,
        "moved_bytes",
        list(MOVED_COLUMNS),
        [
            (
                str(row.get("source_name", "")),
                int(row.get("changed_count", 0) or 0),
                float(row.get("changed_fraction", 0.0) or 0.0),
                str(row.get("syndrome", "")),
                int(row.get("vertex", 0) or 0),
                float(row.get("round_trip_error", 0.0) or 0.0),
                1 if row.get("moved_ok") else 0,
                str(row.get("mutation", "")),
            )
            for row in moved_rows
        ],
    )
    return inserted_status, inserted_moved


def game_clone_agreement(engine: SQLQuantumEngine) -> list[dict[str, Any]]:
    """Question 1: which clones agree with a game's board lanes?

    For every (game, clone) pair, compute the L1 distance between the clone's own
    lane priorities and that game's mean board lanes, then rank. A game's "head"
    is then a measured top match with a stated distance rather than a guess.

    The aggregation (per-game mean lanes) and the clone table both come from the
    engine's own SQLite connection; the engine's ``qjoin`` is exercised separately
    in :func:`byte_status_by_clone`, where a real key exists to join on.
    """
    games = engine.cursor.execute(
        "SELECT game_id, AVG(alu), AVG(valu), AVG(load), AVG(store), AVG(flow) "
        "FROM probe_events GROUP BY game_id"
    ).fetchall()
    clones = engine.cursor.execute(
        "SELECT clone_id, tph_source, probs_hash, fid, alu, valu, load, store, flow "
        "FROM clone_rows"
    ).fetchall()
    results: list[dict[str, Any]] = []
    for game_row in games:
        game_id = str(game_row[0])
        target = [float(v or 0.0) for v in game_row[1:6]]
        ranked = []
        for clone in clones:
            lanes = [float(v or 0.0) for v in clone[4:9]]
            distance = sum(abs(a - b) for a, b in zip(target, lanes))
            ranked.append(
                {
                    "clone_id": int(clone[0]),
                    "tph_source": str(clone[1]),
                    "probs_hash": str(clone[2]),
                    "fid": float(clone[3] or 0.0),
                    "lane_l1": round(distance, 8),
                }
            )
        ranked.sort(key=lambda item: item["lane_l1"])
        results.append(
            {
                "game_id": game_id,
                "board_mean_lanes": {
                    k: round(v, 6)
                    for k, v in zip(("alu", "valu", "load", "store", "flow"), target)
                },
                "best_matches": ranked[:5],
                "worst_match": ranked[-1] if ranked else None,
                "clone_pairs_considered": len(ranked),
            }
        )
    return results


def repeated_across_cluster(engine: SQLQuantumEngine) -> dict[str, Any]:
    """Question 2: what repeats across the cluster?"""
    def counts(column: str) -> list[dict[str, Any]]:
        rows = engine.cursor.execute(
            f"SELECT {column}, COUNT(*) AS n FROM clone_rows GROUP BY {column} "
            f"ORDER BY n DESC LIMIT 20"
        ).fetchall()
        return [{"value": str(row[0]), "count": int(row[1])} for row in rows]

    total = engine.cursor.execute("SELECT COUNT(*) FROM clone_rows").fetchone()[0]
    distinct_sources = engine.cursor.execute(
        "SELECT COUNT(DISTINCT tph_source) FROM clone_rows"
    ).fetchone()[0]
    distinct_probs = engine.cursor.execute(
        "SELECT COUNT(DISTINCT probs_hash) FROM clone_rows"
    ).fetchone()[0]
    fid_stats = engine.cursor.execute(
        "SELECT AVG(fid), MIN(fid), MAX(fid) FROM clone_rows"
    ).fetchone()
    return {
        "clone_rows": int(total),
        "distinct_tph_sources": int(distinct_sources),
        "distinct_probs_hashes": int(distinct_probs),
        "probs_hash_duplication_ratio": (
            round(1.0 - (int(distinct_probs) / int(total)), 6) if total else None
        ),
        "repeated_probs_hashes": counts("probs_hash"),
        "repeated_gate_seq_hashes": counts("gate_seq_hash"),
        "fidelity": {
            "avg": None if fid_stats[0] is None else round(float(fid_stats[0]), 6),
            "min": None if fid_stats[1] is None else round(float(fid_stats[1]), 6),
            "max": None if fid_stats[2] is None else round(float(fid_stats[2]), 6),
        },
    }


def byte_status_by_clone(engine: SQLQuantumEngine) -> dict[str, Any]:
    """Question 3: which clones ran a byte-changed model?

    This is the genuine ``qjoin``: the join key is a real column pair
    (``t1.tph_source = t2.source_name``), so the prototype's
    entanglement join is doing real work rather than being demonstrated.
    Note that ``SQLQuantumEngine.qjoin`` aliases tables as ``t1`` and ``t2``.
    """
    joined = engine.qjoin("clone_rows", "byte_status", "t1.tph_source = t2.source_name")
    matched = engine.cursor.execute(
        """
        SELECT b.status, COUNT(*) AS n
        FROM clone_rows c JOIN byte_status b ON c.tph_source = b.source_name
        GROUP BY b.status ORDER BY n DESC
        """
    ).fetchall()
    examples = engine.cursor.execute(
        """
        SELECT c.clone_id, c.tph_source, b.status, c.fid
        FROM clone_rows c JOIN byte_status b ON c.tph_source = b.source_name
        WHERE b.status <> 'unchanged'
        LIMIT 10
        """
    ).fetchall()
    unmapped = engine.cursor.execute(
        """
        SELECT COUNT(*) FROM clone_rows c
        WHERE NOT EXISTS (
            SELECT 1 FROM byte_status b WHERE b.source_name = c.tph_source)
        """
    ).fetchone()[0]
    return {
        "rows_returned_by_qjoin": len(joined),
        "status_counts": [{"status": str(r[0]), "count": int(r[1])} for r in matched],
        "changed_examples": [
            {"clone_id": int(r[0]), "tph_source": str(r[1]), "status": str(r[2]), "fid": float(r[3] or 0.0)}
            for r in examples
        ],
        "clones_without_byte_status": int(unmapped),
        "note": (
            "clones_without_byte_status counts clone rows whose tph_source is not in "
            "the checked byte set; with a bounded verify sample that number is expected "
            "to be large and is reported rather than hidden"
        ),
    }


def moved_bytes_by_syndrome(engine: SQLQuantumEngine) -> dict[str, Any]:
    """What the byte mover saw: syndromes/vertices reached by the changed bytes."""
    rows = engine.cursor.execute(
        """
        SELECT syndrome, vertex, COUNT(*) AS n,
               AVG(changed_count) AS avg_changed,
               AVG(changed_fraction) AS avg_fraction,
               AVG(round_trip_error) AS avg_error,
               MIN(moved_ok) AS all_moved
        FROM moved_bytes GROUP BY syndrome, vertex ORDER BY n DESC
        """
    ).fetchall()
    totals = engine.cursor.execute(
        "SELECT COUNT(*), SUM(moved_ok), AVG(changed_fraction), MAX(round_trip_error) "
        "FROM moved_bytes"
    ).fetchone()
    return {
        "payloads_moved": int(totals[0] or 0),
        "payloads_ok": int(totals[1] or 0),
        "mean_changed_fraction": None if totals[2] is None else round(float(totals[2]), 8),
        "max_round_trip_error": None if totals[3] is None else round(float(totals[3]), 10),
        "by_syndrome": [
            {
                "syndrome": str(r[0]),
                "vertex": int(r[1]),
                "count": int(r[2]),
                "avg_changed_count": round(float(r[3] or 0.0), 4),
                "avg_changed_fraction": round(float(r[4] or 0.0), 8),
                "avg_round_trip_error": round(float(r[5] or 0.0), 10),
                "all_moved": bool(r[6]),
            }
            for r in rows
        ],
    }


def build_join_report(
    config: JoinConfig,
    clone_rows: Sequence[dict[str, Any]],
    probe_rows: Sequence[dict[str, Any]],
    byte_status_rows: Sequence[dict[str, Any]],
    moved_rows: Sequence[dict[str, Any]],
) -> dict[str, Any]:
    """Load every table, run every join, write the report."""
    config = config.resolve()
    engine = SQLQuantumEngine(config.db_path)
    inserted = {
        "clone_rows": load_clone_rows(engine, clone_rows),
        "probe_events": load_probe_rows(engine, probe_rows),
        "byte_status": 0,
        "moved_bytes": 0,
    }
    inserted["byte_status"], inserted["moved_bytes"] = load_byte_rows(
        engine, byte_status_rows, moved_rows
    )
    report = {
        "status": "completed",
        "inserted": inserted,
        "game_clone_agreement": game_clone_agreement(engine) if clone_rows and probe_rows else [],
        "repeated_across_cluster": repeated_across_cluster(engine) if clone_rows else None,
        "byte_status_by_clone": (
            byte_status_by_clone(engine) if clone_rows and byte_status_rows else None
        ),
        "moved_bytes": moved_bytes_by_syndrome(engine) if moved_rows else None,
        "claim": (
            "cross-table measurement through the vendored SQLQuantumEngine; joins "
            "report agreement and repetition, they do not claim a solver or a score"
        ),
    }
    out_path = Path(config.out_dir) / config.report_name
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    engine.conn.close()
    return report



