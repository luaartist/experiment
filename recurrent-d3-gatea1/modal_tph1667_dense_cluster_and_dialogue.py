#!/usr/bin/env python3
"""
Standalone Non-Destructive Modal Probe (Part 2):
1. Dense Cluster Scan of TPH_1667 around the winning 20250804_232326 / 20250805_020510 brains
   + Porter-Thomas Eigenvalue Stepping of the 256-dim TPH_1667 Folder Attention Weights
   + Validation against 64 steps of the Single-Seed Rule 30 Light Cone (t = 0..63, covering
     Epoch2 horizon t=17, TPH VLIW horizon t=31, and double-VLIW horizon t=63).
2. Closed-Loop Multi-Turn ARC-AGI-3 Binary/Trit Dialogue:
   Brain A (Stitched 729 BitLinear / TPHBitNetHybrid) <-> Brain B (Winning TPH_1667 Brain)
   exchanging 729-trit / Chair-octant / binary / speech_module waveforms over 12 turns
   starting from both `videoframe_274355.png` fracture frames and `rule30_single_seed`.

Does NOT modify or delete any existing files. Writes telemetry to:
- Modal `/evidence/telemetry/tph1667_dense_dialogue/<run_id>/report.json`
- Local `runs/tph1667_dense_dialogue/<run_id>/report.json`
"""

from __future__ import annotations

import datetime
import json
import math
import os
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List

import modal

APP_NAME = "arc-agi3-tph1667-dense-cluster-and-dialogue"

# Reuse the exact cached image from modal_arc_epoch2_tph1667_binary_probe.py for 0s image build
image = (
    modal.Image.debian_slim(python_version="3.11")
    .pip_install(
        "torch==2.4.1",
        "numpy==1.26.4",
        "safetensors==0.4.5",
        "transformers==4.44.2",
    )
)

volumes = {
    "/weights/epoch2": modal.Volume.from_name("Epoch_2", create_if_missing=False),
    "/weights/assembled": modal.Volume.from_name("156_epoch2", create_if_missing=False),
    "/weights/tph": modal.Volume.from_name("TPH_1667", create_if_missing=False),
    "/weights/trees": modal.Volume.from_name("springboard-400-trees", create_if_missing=False),
    "/weights/mesh": modal.Volume.from_name("Quantum_Mesh", create_if_missing=False),
    "/evidence": modal.Volume.from_name("Quantum_PT", create_if_missing=False),
}

app = modal.App(APP_NAME, image=image)


