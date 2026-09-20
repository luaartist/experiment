#!/usr/bin/env python3
"""
Local smoke test for the real Epoch 2 wide arm (no Modal required).

Usage:
  python experiment/recurrent-d3-gatea1/smoke_epoch2_arm.py
  python experiment/recurrent-d3-gatea1/smoke_epoch2_arm.py --ckpt /path/to/quantum_epoch2_master.pt

It loads the master checkpoint, reconstructs the 20-block 1536d forward exactly as in
modal_d3_recurrent_loop.py:load_epoch2_wide_arm, runs a tiny batch, and asserts:
  - output shape (B, 729)
  - all finite
  - reasonable RMS (not collapsed, not exploding)

This proves the owned Epoch 2 math (blocks + ln_f + documented 1536→729 bridge)
is wired and produces usable coordination state for the mesh/reservoir.
"""
import argparse
import sys
from pathlib import Path

import torch
import torch.nn as nn


def find_master() -> Path:
    candidates = [
        Path('/home/ai-conceptions/workspace/quantum_epoch2_master.pt'),
        Path('/home/ai-conceptions/workspace/01_Weights/quantum_epoch_2.pt'),
        Path('/home/ai-conceptions/workspace/quantum-mesh/ai-model-testing/Model_5/quantum_epoch2_master.pt'),
        Path('/home/ai-conceptions/workspace/quantum-mesh/ai-model-testing/quantum_epoch_2.pt'),
        # Modal mount points (when running inside container)
        Path('/epoch2/quantum_epoch2_master.pt'),
        Path('/weights/quantum_epoch2_master.pt'),
        Path('/weights/epoch2/quantum_epoch_2.pt'),
    ]
    for p in candidates:
        if p.exists():
            return p
    # last resort walk
    for root in (Path('/home/ai-conceptions/workspace'), Path('.')):
        if root.exists():
            for p in root.rglob('*epoch2*master*.pt'):
                return p
            for p in root.rglob('*quantum_epoch_2.pt'):
                return p
    raise FileNotFoundError("No Epoch 2 master found. Pass --ckpt or place quantum_epoch2_master.pt in a known location.")


