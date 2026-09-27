"""Vendored DynamicFlux references — two DLLs, tested on this machine.

DLLs (originals, read-only references):
  - DynoFluxCLI.dll       net10.0 linux-x64  ops engine (scan-registry, hash, chain-append, npy load)
  - DynamicFluxSystem.dll DynamicFluxConsole  flux tick engine (G'(t) = S − αG + ΔM + U − F)

Source of truth:
  /home/ai-conceptions/workspace/DynoFluxCLI/bin/Release/net10.0/linux-x64/DynoFluxCLI
  /home/ai-conceptions/workspace/DynamicFluxSystem/DynamicFluxConsole/Program.cs

The Python port in ``flux_tick.py`` reimplements the algorithm verbatim; the
``cli_bridge`` calls the real DLL for model scanning, hashing, and chain data
so the .NET machinery is exercised, not mocked.
"""

from pathlib import Path

# Absolute paths to the originals on this host — never copied into the repo.
DYNOLUX_CLI = Path(
    "/home/ai-conceptions/workspace/DynoFluxCLI/bin/Release/net10.0/linux-x64/DynoFluxCLI"
)
DYNAMIC_FLUX_DLL_DIR = Path(
    "/home/ai-conceptions/workspace/DynamicFluxSystem/DynamicFluxConsole"
)
BACKUP_DLL = Path(
    "/home/ai-conceptions/workspace/DynamicFluxSystem/backups/20250922"
    "/DynamicFluxSystem_20250922_195653.dll"
)