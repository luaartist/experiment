"""Vendored third-party prototype modules (unmodified copies).

Provenance and hashes: see ``../VENDOR.md``. The modules use flat imports
(``from base_quantum_core import ...``), so this package puts its own directory
on ``sys.path`` before re-exporting. Do not edit the vendored files; patch in
``quant_core.stack`` if a compatibility shim is ever needed.
"""
from __future__ import annotations

import sys
from pathlib import Path

_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from base_quantum_core import BaseQuantumCore  # noqa: E402
from quantum_bridge_prototype import QuantumBridgePrototype  # noqa: E402
from quantum_security_prototype import QuantumSecurityPrototype  # noqa: E402
from secure_error_correction_prototype import SecureErrorCorrectionPrototype  # noqa: E402
from sqlquantum_prototype import SQLQuantumEngine, calculate_5d_coordinates_static  # noqa: E402
from tesseract_prototype import TesseractPrototype  # noqa: E402

__all__ = [
    "BaseQuantumCore",
    "QuantumBridgePrototype",
    "QuantumSecurityPrototype",
    "SecureErrorCorrectionPrototype",
    "TesseractPrototype",
    "SQLQuantumEngine",
    "calculate_5d_coordinates_static",
]