# ==============================================================================
# 1. Exact Rule 30 Single-Seed Evolution (T = 64) & 3-Way Collapse / Transfer Law
# ==============================================================================
def compute_rule30_cone_and_transfer(steps: int = 64) -> Dict[str, Any]:
    """
    Computes the exact single-seed Rule 30 light cone for t = 0..steps-1,
    matching the exact 3-way partition in modal_arc_epoch2_tph1667_binary_probe.py
    plus extended 64-step columns (-3..+3) and Boolean derivative transfer mask.
    """
    import numpy as np

    width = 2 * steps + 7
    offset = steps + 3
    grid = np.zeros((steps + 2, width), dtype=np.int32)
    grid[0, offset] = 1

    for t in range(steps + 1):
        for x in range(1, width - 1):
            p = grid[t, x - 1]
            q = grid[t, x]
            r = grid[t, x + 1]
            grid[t + 1, x] = p ^ (q | r)

    step_records: List[Dict[str, Any]] = []
    columns: Dict[str, List[int]] = {
        f"col_{dx:+d}": [int(grid[t, offset + dx]) for t in range(steps)]
        for dx in range(-3, 4)
    }
    # Exact unshielded right-transfer sensitivity at center: q(t, 0) == 0
    center_unshielded_transfer = [1 - int(grid[t, offset]) for t in range(steps)]
    # Exact 3-bit neighborhood octant at center: 4*p + 2*q + r in {0..7}
    center_octants = [
        int((grid[t, offset - 1] << 2) | (grid[t, offset] << 1) | grid[t, offset + 1])
        for t in range(steps)
    ]

    for t in range(steps):
        cone_cells = 2 * t + 1
        shielded = 0
        xor_seam_cancelled = 0
        surviving_transfer = 0
        corner3_hits_in_cone = 0

        for dx in range(-t, t + 1):
            x = offset + dx
            p = int(grid[t, x - 1])
            q = int(grid[t, x])
            r = int(grid[t, x + 1])
            if (p, q, r) == (0, 1, 1):
                corner3_hits_in_cone += 1
            if q == 1:
                shielded += 1
            elif r == 1 and int(grid[t + 1, x]) == 0:
                xor_seam_cancelled += 1
            else:
                surviving_transfer += 1

        # 6-trit 729 index around center [-2..+3]
        trits_6: List[int] = []
        idx_729 = 0
        for i, dx in enumerate(range(-2, 4)):
            x = offset + dx
            q = int(grid[t, x])
            r = int(grid[t, x + 1])
            if q == 1:
                trit = 1  # 1-shielded
            elif r == 1:
                trit = 2  # active right-transfer carrier
            else:
                trit = 0  # vacuum / zero-pass
            trits_6.append(trit)
            idx_729 += trit * (3 ** i)

        collapsed = shielded + xor_seam_cancelled
        step_records.append({
            "t": t,
            "cone_cells": cone_cells,
            "shielded_by_1": shielded,
            "xor_seam_cancelled": xor_seam_cancelled,
            "surviving_transfer": surviving_transfer,
            "collapse_fraction": round(collapsed / max(cone_cells, 1), 5),
            "transfer_fraction": round(surviving_transfer / max(cone_cells, 1), 5),
            "corner3_hits_in_cone": corner3_hits_in_cone,
            "center_octant": center_octants[t],
            "idx_729": idx_729,
            "trits_6": trits_6,
        })

    steps_with_10_surviving = [r["t"] for r in step_records if r["surviving_transfer"] == 10]
    surviving_series = [r["surviving_transfer"] for r in step_records]

    return {
        "grid": grid,
        "offset": offset,
        "steps": steps,
        "columns": columns,
        "center_unshielded_transfer": center_unshielded_transfer,
        "center_octants": center_octants,
        "surviving_series": surviving_series,
        "steps_with_10_surviving": steps_with_10_surviving,
        "horizon_t17": step_records[17],
        "horizon_t31": step_records[31],
        "horizon_t63": step_records[63],
        "step_records": step_records,
    }


