"""Vendored Plank Mesh (DynamicFlux state transitions + gate projection).

Source and hashes: see ``../VENDOR.md``. These modules import ``torch`` at
module level, so this package deliberately does NOT import them eagerly:
consumers (the Modal adapter) import them lazily inside functions.

    from quant_core.vendor.plank_mesh.plank_mesh_core import (
        PlankMeshConfig, initialize_state, step_plank_mesh, cell_metric_records)
    from quant_core.vendor.plank_mesh.plank_mesh_models import (
        GateTensorSpec, DEFAULT_GATE_SPECS, QuantumMeshGateProjection)
"""
