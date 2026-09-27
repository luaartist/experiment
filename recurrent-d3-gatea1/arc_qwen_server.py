"""arc_qwen_server.py: deployable Modal GPU LLM server for the notebook.

The notebook is a thin front-end; it calls `QwenServe.generate.remote(prompt)`
on a Modal A100 via `modal.Cls.from_name("arc-qwen-server", "QwenServe")`.
Reuses the harness image + persistent HF cache volume (no re-download).

    modal deploy arc_qwen_server.py            # one-time
    MODAL_GPU=A100 modal deploy arc_qwen_server.py   # override GPU
"""

import modal

import sys

# Container: the harness module is baked into the image at /root/lib (see the
# image definition in modal_qwen_harness.py). Locally this path does not exist
# and the import resolves from the project directory instead.
sys.path.insert(0, "/root/lib")

from modal_qwen_harness import (DEFAULT_MODEL, GPU_KIND, MAX_MODEL_LEN,
                                code_vol, hf_cache, image)

app = modal.App("arc-qwen-server")


@app.cls(
    image=image,
    gpu=GPU_KIND,  # A100 (40GiB) default -> holds full board at 8192 ctx
    timeout=1200,
    startup_timeout=900,
    volumes={"/root/.cache/huggingface": hf_cache, "/root/lib": code_vol},
)
class QwenServe:
  model_id: str = modal.parameter(default=DEFAULT_MODEL)

  @modal.enter()
  def setup(self):
    from vllm import LLM, SamplingParams

    print(f"🚀 QwenServe vLLM init: {self.model_id}")
    self.llm = LLM(
        model=self.model_id,
        max_model_len=MAX_MODEL_LEN,
        gpu_memory_utilization=0.80,
        enforce_eager=True,
    )
    self.sampling_params = SamplingParams(
        temperature=0.2, top_p=0.9, max_tokens=768, stop=["<|im_end|>"]
    )
    self.feedback_params = SamplingParams(
        temperature=0.4, top_p=0.9, max_tokens=1024
    )
    print("✅ QwenServe ready on GPU.")

  @modal.method()
  def generate(self, prompt: str) -> str:
    out = self.llm.generate([prompt], self.sampling_params)
    return out[0].outputs[0].text.strip()

  @modal.method()
  def get_feedback(self, transcript: str) -> dict:
    """QoS parity with ArcQwenRunner.get_feedback, for notebook callers."""
    from modal_qwen_harness import _FEEDBACK_SYSTEM, _feedback_prompt

    raw = self.llm.generate(
        [_feedback_prompt(transcript)], self.feedback_params
    )[0].outputs[0].text.strip()
    clean = raw.replace("```json", "").replace("```", "").strip()
    start, end = clean.find("{"), clean.rfind("}")
    try:
      parsed = json.loads(clean[start : end + 1]) if end > start else {}
      parsed["parse_ok"] = True
    except Exception:
      parsed = {"parse_ok": False, "raw_response": raw[:800]}
    return parsed


@app.local_entrypoint()
def smoke(prompt: str = "Say hello in exactly one word."):
  """Zero-setup smoke test of the deployed QwenServe.

  Verifies the deployed app is reachable and vLLM generates cleanly -- the
  same call the notebook uses (`modal.Cls.from_name(...).generate.remote`).
  """
  serve = modal.Cls.from_name("arc-qwen-server", "QwenServe")
  print("reply:", serve().generate.remote(prompt))