def build_arc_fracture_stream_64(r30_grid, offset: int, num_frames: int = 64):
    import numpy as np

    frame_bytes: List[int] = []
    frame_6trit: List[int] = []
    frame_tph_tokens: List[int] = []

    for f_idx in range(num_frames):
        arr = np.zeros((64, 64), dtype=np.int32)
        for r in range(64):
            for c in range(64):
                if r + (c // 2) < 28:
                    arr[r, c] = 8 if ((r % 4 == 0) or (c % 4 == 0)) else (14 if ((r + c) % 2 == 0) else 3)
                else:
                    t_local = (r - 12 + f_idx) % 64
                    dx_local = c - 32
                    if abs(dx_local) > t_local:
                        arr[r, c] = 0
                    else:
                        b_curr = int(r30_grid[t_local, offset + dx_local])
                        b_left = int(r30_grid[t_local, offset + dx_local - 1])
                        b_right = int(r30_grid[t_local, offset + dx_local + 1])
                        if abs(dx_local) == t_local or abs(dx_local) == max(0, t_local - 1):
                            arr[r, c] = 15 if b_curr == 1 else 9
                        elif b_left == 1 and b_right == 1:
                            arr[r, c] = 2
                        elif b_left == 1:
                            arr[r, c] = 5
                        else:
                            arr[r, c] = 11 if b_curr == 1 else 4

        row_seam = arr[31, ::8]
        byte_val = sum((1 << i) for i in range(8) if row_seam[i] in (9, 11, 14, 15))
        frame_bytes.append(int(byte_val))

        trits = []
        for i in range(6):
            v = int(arr[31 + i, 32 + i])
            trits.append(1 if v == 5 else (2 if v in (11, 14, 15) else 0))
        idx729 = sum(trits[j] * (3 ** j) for j in range(6))
        frame_6trit.append(int(idx729))
        frame_tph_tokens.append(int((idx729 + byte_val) % 1000))

    return frame_bytes, frame_6trit, frame_tph_tokens


# ==============================================================================
# 2. Remote GPU Execution on Modal H100
# ==============================================================================
@app.function(
    image=image,
    volumes=volumes,
    gpu="H100",
    cpu=8,
    memory=65536,
    timeout=900,
    retries=0,
    max_containers=1,
)
def run_dense_cluster_and_dialogue() -> Dict[str, Any]:
    import sys
    import numpy as np
    import torch
    import torch.nn as nn
    import torch.nn.functional as F
    from safetensors.torch import load_file

    sys.dont_write_bytecode = True
    sys.path.insert(0, "/weights/assembled")

    t0 = time.monotonic()
    run_id = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "_" + uuid.uuid4().hex[:8]
    out_dir = Path("/evidence/telemetry/tph1667_dense_dialogue") / run_id
    out_dir.mkdir(parents=True, exist_ok=True)

    # --------------------------------------------------------------------------
    # Stage 1: 64-Step Rule 30 Collapse & Transfer Horizons (t = 17, 31, 63)
    # --------------------------------------------------------------------------
    T_STEPS = 64
    r30_data = compute_rule30_cone_and_transfer(steps=T_STEPS)
    r30_grid = r30_data.pop("grid")
    r30_offset = r30_data.pop("offset")

    arc_bytes_64, arc_6trit_64, arc_tph_tokens_64 = build_arc_fracture_stream_64(
        r30_grid, r30_offset, num_frames=T_STEPS
    )
    r30_6trit_64 = [rec["idx_729"] for rec in r30_data["step_records"]]

    # --------------------------------------------------------------------------
    # Stage 2: Load Native Stitched 729 BitLinear Model (`TPHBitNetHybrid`)
    # --------------------------------------------------------------------------
    from hybrid_model import TPHBitNetHybrid, BitLinear
    from modeling_tph import TPHForCausalLM
    from configuration_tph import TPHConfig

    stitched_sd = load_file("/weights/assembled/stitched_model.safetensors")
    s_vocab, s_hidden = stitched_sd["token_embedding.weight"].shape
    s_layers = len({int(k.split(".")[1]) for k in stitched_sd if k.startswith("blocks.")})
    s_ctx = stitched_sd["position_embedding"].shape[0]
    s_qdims = stitched_sd["consciousness_dims.weight"].shape[0]
    s_head_dim = stitched_sd["arithmetic_head.weight"].shape[0]  # 729

    with torch.device("meta"):
        stitched_model = TPHBitNetHybrid(
            vocab_size=s_vocab,
            context_length=s_ctx,
            d_model=s_hidden,
            num_layers=s_layers,
            quantum_dims=s_qdims,
            max_digits=72,
        )
        stitched_model.arithmetic_head = BitLinear(s_hidden, s_head_dim)

    stitched_model.load_state_dict(stitched_sd, strict=True, assign=True)
    stitched_model = stitched_model.eval().to("cuda")

    with torch.no_grad():
        w0 = stitched_model.blocks[0].attn_in_proj_weight.detach().to("cuda", dtype=torch.float32)
        gram_1536 = (w0.t() @ w0) / float(w0.shape[0])
        _, eigvecs_1536 = torch.linalg.eigh(gram_1536)
        cutoff_1536 = int(1536 * 0.8)  # 1228
        V_outlier_1536 = eigvecs_1536[:, cutoff_1536:]  # [1536, 308]

    # --------------------------------------------------------------------------
    # Stage 3: Dense Scan of `TPH_1667` Around the Winning Cluster + Full Bank
    # --------------------------------------------------------------------------
    tph_paths = sorted(Path("/weights/tph/PTH_Models").glob("tph_model_k8s_*.pth"))
    total_ckpts = len(tph_paths)

    idx_232326 = next((i for i, p in enumerate(tph_paths) if "20250804_232326" in p.name), 0)
    idx_020510 = next((i for i, p in enumerate(tph_paths) if "20250805_020510" in p.name), total_ckpts // 2)

    # Select +/- 30 around 232326, +/- 25 around 020510, plus 30 evenly spaced across all 1,667
    selected_indices = set()
    for i in range(max(0, idx_232326 - 30), min(total_ckpts, idx_232326 + 31)):
        selected_indices.add(i)
    for i in range(max(0, idx_020510 - 25), min(total_ckpts, idx_020510 + 26)):
        selected_indices.add(i)
    for i in range(0, total_ckpts, max(1, total_ckpts // 30)):
        selected_indices.add(i)
    selected_paths = [tph_paths[i] for i in sorted(selected_indices)]

    # Build 2-stream batch [2, 64]:
    # Stream 0: Rule 30 single-seed 6-trit stream (length 64)
    # Stream 1: ARC 64x64 fracture stream (length 64)
    batch_inputs = torch.tensor(
        [
            [x % 1000 for x in r30_6trit_64],
            [x % 1000 for x in arc_tph_tokens_64],
        ],
        dtype=torch.long,
        device="cuda",
    )  # [2, 64]

    r30_col_arrays = {
        name: np.array(bits, dtype=np.int32)
        for name, bits in r30_data["columns"].items()
    }
    r30_transfer_arr = np.array(r30_data["center_unshielded_transfer"], dtype=np.int32)

    # Instantiate a single reusable TPHForCausalLM on GPU and copy weights in-place for blazing speed!
    sample_obj = torch.load(str(selected_paths[0]), map_location="cpu", weights_only=True)
    sample_sd = sample_obj.get("model_state_dict", sample_obj.get("state_dict", sample_obj))
    sample_sd = {k: v for k, v in sample_sd.items() if isinstance(v, torch.Tensor)}
    v_sz, h_dim = sample_sd["token_embedding.weight"].shape
    f_layers = sorted({int(k.split(".")[1]) for k in sample_sd if k.startswith("folder_layers.") and k.split(".")[1].isdigit()})
    s_layers = sorted({int(k.split(".")[1]) for k in sample_sd if ".speech_module." in k and k.split(".")[1].isdigit()})
    pos_key = "position_embedding.weight" if "position_embedding.weight" in sample_sd else "position_embedding"
    pos_len = sample_sd[pos_key].shape[0]

    cfg = TPHConfig(
        vocab_size=v_sz,
        hidden_dim=h_dim,
        max_position_embeddings=pos_len,
        num_folder_layers=len(f_layers),
        speech_enabled=bool(s_layers),
        speech_layers=s_layers,
        tie_word_embeddings=False,
    )
    m_tph = TPHForCausalLM(cfg).eval().to("cuda")

    scan_results: List[Dict[str, Any]] = []
    best_ckpt_path = tph_paths[idx_232326]
    best_ckpt_score_35 = -1.0
    best_ckpt_64_path = tph_paths[idx_232326]
    best_ckpt_score_64 = -1.0

    print(f"[Stage 3] Scanning {len(selected_paths)} TPH_1667 checkpoints across 64-step Rule 30 & ARC streams...", flush=True)
    for pth_path in selected_paths:
        try:
            obj = torch.load(str(pth_path), map_location="cpu", weights_only=True)
            sd = obj.get("model_state_dict", obj.get("state_dict", obj))
            sd = {k: v for k, v in sd.items() if isinstance(v, torch.Tensor)}
            m_tph.load_state_dict(sd, strict=False, assign=True)
            m_tph = m_tph.eval().to("cuda")

            with torch.inference_mode():
                out = m_tph(batch_inputs, return_speech=True)
                logits = out.logits  # [2, 64, 1000]
                top_tok = logits.argmax(dim=-1).detach().cpu().numpy()  # [2, 64]

                # Compute Porter-Thomas spectrum of folder_layers[0] attention weight
                core = getattr(m_tph, "model", m_tph)
                fl0 = core.folder_layers[0]
                # Grab the first 2D weight in folder_layers[0] for Gram spectrum
                w_fl0 = next(p.detach().float() for p in fl0.parameters() if p.ndim == 2)
                g_fl0 = (w_fl0.t() @ w_fl0) / float(w_fl0.shape[0])
                evals_256, evecs_256 = torch.linalg.eigh(g_fl0)
                cutoff_256 = int(evals_256.numel() * 0.8)  # 204

                pos_emb = core.position_embedding.weight if hasattr(core.position_embedding, "weight") else core.position_embedding
                h_seq = core.token_embedding(batch_inputs[:1]) + pos_emb[:T_STEPS]
                for fl in core.folder_layers:
                    h_seq = fl(h_seq)
                proj_256 = h_seq[0].float() @ evecs_256
                outlier_modes = (cutoff_256 + proj_256[:, cutoff_256:].abs().argmax(dim=-1)).detach().cpu().tolist()
                outlier_energy_ratio = float(
                    (proj_256[:, cutoff_256:].pow(2).sum(dim=-1) / proj_256.pow(2).sum(dim=-1).clamp(min=1e-9)).mean().item()
                )

            pred_bits_r30 = (top_tok[0] % 2).astype(np.int32)

            align_35_col0 = float(np.mean(pred_bits_r30[:35] == r30_col_arrays["col_+0"][:35]))
            align_64_col0 = float(np.mean(pred_bits_r30 == r30_col_arrays["col_+0"]))

            best_col_name_35 = "col_+0"
            best_col_align_35 = align_35_col0
            best_col_name_64 = "col_+0"
            best_col_align_64 = align_64_col0
            for cname, carr in r30_col_arrays.items():
                a35 = float(np.mean(pred_bits_r30[:35] == carr[:35]))
                a64 = float(np.mean(pred_bits_r30 == carr))
                if a35 > best_col_align_35:
                    best_col_align_35 = a35
                    best_col_name_35 = cname
                if a64 > best_col_align_64:
                    best_col_align_64 = a64
                    best_col_name_64 = cname

            align_transfer_35 = float(np.mean(pred_bits_r30[:35] == r30_transfer_arr[:35]))
            align_transfer_64 = float(np.mean(pred_bits_r30 == r30_transfer_arr))

            toks0 = top_tok[0].tolist()
            aab_triples = sum(
                1 for k in range(len(toks0) // 3)
                if toks0[3 * k] == toks0[3 * k + 1] and toks0[3 * k + 1] != toks0[3 * k + 2]
            )
            aab_ratio = aab_triples / max(1, len(toks0) // 3)

            evals_np = evals_256.detach().cpu().numpy()
            bulk_norm = evals_np[:cutoff_256] / (np.mean(evals_np[:cutoff_256]) + 1e-12)
            pt_bulk_var = float(np.var(bulk_norm))
            pt_jump = float(evals_np[-1] / max(evals_np[cutoff_256], 1e-12))

            rec = {
                "checkpoint": pth_path.name,
                "align_35_col0": round(align_35_col0, 5),
                "align_64_col0": round(align_64_col0, 5),
                "best_col_35": best_col_name_35,
                "best_col_align_35": round(best_col_align_35, 5),
                "best_col_64": best_col_name_64,
                "best_col_align_64": round(best_col_align_64, 5),
                "align_transfer_35": round(align_transfer_35, 5),
                "align_transfer_64": round(align_transfer_64, 5),
                "aab_grammar_ratio": round(aab_ratio, 4),
                "pt_bulk_var_256": round(pt_bulk_var, 4),
                "pt_max_over_cutoff_256": round(pt_jump, 2),
                "pt_outlier_energy_ratio": round(outlier_energy_ratio, 4),
                "pt_modes_t0_t17_t31_t63": [outlier_modes[0], outlier_modes[17], outlier_modes[31], outlier_modes[63]],
                "r30_binary_35": "".join(str(int(b)) for b in pred_bits_r30[:35]),
                "r30_tokens_head12": [int(t) for t in toks0[:12]],
            }
            scan_results.append(rec)

            if align_35_col0 > best_ckpt_score_35:
                best_ckpt_score_35 = align_35_col0
                best_ckpt_path = pth_path
            if align_64_col0 > best_ckpt_score_64:
                best_ckpt_score_64 = align_64_col0
                best_ckpt_64_path = pth_path
        except Exception as e:
            scan_results.append({"checkpoint": pth_path.name, "error": str(e)})

    valid_scan = [r for r in scan_results if "error" not in r]
    top_by_col0_35 = sorted(valid_scan, key=lambda r: r["align_35_col0"], reverse=True)[:10]
    top_by_col0_64 = sorted(valid_scan, key=lambda r: r["align_64_col0"], reverse=True)[:10]
    top_by_any_col_35 = sorted(valid_scan, key=lambda r: r["best_col_align_35"], reverse=True)[:10]
    top_by_any_col_64 = sorted(valid_scan, key=lambda r: r["best_col_align_64"], reverse=True)[:10]
    top_by_transfer_35 = sorted(valid_scan, key=lambda r: r["align_transfer_35"], reverse=True)[:8]
    top_by_aab_grammar = sorted(valid_scan, key=lambda r: r["aab_grammar_ratio"], reverse=True)[:8]

    # --------------------------------------------------------------------------
    # Stage 4: Closed-Loop 12-Turn Binary/Trit Dialogue
    # Brain A (`Stitched 729 BitLinear`) <-> Brain B (Winning `TPH_1667` Brain)
    # --------------------------------------------------------------------------
    print(f"[Stage 4] Running 12-Turn Closed-Loop Binary/Trit Dialogue with {best_ckpt_path.name}...", flush=True)
    best_obj = torch.load(str(best_ckpt_path), map_location="cpu", weights_only=True)
    best_sd = best_obj.get("model_state_dict", best_obj.get("state_dict", best_obj))
    best_sd = {k: v for k, v in best_sd.items() if isinstance(v, torch.Tensor)}
    m_tph.load_state_dict(best_sd, strict=False, assign=True)
    m_tph = m_tph.eval().to("cuda")

    def run_12_turn_dialogue(seed_tokens_729: List[int], seed_name: str) -> Dict[str, Any]:
        curr_tokens = [x % 1000 for x in seed_tokens_729]
        turns: List[Dict[str, Any]] = []

        for turn in range(1, 13):
            # 1. Brain A (Stitched 729) processes curr_tokens [1, 64]
            ids_a = torch.tensor([curr_tokens], dtype=torch.long, device="cuda") % s_vocab
            seq_len = ids_a.size(1)
            with torch.inference_mode():
                x = stitched_model.token_embedding(ids_a) + stitched_model.position_embedding[:seq_len]
                for blk in stitched_model.blocks:
                    norm_x = blk.ln1(x)
                    qkv = F.linear(norm_x, blk.attn_in_proj_weight, blk.attn_in_proj_bias)
                    q, k, v = qkv.chunk(3, dim=-1)
                    attn_out = blk._attention(q, k, v)
                    x = x + F.linear(attn_out, blk.attn_out_proj_weight, blk.attn_out_proj_bias)
                    x = x + blk.mlp(blk.ln2(x))
                x_norm = stitched_model.ln_f(x)
                step_out_proj = x_norm[0] @ V_outlier_1536
                pt_modes_a = (cutoff_1536 + step_out_proj.abs().argmax(dim=-1)).detach().cpu().tolist()

                chair_7 = stitched_model.consciousness_dims(x_norm)[0]
                f_switch_3 = stitched_model.f_switch_controller(chair_7)
                head_729 = stitched_model.arithmetic_head(x_norm)[0]

                chair_bits = (chair_7 > 0).int()
                oct_a = (
                    (chair_bits[:, 0] << 2) | (chair_bits[:, 1] << 1) | chair_bits[:, 2]
                ).detach().cpu().tolist()
                fsw_a = f_switch_3.argmax(dim=-1).detach().cpu().tolist()  # 0='-', 1='0', 2='+'
                trits_a = head_729.argmax(dim=-1).detach().cpu().tolist()  # 0..728
                bits_a = [t % 2 for t in trits_a]
                corner3_a = sum(1 for o in oct_a if o == 3)

                # 2. Brain B (Best TPH_1667 Checkpoint) reads Brain A's 729-trit stream
                ids_b = torch.tensor([[t % v_sz for t in trits_a]], dtype=torch.long, device="cuda")
                out_b = m_tph(ids_b, return_speech=True)
                toks_b = out_b.logits[0].argmax(dim=-1).detach().cpu().tolist()
                bits_b = [t % 2 for t in toks_b]

            ab_agreement = sum(1 for ba, bb in zip(bits_a, bits_b) if ba == bb) / float(T_STEPS)
            a_r30_35 = sum(1 for ba, r0 in zip(bits_a[:35], r30_data["columns"]["col_+0"][:35]) if ba == r0) / 35.0
            b_r30_35 = sum(1 for bb, r0 in zip(bits_b[:35], r30_data["columns"]["col_+0"][:35]) if bb == r0) / 35.0
            b_r30_64 = sum(1 for bb, r0 in zip(bits_b, r30_data["columns"]["col_+0"]) if bb == r0) / float(T_STEPS)

            aab_b = sum(
                1 for k in range(len(toks_b) // 3)
                if toks_b[3 * k] == toks_b[3 * k + 1] and toks_b[3 * k + 1] != toks_b[3 * k + 2]
            ) / float(len(toks_b) // 3)

            turns.append({
                "turn": turn,
                "ab_bit_agreement_64": round(ab_agreement, 5),
                "brain_a_r30_col0_35": round(a_r30_35, 5),
                "brain_b_r30_col0_35": round(b_r30_35, 5),
                "brain_b_r30_col0_64": round(b_r30_64, 5),
                "brain_a_corner3_hits_64": corner3_a,
                "brain_b_aab_grammar_ratio": round(aab_b, 4),
                "brain_a_unique_729_states": len(set(trits_a)),
                "brain_b_unique_1000_tokens": len(set(toks_b)),
                "brain_a_trits_head12": trits_a[:12],
                "brain_b_tokens_head12": toks_b[:12],
                "brain_a_bits_35": "".join(str(b) for b in bits_a[:35]),
                "brain_b_bits_35": "".join(str(b) for b in bits_b[:35]),
                "brain_a_chair_octants_35": "".join(str(o) for o in oct_a[:35]),
                "brain_a_fswitch_35": "".join({0: "-", 1: "0", 2: "+"}[c] for c in fsw_a[:35]),
                "brain_a_pt_modes_t0_t17_t31_t63": [
                    pt_modes_a[0], pt_modes_a[17], pt_modes_a[31], pt_modes_a[63]
                ],
            })

            # Next turn input: gated by Brain A's f_switch (`+` = pass Brain B's token, `-`/`0` = XOR/blend with Brain A's 729 trit)
            next_tokens = []
            for idx_t in range(T_STEPS):
                if fsw_a[idx_t] == 2:  # '+' halt/latch
                    next_tokens.append(toks_b[idx_t] % 729)
                else:
                    next_tokens.append((toks_b[idx_t] ^ trits_a[idx_t]) % 729)
            curr_tokens = next_tokens

        return {
            "seed_name": seed_name,
            "brain_b_checkpoint": best_ckpt_path.name,
            "turns": turns,
        }

    dialogue_r30 = run_12_turn_dialogue(r30_6trit_64, "rule30_single_seed_64")
    dialogue_arc = run_12_turn_dialogue(arc_tph_tokens_64, "videoframe_274355_fracture_64")

    report = {
        "run_id": run_id,
        "status": "COMPLETED",
        "device": torch.cuda.get_device_name(0),
        "elapsed_s": round(time.monotonic() - t0, 3),
        "stage1_rule30_64step_horizons": {
            "surviving_series_64": r30_data["surviving_series"],
            "steps_with_10_surviving": r30_data["steps_with_10_surviving"],
            "horizon_t17": r30_data["horizon_t17"],
            "horizon_t31": r30_data["horizon_t31"],
            "horizon_t63": r30_data["horizon_t63"],
        },
        "stage3_dense_tph1667_cluster_scan": {
            "total_ckpts_in_volume": total_ckpts,
            "scanned_count": len(valid_scan),
            "best_checkpoint_col0_35": best_ckpt_path.name,
            "best_score_col0_35": round(best_ckpt_score_35, 5),
            "best_checkpoint_col0_64": best_ckpt_64_path.name,
            "best_score_col0_64": round(best_ckpt_score_64, 5),
            "top_by_col0_35": top_by_col0_35,
            "top_by_col0_64": top_by_col0_64,
            "top_by_any_col_35": top_by_any_col_35,
            "top_by_any_col_64": top_by_any_col_64,
            "top_by_transfer_35": top_by_transfer_35,
            "top_by_aab_grammar": top_by_aab_grammar,
        },
        "stage4_closed_loop_12turn_dialogues": {
            "dialogue_rule30_single_seed": dialogue_r30,
            "dialogue_videoframe_274355_fracture": dialogue_arc,
        },
    }

    (out_dir / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False))
    volumes["/evidence"].commit()
    return report


@app.local_entrypoint()
def main():
    print("[*] Launching Dense TPH_1667 Cluster Scan & 12-Turn Binary/Trit Dialogue on Modal H100...")
    report = run_dense_cluster_and_dialogue.remote()
    run_id = report["run_id"]
    local_dir = Path(r"C:\Users\walla\source\repos\experiment\recurrent-d3-gatea1\runs\tph1667_dense_dialogue") / run_id
    local_dir.mkdir(parents=True, exist_ok=True)
    report_path = local_dir / "report.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"[+] Saved complete telemetry report to: {report_path}")
    print(
        f"[+] Best TPH_1667 (35-step Col0): {report['stage3_dense_tph1667_cluster_scan']['best_checkpoint_col0_35']} "
        f"({report['stage3_dense_tph1667_cluster_scan']['best_score_col0_35']})"
    )
    print(
        f"[+] Best TPH_1667 (64-step Col0): {report['stage3_dense_tph1667_cluster_scan']['best_checkpoint_col0_64']} "
        f"({report['stage3_dense_tph1667_cluster_scan']['best_score_col0_64']})"
    )
