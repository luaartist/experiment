#!/usr/bin/env python3
"""Compare the optional ReservoirPy point against the Section 11 corridor.

This does not replace the production NumPy reservoir. It records the requested
ReservoirPy point (spectral radius .92, leak .08) and a tiny finite-output smoke.
"""

import json
from pathlib import Path

import numpy as np
from reservoirpy.nodes import Reservoir, Ridge


CASES = [(0.92, 0.08), (0.80, 0.35), (0.95, 0.08)]


def run_case(sr: float, lr: float) -> dict:
    rng = np.random.default_rng(7)
    x = rng.normal(size=(48, 4))
    y = rng.normal(size=(48, 2))
    model = Reservoir(units=729, sr=sr, lr=lr, seed=7) >> Ridge(
        ridge=1e-6, output_dim=2
    )
    model = model.fit(x, y)
    out = model.run(x)
    return {
        "spectral_radius": sr,
        "leak_rate": lr,
        "shape": list(out.shape),
        "finite": bool(np.isfinite(out).all()),
        "output_rms": float(np.sqrt(np.mean(out * out))),
        "section_11_corridor_point": bool(abs(sr) < 1.0 and 0.0 < lr < 1.0),
    }


def main() -> None:
    results = [run_case(sr, lr) for sr, lr in CASES]
    output = Path(__file__).parent / "research" / "reservoirpy_corridor_comparison.json"
    output.write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps(results, indent=2))
    print(f"wrote {output}")


if __name__ == "__main__":
    main()
