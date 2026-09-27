"""Append-only event ledger — seed of the particle-ledger P1/P3 items.

One JSON line per captured event: digests, byte counts and scalar metrics only.
No large tensor blobs per ordinary step. ``parent_event_id`` is explicit so a
replay can rebuild the exact order without trusting wall-clock time.
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any

CHUNK = 1024 * 1024


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(CHUNK), b""):
            digest.update(block)
    return digest.hexdigest()


class Ledger:
    """Minimal append-only JSONL ledger with an explicit parent chain."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.count = 0
        self.last_event_id: str | None = None

    def append(self, kind: str, payload: dict[str, Any]) -> dict[str, Any]:
        body = {
            "kind": str(kind),
            "parent_event_id": self.last_event_id,
            "payload_sha256": sha256_bytes(
                json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode()
            ),
            "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            **payload,
        }
        event_id = sha256_bytes(
            json.dumps([self.last_event_id, body["payload_sha256"], self.count], separators=(",", ":")).encode()
        )[:16]
        body["event_id"] = event_id
        with open(self.path, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(body, sort_keys=True, separators=(",", ":"), default=str) + "\n")
        self.count += 1
        self.last_event_id = event_id
        return body

    def read_all(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        return [json.loads(line) for line in self.path.read_text(encoding="utf-8").splitlines() if line.strip()]
