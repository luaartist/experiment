#!/usr/bin/env python3
"""Batch spectral scans across multiple large safetensors models or shards.

This complements the single-tensor probe by letting you define several model jobs
in one JSON file and compute comparable spectral summaries per tensor.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

import numpy as np

from advanced_svd_remote import coerce_matrix, list_tensor_keys, load_tensor


def spectral_summary(matrix: np.ndarray, top_k: int, gram_dim_limit: int) -> dict[str, Any]:
    singular_values = np.linalg.svd(matrix, compute_uv=False)
    sigma0 = float(singular_values[0])
    sigma_min = float(singular_values[-1]) if singular_values.size else 0.0
    fro_sq = float(np.sum(np.square(singular_values)))
    nuclear_norm = float(np.sum(singular_values))
    stable_rank = float(fro_sq / (sigma0 * sigma0)) if sigma0 else 0.0
    probabilities = singular_values / np.sum(singular_values) if nuclear_norm else singular_values
    spectral_entropy = float(-np.sum(probabilities * np.log(probabilities + 1e-12))) if nuclear_norm else 0.0
    effective_rank = float(math.exp(spectral_entropy)) if nuclear_norm else 0.0
    condition_number = float(sigma0 / sigma_min) if sigma_min else math.inf

    payload: dict[str, Any] = {
        "matrix_shape": list(matrix.shape),
        "top_singular_values": [float(value) for value in singular_values[:top_k]],
        "sigma_0": sigma0,
        "sigma_min": sigma_min,
        "frobenius_norm": float(math.sqrt(fro_sq)),
        "nuclear_norm": nuclear_norm,
        "stable_rank": stable_rank,
        "spectral_entropy": spectral_entropy,
        "effective_rank": effective_rank,
        "condition_number": condition_number,
    }

    if min(matrix.shape) <= gram_dim_limit:
        gram = matrix.T @ matrix if matrix.shape[1] <= matrix.shape[0] else matrix @ matrix.T
        eigenvalues = np.linalg.eigvalsh(gram)
        payload["top_gram_eigenvalues"] = [float(value) for value in eigenvalues[::-1][:top_k]]
        payload["bottom_gram_eigenvalue"] = float(eigenvalues[0])
    else:
        payload["top_gram_eigenvalues"] = None
        payload["gram_skipped_reason"] = f"min(matrix.shape) > {gram_dim_limit}"

    return payload


def expand_job_keys(job: dict[str, Any]) -> list[str]:
    model_path = Path(str(job["model"])).expanduser().resolve()
    if job.get("tensor_keys"):
        return [str(key) for key in job["tensor_keys"]]
    matched = list_tensor_keys(model_path, job.get("key_match"))
    limit = job.get("limit")
    if limit is not None:
        matched = matched[: int(limit)]
    return matched


def main() -> None:
    parser = argparse.ArgumentParser(description="Run batch spectral scans across multiple models")
    parser.add_argument("--job-file", required=True, help="JSON job file describing models and tensors to scan")
    parser.add_argument("--top-k", type=int, default=12, help="Number of leading singular values/eigenvalues to keep")
    parser.add_argument("--gram-dim-limit", type=int, default=4096, help="Skip Gram eigenspectra above this matrix dimension")
    parser.add_argument("--out", help="Optional JSON output path")
    args = parser.parse_args()

    job_path = Path(args.job_file).expanduser().resolve()
    payload = json.loads(job_path.read_text(encoding="utf-8"))
    results: dict[str, Any] = {"job_file": str(job_path), "jobs": []}

    for job in payload.get("jobs", []):
        model_path = Path(str(job["model"])).expanduser().resolve()
        reshape_policy = str(job.get("reshape_policy", "flatten-last"))
        job_result: dict[str, Any] = {
            "name": job.get("name", str(model_path)),
            "model": str(model_path),
            "reshape_policy": reshape_policy,
            "tensors": [],
        }
        for tensor_key in expand_job_keys(job):
            try:
                tensor = load_tensor(model_path, tensor_key)
                matrix = coerce_matrix(tensor, reshape_policy)
            except Exception as exc:
                job_result["tensors"].append(
                    {
                        "tensor_key": tensor_key,
                        "status": "skipped",
                        "error": str(exc),
                    }
                )
                continue

            job_result["tensors"].append(
                {
                    "tensor_key": tensor_key,
                    "status": "ok",
                    "original_shape": list(tensor.shape),
                    "spectral": spectral_summary(matrix, args.top_k, args.gram_dim_limit),
                }
            )
        results["jobs"].append(job_result)

    if args.out:
        out_path = Path(args.out).expanduser().resolve()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
        print(out_path)
        return

    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()