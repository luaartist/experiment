"""Single-model node description — host-agnostic, no hard framework imports.

Always available: file digest and byte counts (stdlib only).
Optional extras, each guarded: ``safetensors`` headers are parsed with stdlib
(the format is an 8-byte little-endian header length followed by JSON), and
``.pth``/``.pt`` state dicts are summarised only if torch is importable.
"""
from __future__ import annotations

import json
import struct
from pathlib import Path

from .ledger import sha256_file


def _safetensors_header(path: Path) -> dict | None:
    try:
        with open(path, "rb") as handle:
            length_bytes = handle.read(8)
            if len(length_bytes) != 8:
                return None
            header_length = struct.unpack("<Q", length_bytes)[0]
            if not 0 < header_length <= 100 * 1024 * 1024:
                return None
            return json.loads(handle.read(header_length).decode("utf-8"))
    except Exception:
        return None


def _torch_summary(path: Path) -> dict | None:
    try:
        import torch  # noqa: PLC0415 - optional, guarded
    except Exception:
        return None
    try:
        state = torch.load(path, map_location="cpu", weights_only=True)
    except Exception as exc:  # checkpoint formats vary; record, never fake
        return {"torch_load_error": type(exc).__name__}
    tensors = {k: list(v.shape) for k, v in state.items() if hasattr(v, "shape")} if isinstance(state, dict) else {}
    return {
        "tensor_count": len(tensors),
        "first_tensors": dict(list(sorted(tensors.items()))[:8]),
    }


def describe_model(path: Path | None) -> dict:
    """Describe the single model node; digest is the identity that matters."""
    if path is None:
        return {"present": False, "note": "no model path supplied; digest-only mode"}
    path = Path(path)
    if not path.exists():
        return {"present": False, "path": str(path), "note": "model path does not exist"}
    record: dict = {
        "present": True,
        "name": path.name,
        "bytes": path.stat().st_size,
        "sha256": sha256_file(path),
        "suffix": path.suffix,
    }
    if path.suffix == ".safetensors":
        header = _safetensors_header(path)
        if header is not None:
            record["safetensors"] = {
                "tensor_count": len([key for key in header if key != "__metadata__"]),
                "metadata_keys": sorted((header.get("__metadata__") or {}).keys()),
            }
    else:
        summary = _torch_summary(path)
        if summary is not None:
            record["torch"] = summary
    return record


def node_digest(record: dict) -> str:
    """Stable identity for the ledger: the model's sha256 or an explicit marker."""
    return str(record.get("sha256") or f"no-model:{record.get('note', 'unknown')}")
