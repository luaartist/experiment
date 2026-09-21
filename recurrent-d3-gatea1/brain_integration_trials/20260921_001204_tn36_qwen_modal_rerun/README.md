# Modal Qwen forebrain re-run — `tn36`, 40 steps (cache verification)

Repeat of `../20260921_000724_tn36_qwen_modal/` with a longer horizon, run to
confirm that weights and kernel caches persist on the Modal volume and that cold
starts no longer download anything.

## Cache evidence (this run)

| Signal | Value |
| --- | --- |
| HuggingFace download events (`Downloading` / `Fetching`) | **0** |
| `Loading weights took` | 6.19 s |
| `Model loading took` | 14.29 GiB in 8.61 s |
| Container window | 04:12:30 → 04:13:24 (**54 s total**, init + 40 game steps) |
| Checkpoint source | volume `arc-qwen-hf-cache` → `hub/models--Qwen--Qwen2.5-7B-Instruct` (9P mount, 14.19 GiB, 4 shards) |

Volume layout after two runs: `hub/`, `xet/` (HF weights), plus `vllm/`,
`triton/`, `torchinductor/` (compile caches, redirected there via
`VLLM_CACHE_ROOT`, `TRITON_CACHE_DIR`, `TORCHINDUCTOR_CACHE_DIR`).

## Result

| Metric | Value |
| --- | --- |
| `final_state` | `NOT_FINISHED` |
| `levels_completed` / `win_levels` | 0 / 7 |
| `steps_taken` | 40 |
| `deliberations` | 3 (steps 0, 18, 36) |
| `parse_failures` | 0 |

Same policy as the 20-step run: `ACTION6` at `(32, 32)` with `hold_steps=17`.
With 40 steps the forebrain produced three identical hypotheses — a stable
attractor, not a level-solving policy. Both runs leave `levels_completed=0`, so
this configuration is a **plumbing/telemetry baseline**, not a solver.

## Files

`trial_log.json`, `metrics.csv`, `errors.txt` (empty — no engine step failures).
