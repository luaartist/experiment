
## Optional backend and VLIW source map (2026-09-20)

- `requirements-optional.txt`: `reservoirpy[hyper]==0.4.2`.
- `reservoirpy_compat_smoke.py`: fit-before-run compatibility check; output is
  finite and shape `(32, 2)`.
- `scrap_yard/vliw_framework/`: cloned from the vessel-production Prologue and
  the VLIW submission archive. It includes the runtime backbone, stagger
  controller, temporal folding, pipeline modules, orphan scanner, and hazard
  evidence. It is reference-only until a named `sidecar_`/`poc_` integration
  has its own ARC test.
- ReservoirPy is additive and does not replace the validated NumPy reservoir or
  block competition output.