def build_epoch2_arm_from_state(state: dict, device: str = "cpu") -> nn.Module:
    """Exact reconstruction used by D3 (see load_epoch2_wide_arm)."""
    token_w = state['token_embedding.weight']
    vocab, hidden = token_w.shape
    assert hidden == 1536, f"Expected 1536d, got {hidden}"

    class QuantumBlock(nn.Module):
        def __init__(self, hidden_dim: int, layer_idx: int, state: dict):
            super().__init__()
            p = lambda s: state[f'blocks.{layer_idx}.{s}']
            self.ln1 = nn.LayerNorm(hidden_dim, eps=1e-5)
            self.ln1.weight = nn.Parameter(p('ln1.weight').clone())
            self.ln1.bias = nn.Parameter(p('ln1.bias').clone())
            self.ln2 = nn.LayerNorm(hidden_dim, eps=1e-5)
            self.ln2.weight = nn.Parameter(p('ln2.weight').clone())
            self.ln2.bias = nn.Parameter(p('ln2.bias').clone())
            self.attn_in_proj_weight = nn.Parameter(p('attn.in_proj_weight').clone())
            self.attn_in_proj_bias = nn.Parameter(p('attn.in_proj_bias').clone())
            self.attn_out_proj_weight = nn.Parameter(p('attn.out_proj.weight').clone())
            self.attn_out_proj_bias = nn.Parameter(p('attn.out_proj.bias').clone())
            self.mlp0 = nn.Linear(hidden_dim, 6144, bias=True)
            self.mlp0.weight = nn.Parameter(p('mlp.0.weight').clone())
            self.mlp0.bias = nn.Parameter(p('mlp.0.bias').clone())
            self.mlp2 = nn.Linear(6144, hidden_dim, bias=True)
            self.mlp2.weight = nn.Parameter(p('mlp.2.weight').clone())
            self.mlp2.bias = nn.Parameter(p('mlp.2.bias').clone())
            self.quantum_proj = nn.Linear(hidden_dim, 7, bias=True)
            self.quantum_proj.weight = nn.Parameter(p('quantum_proj.weight').clone())
            self.quantum_proj.bias = nn.Parameter(p('quantum_proj.bias').clone())

        def forward(self, x: torch.Tensor) -> torch.Tensor:
            norm_x = self.ln1(x)
            qkv = nn.functional.linear(norm_x, self.attn_in_proj_weight, self.attn_in_proj_bias)
            q, k, v = qkv.chunk(3, dim=-1)
            d_k = q.size(-1)
            scores = torch.matmul(q, k.transpose(-2, -1)) / (d_k ** 0.5)
            attn_w = torch.softmax(scores, dim=-1)
            attn_out = torch.matmul(attn_w, v)
            attn_proj = nn.functional.linear(attn_out, self.attn_out_proj_weight, self.attn_out_proj_bias)
            x = x + attn_proj
            norm_x2 = self.ln2(x)
            mlp_h = torch.nn.functional.gelu(self.mlp0(norm_x2))
            mlp_out = self.mlp2(mlp_h)
            x = x + mlp_out
            _ = self.quantum_proj(x)
            return x

    class Epoch2WideArm(nn.Module):
        """Real 20-block 1536d + documented 1536→729 bridge (NOT the old stitched head)."""
        def __init__(self, state: dict):
            super().__init__()
            self.token_embedding = nn.Embedding.from_pretrained(state['token_embedding.weight'], freeze=True)
            self.position_embedding = nn.Parameter(state['position_embedding.weight'].clone())
            self.blocks = nn.ModuleList([QuantumBlock(1536, i, state) for i in range(20)])
            self.ln_f = nn.LayerNorm(1536, eps=1e-5)
            self.ln_f.weight = nn.Parameter(state['ln_f.weight'].clone())
            self.ln_f.bias = nn.Parameter(state['ln_f.bias'].clone())
            self.coord_adapter = nn.Linear(1536, 729, bias=False)
            torch.nn.init.normal_(self.coord_adapter.weight, mean=0.0, std=0.02)

        def forward(self, input_ids: torch.Tensor, tap_layer: int | None = None) -> torch.Tensor:
            b, t = input_ids.shape
            x = self.token_embedding(input_ids) + self.position_embedding[:t].unsqueeze(0)
            for i, blk in enumerate(self.blocks):
                x = blk(x)
                if tap_layer is not None and i == tap_layer:
                    break
            x = self.ln_f(x)
            h = x[:, -1, :]
            coord = self.coord_adapter(h)
            return coord

    arm = Epoch2WideArm(state)
    arm.to(device).eval()
    return arm


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ckpt', type=str, default=None, help='Path to quantum_epoch2_master.pt (or quantum_epoch_2.pt)')
    ap.add_argument('--device', type=str, default='cpu', help='cpu or cuda')
    ap.add_argument('--batch', type=int, default=2)
    ap.add_argument('--seq', type=int, default=1)
    args = ap.parse_args()

    device = args.device
    if device == 'cuda' and not torch.cuda.is_available():
        print("CUDA not available, falling back to cpu", flush=True)
        device = 'cpu'

    ckpt = Path(args.ckpt) if args.ckpt else find_master()
    print(f"[SMOKE] Loading master: {ckpt}", flush=True)

    obj = torch.load(str(ckpt), map_location='cpu', weights_only=False)
    if isinstance(obj, dict):
        state = obj.get('model_state_dict') or obj.get('state_dict') or obj
    else:
        state = obj
    state = {k: v for k, v in state.items() if isinstance(v, torch.Tensor)}

    print(f"[SMOKE] Tensors in state: {len(state)}", flush=True)
    arm = build_epoch2_arm_from_state(state, device=device)

    # Fake drive tokens (the same hack the reservoir loop uses)
    vocab = arm.token_embedding.num_embeddings
    torch.manual_seed(42)
    input_ids = torch.randint(0, min(vocab, 50000), (args.batch, args.seq), device=device)

    with torch.inference_mode():
        coord = arm(input_ids)  # (B, 729)

    finite = torch.isfinite(coord).all().item()
    rms = float(coord.float().square().mean().sqrt().item())
    shape = list(coord.shape)

    print(f"[SMOKE] coord shape={shape} finite={finite} rms={rms:.6f}", flush=True)

    assert shape == [args.batch, 729], f"Bad shape: {shape}"
    assert finite, "Non-finite output from Epoch 2 wide arm"
    assert 0.1 < rms < 50.0, f"RMS out of reasonable band for a fresh adapter: {rms}"

    print("[SMOKE] SUCCESS: real Epoch 2 (20 blocks) + 1536→729 documented bridge produces finite 729-dim coordination.", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
