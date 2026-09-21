# Modal Qwen forebrain trial — `tn36`, 20 steps

First end-to-end run of `modal_qwen_harness.py`: the ARC-AGI-3 offline game loop
driven by a real 7B LLM forebrain on a Modal A10G GPU, with the 729-d leaky
reservoir + 31-tone ATMR phase as the somatic channel.

## Configuration

| Item | Value |
| --- | --- |
| App | `arc-agi3-qwen-agent` (ephemeral, `modal run`) |
| Model | `Qwen/Qwen2.5-7B-Instruct` via vLLM |
| GPU | A10G (22.06 GiB), `gpu_memory_utilization=0.80`, `enforce_eager=True` |
| Sampling | `temperature=0.2`, `top_p=0.9`, `max_tokens=256` |
| Game | `tn36` (`tn36-ef4dde99`), `OperationMode.OFFLINE`, `/root/games` |
| Reservoir | 729-d, `CARRY=0.92`, `DRIVE_GAIN=0.08`, `EFFERENCE_GAIN=0.15`, seed 0 |
| Commitment hold | 17 steps (forebrain wakes on expiry) |
| Caches | HF weights + vLLM/triton/torchinductor caches on volume `arc-qwen-hf-cache` |

## Result

| Metric | Value |
| --- | --- |
| `final_state` | `NOT_FINISHED` |
| `levels_completed` / `win_levels` | 0 / 7 |
| `steps_taken` | 20 |
| `deliberations` | 2 (steps 0 and 18 — one per 17-step hold) |
| `parse_failures` | 0 |
| Engine errors | none (`errors.txt` is empty) |

Both deliberations produced the same zero-shot policy: `ACTION6` at the grid
centre `(32, 32)` with `hold_steps=17`. The ATMR phase sat at tone 12 for the
whole run and reservoir energy climbed monotonically (0.95 → ~5.8), i.e. no
phase-velocity change and no level progress — the flat-Δθ convergence signature
already seen for `tn36` with the reservoir agent
(`research/ARC_RESERVOIR_OFFLINE_20260920.md`).

## Files

- `trial_log.json` — full ledger: per-deliberation hypotheses (raw response,
  parsed action, phase, `parse_ok`) plus the per-step trace.
- `metrics.csv` — per-step `action, x, y, hold_remaining, atmr_31_degree,
  reservoir_energy, levels_completed`.
- `errors.txt` — engine step failures (empty here).

## Notes for the next run

- Startup is now cheap: model load **9.4 s** from the volume, engine init
  **14.5 s**, and no HuggingFace download traffic at all — the volume holds
  `hub/models--Qwen--Qwen2.5-7B-Instruct` plus `vllm/`, `triton/`,
  `torchinductor/` compile caches.
- FlashInfer's JIT sampler needs `nvcc`, which `debian_slim` lacks, so the image
  sets `VLLM_USE_FLASHINFER_SAMPLER=0` (falls back to vLLM's native sampler).
  The `deep_gemm` import warning is likewise benign (no CUDA home).
- Gated models (e.g. Gemma) need a token: `modal secret create huggingface
  HF_TOKEN=...` and reference it from `@app.cls(secrets=[...])`.
- A 6-step CPU preflight of the same loop logic lives in
  `modal_qwen_preflight.py` — run it before paying for GPU time.
