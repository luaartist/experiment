#!/usr/bin/env python3
"""One-step Qwen training smoke test, isolated from the ARC inference harness."""
import argparse
import json
import time
import uuid
from pathlib import Path

import modal

app = modal.App("arc-qwen-training-smoke")
model_cache = modal.Volume.from_name("arc-qwen-hf-cache")
training_volume = modal.Volume.from_name("arc-qwen-training")
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install(
        "torch>=2.2.0", "transformers>=4.45.0", "peft>=0.13.0",
        "accelerate>=0.34.0", "safetensors>=0.4.0",
    )
    .env({"HF_HOME": "/root/.cache/huggingface"})
)

@app.function(
    image=image, gpu="B200", timeout=1800, startup_timeout=900,
    max_containers=1,
    volumes={"/root/.cache/huggingface": model_cache, "/root/training": training_volume},
)
def train_smoke(model_id="Qwen/Qwen2.5-7B-Instruct", mode="lora", steps=1,
                max_length=128, learning_rate=0.01, seed=1234):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    from peft import LoraConfig, TaskType, get_peft_model

    # Modal's CLI exposes remote arguments as strings; normalize them at the
    # boundary before validation so the function is safe from CLI and .remote().
    mode = str(mode)
    model_id = str(model_id)
    steps = int(steps)
    max_length = int(max_length)
    learning_rate = float(learning_rate)
    seed = int(seed)
    if mode not in {"lora", "full"} or not 1 <= steps <= 4:
        raise ValueError("mode must be lora/full and steps must be 1..4")
    if not 16 <= max_length <= 512:
        raise ValueError("max_length must be 16..512")
    started = time.monotonic()
    torch.manual_seed(seed)
    device = torch.device("cuda")
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is required")
    tokenizer = AutoTokenizer.from_pretrained(model_id, use_fast=True)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    model = AutoModelForCausalLM.from_pretrained(
        model_id, torch_dtype=torch.bfloat16, device_map={"": 0},
        low_cpu_mem_usage=True,
    )
    model.config.use_cache = False
    model.gradient_checkpointing_enable()
    if mode == "lora":
        model = get_peft_model(model, LoraConfig(
            r=8, lora_alpha=16, lora_dropout=0.0,
            target_modules=["q_proj", "v_proj"],
            task_type=TaskType.CAUSAL_LM, bias="none",
        ))
        params = [p for p in model.parameters() if p.requires_grad]
        optimizer = torch.optim.AdamW(params, lr=learning_rate)
    else:
        for p in model.parameters():
            p.requires_grad_(True)
        params = list(model.parameters())
        optimizer = torch.optim.SGD(params, lr=learning_rate, momentum=0.0)
    texts = [
        "The observer recorded a target and chose a safe action.",
        "A delayed state change confirmed the previous action caused movement.",
        "The next action should avoid repeating a failed transition.",
        "Memory is useful only when it improves the next decision.",
    ]
    encoded = tokenizer(texts, return_tensors="pt", padding=True,
                        truncation=True, max_length=max_length)
    batch = {k: v.to(device) for k, v in encoded.items()}
    labels = batch["input_ids"].clone()
    labels[batch["attention_mask"] == 0] = -100
    batch["labels"] = labels
    total = sum(p.numel() for p in model.parameters())
    trainable = sum(p.numel() for p in params)
    model.eval()
    with torch.no_grad():
        before = float(model(**batch).loss.detach().cpu())
    model.train()
    losses = []
    for _ in range(steps):
        optimizer.zero_grad(set_to_none=True)
        loss = model(**batch).loss
        if not torch.isfinite(loss):
            raise FloatingPointError(f"non-finite loss: {loss.item()}")
        loss.backward()
        torch.nn.utils.clip_grad_norm_(params, 1.0)
        optimizer.step()
        losses.append(float(loss.detach().cpu()))
    model.eval()
    with torch.no_grad():
        after = float(model(**batch).loss.detach().cpu())
    run_id = f"{mode}_{seed}_{uuid.uuid4().hex[:10]}"
    out = Path("/root/training") / run_id
    out.mkdir(parents=True, exist_ok=True)
    if mode == "lora":
        model.save_pretrained(out / "adapter", safe_serialization=True)
    else:
        model.save_pretrained(out / "full_model", safe_serialization=True)
    tokenizer.save_pretrained(out / "tokenizer")
    report = {
        "run_id": run_id, "model_id": model_id, "mode": mode,
        "device": str(device), "gpu": torch.cuda.get_device_name(0),
        "steps": steps, "max_length": max_length, "seed": seed,
        "learning_rate": learning_rate, "total_parameters": total,
        "trainable_parameters": trainable, "loss_before": before,
        "loss_after": after, "step_losses": losses,
        "finite": all(torch.isfinite(torch.tensor(losses)).tolist()),
        "elapsed_s": round(time.monotonic() - started, 3),
        "output_dir": str(out),
    }
    (out / "training_report.json").write_text(json.dumps(report, indent=2))
    return report

@app.local_entrypoint()
def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model", default="Qwen/Qwen2.5-7B-Instruct")
    p.add_argument("--mode", choices=["lora", "full"], default="lora")
    p.add_argument("--steps", type=int, default=1)
    p.add_argument("--max-length", type=int, default=128)
    p.add_argument("--learning-rate", type=float, default=0.01)
    p.add_argument("--seed", type=int, default=1234)
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    if a.dry_run:
        print(json.dumps({"model": a.model, "mode": a.mode, "steps": a.steps,
                          "gpu": "B200", "model_volume": "arc-qwen-hf-cache",
                          "output_volume": "arc-qwen-training", "remote_call": False}, indent=2))
        return
    print(json.dumps(train_smoke.remote(a.model, a.mode, a.steps, a.max_length,
                                       a.learning_rate, a.seed), indent=2))

if __name__ == "__main__":
    main()
