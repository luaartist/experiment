"""
Shared runtime for the reservoir stability sweeps (Gate A.4 / B.2).

Failure-tolerant sweep helper. The core experiment writes its own report.json
regardless of Gate A.1 pass/fail; this module's job is to:

  1. Locate the freshly-written report for a given config,
  2. Normalize it (so NaN -> None, missing fields -> None) for safe CSV/JSON,
  3. Extract the row of interest for the stability phase diagram,
  4. Aggregate every row into results.csv and a JSON matrix.

Deliberately dependency-light (stdlib + numpy already present) so the same
code can run locally or inside the container.
"""
from __future__ import annotations

import csv
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, Optional

# Per-run directories live under springboard/runs/recurrent_d3/<run_id>/report.json
RUNTIME_ROOT = Path(__file__).resolve().parents[2]  # workspace root
CONSOLIDATED_DIR = RUNTIME_ROOT / "springboard" / "runs" / "recurrent_d3"

# CSV schema (stable across runs; keep column order meaningful for plotting)
CSV_FIELDS = [
    "run_id", "track", "phase", "config_index",
    "INJECTION_POINT", "CARRY_BETA", "INPUT_GAIN", "LEAK_LAMBDA", "NORM_MODE",
    "gate_a1_status", "all_finite", "all_rms_in_range", "all_entropy_below_threshold",
    "final_separation", "mean_separation",
    "lag1_cosine_mean",
    "memory_capacity_lag_1", "memory_capacity_lag_2",
    "memory_capacity_lag_3", "memory_capacity_lag_4",
    "max_rms", "mean_rms", "max_entropy", "mean_entropy", "mean_absolute",
    "sidecar_loaded", "sidecar_loaded_from", "elapsed_s", "n_steps", "status",
]


def _safe_float(v: Any) -> Optional[float]:
    if v is None:
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def extract_row(run_id: str, report: Dict[str, Any], track: str = "", phase: str = "",
                config_index: Optional[int] = None) -> Dict[str, Any]:
    """Flatten a report.json into a CSV row (NaN-safe)."""
    rc = report.get("reservoir_config") or {}
    gate = report.get("gate_a1") or {}
    fm = report.get("fading_memory_diagnostics") or {}
    b1 = report.get("b1") or {}
    prov = report.get("code_provenance") or {}

    tels = list(_iter_telemetry(report))
    rmses = [t["rms"] for t in tels if t.get("rms") is not None]
    ents = [t["entropy"] for t in tels if t.get("entropy") is not None]

    steps = report.get("steps", []) or []

    return {
        "run_id": run_id,
        "track": track,
        "phase": phase,
        "config_index": config_index,
        "INJECTION_POINT": rc.get("INJECTION_POINT"),
        "CARRY_BETA": _safe_float(rc.get("CARRY_BETA")),
        "INPUT_GAIN": _safe_float(rc.get("INPUT_GAIN")),
        "LEAK_LAMBDA": _safe_float(rc.get("LEAK_LAMBDA")),
        "NORM_MODE": rc.get("NORM_MODE"),
        "gate_a1_status": report.get("gate_a1_status"),
        "all_finite": gate.get("all_finite"),
        "all_rms_in_range": gate.get("all_rms_in_range"),
        "all_entropy_below_threshold": gate.get("all_entropy_below_threshold"),
        "final_separation": _safe_float(b1.get("final_separation")),
        "mean_separation": _safe_float(b1.get("mean_separation")),
        "lag1_cosine_mean": _safe_float(fm.get("lag1_cosine_mean")),
        "memory_capacity_lag_1": _safe_float(fm.get("memory_capacity_lag_1")),
        "memory_capacity_lag_2": _safe_float(fm.get("memory_capacity_lag_2")),
        "memory_capacity_lag_3": _safe_float(fm.get("memory_capacity_lag_3")),
        "memory_capacity_lag_4": _safe_float(fm.get("memory_capacity_lag_4")),
        "max_rms": _safe_float(max(rmses)) if rmses else None,
        "mean_rms": _safe_float(sum(rmses) / len(rmses)) if rmses else None,
        "max_entropy": _safe_float(max(ents)) if ents else None,
        "mean_entropy": _safe_float(sum(ents) / len(ents)) if ents else None,
        "mean_absolute": None,  # |x| not recorded per-step; placeholder
        "sidecar_loaded": prov.get("sidecar_loaded"),
        "sidecar_loaded_from": prov.get("sidecar_loaded_from"),
        "elapsed_s": _safe_float(report.get("elapsed_s")),
        "n_steps": len(steps),
        "status": report.get("status"),
    }


