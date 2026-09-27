"""Kaggle offline entry — no modal, no network, no downloads.

Inside a Kaggle notebook (everything attached as datasets first):

    import sys
    sys.path.insert(0, "/kaggle/input/quant-core-app/implementation")
    from adapters.kaggle_entry import main

    report = main(
        node_id="model-001",
        points_path="/kaggle/input/quant-points/evolution_data.json",
        out_dir="/kaggle/working/quant_smoke",
        model_path=None,          # or an attached checkpoint inside /kaggle/input
    )

The offline contract: every input already exists on disk; output goes under
/kaggle/working. This module imports the same ``quant_core`` the Modal adapter
uses, which is the point: one app, three hosts.
"""
from __future__ import annotations

import re
from pathlib import Path

from quant_core.config import SmokeConfig
from quant_core.run import run_smoke

FORBIDDEN_HERE = ("modal", "requests", "openai", "httpx", "urllib.request", "socket")


def build_config(
    node_id: str,
    points_path: str | Path,
    out_dir: str | Path = "/kaggle/working/quant_smoke",
    model_path: str | Path | None = None,
    max_points: int = 100,
    seed: int = 1234,
) -> SmokeConfig:
    return SmokeConfig(
        node_id=node_id,
        points_path=Path(points_path),
        out_dir=Path(out_dir),
        model_path=Path(model_path) if model_path else None,
        max_points=max_points,
        seed=seed,
    ).resolve()


def main(
    node_id: str,
    points_path: str | Path,
    out_dir: str | Path = "/kaggle/working/quant_smoke",
    model_path: str | Path | None = None,
    max_points: int = 100,
    seed: int = 1234,
) -> dict:
    return run_smoke(build_config(node_id, points_path, out_dir, model_path, max_points, seed))


def offline_selfcheck() -> dict:
    """Confirm this entry point imports nothing from the network or Modal."""
    source = Path(__file__).read_text(encoding="utf-8")
    hits = [
        name
        for name in FORBIDDEN_HERE
        if re.search(rf"^\s*(?:import|from)\s+{name}\b", source, flags=re.M)
    ]
    return {"offline_clean": not hits, "violations": hits}
