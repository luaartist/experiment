"""Small deterministic ridge ranker for reservoir candidate features."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class RidgeRanker:
    weights: np.ndarray
    bias: float
    mean: np.ndarray
    scale: np.ndarray

    @classmethod
    def fit(cls, features: np.ndarray, labels: np.ndarray, ridge: float = 1e-3) -> "RidgeRanker":
        x = np.asarray(features, dtype=np.float64)
        y = np.asarray(labels, dtype=np.float64).reshape(-1, 1)
        if x.ndim != 2 or len(x) != len(y):
            raise ValueError("features and labels must have matching rows")
        mean = x.mean(axis=0)
        scale = x.std(axis=0)
        scale[scale < 1e-8] = 1.0
        z = (x - mean) / scale
        design = np.concatenate([z, np.ones((len(z), 1))], axis=1)
        reg = np.eye(design.shape[1]) * float(ridge)
        reg[-1, -1] = 0.0
        beta = np.linalg.solve(design.T @ design + reg, design.T @ y)
        return cls(beta[:-1, 0], float(beta[-1, 0]), mean, scale)

    def score(self, features: np.ndarray) -> np.ndarray:
        x = (np.asarray(features, dtype=np.float64) - self.mean) / self.scale
        return x @ self.weights + self.bias
