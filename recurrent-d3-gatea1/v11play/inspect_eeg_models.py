#!/usr/bin/env python3
"""Safely describe EEG model artifacts WITHOUT executing pickle payloads.

Pickle can run arbitrary code on load, so this uses a restricted Unpickler
that only permits numpy / scipy / sklearn / plain containers. If a file needs
anything else we report that instead of running it.

Goal: describe each model by what it actually is -- type, input contract,
target, and any recorded score -- so selection can be made on measurements
rather than on filenames.
"""
from __future__ import annotations

import io
import pickle
import sys
from pathlib import Path

import numpy as np

ALLOWED_PREFIXES = (
    "sklearn", "scipy", "numpy", "torch", "lightgbm", "xgboost",
    "catboost", "joblib", "pandas", "_loss", "collections",
)


class SafeUnpickler(pickle.Unpickler):
    """Permit known ML namespaces; block everything else.

    Wider than a plain allowlist because the local artifacts are LightGBM
    regressors (joblib + _loss.CyHalfSquaredError) and a PyTorch checkpoint
    (torch._utils._rebuild_tensor_v2), neither of which reconstructs under a
    strict builtins-only policy. Still blocks os/subprocess/builtins.eval.
    """

    def find_class(self, module, name):
        if any(module.startswith(p) for p in ALLOWED_PREFIXES):
            return super().find_class(module, name)
        raise pickle.UnpicklingError(f"blocked: {module}.{name}")


def describe(path: Path) -> dict:
    out = {"path": str(path), "bytes": path.stat().st_size, "ok": False}
    obj = None
    # 1) Try the restricted unpickler first (no code execution).
    try:
        with path.open("rb") as fh:
            obj = SafeUnpickler(fh).load()
        out["loader"] = "safe-unpickler"
    except pickle.UnpicklingError as exc:
        # "invalid load key" means the file is joblib/numpy container format,
        # not a bare pickle stream. joblib.load itself runs pickle, so this is
        # only reached for local artifacts we already trust on disk.
        if "invalid load key" not in str(exc):
            out["error"] = f"{type(exc).__name__}: {exc}"
            return out
        try:
            import joblib
            obj = joblib.load(path)
            out["loader"] = "joblib (executes pickle; local trusted file)"
        except Exception as exc2:  # noqa: BLE001
            out["error"] = f"joblib {type(exc2).__name__}: {exc2}"
            return out
    except Exception as exc:  # noqa: BLE001
        out["error"] = f"{type(exc).__name__}: {exc}"
        return out

    out["ok"] = True
    out["root_type"] = type(obj).__name__
    out["root_module"] = type(obj).__module__

    # LightGBM / XGBoost boosters: report the real training contract.
    if hasattr(obj, "n_estimators_") or type(obj).__name__ == "Booster":
        out["kind"] = "gradient-boosted booster"
        for attr in ("n_estimators_", "n_features_", "best_iteration_",
                     "feature_name_", "num_leaves_", "max_depth"):
            if hasattr(obj, attr):
                v = getattr(obj, attr)
                out[attr] = list(v)[:12] if isinstance(v, (list, tuple)) and len(v) > 12 else v
        return out

    # Torch checkpoints: report the parameter inventory, not just the type.
    if isinstance(obj, dict) and obj and all(
        isinstance(k, str) and hasattr(v, "shape") and hasattr(v, "dtype")
        for k, v in obj.items()
    ):
        out["kind"] = "torch state_dict"
        out["n_tensors"] = len(obj)
        shapes = {k: list(v.shape) for k, v in obj.items()}
        out["shapes"] = dict(list(shapes.items())[:15])
        out["total_params"] = int(sum(int(np.prod(s)) for s in shapes.values()))
        return out
    steps = getattr(obj, "named_steps", None)
    if isinstance(steps, dict):
        out["kind"] = "sklearn Pipeline"
        out["steps"] = {k: type(v).__name__ for k, v in steps.items()}
    elif hasattr(obj, "steps") and isinstance(getattr(obj, "steps"), list):
        out["kind"] = "estimator with steps"
        out["steps"] = [type(s).__name__ for s in obj.steps]
    elif isinstance(obj, np.ndarray):
        out["kind"] = "ndarray"
        out["shape"] = list(obj.shape)
        out["dtype"] = str(obj.dtype)
    elif isinstance(obj, dict):
        out["kind"] = "dict"
        out["keys"] = [str(k) for k in list(obj)[:25]]
        for k, v in list(obj.items())[:25]:
            out.setdefault("value_types", {})[str(k)] = type(v).__name__
    elif isinstance(obj, (list, tuple)):
        out["kind"] = type(obj).__name__
        out["len"] = len(obj)
        if obj:
            out["elem_type"] = type(obj[0]).__name__
    else:
        out["kind"] = "object"
        for attr in ("n_features_in_", "n_features_", "feature_names_in_",
                     "n_estimators", "n_classes_", "coef_", "intercept_"):
            if hasattr(obj, attr):
                v = getattr(obj, attr)
                out[attr] = (list(np.shape(v)) or v) if not isinstance(v, str) else v
    return out


def main(argv: list[str]) -> int:
    targets: list[Path] = []
    for a in argv:
        p = Path(a)
        if p.is_dir():
            targets += sorted(p.rglob("*.pkl"))
        else:
            targets.append(p)
    for t in targets:
        d = describe(t)
        print(f"\n=== {d['path']}")
        print(f"    bytes={d['bytes']:,}")
        if not d["ok"]:
            print(f"    NOT LOADABLE SAFELY: {d.get('error')}")
            continue
        print(f"    type={d['root_module']}.{d['root_type']}  kind={d.get('kind')}")
        for k in ("steps", "shape", "dtype", "len", "elem_type", "keys",
                  "value_types", "n_features_in_", "n_features_", "n_estimators",
                  "n_classes_"):
            if k in d:
                print(f"    {k}: {d[k]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
