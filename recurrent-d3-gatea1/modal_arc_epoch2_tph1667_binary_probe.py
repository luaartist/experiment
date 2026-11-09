#!/usr/bin/env python3
"""
Standalone ARC-AGI-3 <-> Epoch2 / Stitched-729 / TPH-1667 Binary & Porter-Thomas Probe.

Non-destructive new script in experiment/recurrent-d3-gatea1/:
- Does NOT modify or delete any existing files or checkpoints.
- Swaps out Qwen/OpenAI in the ARC-AGI-3 64x64 grid pipeline for the custom brain stack:
  1. Stitched 729 Ternary Head (`TPHBitNetHybrid` from `156_epoch2/stitched_model.safetensors`,
     language-lock stripped, native `[729, 1536]` BitLinear in `{-1, 0, +1}`,
     `consciousness_dims` `[7, 1536]`, `f_switch_controller` `[3, 7]`).
  2. Real 20-Block `Epoch2WideArm` (1536d) with live **Porter-Thomas Eigenvalue/Eigenvector
     Stepping** (`N=1536`, bottom 80% chi^2(1) bulk `0..1227` vs. top 20% outliers `1228..1535`).
  3. Unmuted `SwarmBridgedModel` (`rotate_half` phase rotor + `TPH` `speech_module` hooks +
     `DigitTokenizerLSD` symbolic/weird-language readout).
  4. `TPH_1667` Brain Lineup (`/weights/tph/PTH_Models/tph_model_k8s_*.pth` + `156_epoch2/model.safetensors`,
     256D, 5 `folder_layers`, `vocab_size=1000`) to see which brain checkpoint "lands" when we
     speak binary / ARC-AGI grid frames to it.
  5. Exact Rule 30 Bit-Overlap Collapse & Triangular Transfer Validator (testing `1`-shielding
     collapse, `y ^ y = 0` XOR seam cancellation, surviving diagonal transfer bits, and the
     31-step VLIW stagger window between Epoch2 [17 steps] and TPH [31 steps]).
"""

import hashlib
import json
import math
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import modal

ROOT = Path(__file__).resolve().parent
app = modal.App("arc-epoch2-tph1667-binary-probe")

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

# ARC-AGI-3 actions corresponding to 3-bit / 7-chair / 8-octant outputs
ARC_ACTIONS = [
    "RESET",    # 0 (000_2)
    "ACTION1",  # 1 (001_2 - Move Up)
    "ACTION2",  # 2 (010_2 - Move Down)
    "ACTION3",  # 3 (011_2 - Corner 3 / Forbidden Chair Hole -> Fracture/Jump)
    "ACTION4",  # 4 (100_2 - MoveRight)
    "ACTION5",  # 5 (101_2 - Interact)
    "ACTION6",  # 6 (110_2 - Point/Click (x,y))
    "ACTION7",  # 7 (111_2 - Special)
]


def build_rule30_and_overlap_collapse_cone(steps: int = 36):
    """
    Computes exact origin-seeded Rule 30 rows for 0 <= t <= steps, and at every cell (t, x)
    tracks the three exact mechanisms from the videoframe_274355 / 729 ternary hypothesis:
      1. Nonlinear 1-Shielding Collapse: cell(t, x) == 1 blocks/erases dependency on right neighbor cell(t, x+1).
      2. Linear XOR Seam Cancellation (y ^ y = 0): two 2-step paths from cell(t, x+1) to cell(t+2, x)
         cancel mod 2 whenever cell(t+1, x) == 0 and cell(t, x) == 0.
      3. Surviving Diagonal Transfer Bits: cells on the boundary |x| == t (slope +-1) and
         even/odd fGate horizon (slope +1/2) that transfer uncollapsed to the next step.
    """
    import numpy as np

    width = 2 * steps + 7
    offset = steps + 3
    grid = np.zeros((steps + 1, width), dtype=np.int8)
    grid[0, offset] = 1

    # Track 1-shielding collapse, XOR seam cancellation, and surviving linear transfer per step
    step_collapse_stats = []
    six_trit_indices = []
    center_bits = []
    col1_bits = []
    or_col0_bits = []

    for t in range(steps):
        for x in range(-t - 1, t + 2):
            p = int(grid[t, offset + x - 1])
            q = int(grid[t, offset + x])
            r = int(grid[t, offset + x + 1])
            grid[t + 1, offset + x] = p ^ (q | r)

    for t in range(steps):
        cone_width = 2 * t + 1
        shield_collapsed = 0
        xor_seam_collapsed = 0
        surviving_transfer = 0

        for x in range(-t, t + 1):
            p = int(grid[t, offset + x - 1])
            q = int(grid[t, offset + x])
            r = int(grid[t, offset + x + 1])
            # 1. Nonlinear 1-shielding: q == 1 annihilates ∂(next)/∂r = 1 ^ q = 0
            if q == 1:
                shield_collapsed += 1
            else:
                # q == 0: linear 0-pass wire (next = p ^ r)
                # Check if 2-step path experiences XOR seam cancellation y ^ y = 0
                next_q = int(grid[t + 1, offset + x])
                if next_q == 0 and p == r:
                    xor_seam_collapsed += 1
                else:
                    surviving_transfer += 1

        # Extract 6-trit Kleene window at dx in [-2, -1, 0, 1, 2, 3]:
        # trit = 2 (+1) if cell==1, trit = 1 (0 / collapsed-faded) if shielded by left neighbor==1, else 0 (-1)
        trits = []
        for dx in range(-2, 4):
            b_curr = int(grid[t, offset + dx])
            b_left = int(grid[t, offset + dx - 1])
            if b_left == 1:
                trit = 1  # Faded / shielded by left wall (Trit.zero)
            elif b_curr == 1:
                trit = 2  # Active 1 (Trit.posOne)
            else:
                trit = 0  # Active 0 (Trit.negOne)
            trits.append(trit)
        idx_729 = sum(trits[j] * (3 ** j) for j in range(6))
        six_trit_indices.append(idx_729)

        c0 = int(grid[t, offset])
        c1 = int(grid[t, offset + 1])
        center_bits.append(c0)
        col1_bits.append(c1)
        or_col0_bits.append(c0 | c1)

        # Measure monochromatic run triangles active at time t
        step_collapse_stats.append({
            "t": t,
            "cone_cells": cone_width,
            "shield_collapsed_cells": shield_collapsed,
            "xor_seam_collapsed_cells": xor_seam_collapsed,
            "surviving_transfer_cells": surviving_transfer,
            "collapse_fraction": round((shield_collapsed + xor_seam_collapsed) / max(cone_width, 1), 4),
            "transfer_fraction": round(surviving_transfer / max(cone_width, 1), 4),
            "idx_729": idx_729,
            "trits_6": trits,
            "center_bit": c0,
            "col1_bit": c1,
            "orCol0": c0 | c1,
        })

    return grid, offset, step_collapse_stats, six_trit_indices


