#!/usr/bin/env python3
"""B200 LoRA trainer for real ARC-AGI-3 transition traces."""
from __future__ import annotations

import argparse
import json
import time
import uuid
from pathlib import Path

import modal

from arc_transition_data import build_examples

app = modal.App("arc-qwen-arc-transition-train")
model_cache = modal.Volume.from_name("arc-qwen-hf-cache")
data_volume = modal.Volume.from_name("arc-agi-3-traces")
training_volume = modal.Volume.from_name("arc-qwen-training")
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install(
        "torch>=2.2.0", "transformers>=4.45.0", "peft>=0.13.0",
        "accelerate>=0.34.0", "safetensors>=0.4.0", "pyarrow>=15.0.0",
    )
    .env({"HF_HOME": "/root/.cache/huggingface"})
    .add_local_file("arc_transition_data.py", "/root/arc_transition_data.py", copy=True)
)

@app.function(
    image=image, gpu="B200", timeout=1800, startup_timeout=900,
    max_containers=1,
    volumes={
        "/root/.cache/huggingface": model_cache,
        "/root/arc_data": data_volume,
        "/root/training": training_volume,
    },
)
def train_arc(model_id="Qwen/Qwen2.5-7B-Instruct", split="hhazard", task="policy",
              max_examples=32, max_frames=4, max_length=2048, steps=1,
              learning_rate=0.00005, seed=1234):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    from peft import LoraConfig, TaskType, get_peft_model

    model_id, split, task = str(model_id), str(split), str(task)
    max_examples, max_frames, max_length = int(max_examples), int(max_frames), int(max_length)
    steps, seed = int(steps), int(seed)
    learning_rate = float(learning_rate)
    if task not in {"policy", "world_model"}:
        raise ValueError("task must be policy or world_model")
    if not 1 <= max_examples <= 512 or not 1 <= max_length <= 8192:
        raise ValueError("max_examples must be 1..512 and max_length 1..8192")
    if not 1 <= max_frames <= 32 or not 1 <= steps <= 20:
        raise ValueError("max_frames must be 1..32 and steps 1..20")
    started = time.monotonic()
    torch.manual_seed(seed)
    device = torch.device("cuda")
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is required")
    examples = build_examples(split, "/root/arc_data/data", task, max_examples, max_frames)
    tokenizer = AutoTokenizer.from_pretrained(model_id, use_fast=True)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    model = AutoModelForCausalLM.from_pretrained(
        model_id, dtype=torch.bfloat16, device_map={"": 0}, low_cpu_mem_usage=True,
    )
    model.config.use_cache = False
    model.gradient_checkpointing_enable()
    model = get_peft_model(model, LoraConfig(
        r=16, lora_alpha=32, lora_dropout=0.0,
        target_modules=["q_proj", "v_proj"],
        task_type=TaskType.CAUSAL_LM, bias="none",
    ))
    params = [p for p in model.parameters() if p.requires_grad]
    optimizer = torch.optim.AdamW(params, lr=learning_rate)

    encoded = []
    for example in examples:
        prompt_ids = tokenizer(example["prompt"], add_special_tokens=True)["input_ids"]
        target_ids = tokenizer(example["target"], add_special_tokens=False)["input_ids"]
        target_ids = target_ids[:max_length // 2]
        budget = max_length - len(target_ids)
        prompt_ids = prompt_ids[-max(1, budget):]
        input_ids = prompt_ids + target_ids
        labels = [-100] * len(prompt_ids) + target_ids
        encoded.append((input_ids, labels, example["metadata"]))
    max_len = max(len(x[0]) for x in encoded)
    pad_id = tokenizer.pad_token_id
    input_batch = torch.full((len(encoded), max_len), pad_id, dtype=torch.long)
    label_batch = torch.full((len(encoded), max_len), -100, dtype=torch.long)
    mask_batch = torch.zeros((len(encoded), max_len), dtype=torch.long)
    for i, (ids, labels, _) in enumerate(encoded):
        input_batch[i, :len(ids)] = torch.tensor(ids)
        label_batch[i, :len(labels)] = torch.tensor(labels)
        mask_batch[i, :len(ids)] = 1
    batch = {
        "input_ids": input_batch.to(device),
        "attention_mask": mask_batch.to(device),
        "labels": label_batch.to(device),
    }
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
    run_id = f"arc_{task}_{split}_{seed}_{uuid.uuid4().hex[:10]}"
    out = Path("/root/training") / run_id
    out.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(out / "adapter", safe_serialization=True)
    tokenizer.save_pretrained(out / "tokenizer")
    report = {
        "run_id": run_id, "model_id": model_id, "split": split, "task": task,
        "gpu": torch.cuda.get_device_name(0), "steps": steps,
        "max_examples": max_examples, "max_frames": max_frames,
        "max_length": max_length, "seed": seed, "learning_rate": learning_rate,
        "trainable_parameters": sum(p.numel() for p in params),
        "sequence_lengths": [len(x[0]) for x in encoded],
        "prompt_token_lengths": [len(x[0]) - sum(y >= 0 for y in x[1]) for x in encoded],
        "target_token_lengths": [sum(y >= 0 for y in x[1]) for x in encoded],
        "loss_before": before, "loss_after": after, "step_losses": losses,
        "finite": all(torch.isfinite(torch.tensor(losses)).tolist()),
        "examples": [x[2] for x in encoded[:3]],
        "elapsed_s": round(time.monotonic() - started, 3), "output_dir": str(out),
    }
    (out / "training_report.json").write_text(json.dumps(report, indent=2))
    return report

@app.local_entrypoint()
def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model", default="Qwen/Qwen2.5-7B-Instruct")
    p.add_argument("--split", default="hhazard")
    p.add_argument("--task", choices=["policy", "world_model"], default="policy")
    p.add_argument("--max-examples", type=int, default=32)
    p.add_argument("--max-frames", type=int, default=4)
    p.add_argument("--max-length", type=int, default=2048)
    p.add_argument("--steps", type=int, default=1)
    p.add_argument("--learning-rate", type=float, default=0.00005)
    p.add_argument("--seed", type=int, default=1234)
    a = p.parse_args()
    print(json.dumps(train_arc.remote(a.model, a.split, a.task, a.max_examples,
                                    a.max_frames, a.max_length, a.steps,
                                    a.learning_rate, a.seed), indent=2))

if __name__ == "__main__":
    main()
