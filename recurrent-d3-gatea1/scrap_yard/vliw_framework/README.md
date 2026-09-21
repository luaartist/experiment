# VLIW Framework Sidecar — Competition First Wave

This directory is a **cloned reference snapshot**, not imported into the live
ARC agent. It preserves the VLIW framework pieces found during the dependency
and architecture audit.

## Source map

| Sidecar area | Cloned source | Role | Competition mapping |
|---|---|---|---|
| `backbone/` | `vliw_backbone_engine.py` | headless CPU/729-state backbone, F-stop generation, interceptors | reservoir body / guard reference |
| `optimization_modular/` | `constants.py`, `stagger_controller.py` | slot limits, stagger mutation, collision penalties, elite patterns | `STAGGER_WINDOW=31`, `HOLD=26` contract reference |
| `optimization_modular/` | `temporal.py`, `signature.py` | temporal signatures, orbit compatibility, folding into cycles | speculative/recovery slot planning |
| `optimization_modular/` | `pipelined_kernel.py`, `kernel_body.py`, `kernel_builder.py` | pipeline/kernel construction | future VLIW action bundle |
| `orphan_detection/` | `detect_orphans.py` | registry-based undocumented-module scan | conceptual basis for feature orphan detector |
| `evidence/` | stagger notes, dependency analysis, benchmark | preserved hazard evidence | explains critical path and RAW-style hazards |

## Confirmed parameters carried into ARC

- `STAGGER_WINDOW = 31` — maximum composed-arm recovery window.
- `HOLD_SIGNAL = 26` — difference between 31-step and 5-step recovery paths.
- `floor = 0.158` — observed trough separation floor for the tph edge case.

These are not silently changed by the sidecar. The live ARC agent continues to
use its own explicit `phase_velocity` and `escape_count` telemetry.

## ReservoirPy status

`reservoirpy[hyper]==0.4.2` is installed and verified by
`reservoirpy_compat_smoke.py`. It is an optional comparison backend only. The
production ARC path remains the self-contained NumPy reservoir because its
parameters, 729-d projection, spatial argmax, phase velocity, and game loop are
already validated. A future comparison must report both backends side by side;
it must not replace or block the NumPy output.

## Reuse rule

Before any VLIW component is wired into the live agent:

1. isolate it under a named `sidecar_` or `poc_` module;
2. add a real ARC smoke test;
3. preserve the NumPy output as the fallback;
4. record recovery, orphan, and action-slot telemetry;
5. commit only after the branch remains clean and all outputs are available.

The VLIW framework is therefore ready for controlled experiments without
becoming a hidden dependency of the competition path.
