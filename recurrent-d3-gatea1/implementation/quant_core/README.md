# quant_core — the host-agnostic app core

**The rule:** the app is the Python; Modal and Kaggle are infrastructure.
`quant_core` imports numpy + stdlib only and never imports `modal`, network
clients, or host-specific path constants.

## One app, three hosts

| Host | Adapter | Paths |
|---|---|---|
| Local / CI | `python3 -m quant_core.run --node … --points … --out …` | any local paths |
| Modal (dev/GPU) | `adapters/modal_app.py` (thin wrapper; infra only) | Modal volumes → mounted dirs |
| Kaggle (offline eval) | `adapters/kaggle_entry.py` (no modal import, no network) | `/kaggle/input/…`, output `/kaggle/working` |

## What the smoke does

`run_smoke(config)` = describe the single model node (sha256 + optional
safetensors/torch summary) → load the stored evolution sample points →
run each point through angle encode → tesseract mapping + BLAKE2b syndrome →
5D coordinates → append one ledger event per point (digests, byte counts,
round-trip error, syndrome, coordinates) → write `quant_smoke_report.json`.

It measures **plumbing only**. It does not measure model quality and must never
be reported as "quantum" capability. Claim level: source-backed smoke.

## Import rules (enforced by tests)

- `quant_core/**` forbids: `modal`, `requests`, `openai`, `httpx`,
  `huggingface_hub`, `langchain`, `langgraph`, `socket`, `urllib.request`.
- `adapters/kaggle_entry.py` additionally forbids `modal`.
- `adapters/modal_app.py` is the only file allowed to import modal.

## Vendored prototypes

`quant_core/vendor/quant_prototypes/` — unmodified copies of the external
prototype modules, hashes recorded in `vendor/VENDOR.md`. `test_prototypes.py`
from that source directory was deliberately not vendored: it is a copy of
CPython's ctypes tests, not a prototype harness.

## Next steps (not built yet)

1. Per-node prototype-set manifests for the 156→1667 checkpoint library.
2. Attach the pipeline to a real single model forward (POC-1/POC-2 paths) and
   capture triage metrics + byte transfers per model call.
3. Run the same `run_smoke` from `adapters/modal_app.py`, then from a Kaggle
   notebook with the points/model attached as datasets.

## Bonded plumbing (2026-09-25)

`quant_core/backbone.py` bonds the full chain —
`.pkl` → padded132 → 22 elite trees → tesseract/5D → compact44 → latents →
gate drive → 2,187-cell mesh — with a sha256 at every boundary. The contract is
`PLUMBING_BOND.md`; execution lives in `adapters/modal_plumbing.py` (Modal only;
no local runs). Vendored: `vendor/elite_forest/` (22 pure-Python trees) and
`vendor/plank_mesh/` (DynamicFlux core + `QuantumMeshGateProjection`, torch,
imported lazily). Claim level: `implemented_unvalidated` until a Modal run
reports `bond_all_ok=true`.

