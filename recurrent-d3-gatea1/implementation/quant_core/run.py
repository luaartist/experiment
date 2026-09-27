"""Run the quant prototype smoke: one model node + the stack + stored sample points.

Host-agnostic entry point. Local:

    python3 -m quant_core.run --node model-001 \
        --points /path/evolution_data.json --out /tmp/quant_smoke

Modal:  adapters/modal_app.py calls ``run_smoke`` with mounted paths.
Kaggle: adapters/kaggle_entry.py calls ``run_smoke`` with /kaggle paths (offline).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .config import SmokeConfig
from .ledger import Ledger, sha256_bytes
from .model_node import describe_model, node_digest
from .sample_points import load_points
from .stack import QuantPipeline


def run_smoke(config: SmokeConfig) -> dict:
    cfg = config.resolve()
    cfg.out_dir.mkdir(parents=True, exist_ok=True)
    ledger = Ledger(cfg.out_dir / cfg.ledger_name)

    model = describe_model(cfg.model_path)
    model_id = node_digest(model)
    points = load_points(cfg.points_path, cfg.max_points)

    pipeline = QuantPipeline(node_id=cfg.node_id, dimensions=cfg.dimensions, seed=cfg.seed)
    initialized = pipeline.initialize()
    if not initialized:
        raise RuntimeError(f"pipeline failed to initialize for node {cfg.node_id}")
    verification = pipeline.verify()

    ledger.append("run_start", {
        "node_id": cfg.node_id,
        "model_digest": model_id,
        "points_sha256": sha256_bytes(json.dumps(points["markers"], sort_keys=True).encode()),
        "sampled_count": int(points["sampled"].shape[0]),
        "seed": cfg.seed,
        "core_version": __import__("quant_core").__version__,
    })

    summaries = []
    for index, vector in enumerate(points["sampled"]):
        summary = pipeline.process_point(vector, index)
        ledger.append("quant_point", {
            "node_id": cfg.node_id,
            "model_digest": model_id,
            **{key: summary[key] for key in ("index", "input_bytes", "input_digest", "quantum_bytes", "quantum_digest", "mapped_bytes", "round_trip_error", "vertex", "syndrome", "coords5d")},
        })
        summaries.append(summary)

    report = {
        "node_id": cfg.node_id,
        "model": model,
        "model_digest": model_id,
        "points_meta": points["meta"],
        "points_structure_codes": points["structure_codes"],
        "sampled_shape": list(points["sampled"].shape),
        "seed": cfg.seed,
        "pipeline_verification": verification,
        "aggregates": {
            "points_processed": len(summaries),
            "round_trip_error_max": max((s["round_trip_error"] for s in summaries), default=None),
            "distinct_syndromes": len({s["syndrome"] for s in summaries}),
            "vertex_histogram": {str(v): sum(1 for s in summaries if s["vertex"] == v) for v in sorted({s["vertex"] for s in summaries})},
            "total_input_bytes": sum(s["input_bytes"] for s in summaries),
            "total_quantum_bytes": sum(s["quantum_bytes"] for s in summaries),
        },
        "first_points": summaries[:3],
    }
    report_path = cfg.out_dir / cfg.report_name
    ledger.append("run_end", {"node_id": cfg.node_id, "report": str(report_path), "events": ledger.count})
    report["ledger"] = {"path": str(cfg.out_dir / cfg.ledger_name), "events": ledger.count}
    report_path.write_text(json.dumps(report, indent=2, sort_keys=True, default=str), encoding="utf-8")
    report["report_path"] = str(report_path)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="quant prototype smoke (host-agnostic core)")
    parser.add_argument("--node", required=True, help="node/checkpoint identifier")
    parser.add_argument("--points", required=True, help="path to the stored sample points JSON")
    parser.add_argument("--out", required=True, help="output directory for ledger + report")
    parser.add_argument("--model", default=None, help="optional single-model file (safetensors/.pth)")
    parser.add_argument("--max-points", type=int, default=100)
    parser.add_argument("--seed", type=int, default=1234)
    args = parser.parse_args(argv)
    report = run_smoke(SmokeConfig(node_id=args.node, points_path=Path(args.points), out_dir=Path(args.out), model_path=Path(args.model) if args.model else None, max_points=args.max_points, seed=args.seed))
    print(json.dumps(report["aggregates"], indent=2, sort_keys=True))
    print("report:", report["report_path"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
