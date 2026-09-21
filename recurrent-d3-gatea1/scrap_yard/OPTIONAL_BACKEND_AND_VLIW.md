# Optional comparison backend

- `requirements-optional.txt` — `reservoirpy[hyper]==0.4.2`.
- `reservoirpy_compat_smoke.py` — fit-before-run smoke; passes with finite `(32, 2)` output.
- `scrap_yard/vliw_framework/` — 16 source/reference files cloned from the located
  VLIW framework (backbone, stagger controller, temporal folding, pipeline,
  orphan scanner, and hazard evidence). Compileall passes.
- The VLIW framework is sidecar-only and cannot block NumPy ARC output.
