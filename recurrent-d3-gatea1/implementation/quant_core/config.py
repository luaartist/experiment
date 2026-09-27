"""Host-agnostic configuration for the quant prototype smoke/app core.

The core never reads Modal volume names or Kaggle dataset paths. Each host
adapter builds a ``SmokeConfig`` and hands it to ``quant_core.run.run_smoke``.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class SmokeConfig:
    """Everything the smoke/app needs, with no host assumptions."""

    node_id: str
    points_path: Path
    out_dir: Path
    model_path: Path | None = None
    max_points: int = 100
    seed: int = 1234
    dimensions: int = 5
    ledger_name: str = "quant_ledger.jsonl"
    report_name: str = "quant_smoke_report.json"

    def resolve(self) -> "SmokeConfig":
        """Return a copy with concrete Path objects (accepts str inputs)."""
        return SmokeConfig(
            node_id=str(self.node_id),
            points_path=Path(self.points_path),
            out_dir=Path(self.out_dir),
            model_path=Path(self.model_path) if self.model_path is not None else None,
            max_points=int(self.max_points),
            seed=int(self.seed),
            dimensions=int(self.dimensions),
            ledger_name=self.ledger_name,
            report_name=self.report_name,
        )


def config_from_env() -> SmokeConfig:
    """Build a SmokeConfig from environment variables (host adapters use this).

    QUANT_NODE_ID    node/checkpoint identifier           (required)
    QUANT_POINTS     path to the stored sample points     (required)
    QUANT_OUT_DIR    writable output directory            (required)
    QUANT_MODEL      optional single-model file
    QUANT_MAX_POINTS sample count, default 100 (the value used by the original capture)
    QUANT_SEED       integer seed, default 1234
    """
    missing = [name for name in ("QUANT_NODE_ID", "QUANT_POINTS", "QUANT_OUT_DIR") if not os.environ.get(name)]
    if missing:
        raise SystemExit(f"missing required environment variables: {', '.join(missing)}")
    model = os.environ.get("QUANT_MODEL") or None
    return SmokeConfig(
        node_id=os.environ["QUANT_NODE_ID"],
        points_path=Path(os.environ["QUANT_POINTS"]),
        out_dir=Path(os.environ["QUANT_OUT_DIR"]),
        model_path=Path(model) if model else None,
        max_points=int(os.environ.get("QUANT_MAX_POINTS", "100")),
        seed=int(os.environ.get("QUANT_SEED", "1234")),
    ).resolve()
