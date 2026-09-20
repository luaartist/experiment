# Stitched Head Lineage — neural_surgery origin record
Date: 2026-09-20 · Location found by user:
`/home/ai-conceptions/workspace/Flatten_Repo/Yangmills/Yang-Mills-backup/neural_surgery/`

## The origin directory (what it is)
"Model surgery: FP32 core + ternary BitNet arithmetic head" — the ORIGINAL
procedure that created the stitched head:
- `stitch_checkpoints.py`: loads the 2.8GB FP32 base (700M params,
  `quantum_epoch2_master.pt`), remaps keys, STRIPS the language-projection
  layers (the "language lock"), stitches a ternary BitNet `BitLinear`
  arithmetic head of shape [729, 1536], saves ONE unified
  `stitched_model.safetensors` (2.6GB, present in the directory).
- `hybrid_model.py`: the `TPHBitNetHybrid` class — FP32 transformer blocks +
  consciousness/F-switch variables + the BitLinear head.
- Training curriculum lineage: `train_stitched_head.py`,
  `train_stitched_fourier_head*.py` (frozen/unfrozen x small/large decay) —
  matching the `01..06_*curriculum*` directories later seen in the 156_epoch2
  Modal volume (which also carries its own copy of stitched_model.safetensors
  and modeling_tph.py).
- Tests: `test_stitched_model.py`, `test_frozen_large_checkpoint.py`,
  `test_unfrozen_checkpoint.py`; `prepare_upload.sh`, `Archive.zip`.

## How this connects to the experiment lineage
1. The old D3 harness (pre-2026-09-20 pivot) ran Tree/Bridge -> TPH ->
   **stitched_native_head** -> Quantum Mesh — the path this surgery created.
2. The Sep-18 mesh residual bug history (`RuntimeError: mat1 and mat2 shapes
   cannot be multiplied (4x1536 and 50000x1536)`) was a width mismatch in
   exactly this lineage: the head emitting vocab-50000 instead of 729;
   fixed by forcing the 729-wide arithmetic head (stitched_native_head.py).
3. The 2026-09-20 pivot replaced the whole path: the D3 harness now runs the
   REAL Epoch 2 wide arm (20 blocks + ln_f) with a documented small-normal
   1536->729 coordination adapter — explicitly NOT the stitched/BitLinear
   head (README architecture note; checklist commit 2c0437b).
4. `stitched_native_head.py` in the experiment dir is therefore
   DORMANT-BY-DESIGN legacy diagnostic (ORPHAN_ANALYSIS_20260920.md §4) —
   kept for lineage, reachable only through the legacy diagnostic path.
5. The 156_epoch2 Modal volume is the continuation of this lineage's
   training curriculum (frozen/unfrozen head checkpoints) — the volume the
   tph POC arm loads its base model from today.

## Status
Historical record only. No action items; nothing from this lineage feeds the
current primary arms (epoch2_brain/tph use the real Epoch 2 / TPH forwards
with documented bridges). Retained per the store-and-version policy.
