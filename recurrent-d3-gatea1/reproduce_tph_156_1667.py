#!/usr/bin/env python3
"""Dry-run-first reproduction driver for the TPH 156/1667 method.

By default this only verifies source paths, computes hashes, and prints the
reproduction commands. It never launches Modal, Qiskit, Ray, or IBM jobs.
Pass --execute only after reviewing the plan.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "vessel-production"
ITER = ROOT / "Prologue/05_Scripts/governance_tokens/iter_006"
SIEVE = ROOT / "backend/internal/cloud/modal_full_1667_a100_sieve.py"
IBM_SMOKE = ITER / "modal_ibm_tph_hardware_smoke.py"
FILES = [
    ITER / "modal_quimb_ray_test.py",
    ITER / "qubit_clone_ray_cluster.py",
    ITER / "folder_surgery.py",
    ITER / "vliw_5d_router.py",
    ITER / "constant_seq_prototype.py",
    SIEVE,
    IBM_SMOKE,
]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def manifest() -> dict:
    present = {str(p.relative_to(ROOT)): p.exists() for p in FILES}
    hashes = {str(p.relative_to(ROOT)): sha256(p) for p in FILES if p.exists()}
    return {
        "repository_root": str(ROOT),
        "method": "TPH-156-1667",
        "qwen_used": False,
        "ibm_secret_name": "ibm-quantum-api",
        "ibm_secret_value_never_read": True,
        "modal_volumes": ["TPH_1667", "156_epoch2", "Quantum_Mesh", "Quantum_PT"],
        "expected_tph_checkpoint_count": 1667,
        "historical_clone_count": 156,
        "full_sweep_requirement": "all checkpoint files in one function invocation; load/release individually on GPU",
        "source_files": present,
        "source_sha256": hashes,
        "stages": {
            "clone_validation": "modal run modal_quimb_ray_test.py::run_ray_cluster_test --num-clones 156 --steps 5 --mode unbound --tph-strategy sequential",
            "full_spectral_sieve": "modal run backend/internal/cloud/modal_full_1667_a100_sieve.py",
            "ibm_smoke": "modal run modal_ibm_tph_hardware_smoke.py::run_ibm_smoke --no-dry-run --backend-name ibm_fez --shots 256",
        },
        "limitations": [
            "156 is a site/actor topology, not a TPH hidden width",
            "1667 is a checkpoint-library count, not a proven 1667-layer model",
            "full sieve is spectral checkpoint forensics, not ARC policy evaluation",
            "nearest PDG mass labels are diagnostic annotations, not physical particle detections",
        ],
    }


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--manifest", action="store_true", help="write tph_156_1667_manifest.json")
    p.add_argument("--verify", action="store_true", help="verify sources and print the manifest; never launches work")
    p.add_argument("--execute", action="store_true", help="execute one explicitly selected stage")
    p.add_argument("--stage", choices=["clone", "full-sieve", "ibm-smoke"], help="stage to execute with --execute")
    args = p.parse_args()
    m = manifest()
    if args.manifest:
        out = Path(__file__).with_name("tph_156_1667_manifest.json")
        out.write_text(json.dumps(m, indent=2), encoding="utf-8")
        print(f"wrote {out}")
    print(json.dumps(m, indent=2))
    if not args.execute:
        print("\nDRY RUN ONLY: no Modal, Ray, Qiskit, or IBM job launched.")
        print("Review the commands above, then use --execute --stage <stage> only for an intentional run.")
        return
    if not args.stage:
        raise SystemExit("--execute requires --stage {clone,full-sieve,ibm-smoke}")
    commands = {
        "clone": [
            "modal", "run", "Prologue/05_Scripts/governance_tokens/iter_006/modal_quimb_ray_test.py::run_ray_cluster_test",
            "--num-clones", "156", "--steps", "5", "--mode", "unbound", "--tph-strategy", "sequential",
        ],
        "full-sieve": ["modal", "run", "backend/internal/cloud/modal_full_1667_a100_sieve.py"],
        "ibm-smoke": [
            "modal", "run", "Prologue/05_Scripts/governance_tokens/iter_006/modal_ibm_tph_hardware_smoke.py::run_ibm_smoke",
            "--no-dry-run", "--backend-name", "ibm_fez", "--shots", "256",
        ],
    }
    print(f"EXECUTING_STAGE={args.stage}")
    print("$ " + " ".join(commands[args.stage]))
    completed = subprocess.run(commands[args.stage], cwd=ROOT, check=False)
    raise SystemExit(completed.returncode)


if __name__ == "__main__":
    main()