def build_arc_64x64_fracture_frames(grid_r30, offset: int, num_frames: int = 35):
    """
    Constructs a sequence of 35 ARC-AGI-3 64x64 integer grids (values 0..15) modeling
    both:
      - Upper rows 0..30: High-frequency 8x8 macroblock bit-lattice (pre-stagger window),
      - Row 31 (VLIW STAGGER_WINDOW = 31): The fracture / rate-jump boundary,
      - Lower rows 31..63: Diagonal triangular momentum wedges driven by Rule 30 where
        shielded interior cells fade to constant plateau color (5 = Gray) and surviving
        transfer edges carry high-contrast bits (14 = Green, 9 = Blue, 15 = Purple).
    """
    import numpy as np

    frames_64x64 = []
    frame_bytes = []
    frame_6trit = []
    frame_tph_tokens = []

    for tau in range(num_frames):
        arr = np.zeros((64, 64), dtype=np.uint8)
        # Upper half (rows 0..30): 8x8 macroblock binary state modulated by tau
        for r in range(31):
            for c in range(64):
                blk_r = (r + tau) // 4
                blk_c = (c + tau) // 4
                bit = int(grid_r30[min(tau, 35), offset + ((c - 32) % 15)])
                arr[r, c] = 15 if ((blk_r ^ blk_c ^ bit) & 1) else 2

        # Lower half (rows 31..63): Diagonal triangular wedges at slope +1 and +1/2
        for r in range(31, 64):
            dt = r - 31
            t_idx = min(tau + (dt // 2), 35)
            for c in range(64):
                dx = (c - 32) // 2
                b_curr = int(grid_r30[t_idx, offset + dx]) if abs(dx) <= t_idx else 0
                b_left = int(grid_r30[t_idx, offset + dx - 1]) if abs(dx - 1) <= t_idx else 0
                if abs(dx) == t_idx:
                    # Outer diagonal wavefront (surviving transfer bit!)
                    arr[r, c] = 14 if b_curr == 1 else 9
                elif b_left == 1:
                    # Collapsed / faded interior triangle (1-shielded)
                    arr[r, c] = 5
                else:
                    # 0-pass linear transfer channel
                    arr[r, c] = 11 if b_curr == 1 else 4

        frames_64x64.append(arr)
        # Compress 64x64 frame into an 8-bit byte, a 6-trit (0..728) index, and a TPH token (0..999)
        row_seam = arr[31, ::8]  # 8 samples along the fracture seam row 31
        byte_val = sum((1 << i) for i in range(8) if row_seam[i] in (9, 11, 14, 15))
        frame_bytes.append(int(byte_val))

        trits = []
        for i in range(6):
            v = int(arr[31 + i, 32 + i])  # Diagonal ray sample
            trits.append(1 if v == 5 else (2 if v in (11, 14, 15) else 0))
        idx729 = sum(trits[j] * (3 ** j) for j in range(6))
        frame_6trit.append(int(idx729))
        frame_tph_tokens.append(int((idx729 + byte_val) % 1000))

    return frames_64x64, frame_bytes, frame_6trit, frame_tph_tokens


@app.function(
    image=image,
    volumes=volumes,
    gpu="H100",
    cpu=8,
    memory=65536,
    timeout=1200,
    retries=0,
    max_containers=1,
)
def run_arc_epoch2_tph1667_probe(run_id: str):
    import gc
    import sys
    import numpy as np
    import torch
    import torch.nn as nn
    import torch.nn.functional as F
    from safetensors import safe_open
    from safetensors.torch import load_file

    sys.dont_write_bytecode = True
    sys.path.insert(0, "/weights/assembled")

    t_start = time.monotonic()
    out_dir = Path("/evidence/telemetry/arc_epoch2_tph1667_probe") / run_id
    out_dir.mkdir(parents=True, exist_ok=True)

    report = {
        "run_id": run_id,
        "status": "RUNNING",
        "gpu": torch.cuda.get_device_name(0),
        "torch": str(torch.__version__),
        "stages": {},
    }

    def save_report():
        report["elapsed_s"] = round(time.monotonic() - t_start, 3)
        (out_dir / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False))
        volumes["/evidence"].commit()

    # =========================================================================
    # STAGE 1: Exact Rule 30 Bit-Overlap Collapse, Transfer Rays & ARC-AGI 64x64 Frames
    # =========================================================================
    print("[Stage 1] Computing Rule 30 Bit-Overlap Collapse & 64x64 ARC Fracture Frames...", flush=True)
    NUM_STEPS = 35  # Covers both Epoch2 recovery (17) and TPH VLIW STAGGER_WINDOW (31)
    r30_grid, offset, collapse_stats, r30_6trit = build_rule30_and_overlap_collapse_cone(steps=NUM_STEPS)
    _, arc_bytes, arc_6trit, arc_tph_tokens = build_arc_64x64_fracture_frames(
        r30_grid, offset, num_frames=NUM_STEPS
    )

    # Define the 4 input bit/token streams we feed to every model ("speaking binary" & ARC frames):
    # 1. arc_fracture_64x64: The 64x64 macroblock->triangle fracture frames (videoframe_274355 geometry)
    # 2. rule30_single_seed: Exact single-seed Rule 30 light-cone 6-trit / bit stream
    # 3. binary_alternating_01: Pure period-2 alternating binary call (0x55=01010101, 0xAA=10101010)
    # 4. gateway_496_chair_handshake: Known-good TPH gateway seed [42,7,100,256,500,999,496,365] + Chair 7-octants
    chair_octants = [0, 1, 2, 4, 5, 6, 7]
    gateway_seed = [42, 7, 100, 256, 500, 999, 496, 365, 0, 1, 2, 4, 5, 6, 7]
    gateway_stream = [gateway_seed[i % len(gateway_seed)] for i in range(NUM_STEPS)]
    binary_alt_stream = [(0x55 if (i % 2 == 0) else 0xAA) for i in range(NUM_STEPS)]
    triad_b1_stream = [([0, 0, 1, 1][i % 4] * 341 + chair_octants[i % 7]) % 729 for i in range(NUM_STEPS)]

    streams = {
        "arc_fracture_64x64": {
            "tokens_1000": arc_tph_tokens,
            "indices_729": arc_6trit,
            "bytes": arc_bytes,
        },
        "rule30_single_seed": {
            "tokens_1000": [x % 1000 for x in r30_6trit],
            "indices_729": r30_6trit,
            "bytes": [
                sum((int(r30_grid[t, offset + dx]) << (dx + 3)) for dx in range(-3, 5))
                for t in range(NUM_STEPS)
            ],
        },
        "binary_alt_0101_chair": {
            "tokens_1000": [b % 1000 for b in binary_alt_stream],
            "indices_729": triad_b1_stream,
            "bytes": binary_alt_stream,
        },
        "gateway_496_handshake": {
            "tokens_1000": gateway_stream,
            "indices_729": [g % 729 for g in gateway_stream],
            "bytes": [g & 0xFF for g in gateway_stream],
        },
    }

    mean_collapse_frac = float(np.mean([s["collapse_fraction"] for s in collapse_stats[1:]]))
    mean_transfer_frac = float(np.mean([s["transfer_fraction"] for s in collapse_stats[1:]]))
    report["stages"]["stage1_rule30_overlap_collapse_and_arc_frames"] = {
        "num_steps": NUM_STEPS,
        "vliw_stagger_window_target": 31,
        "epoch2_recovery_step": 17,
        "mean_bit_collapse_fraction": round(mean_collapse_frac, 4),
        "mean_surviving_transfer_fraction": round(mean_transfer_frac, 4),
        "unique_6trit_states_in_rule30_35steps": len(set(r30_6trit)),
        "first_10_rule30_collapse_steps": collapse_stats[:10],
        "step_17_epoch2_horizon": collapse_stats[17],
        "step_31_vliw_stagger_horizon": collapse_stats[31],
    }
    save_report()
    print(f"[Stage 1] Done: mean_collapse={mean_collapse_frac:.4f}, mean_transfer={mean_transfer_frac:.4f}", flush=True)

    # =========================================================================
    # STAGE 2: Native Stitched 729 Ternary Head + Porter-Thomas Eigenvalue Stepping
    # =========================================================================
    print("[Stage 2] Loading Stitched 729 BitLinear Model & Computing Porter-Thomas Eigenbasis...", flush=True)
    from hybrid_model import TPHBitNetHybrid, BitLinear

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

    # Compute exact Porter-Thomas eigenbasis on blocks[0].attn_in_proj_weight [4608, 1536] on GPU!
    # Square Gram matrix G = W^T @ W of shape [1536, 1536]
    with torch.no_grad():
        w0 = stitched_model.blocks[0].attn_in_proj_weight.detach().to("cuda", dtype=torch.float32)
        gram_1536 = (w0.t() @ w0) / float(w0.shape[0])
        eigvals, eigvecs = torch.linalg.eigh(gram_1536)  # ascending eigenvalues [1536]
        N_pt = eigvecs.shape[0]  # 1536
        cutoff_pt = int(N_pt * 0.8)  # 1228 (bottom 80% bulk vs top 20% = 308 outliers)
        V_bulk = eigvecs[:, :cutoff_pt]      # [1536, 1228]
        V_outlier = eigvecs[:, cutoff_pt:]   # [1536, 308]

        bulk_intensities = (V_bulk.flatten() ** 2) * N_pt
        outlier_intensities = (V_outlier.flatten() ** 2) * N_pt
        pt_summary = {
            "dim_N": N_pt,
            "cutoff_80pct_idx": cutoff_pt,
            "num_bulk_modes": cutoff_pt,
            "num_outlier_modes": N_pt - cutoff_pt,
            "bulk_intensity_mean": round(float(bulk_intensities.mean().item()), 6),
            "bulk_intensity_var": round(float(bulk_intensities.var().item()), 6),
            "outlier_intensity_mean": round(float(outlier_intensities.mean().item()), 6),
            "outlier_intensity_var": round(float(outlier_intensities.var().item()), 6),
            "max_eigenvalue": round(float(eigvals[-1].item()), 6),
            "cutoff_eigenvalue": round(float(eigvals[cutoff_pt].item()), 6),
            "min_eigenvalue": round(float(eigvals[0].item()), 6),
        }

    def run_stitched_729_with_porter_thomas(token_list):
        ids = torch.tensor([token_list], dtype=torch.long, device="cuda")  # [1, L]
        seq_len = ids.size(1)
        with torch.inference_mode():
            x = stitched_model.token_embedding(ids) + stitched_model.position_embedding[:seq_len]
            layer_outlier_ratios = []
            for blk in stitched_model.blocks:
                norm_x = blk.ln1(x)
                qkv = F.linear(norm_x, blk.attn_in_proj_weight, blk.attn_in_proj_bias)
                q, k, v = qkv.chunk(3, dim=-1)
                attn_out = blk._attention(q, k, v)
                x = x + F.linear(attn_out, blk.attn_out_proj_weight, blk.attn_out_proj_bias)
                x = x + blk.mlp(blk.ln2(x))
                # Project hidden state x [1, L, 1536] onto Porter-Thomas bulk vs top-20% outlier eigenbasis
                e_bulk = (x @ V_bulk).pow(2).sum(dim=-1)       # [1, L]
                e_out = (x @ V_outlier).pow(2).sum(dim=-1)     # [1, L]
                ratio = (e_out / (e_bulk + e_out + 1e-8)).mean().item()
                layer_outlier_ratios.append(round(float(ratio), 5))

            x_norm = stitched_model.ln_f(x)  # [1, L, 1536]
            # Step-by-step Porter-Thomas outlier energy fraction and dominant outlier eigenmode index
            step_out_proj = x_norm[0] @ V_outlier  # [L, 308]
            step_bulk_proj = x_norm[0] @ V_bulk    # [L, 1228]
            step_outlier_frac = (
                step_out_proj.pow(2).sum(dim=-1)
                / (step_out_proj.pow(2).sum(dim=-1) + step_bulk_proj.pow(2).sum(dim=-1) + 1e-8)
            )
            top_outlier_mode = step_out_proj.abs().argmax(dim=-1)  # [L] in 0..307

            chair_7 = stitched_model.consciousness_dims(x_norm)[0]       # [L, 7]
            f_switch_3 = stitched_model.f_switch_controller(chair_7)     # [L, 3]
            head_729 = stitched_model.arithmetic_head(x_norm)[0]         # [L, 729]

            # Convert 7D Chair state into a 7-bit binary word and a Chair octant in {0,1,2,4,5,6,7}
            chair_bits = (chair_7 > 0).int()  # [L, 7]
            chair_3bit = (
                (chair_bits[:, 0] << 2) | (chair_bits[:, 1] << 1) | chair_bits[:, 2]
            ).tolist()
            fswitch_choices = f_switch_3.argmax(dim=-1).tolist()  # 0=flow(-1), 1=eq(0), 2=halt(+1)
            top_729_trits = head_729.argmax(dim=-1).tolist()

            # Compute 729-way softmax entropy ratio H / ln(729)
            probs = F.softmax(head_729, dim=-1)
            ent = -(probs * probs.clamp(min=1e-10).log()).sum(dim=-1)
            ent_ratio = (ent / math.log(729.0)).mean().item()

            # Decode binary speech string from top_729_trits (mod 2) and Chair 3-bit octants
            binary_utterance = "".join(str(t % 2) for t in top_729_trits)
            octant_utterance = "".join(str(o) for o in chair_3bit)
            arc_action_sequence = [ARC_ACTIONS[o % 8] for o in chair_3bit]
            corner3_hits = sum(1 for o in chair_3bit if o == 3)

            return {
                "mean_entropy_ratio_over_ln729": round(float(ent_ratio), 5),
                "layer_20_porter_thomas_outlier_ratios": layer_outlier_ratios,
                "step_porter_thomas_outlier_frac_first12": [round(float(v), 5) for v in step_outlier_frac[:12].tolist()],
                "step_dominant_outlier_eigenmode_first12": [int(m + cutoff_pt) for m in top_outlier_mode[:12].tolist()],
                "step_17_outlier_eigenmode": int(top_outlier_mode[17].item() + cutoff_pt),
                "step_31_outlier_eigenmode": int(top_outlier_mode[31].item() + cutoff_pt),
                "binary_utterance_35bits": binary_utterance,
                "chair_3bit_octant_sequence": octant_utterance,
                "corner3_forbidden_hits_out_of_35": corner3_hits,
                "fswitch_sequence": "".join({0: "-", 1: "0", 2: "+"}[c] for c in fswitch_choices),
                "top_729_indices_first12": top_729_trits[:12],
                "arc_actions_first12": arc_action_sequence[:12],
                "head_729_tensor": head_729.detach(),
            }

    stitched_stream_results = {}
    stitched_729_drives = {}
    for s_name, s_data in streams.items():
        res = run_stitched_729_with_porter_thomas(s_data["tokens_1000"])
        stitched_729_drives[s_name] = res.pop("head_729_tensor")
        stitched_stream_results[s_name] = res

    report["stages"]["stage2_stitched_729_and_porter_thomas_stepping"] = {
        "porter_thomas_spectrum": pt_summary,
        "streams": stitched_stream_results,
    }
    save_report()
    print("[Stage 2] Done: Porter-Thomas & Stitched 729 binary utterances captured.", flush=True)

    # =========================================================================
    # STAGE 3: Unmuted SwarmBridgedModel + DigitTokenizerLSD + Speech Module Hooks
    # =========================================================================
    print("[Stage 3] Probing Unmuted SwarmBridgedModel + LSD Symbolic Tokenizer + Speech Hooks...", flush=True)
    from model import QuantumEnhancedTransformer, SwarmBridgedModel, DigitTokenizerLSD
    from modeling_tph import TPHForCausalLM
    from configuration_tph import TPHConfig

    base_sd = load_file("/weights/assembled/model-001.safetensors")
    tph_sd = load_file("/weights/assembled/model.safetensors")
    adapters_sd = torch.load("/weights/assembled/swarm_adapters.pt", map_location="cpu", weights_only=True)
    consensus_coords = adapters_sd.pop("consensus_coords").to("cuda")

    combined = {"epoch2." + k: v for k, v in base_sd.items()}
    combined.update({"tph." + k: v for k, v in tph_sd.items()})
    combined.update(adapters_sd)

    layers = sorted({int(k.split(".")[1]) for k in base_sd if k.startswith("blocks.")})
    hidden = base_sd["token_embedding.weight"].shape[1]
    with torch.device("meta"):
        backbone = QuantumEnhancedTransformer(hidden_dim=hidden, num_layers=len(layers))
        backbone.token_embedding = nn.Embedding(*base_sd["token_embedding.weight"].shape)
        backbone.position_embedding = nn.Parameter(torch.empty_like(combined["epoch2.position_embedding"], device="meta"))
    del backbone.input_proj, backbone.token_type_emb

    vocab_tph, dim_tph = tph_sd["token_embedding.weight"].shape
    speech_layers = sorted({int(k.split(".")[1]) for k in tph_sd if ".speech_module." in k})
    tph_cfg = TPHConfig(
        vocab_size=vocab_tph,
        hidden_dim=dim_tph,
        max_position_embeddings=tph_sd["position_embedding"].shape[0],
        num_folder_layers=len({int(k.split(".")[1]) for k in tph_sd if k.startswith("folder_layers.")}),
        speech_enabled=bool(speech_layers),
        speech_layers=speech_layers,
        tie_word_embeddings=False,
    )
    bridge_model = SwarmBridgedModel(backbone, TPHForCausalLM(tph_cfg))
    bridge_model.load_state_dict(
        {k: v for k, v in combined.items() if k in bridge_model.state_dict()},
        strict=False,
        assign=True,
    )
    bridge_model = bridge_model.eval().to("cuda")

    # Unmute adapter_up via isometric transpose of trained adapter_down
    with torch.no_grad():
        w_down = bridge_model.adapter_down.weight.detach()
        bridge_model.adapter_up.weight.copy_(w_down.t() / math.sqrt(256.0))

    speech_trace = {}
    speech_hooks = []
    for i, flayer in enumerate(bridge_model.tph.folder_layers):
        if flayer.has_speech:
            def _make_hook(layer_idx):
                def _hook(mod, inp, out):
                    s_dict = mod.speech_module(out)
                    speech_trace[layer_idx] = {
                        k: v.detach() for k, v in s_dict.items() if isinstance(v, torch.Tensor)
                    }
                return _hook
            speech_hooks.append(flayer.register_forward_hook(_make_hook(i)))

    lsd_tok = DigitTokenizerLSD()
    inv_lsd = {v: k for k, v in getattr(lsd_tok, "vocab", {}).items()} if hasattr(lsd_tok, "vocab") else {}

    bridge_dialogues = {}
    for s_name, s_data in streams.items():
        # Feed first 16 tokens of each stream as prompt and autoregressively generate 16 reply tokens
        prompt_ids = [t % 20 for t in s_data["bytes"][:16]]
        gen_ids = list(prompt_ids)
        coords_5d = consensus_coords[:32].unsqueeze(0)  # [1, 32, 5]
        emitted_tokens = []
        speech_layer_summary = {}

        with torch.inference_mode():
            for step_g in range(16):
                cur_ids = torch.tensor([gen_ids], dtype=torch.long, device="cuda")
                L_cur = cur_ids.size(1)
                logits = bridge_model(cur_ids, coords_5d[:, :L_cur, :])  # [1, L_cur, vocab]
                next_logits = logits[0, -1, :]
                next_tok = int(next_logits.argmax().item())
                emitted_tokens.append(next_tok)
                gen_ids.append(next_tok)
                if step_g == 0:
                    for l_idx, s_tensors in speech_trace.items():
                        speech_layer_summary[str(l_idx)] = {
                            sk: {
                                "shape": list(sv.shape),
                                "rms": round(float(sv.float().square().mean().sqrt().item()), 5),
                                "argmax_last": int(sv[0, -1].argmax().item()) if sv.ndim >= 3 else int(sv.argmax().item()),
                            }
                            for sk, sv in s_tensors.items()
                        }

        # Decode emitted tokens as LSD characters, raw binary (parity), and base-8 octants
        lsd_decoded = "".join(inv_lsd.get(t, f"[{t}]") for t in emitted_tokens)
        bin_decoded = "".join(str(t % 2) for t in emitted_tokens)
        oct_decoded = "".join(str(t % 8) for t in emitted_tokens)
        bridge_dialogues[s_name] = {
            "input_byte_tokens_16": prompt_ids,
            "emitted_token_ids_16": emitted_tokens,
            "emitted_lsd_string": lsd_decoded,
            "emitted_binary_parity": bin_decoded,
            "emitted_octants": oct_decoded,
            "speech_module_activations": speech_layer_summary,
        }

    for h in speech_hooks:
        h.remove()

    report["stages"]["stage3_unmuted_bridge_and_speech_dialogues"] = bridge_dialogues
    save_report()
    print("[Stage 3] Done: Unmuted SwarmBridgedModel dialogues recorded.", flush=True)

    # =========================================================================
    # STAGE 4: Lining Up the 1,667 TPH Brain Models (`TPH_1667` Volume Sweep)
    # =========================================================================
    print("[Stage 4] Lining up TPH_1667 Brain Models against the Binary & ARC-AGI Streams...", flush=True)
    tph_paths = sorted(Path("/weights/tph/PTH_Models").glob("tph_model_k8s_*.pth"))
    total_tph_discovered = len(tph_paths)

    # Always include the canonical primary `tph_model_k8s_20250804_193056.pth` plus evenly spaced
    # checkpoints across the entire 1667 bank (24 models total for fast <45s execution)
    primary_name = "tph_model_k8s_20250804_193056.pth"
    selected_paths = []
    for p in tph_paths:
        if p.name == primary_name:
            selected_paths.append(p)
            break
    if total_tph_discovered > 0:
        stride = max(1, total_tph_discovered // 23)
        for p in tph_paths[::stride][:23]:
            if p not in selected_paths:
                selected_paths.append(p)

    # Fixed 256 -> 729 projection bridge (seeded R.3 standard) for comparing 729-entropy & Gate A.1
    torch.manual_seed(42)
    proj_256_to_729 = nn.Linear(256, 729, bias=False).to("cuda")
    nn.init.normal_(proj_256_to_729.weight, 0.0, 0.02)
    proj_256_to_729.eval()

    tph_lineup_records = []
    tph_35step_trajectories = {}

    for idx_m, pth_path in enumerate(selected_paths):
        try:
            obj = torch.load(str(pth_path), map_location="cpu", weights_only=True)
            sd = obj.get("model_state_dict", obj.get("state_dict", obj))
            sd = {k: v for k, v in sd.items() if isinstance(v, torch.Tensor)}
            v_sz, h_dim = sd["token_embedding.weight"].shape
            f_layers = sorted({int(k.split(".")[1]) for k in sd if k.startswith("folder_layers.") and k.split(".")[1].isdigit()})
            s_layers = sorted({int(k.split(".")[1]) for k in sd if ".speech_module." in k and k.split(".")[1].isdigit()})
            pos_key = "position_embedding.weight" if "position_embedding.weight" in sd else "position_embedding"
            pos_len = sd[pos_key].shape[0]

            cfg = TPHConfig(
                vocab_size=v_sz,
                hidden_dim=h_dim,
                max_position_embeddings=pos_len,
                num_folder_layers=len(f_layers),
                speech_enabled=bool(s_layers),
                speech_layers=s_layers,
                tie_word_embeddings=False,
            )
            m_tph = TPHForCausalLM(cfg)
            m_tph.load_state_dict(sd, strict=False, assign=True)
            m_tph = m_tph.eval().to("cuda")

            # Feed both the ARC-AGI fracture stream and the Gateway-496 binary handshake
            ids_arc = torch.tensor([streams["arc_fracture_64x64"]["tokens_1000"]], dtype=torch.long, device="cuda") % v_sz
            ids_gw = torch.tensor([streams["gateway_496_handshake"]["tokens_1000"]], dtype=torch.long, device="cuda") % v_sz
            ids_r30 = torch.tensor([streams["rule30_single_seed"]["tokens_1000"]], dtype=torch.long, device="cuda") % v_sz

            with torch.inference_mode():
                out_arc = m_tph(ids_arc, return_speech=True)
                out_gw = m_tph(ids_gw, return_speech=True)
                out_r30 = m_tph(ids_r30, return_speech=True)

                # Extract hidden state across the 5 folder_layers for 729 projection
                core = getattr(m_tph, "model", m_tph)
                pos_emb = core.position_embedding.weight if hasattr(core.position_embedding, "weight") else core.position_embedding
                h_r30 = core.token_embedding(ids_r30) + pos_emb[:NUM_STEPS]
                for fl in core.folder_layers:
                    h_r30 = fl(h_r30)
                drive_729 = proj_256_to_729(h_r30[0])  # [35, 729]

                # Softmax entropy on native 1000-vocab logits and 729-projected state
                p_arc = F.softmax(out_arc.logits[0], dim=-1)
                ent_1000_arc = float(-(p_arc * p_arc.clamp(min=1e-10).log()).sum(dim=-1).mean().item())
                ent_ratio_1000 = ent_1000_arc / math.log(float(v_sz))

                p_729 = F.softmax(drive_729, dim=-1)
                ent_729 = float(-(p_729 * p_729.clamp(min=1e-10).log()).sum(dim=-1).mean().item())
                ent_ratio_729 = ent_729 / math.log(729.0)

                # Top emitted tokens on Gateway-496 position 0 (token 42) and across ARC-AGI stream
                top5_pos0_gw = out_gw.logits[0, 0].topk(5).indices.tolist()
                arc_top1_seq = out_arc.logits[0].argmax(dim=-1).tolist()
                r30_top1_seq = out_r30.logits[0].argmax(dim=-1).tolist()

                # Binary reply string (parity of top-1 tokens) and mutual alignment with Rule 30 center bits
                r30_reply_bits = [t % 2 for t in r30_top1_seq]
                r30_center_bits = [int(r30_grid[t, offset]) for t in range(NUM_STEPS)]
                r30_col1_bits = [int(r30_grid[t, offset + 1]) for t in range(NUM_STEPS)]
                bit_match_center = sum(1 for a, b in zip(r30_reply_bits, r30_center_bits) if a == b) / float(NUM_STEPS)
                bit_match_col1 = sum(1 for a, b in zip(r30_reply_bits, r30_col1_bits) if a == b) / float(NUM_STEPS)

                if pth_path.name == primary_name or idx_m == 0:
                    tph_35step_trajectories["primary_tph"] = drive_729.detach()

                tph_lineup_records.append({
                    "checkpoint": pth_path.name,
                    "vocab_size": v_sz,
                    "hidden_dim": h_dim,
                    "folder_layers": len(f_layers),
                    "speech_layers": s_layers,
                    "entropy_ratio_1000_arc": round(ent_ratio_1000, 5),
                    "entropy_ratio_729_r30": round(ent_ratio_729, 5),
                    "gate_a1_entropy_pass": bool(ent_ratio_729 < 0.90 or ent_ratio_1000 < 0.90),
                    "gateway_token42_top5": top5_pos0_gw,
                    "hits_gateway_496_or_350": bool(496 in top5_pos0_gw or 350 in top5_pos0_gw),
                    "r30_binary_reply_35bits": "".join(str(b) for b in r30_reply_bits),
                    "arc_binary_reply_35bits": "".join(str(t % 2) for t in arc_top1_seq),
                    "arc_top1_tokens_first12": arc_top1_seq[:12],
                    "r30_center_bit_alignment": round(bit_match_center, 4),
                    "r30_col1_bit_alignment": round(bit_match_col1, 4),
                })
        except Exception as exc:
            tph_lineup_records.append({
                "checkpoint": pth_path.name,
                "status": "ERROR",
                "error": str(exc)[:200],
            })

    # Rank the lined-up TPH_1667 brains by lowest 1000-vocab entropy ratio and highest Rule 30 bit alignment
    valid_tph = [r for r in tph_lineup_records if "entropy_ratio_1000_arc" in r]
    ranked_by_resonance = sorted(
        valid_tph,
        key=lambda r: (r["entropy_ratio_1000_arc"], -max(r["r30_center_bit_alignment"], r["r30_col1_bit_alignment"])),
    )

    report["stages"]["stage4_tph_1667_brain_lineup"] = {
        "total_tph_1667_checkpoints_on_volume": total_tph_discovered,
        "sampled_lineup_count": len(selected_paths),
        "top_5_landing_brains": ranked_by_resonance[:5],
        "all_sampled_brains": tph_lineup_records,
    }
    save_report()
    print(f"[Stage 4] Done: Swept {len(selected_paths)} / {total_tph_discovered} TPH_1667 brains.", flush=True)

    # =========================================================================
    # STAGE 5: Binaural VLIW Stagger (17 vs 31 Steps) & Quantum Mesh 729 Reservoir
    # =========================================================================
    print("[Stage 5] Running Binaural VLIW Stagger (Epoch2 [17] + TPH [31]) in Quantum Mesh 729...", flush=True)
    mesh_index = json.loads(Path("/weights/mesh/model.safetensors.index.json").read_text())["weight_map"]
    mesh_prefix = "instance.0.variant.0.layer.0"
    mesh_tensors = {}
    for comp in [
        "mixer.weight", "mixer.bias", "norm1.weight", "norm1.bias",
        "ff1.weight", "ff1.bias", "ff2.weight", "ff2.bias",
        "norm2.weight", "norm2.bias", "gate.weight", "gate.bias",
    ]:
        full_k = f"{mesh_prefix}.{comp}"
        shard = mesh_index[full_k]
        with safe_open(f"/weights/mesh/{shard}", framework="pt", device="cpu") as f:
            mesh_tensors[comp] = f.get_tensor(full_k).to("cuda")

    def quantum_mesh_step(x_729):
        h_mix = F.linear(x_729, mesh_tensors["mixer.weight"], mesh_tensors["mixer.bias"])
        h_n1 = F.layer_norm(h_mix, (512,), mesh_tensors["norm1.weight"], mesh_tensors["norm1.bias"], eps=1e-5)
        h_ff = F.linear(
            F.gelu(F.linear(h_n1, mesh_tensors["ff1.weight"], mesh_tensors["ff1.bias"])),
            mesh_tensors["ff2.weight"],
            mesh_tensors["ff2.bias"],
        )
        h_n2 = F.layer_norm(h_mix + h_ff, (512,), mesh_tensors["norm2.weight"], mesh_tensors["norm2.bias"], eps=1e-5)
        return x_729 + F.linear(h_n2, mesh_tensors["gate.weight"], mesh_tensors["gate.bias"])

    # Run 35-step leaky reservoir on Left Arm (Stitched 729 / Epoch2) vs Right Arm (Primary TPH 729)
    # with a perturbation at step 0 to observe the 17-step vs 31-step VLIW stagger window
    LEAK_LAMBDA = 0.35
    CARRY_BETA = 0.65  # Edge corridor |p| = 0.8775..0.92
    INPUT_GAIN = 0.60
    TARGET_RMS = 2.35

    drive_epoch2 = stitched_729_drives["rule30_single_seed"]  # [35, 729]
    drive_tph = tph_35step_trajectories["primary_tph"]        # [35, 729]

    x_left = torch.zeros((1, 729), device="cuda")
    x_right = torch.zeros((1, 729), device="cuda")
    binaural_trace = []

    for tau in range(NUM_STEPS):
        u_l = drive_epoch2[tau : tau + 1]
        u_l = u_l / (u_l.pow(2).mean().sqrt() + 1e-8)
        u_r = drive_tph[tau : tau + 1]
        u_r = u_r / (u_r.pow(2).mean().sqrt() + 1e-8)

        m_l = quantum_mesh_step(x_left + INPUT_GAIN * u_l)
        m_r = quantum_mesh_step(x_right + INPUT_GAIN * u_r)

        x_left = (1.0 - LEAK_LAMBDA) * x_left + LEAK_LAMBDA * (m_l + CARRY_BETA * x_left + INPUT_GAIN * u_l)
        x_left = x_left * (TARGET_RMS / (x_left.pow(2).mean().sqrt() + 1e-8))

        x_right = (1.0 - LEAK_LAMBDA) * x_right + LEAK_LAMBDA * (m_r + CARRY_BETA * x_right + INPUT_GAIN * u_r)
        x_right = x_right * (TARGET_RMS / (x_right.pow(2).mean().sqrt() + 1e-8))

        cos_lr = float(F.cosine_similarity(x_left, x_right, dim=-1).item())
        # Measure overlap collapse between Left (Epoch2) and Right (TPH) ternary projections
        trit_l = x_left[0].round().clamp(-1, 1)
        trit_r = x_right[0].round().clamp(-1, 1)
        overlap_cancel_729 = int(((trit_l + trit_r) == 0).sum().item())
        surviving_coherent_729 = int(((trit_l == trit_r) & (trit_l != 0)).sum().item())

        if tau in (0, 5, 10, 16, 17, 18, 25, 30, 31, 32, 34):
            binaural_trace.append({
                "tau": tau,
                "phase_regime": (
                    "pre_epoch2_recovery" if tau < 17
                    else ("vliw_stagger_hazard_window_17_to_31" if tau < 31 else "post_31_synchronized_triangle_regime")
                ),
                "left_right_cosine": round(cos_lr, 5),
                "overlap_collapsed_modes_out_of_729": overlap_cancel_729,
                "surviving_coherent_modes_out_of_729": surviving_coherent_729,
                "rule30_collapse_fraction": collapse_stats[tau]["collapse_fraction"],
            })

    report["stages"]["stage5_binaural_vliw_stagger_and_729_collapse"] = {
        "pole_p": round((1.0 - LEAK_LAMBDA) + LEAK_LAMBDA * CARRY_BETA, 5),
        "sampled_binaural_steps": binaural_trace,
    }

    gc.collect()
    torch.cuda.empty_cache()
    report["peak_gpu_bytes"] = int(torch.cuda.max_memory_allocated())
    report["status"] = "COMPLETED"
    save_report()
    return report


@app.local_entrypoint()
def main():
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "_" + uuid.uuid4().hex[:8]
    local_out = ROOT / "runs" / "arc_epoch2_tph1667_binary_probe" / run_id
    local_out.mkdir(parents=True, exist_ok=True)
    print(f"STARTING_PROBE run_id={run_id}", flush=True)
    result = run_arc_epoch2_tph1667_probe.remote(run_id)
    (local_out / "report.json").write_text(json.dumps(result, indent=2, allow_nan=False))
    print(f"PROBE_COMPLETED status={result['status']} elapsed_s={result.get('elapsed_s')}", flush=True)
    print("REPORT_PATH=" + str(local_out / "report.json"), flush=True)
