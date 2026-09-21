#!/usr/bin/env python3
"""Minimal ReservoirPy compatibility smoke test.

This is deliberately separate from arc_reservoir_agent.py: ReservoirPy is an
optional comparison backend, not a replacement for the validated NumPy path.
"""

import numpy as np
from reservoirpy import __version__
from reservoirpy.nodes import Reservoir, Ridge


def main() -> None:
    rng = np.random.default_rng(0)
    x = rng.normal(size=(32, 4))
    y = rng.normal(size=(32, 2))
    model = Reservoir(units=12, sr=0.8, lr=0.35, seed=0) >> Ridge(
        ridge=1e-6, output_dim=2
    )
    model = model.fit(x, y)
    out = model.run(x)
    assert out.shape == (32, 2)
    assert np.isfinite(out).all()
    print(f"reservoirpy={__version__} shape={out.shape} finite=True")


if __name__ == "__main__":
    main()