def find_report_for_config(cfg: Dict[str, Any], since_unix: Optional[float] = None) -> Dict[str, Any]:
    """
    Find the most recent report whose reservoir_config matches *cfg* exactly,
    optionally constrained to reports modified after `since_unix` (epoch seconds).
    """
    candidates: list[tuple[float, Dict[str, Any]]] = []
    for p in CONSOLIDATED_DIR.glob("*/report.json"):
        try:
            if since_unix is not None and p.stat().st_mtime < since_unix:
                continue
            rep = json.loads(p.read_text())
        except Exception:
            continue
        rc = rep.get("reservoir_config") or {}
        if all(rc.get(k) == v for k, v in cfg.items()):
            candidates.append((p.stat().st_mtime, rep))
    if not candidates:
        raise FileNotFoundError(f"No report.json found for config {cfg}")
    candidates.sort(key=lambda t: t[0], reverse=True)
    return candidates[0][1]


def write_csv(rows: Iterable[Dict[str, Any]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    need_header = not path.exists()
    with path.open("a", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_FIELDS, extrasaction="ignore")
        if need_header:
            writer.writeheader()
        for r in rows:
            writer.writerow(r)


def write_matrix(sweep_name: str, grid: dict, rows: Iterable[Dict[str, Any]], out_dir: Path) -> Path:
    """Write a self-contained JSON matrix (NaN-safe) + return its path."""
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_dir.mkdir(parents=True, exist_ok=True)
    clean = []
    for r in rows:
        clean.append({k: (None if isinstance(v, float) and math.isnan(v) else v)
                      for k, v in r.items()})
    payload = {
        "sweep": sweep_name,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "grid": grid,
        "rows": clean,
    }
    path = out_dir / f"{sweep_name}_{stamp}.json"
    path.write_text(json.dumps(payload, indent=2))
def classify(report: Dict[str, Any]) -> str:
    """
    Label the *stability region* of a completed run, not just pass/fail.
    This is what makes the phase diagram informative: we want to distinguish
    "exploded non-finite" from "flat/unresponsive" from "entropy collapsed".

    Ordering matters (most severe first):
      - NONFINITE       some step produced inf/nan (numeric blow-up)
      - RMS_OUT         finite but RMS left [0.5, 3.0] band (only reachable
                        when NORM_MODE != rms_only, since rms_only pins RMS)
      - ENTROPY_CEILING finite+RMS ok but entropy/ln(729) >= 0.90 (direction collapsed)
      - FLAT            stable but A/B trajectories barely separate (input-insensitive)
      - STABLE          everything within bounds and separation is meaningful
    """
    status = report.get("status")
    if status and status != "COMPLETED":
        return "CRASH"

    gate = report.get("gate_a1") or {}
    # blow-up
    if gate.get("all_finite") is False:
        return "NONFINITE"
    if gate.get("all_rms_in_range") is False:
        return "RMS_OUT"
    if gate.get("all_entropy_below_threshold") is False:
        return "ENTROPY_CEILING"

    # stable numerically; now check responsiveness
    b1 = report.get("b1") or {}
    final_sep = b1.get("final_separation")
    lag1 = (report.get("fading_memory_diagnostics") or {}).get("lag1_cosine_mean")

    # Flat: A/B streams tracked identically -> separation near zero.
    # Use a generous threshold (0.02) so borderline cases get flagged for review,
    # and separately flag lag1 pinned at ~1.0 (carry swamping the signal).
    if final_sep is None or (isinstance(final_sep, (int, float)) and final_sep < 0.02):
        return "FLAT"
    if isinstance(lag1, (int, float)) and lag1 > 0.995:
        return "OVERDAMPED"

    return "STABLE"


def config_key(cfg: Dict[str, Any]) -> str:
    """Stable, sortable key for a config dictionary (used for dedup + logging)."""
    return json.dumps(cfg, sort_keys=True)

    (out_dir / f"{sweep_name}_latest.json").write_text(json.dumps({"source": str(path)}, indent=2))
    return path

def _iter_telemetry(report: Dict[str, Any]):
    for s in report.get("steps", []) or []:
        tel = s.get("telemetry") or {}
        if tel.get("finite") is False:
            continue  # non-finite step carries no usable rms/entropy numbers
        yield tel
