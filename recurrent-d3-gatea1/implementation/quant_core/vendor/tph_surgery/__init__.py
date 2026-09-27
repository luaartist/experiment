"""Vendored TPH surgery: SVD priorities + VLIW 5D router (verbatim copies).

Sources (md5-verified identical to the originals on 2026-09-25):

  folder_surgery.py  95683f0f38a06bf84623eb8b5f831168
  vliw_5d_router.py  e1b1500b971eb44d3c592f90a0583136

Origin: ``vessel-production/Prologue/05_Scripts/governance_tokens/iter_006/``.
These are the exact modules the 156-clone Ray run uses:

  * ``extract_vliw_priorities_via_svd`` maps a 2-D weight matrix onto the five
    routing lanes ['alu', 'valu', 'load', 'store', 'flow'] via the dominant
    right singular vector + softmax — the same function `TPHVolumeHead` calls
    on every real .pth checkpoint.
  * ``BundleAware5DRouter`` packs lane op-counts into a VLIW bundle.

torch is imported lazily so the core stays host-agnostic: consumers import
these inside functions. Nothing here was modified; the Ray/Quimb orchestration
layer lives in the iter_006 scripts, not in this vendor directory.
"""
from __future__ import annotations

import importlib

_module_surgery = importlib.import_module(".folder_surgery", __name__)
_module_router = importlib.import_module(".vliw_5d_router", __name__)

TPH_LANES = ("alu", "valu", "load", "store", "flow")

extract_vliw_priorities_via_svd = _module_surgery.extract_vliw_priorities_via_svd
BundleAware5DRouter = _module_router.BundleAware5DRouter

__all__ = ["TPH_LANES", "extract_vliw_priorities_via_svd", "BundleAware5DRouter"]
