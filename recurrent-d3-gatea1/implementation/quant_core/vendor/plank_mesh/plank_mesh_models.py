"""Model adapters that produce drive fields for the DynamicFlux plank mesh."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
from typing import Sequence

import torch
from torch import Tensor


@dataclass(frozen=True)
class GateTensorSpec:
    plane: int
    variant: int
    layer: int

    @property
    def weight_key(self) -> str:
        return f"instance.0.variant.{self.variant}.layer.{self.layer}.gate.weight"

    @property
    def bias_key(self) -> str:
        return f"instance.0.variant.{self.variant}.layer.{self.layer}.gate.bias"


DEFAULT_GATE_SPECS = (
    GateTensorSpec(plane=0, variant=0, layer=0),
    GateTensorSpec(plane=1, variant=1, layer=2),
    GateTensorSpec(plane=2, variant=2, layer=4),
)


class QuantumMeshGateProjection:
    """Project three 512D latent vectors through shared 729D mesh gates.

    This adapter intentionally loads only one shared gate basis per variant.
    It does not claim to execute the complete six-layer Quantum_Mesh graph.
    """

    execution_kind = "quantum_mesh_gate_projection"

    def __init__(
        self,
        weights: Tensor,
        biases: Tensor,
        *,
        model_digest: str = "unversioned",
        tensor_keys: Sequence[str] = (),
    ) -> None:
        if weights.ndim != 3 or tuple(weights.shape[:2]) != (3, 729):
            raise ValueError("weights must have shape [3, 729, latent_size]")
        if tuple(biases.shape) != (3, 729):
            raise ValueError("biases must have shape [3, 729]")
        if weights.device != biases.device:
            raise ValueError("weights and biases must use the same device")
        self.weights = weights
        self.biases = biases
        self.model_digest = model_digest
        self.tensor_keys = tuple(tensor_keys)

    @property
    def device(self) -> torch.device:
        return self.weights.device

    @property
    def latent_size(self) -> int:
        return self.weights.shape[-1]

    @classmethod
    def from_safetensors_index(
        cls,
        volume_root: str | Path,
        *,
        index_name: str = "model.safetensors.index.json",
        specs: Sequence[GateTensorSpec] = DEFAULT_GATE_SPECS,
        device: str | torch.device = "cpu",
        dtype: torch.dtype = torch.float32,
    ) -> "QuantumMeshGateProjection":
        from safetensors import safe_open

        root = Path(volume_root)
        index_path = root / index_name
        index_bytes = index_path.read_bytes()
        index = json.loads(index_bytes)
        weight_map = index.get("weight_map", {})

        weights: list[Tensor] = []
        biases: list[Tensor] = []
        tensor_keys: list[str] = []
        for spec in sorted(specs, key=lambda item: item.plane):
            plane_tensors: list[Tensor] = []
            for key in (spec.weight_key, spec.bias_key):
                shard_name = weight_map.get(key)
                if not shard_name:
                    raise KeyError(f"Tensor key is absent from mesh index: {key}")
                shard_path = root / shard_name
                with safe_open(shard_path, framework="pt", device="cpu") as shard:
                    plane_tensors.append(shard.get_tensor(key).to(dtype=dtype))
                tensor_keys.append(key)
            weights.append(plane_tensors[0])
            biases.append(plane_tensors[1])

        return cls(
            torch.stack(weights).to(device),
            torch.stack(biases).to(device),
            model_digest=hashlib.sha256(index_bytes).hexdigest(),
            tensor_keys=tensor_keys,
        )

    def project(self, latent_vectors: Tensor) -> Tensor:
        """Return a `[3, 27, 27]` or `[batch, 3, 27, 27]` drive field."""

        latent = torch.as_tensor(
            latent_vectors,
            dtype=self.weights.dtype,
            device=self.weights.device,
        )
        if tuple(latent.shape) == (3, self.latent_size):
            projected = torch.einsum("pni,pi->pn", self.weights, latent) + self.biases
            return torch.tanh(projected).reshape(3, 27, 27)
        if latent.ndim == 3 and tuple(latent.shape[1:]) == (3, self.latent_size):
            projected = torch.einsum("pni,bpi->bpn", self.weights, latent)
            projected = projected + self.biases.unsqueeze(0)
            return torch.tanh(projected).reshape(latent.shape[0], 3, 27, 27)
        raise ValueError(
            f"latent_vectors must have shape [3, {self.latent_size}] or "
            f"[batch, 3, {self.latent_size}]"
        )

    def manifest(self) -> dict[str, object]:
        return {
            "execution_kind": self.execution_kind,
            "model_digest": self.model_digest,
            "tensor_keys": list(self.tensor_keys),
            "weight_shape": list(self.weights.shape),
            "bias_shape": list(self.biases.shape),
            "device": str(self.device),
            "authoritative_full_inference": False,
        }