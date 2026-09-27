"""Vendored Mutagen-gank elite forest: 22 pure-Python trees (numpy only).

Source and hashes: see ``../VENDOR.md``. The functions are exact copies of
``evolved_challenge1_forest_2187forests.py`` (2,187-forest run culled to 22
elite trees). ``ELITE_TREES`` is ordered tree_000 .. tree_021.
"""
from __future__ import annotations

import importlib

_module = importlib.import_module(
    ".evolved_challenge1_forest_2187forests", __name__
)

ELITE_TREE_NAMES = tuple(f"elite_tree_{i:03d}" for i in range(22))
ELITE_TREES = tuple(getattr(_module, name) for name in ELITE_TREE_NAMES)
PREDICT = _module.predict
EvolvedQuantumForest = _module.EvolvedQuantumForest

__all__ = ["ELITE_TREE_NAMES", "ELITE_TREES", "PREDICT", "EvolvedQuantumForest"]
