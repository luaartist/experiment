CH THA# PLAN — Modal Notebook (GPU) for ARC-AGI-3

Goal: run the offline game in a notebook, but route the **LLM to a Modal GPU**
server, so the notebook is a thin interactive front-end and model inference never
runs locally.

## Decisions
- Notebook file: `arc_game_book.ipynb` (in this dir, committed to the project).
- Reuse, don't fork: the notebook imports `board_as_text`, card/prompt helpers,
  and constants from `modal_qwen_harness.py` (single source of truth).
- GPU server: new deployable `arc_qwen_server.py` (`modal deploy`) exposing
  `QwenServe.generate(prompt) -> str` over vLLM, sharing the same image + the
  `arc-qwen-hf-cache` volume (no re-download).
- The notebook calls it via `modal.Cls.from_name("arc-qwen-server", "QwenServe")`.

## Open constraints
- A10G holds ~17.6 GiB usable (0.80 util). Board (64x64 hex) token count must fit
  `max_model_len` without KV OOM. (See token measurement in IMPLEMENTATION_LOG.)

## Notebook cells (done / to wire)
1. setup + game list — DONE
2. action legend — DONE
3. helpers (`board_as_text`, render) — DONE (import from harness)
4. load game + render + hex board — DONE
5. `step()` one move — DONE
6. optional widgets — DONE
7. Modal GPU LLM loop — TO WIRE (`QwenServe.generate.remote`)

## Next actions
1. Measure real board token count (settles max_model_len on A10G).
2. Write `arc_qwen_server.py`; `modal deploy arc_qwen_server.py`.
3. Add Modal cell to notebook; smoke-test one remote `generate`.
4. Then re-run cd82/tn36 WITH the board in the card.
