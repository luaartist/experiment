#!/usr/bin/env python3
"""arc_weights_fetch.py: pre-download model weights onto the HF cache volume.

Saves the model into the persistent `arc-qwen-hf-cache` volume so GPU cold
starts never re-download (one ~28 GiB pull for Qwen2.5-14B-Instruct):

    modal run arc_weights_fetch.py                       # DEFAULT_MODEL
    modal run arc_weights_fetch.py --model Qwen/Qwen2.5-7B-Instruct
"""

import modal

hf_cache = modal.Volume.from_name("arc-qwen-hf-cache", create_if_missing=True)

app = modal.App("arc-weights-fetch")

image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("huggingface_hub")
    .pip_install("hf_transfer")
    .env({"HF_HUB_ENABLE_HF_TRANSFER": "1"})
)


@app.function(image=image, volumes={"/root/.cache/huggingface": hf_cache},
              timeout=7200)
def fetch(model: str) -> str:
  from huggingface_hub import snapshot_download

  path = snapshot_download(model)
  print(f"✅ {model} -> {path} (persisted on arc-qwen-hf-cache)")
  return path


@app.local_entrypoint()
def main(model: str = "Qwen/Qwen2.5-14B-Instruct"):
  print(f"⬇️  fetching {model} into volume 'arc-qwen-hf-cache'...")
  fetch.remote(model)
  print("done")