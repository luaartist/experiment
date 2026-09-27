"""quant_core — the host-agnostic app core (no Modal, no network).

Runs identically on:

- local Python (development, tests);
- Modal (via ``adapters/modal_app.py`` — infrastructure adapter only);
- Kaggle offline (via ``adapters/kaggle_entry.py`` — no internet).

Import rules (enforced by tests/test_quant_core.py):

1. This package imports numpy and the standard library only.
2. It never imports ``modal``, ``requests``, ``openai`` or any network client.
3. Paths are always injected via ``quant_core.config.SmokeConfig``; the core
   never knows about Modal volumes or Kaggle dataset layouts.

Naming follows NAMING_POLICY.md: project-owned artifacts use "quant".
"""

__version__ = "0.1.0"
