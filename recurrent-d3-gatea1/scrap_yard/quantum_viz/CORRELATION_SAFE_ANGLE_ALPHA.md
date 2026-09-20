# Quantum-Viz "Safe / Stop / Control" → Reservoir Correlation

Source files cloned into `scrap_yard/quantum_viz/` and `scrap_yard/eeg_cli_alpha_pi/`.
This doc maps the source-side functions to our recurrent-d3-gatea1 reservoir
model-line so each function is **separated before committing** (versioned
side-car → candidate POC → committed model function).

## 1. The "safe option" = a stop/guard function (not a delete)

From `quantum-viz-restored-mesh.html` (103 functions total):

| Source function | What it does | Reservoir equivalent | Status |
|-----------------|--------------|----------------------|--------|
| `updateSafetyState(flux, conv, plates)` | compares `flux < threshold` → `safe` | Gate A.1 / VLIW `HOLD` guard | MATCHES our `guard()` |
| `safeReset()` | full reset while preserving config | `full_reset` / `active_reservoir_params.json` sidecar | ALREADY HAVE |
| `handleShutdown()` | graceful stop, ack, close WS | launcher `None`-safe + clean exit | ALREADY HAVE |
| `stopPan()` | clears the pan interval (idempotent stop) | `guard()` clearing `hold` counters | ALREADY HAVE |
| `pausePlayback()/resumePlayback()` | freeze/resume state | hold-then-release stagger | PARTIAL |
| `safetyThreshold` (slider, 50.0 default) | flux ceiling | 0.5 ≤ RMS ≤ 3.0 band | MATCHES floor/ceiling |
| `activePlates` `n/729` | plate counter | 729-d mesh state norm | SAME 729 SCALE |

**Key insight:** `safetyState.safe = fluxLevel < safetyState.threshold` is exactly
the shape of our contractive guard — a scalar bound that flips a boolean gate.
The VLIW stagger floor `0.158` is our `safetyThreshold` equivalent; `HOLD=26`
is our `stopPan()`-style idempotent hold.

## 2. Angle → alpha → phase → π (the "angle in the game" chain)

The competition is angle-driven. Across `000_EEG_CLI` the chain is:

```
alpha  (damping / governance scalar,  0..1)          e.g. alpha = 0.5
  │   × 2π
  ▼
angle  (rotation angle,  0..2π)                      angle = 2 * np.pi * alpha
  │   ry(angle, q)  /  rz(angle, q)
  ▼
phase  (Qiskit rotation gate parameter)
```

Files that encode this (cloned):
- `test_tph_quantum_readiness.py`  L124-129: `alpha=0.5 → angle=2π·alpha → qc_flux.ry(angle,*)`
- `sqlquantum_ibm_bridge.py`        L97-119, 132-158, 194-205: byte→`2π·norm`→`ry/rz`, entangled JOIN via CNOT
- `quantum_mesh_launcher_729.py`    729×729 entanglement matrix
- `quantum_flow_trainer_sql.py`     `flavor_safety_bounds` (per-flavor bounds = per-arm `mesh_w_op_norm`)
- `COMPLETE_PACKAGE/PI_FALLBACK_STATUS.md` — π fallback status (the "PI variation")

Reservoir mapping:
- `alpha` ≡ our `CARRY_BETA` / governance reward scalar (0..1 damping).
- `angle` ≡ the per-step phase advance the mesh applies to the drive.
- `ry(angle)` ≡ rotation coupling in the 729-d mesh (matches `mesh_w_op_norm`).
- `safety bounds` ≡ per-arm Jacobian bound `ρ(J) = |p|` inside the corridor.

## 3. Why this meshes with the ARC-AGI-3 game (angle-basis)

The offline reservoir agent (`arc_reservoir_agent.py`) projects 64×64 int8
frames → 4096-d drive → 729-d reservoir. The quantum-viz mesh *already* maps
729 "flavors" onto a consciousness triangle using angle (`Math.PI`) transforms:

```
QUANTUM_5D_MAPPING.consciousness_flavor / 729   (line 1600)
point5D.triangle_vertex  miami/bermuda/brazil_saa  → vertexModifier   (line 1601)
```

That means we can feed the reservoir's emergent 729-vector straight into the
same angle/phase basis the mesh uses, then read back the "safe" gate as our
policy guard. This is the **side-car test**: run the simplified π-variation
alongside the model-line and check `safetyState.safe` correlates with our
`success_proxy`.

## 4. Versioning policy (functions separated before commit)

Each candidate gets its own filename so the gate stays separable:
- `sidecar_<name>.py` — cloned/adapted source (read-only reference).
- `poc_<name>.py` — simplest working adaptation (may be wrong; kept).
- `model_<name>.py` — committed only after it beats the floor on a real game.

Nothing deleted; superseded → `archive/superseded/`, logs → `archive/logs_*`.

## 5. Axes3D — NOT committing the install yet

`mpl_toolkits.mplot3d.Axes3D` currently fails to import
(`ModuleNotFoundError: matplotlib.tri.triangulation` — a broken/mismatched
matplotlib install). The quantum-viz mesh uses its own Three.js-style 3D, so the
3D side-car is **not** blocked by this for the HTML path. We defer the matplotlib
Axes3D reinstall (do not commit a partial fix) and track it as an open item.
