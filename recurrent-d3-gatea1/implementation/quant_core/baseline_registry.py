"""Baseline registry: the unaltered clone-of-record for the 1667 library.

The user's requirement: "we need a clone of the 1667 there also that arent
altered when monitoring the byte change ... showing which models are byte
changed versus the original structure".

So the registry is deliberately *write-once*:

  * ``build`` mode records, per .pth file: size, payload sha256, structure
    digest, and the leading container uint32s. It refuses to overwrite an
    existing registry unless ``force`` is set, because a baseline you can quietly
    rewrite is not a baseline.
  * ``verify`` mode re-reads the library and compares against that record,
    reporting per file: unchanged / payload_changed / structure_changed /
    size_changed / missing / new. Nothing is repaired, nothing is deleted — a
    changed file is *reported*, never fixed.

"Which models are byte changed versus the original structure" therefore has a
precise answer here: payload hash differs while the structure digest matches
means the weights moved inside an intact container; a structure change means the
container itself was rebuilt.

This module never writes to the model library. It only reads, and writes its own
registry into the output volume. Modal-only execution.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .byte_mover import container_structure_digest, struct_view
from .ledger import Ledger, sha256_bytes


@dataclass(frozen=True)
class RegistryConfig:
    """Host-agnostic registry settings. No Modal or Kaggle paths in here."""

    tph_dir: Path = Path("/tph/PTH_Models")
    out_dir: Path = Path("/out/byte_monitor")
    registry_name: str = "baseline_registry.json"
    max_files: int = 0  # 0 = every file found; a bound is recorded when used
    pattern: str = "*.pth"
    force: bool = False
    node_id: str = "byte-monitor"

    def resolve(self) -> "RegistryConfig":
        return RegistryConfig(
            tph_dir=Path(self.tph_dir),
            out_dir=Path(self.out_dir),
            registry_name=str(self.registry_name),
            max_files=int(self.max_files),
            pattern=str(self.pattern),
            force=bool(self.force),
            node_id=str(self.node_id),
        )


def list_library(tph_dir: Path, pattern: str = "*.pth", max_files: int = 0) -> list[Path]:
    """Every model file in the library, or a bounded, *recorded* prefix of it."""
    files = sorted(Path(tph_dir).glob(pattern))
    if max_files and max_files > 0:
        files = files[:max_files]
    return files


def fingerprint(path: Path) -> dict[str, Any]:
    """Per-file record: size, payload digest, structure digest, container facts."""
    raw = path.read_bytes()
    view = struct_view(raw)
    return {
        "name": path.name,
        "nbytes": int(view["nbytes"]),
        "is_zip": bool(view["is_zip"]),
        "leading_uint32s": list(view["leading_uint32s"]),
        "payload_sha256": sha256_bytes(raw),
        "structure_sha256": container_structure_digest(raw),
    }


def build_registry(config: RegistryConfig, ledger: Ledger) -> dict[str, Any]:
    """Record the baseline once. Refuses to clobber unless ``force`` is set."""
    config = config.resolve()
    registry_path = Path(config.out_dir) / config.registry_name
    if registry_path.exists() and not config.force:
        raise FileExistsError(
            f"baseline registry already exists at {registry_path}; a baseline that "
            "can be silently rewritten is not a baseline (pass force=True to rebuild "
            "deliberately, and say so in the report)"
        )
    files = list_library(config.tph_dir, config.pattern, config.max_files)
    if not files:
        raise FileNotFoundError(
            f"no model files matching {config.pattern} under {config.tph_dir} "
            "(mount the TPH_1667 volume at /tph)"
        )
    # complete_library must be measured against the *unsliced* library, otherwise
    # any bounded run would report itself as complete by comparing to its own tail.
    full_library_count = len(sorted(Path(config.tph_dir).glob(config.pattern)))
    records: dict[str, dict[str, Any]] = {}
    for path in files:
        record = fingerprint(path)
        records[record["name"]] = record
        ledger.append(
            "baseline_file",
            {
                "name": record["name"],
                "nbytes": record["nbytes"],
                "payload_sha256": record["payload_sha256"],
                "structure_sha256": record["structure_sha256"],
            },
        )
    registry = {
        "kind": "tph_baseline_registry",
        "version": 1,
        "library_dir": str(config.tph_dir),
        "pattern": config.pattern,
        "file_count": len(records),
        "max_files_applied": int(config.max_files),
        "complete_library": bool(
            config.max_files == 0 or config.max_files >= full_library_count
        ),
        "claim": (
            "read-only fingerprint of the model library as-found; this run did not "
            "write a single byte into the library"
        ),
        "files": records,
    }
    registry_path.parent.mkdir(parents=True, exist_ok=True)
    registry_path.write_text(
        json.dumps(registry, indent=2, sort_keys=True), encoding="utf-8"
    )
    return registry


def verify_registry(config: RegistryConfig, ledger: Ledger) -> dict[str, Any]:
    """Compare the library against the baseline; classify every file."""
    config = config.resolve()
    registry_path = Path(config.out_dir) / config.registry_name
    if not registry_path.exists():
        raise FileNotFoundError(
            f"no baseline registry at {registry_path}; build it first with build=True"
        )
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    baseline: dict[str, dict[str, Any]] = registry.get("files", {})

    files = list_library(config.tph_dir, config.pattern, config.max_files)
    if not files:
        raise FileNotFoundError(
            f"no model files matching {config.pattern} under {config.tph_dir}"
        )

    statuses: dict[str, int] = {
        "unchanged": 0,
        "payload_changed": 0,
        "structure_changed": 0,
        "size_changed": 0,
        "new": 0,
    }
    details: list[dict[str, Any]] = []
    seen: set[str] = set()
    for path in files:
        current = fingerprint(path)
        seen.add(current["name"])
        base = baseline.get(current["name"])
        if base is None:
            statuses["new"] += 1
            details.append({"name": current["name"], "status": "new"})
            continue
        if current["nbytes"] != base["nbytes"]:
            status = "size_changed"
        elif current["structure_sha256"] != base["structure_sha256"]:
            status = "structure_changed"
        elif current["payload_sha256"] != base["payload_sha256"]:
            status = "payload_changed"
        else:
            status = "unchanged"
        statuses[status] += 1
        row: dict[str, Any] = {
            "name": current["name"],
            "status": status,
            "nbytes": current["nbytes"],
            "payload_sha256": current["payload_sha256"],
        }
        if status != "unchanged":
            row["baseline_payload_sha256"] = base["payload_sha256"]
            row["baseline_structure_sha256"] = base["structure_sha256"]
            row["current_structure_sha256"] = current["structure_sha256"]
        details.append(row)
        ledger.append("verify_file", row)

    missing = sorted(set(baseline) - seen)
    return {
        "status": "completed",
        "library_dir": str(config.tph_dir),
        "checked": len(files),
        "baseline_file_count": len(baseline),
        "statuses": statuses,
        "changed_files": [row for row in details if row["status"] != "unchanged"],
        "files": details,
        "missing_from_library": missing,
        "library_untouched": True,
        "claim": (
            "structural comparison only; payload_changed means weights moved inside "
            "an intact container, structure_changed means the container was rebuilt, "
            "and neither is repaired by this tool"
        ),
    }


