#!/usr/bin/env python3
"""
POC-1: Epoch 2 wide arm forward (quantum_epoch_2.pt / quantum_epoch2_master.pt from Epoch_2 volume).

Technical contract:
- Loads the 290-tensor master (20 QuantumBlocks, 1536d).
- Runs full embedding + 20 blocks + ln_f.
- Projects last-token 1536 -> 729 via documented coord_adapter (small normal init, std~0.02).
  This adapter is the explicit bridge to 729-state mesh/reservoir. It is not a trained head from the checkpoint.
- Same reservoir harness, Gate A.1, B.1 separation, fading memory diagnostics as other POCs.
- Params accepted as explicit function arguments (for sweep compatibility, no sidecar).

Higher-order math (spectral radius bounds, memory capacity theory, stability) is in RESERVOIR_SYMBOLIC.wl (Wolfram).
Python only measures and wires.

No semantic labels in variable names or comments beyond technical necessity.
"""

import json, time, hashlib, math, os
from datetime import datetime, timezone
from pathlib import Path

import modal

# ── Modal app ────────────────────────────────────────────────────────────────
app = modal.App("epoch2-brain-forward")

VOL_EPOCH2   = modal.Volume.from_name("Epoch_2")
VOL_MESH     = modal.Volume.from_name("Quantum_Mesh")
VOL_TREES    = modal.Volume.from_name("springboard-400-trees")
# Account has no "springboard-vol"; report artifacts land in the Quantum_PT
# evidence volume (mounted ONCE at /springboard — Modal forbids mounting the
# same volume at multiple paths in one function). Same policy as tph/qstep.
VOL_SPRING   = modal.Volume.from_name("Quantum_PT")

# CPU tier: this arm is Python + CPU torch end to end (tree/embedding math,
# identical reservoir harness). No GPU requirement — keep cost near zero.
CPU_IMAGE = (
    modal.Image.debian_slim(python_version="3.11")
    .pip_install(
        "torch==2.4.1",
        "safetensors",
        "transformers",
        "numpy",
        "einops",
    )
)

# ── Reservoir params — best corridor cell ────────────────────────────────────
CARRY_BETA   = 0.75
INPUT_GAIN   = 0.60
LEAK_LAMBDA  = 0.65
NORM_MODE    = "rms_only"
TARGET_RMS   = 2.35
NUM_STEPS    = 20      # longer than the corridor — give Epoch 2 room to express memory
BATCH_SIZE   = 4

# ── Probe byte sequences ─────────────────────────────────────────────────────
STREAM_A = [0x55, 0xAA] * (NUM_STEPS // 2)
STREAM_B = [0x55, 0xAA, 0xFF, 0x00] * (NUM_STEPS // 4)


# Bridge init seed (R.3 record default). Parameterizable for 11.8(b) seed
# sensitivity: the impl accepts bridge_seed and sets this global before the
# epoch2 wide arm is built (the coord_adapter init draws from it).
BRIDGE_SEED = 42

# 11.8(c) task-floor probes set this via run_probe_stress(collect_states=True):
# the B.1 loop then records the per-step 729-d states in the report.
COLLECT_STATES = False


def _epoch2_brain_impl(carry_beta: float | None = None,
                       leak_lambda: float | None = None,
                       input_gain: float | None = None,
                       norm_mode: str | None = None,
                       bridge_seed: int | None = None,
                       num_steps: int | None = None,
                       perturb_at: int | None = None,
                       perturb_stream: str | None = None,
                       collect_states: bool | None = None):
    """Main entry. Params via function args for sweep compatibility (no sidecar).

    bridge_seed: 729-bridge init seed (default 42, the R.3 record seed).
    num_steps:   long-horizon override (11.5 stress runs); rebuilds the streams.
    perturb_at / perturb_stream: A.2-style perturbation — at step index
                 perturb_at of stream perturb_stream ("A"/"B"), inject
                 eps = randn * (0.15 * rms) into the reservoir state
                 (post-update, pre-telemetry).

    Higher math (pole, spectral radius bounds, MC theory) is in RESERVOIR_SYMBOLIC.wl.
    """
    import torch
    import torch.nn as nn
    import safetensors.torch as st
    from pathlib import Path

    global BRIDGE_SEED
    if bridge_seed is not None:
        BRIDGE_SEED = int(bridge_seed)

    global COLLECT_STATES
    if collect_states is not None:
        COLLECT_STATES = bool(collect_states)

    global NUM_STEPS, STREAM_A, STREAM_B
    if num_steps is not None:
        NUM_STEPS = int(num_steps)
        STREAM_A = [0x55, 0xAA] * (NUM_STEPS // 2)
        STREAM_B = [0x55, 0xAA, 0xFF, 0x00] * (NUM_STEPS // 4)

    device = torch.device("cpu")
    t_start = time.monotonic()
    report  = {}

    # Override from explicit args (sweep path)
    if carry_beta is not None:
        global CARRY_BETA
        CARRY_BETA = float(carry_beta)
    if leak_lambda is not None:
        global LEAK_LAMBDA
        LEAK_LAMBDA = float(leak_lambda)
    if input_gain is not None:
        global INPUT_GAIN
        INPUT_GAIN = float(input_gain)
    if norm_mode is not None:
        global NORM_MODE
        NORM_MODE = norm_mode

    # Reservoir dynamics (apply_reservoir_norm + reservoir_update) are defined
    # ONCE in section 5 below — no early duplicate shadow definitions.

    # ── 1. Load Epoch 2 checkpoint (robust) ───────────────────────────────────
    ckpt_candidates = [
        Path("/weights/epoch2/quantum_epoch2_master.pt"),
        Path("/weights/epoch2/quantum_epoch_2.pt"),
        Path("/weights/epoch2/quantum_epoch2_master.pt"),
    ]
    ckpt_path = None
    for c in ckpt_candidates:
        if c.exists():
            ckpt_path = c
            break
    if ckpt_path is None:
        raise FileNotFoundError(f"No Epoch 2 master in candidates: {ckpt_candidates}")

    raw = torch.load(str(ckpt_path), map_location="cpu", weights_only=False)
    if isinstance(raw, dict):
        sd = raw.get("model_state_dict") or raw.get("state_dict") or raw.get("model") or raw
    else:
        sd = raw
    sd = {k: v for k, v in sd.items() if isinstance(v, torch.Tensor)}

    report["epoch2_keys"] = len(sd)
    report["epoch2_ckpt"] = str(ckpt_path)
    report["epoch2_ckpt_sha"] = hashlib.md5(ckpt_path.read_bytes()).hexdigest()[:12]

    # ── 2. Build real Epoch 2 wide arm (20 blocks + documented 1536→729 bridge) ─
    # This is the proven construction (see modal_d3_recurrent_loop.py).
    # The adapter is synthetic by design for the 729 coordination contract.
    # It is NOT a trained head from the checkpoint.

    def _build_epoch2_arm(state: dict, dev: torch.device) -> nn.Module:
        class QuantumBlock(nn.Module):
            def __init__(self, hidden_dim: int, layer_idx: int, st: dict):
                super().__init__()
                p = lambda s: st[f"blocks.{layer_idx}.{s}"]
                self.ln1 = nn.LayerNorm(hidden_dim, eps=1e-5)
                self.ln1.weight = nn.Parameter(p("ln1.weight").clone())
                self.ln1.bias = nn.Parameter(p("ln1.bias").clone())
                self.ln2 = nn.LayerNorm(hidden_dim, eps=1e-5)
                self.ln2.weight = nn.Parameter(p("ln2.weight").clone())
                self.ln2.bias = nn.Parameter(p("ln2.bias").clone())
                self.attn_in_proj_weight = nn.Parameter(p("attn.in_proj_weight").clone())
                self.attn_in_proj_bias = nn.Parameter(p("attn.in_proj_bias").clone())
                self.attn_out_proj_weight = nn.Parameter(p("attn.out_proj.weight").clone())
                self.attn_out_proj_bias = nn.Parameter(p("attn.out_proj.bias").clone())
                self.mlp0 = nn.Linear(hidden_dim, 6144, bias=True)
                self.mlp0.weight = nn.Parameter(p("mlp.0.weight").clone())
                self.mlp0.bias = nn.Parameter(p("mlp.0.bias").clone())
                self.mlp2 = nn.Linear(6144, hidden_dim, bias=True)
                self.mlp2.weight = nn.Parameter(p("mlp.2.weight").clone())
                self.mlp2.bias = nn.Parameter(p("mlp.2.bias").clone())
                self.quantum_proj = nn.Linear(hidden_dim, 7, bias=True)
                self.quantum_proj.weight = nn.Parameter(p("quantum_proj.weight").clone())
                self.quantum_proj.bias = nn.Parameter(p("quantum_proj.bias").clone())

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
            """Real 20-block 1536d forward + documented 1536→729 coordination adapter."""
            def __init__(self, st: dict):
                super().__init__()
                self.token_embedding = nn.Embedding.from_pretrained(st["token_embedding.weight"], freeze=True)
                self.position_embedding = nn.Parameter(st["position_embedding.weight"].clone())
                self.blocks = nn.ModuleList([QuantumBlock(1536, i, st) for i in range(20)])
                self.ln_f = nn.LayerNorm(1536, eps=1e-5)
                self.ln_f.weight = nn.Parameter(st["ln_f.weight"].clone())
                self.ln_f.bias = nn.Parameter(st["ln_f.bias"].clone())
                # Fixed-seed bridge init for reproducibility (R.3 formal record;
                # seed parameterizable for 11.8(b) sensitivity).
                torch.manual_seed(BRIDGE_SEED)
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
        arm.to(dev).eval()
        return arm

    arm = _build_epoch2_arm(sd, device)
    report["encoder_mode"] = "epoch2_20block_real"
    report["coord_adapter"] = "documented_1536_to_729"
    report["arm_blocks"] = 20
    report["arm_hidden"] = 1536

    def encode_byte(b: int) -> torch.Tensor:
        """Drive the real Epoch 2 arm with a byte-derived token id."""
        input_ids = torch.full((BATCH_SIZE, 1), int(b) % 50000, dtype=torch.long, device=device)
        with torch.inference_mode():
            coord = arm(input_ids)  # (B, 729)
        return coord

    # ── 4. Load Quantum Mesh ──────────────────────────────────────────────────
    mesh_path = Path("/weights/mesh")
    mesh_files = sorted(mesh_path.glob("*.safetensors")) + sorted(mesh_path.glob("*.pt"))
    assert mesh_files, f"No mesh checkpoint in {mesh_path}: {list(mesh_path.iterdir())}"
    mesh_ckpt = mesh_files[0]

    if mesh_ckpt.suffix == ".safetensors":
        mesh_sd = st.load_file(str(mesh_ckpt))
    else:
        mesh_sd = torch.load(str(mesh_ckpt), map_location=device, weights_only=True)

    # Determine mesh hidden dim from first weight tensor
    mesh_hidden = None
    for k, v in mesh_sd.items():
        if isinstance(v, torch.Tensor) and v.ndim == 2:
            mesh_hidden = v.shape[-1]
            break
    mesh_hidden = mesh_hidden or 729

    report["mesh_keys"]   = len(mesh_sd)
    report["mesh_hidden"] = mesh_hidden

    # Build minimal mesh forward: linear layer from mesh_sd
    # Use the first available weight tensor as the mesh transform
    mesh_weight_key = next((k for k, v in mesh_sd.items()
                            if isinstance(v, torch.Tensor) and v.ndim == 2
                            and v.shape[0] == 729 and v.shape[1] == 729), None)
    if mesh_weight_key:
        mesh_W = mesh_sd[mesh_weight_key].float().to(device)   # [729, 729]
        report["mesh_weight_key"] = mesh_weight_key
    else:
        mesh_W = torch.eye(729, device=device)
        report["mesh_weight_key"] = "IDENTITY_FALLBACK"

    # Measure the operator norm of the mesh transform (spectral norm).
    # This is input to the Jacobian bound in RESERVOIR_SYMBOLIC.wl.
    # Python only measures; the bound formula and hyperbolic region stay in Wolfram.
    w_op_norm = 1.0
    try:
        if isinstance(mesh_W, torch.Tensor) and mesh_W.ndim == 2:
            w_op_norm = float(torch.linalg.matrix_norm(mesh_W.float(), ord=2).item())
    except Exception:
        w_op_norm = 1.0
    report["mesh_w_op_norm"] = w_op_norm

    def mesh_forward(x: torch.Tensor) -> torch.Tensor:
        """x: [B, 729] → [B, 729]"""
        return torch.tanh(x @ mesh_W.T)

    # ── 5. Reservoir functions (SINGLE definition — see note at impl top) ─────
    def apply_reservoir_norm(x: torch.Tensor, mode: str | None = None, target_rms: float = 2.35) -> torch.Tensor:
        m = mode or NORM_MODE
        if m == "unnormalized":
            return x
        elif m == "rms_only":
            rms = torch.sqrt(torch.mean(x ** 2, dim=-1, keepdim=True) + 1e-8)
            return x * (target_rms / (rms + 1e-8))
        else:  # standard_norm (destructive; kept for parity with D3)
            return (x - x.mean(-1, keepdim=True)) / (x.std(-1, keepdim=True) + 1e-8)

    def _telemetry(x: torch.Tensor) -> dict:
        finite = bool(x.isfinite().all().item())
        if finite:
            rms = float(x.pow(2).mean().sqrt().item())
            ent = float(-(x.softmax(-1) * x.softmax(-1).clamp(min=1e-9).log()).sum(-1).mean().item())
        else:
            rms, ent = None, None
        return {"finite": finite, "rms": rms, "entropy": ent}

    def reservoir_update(x_prev: torch.Tensor, mesh_out: torch.Tensor,
                         input_vec: torch.Tensor | None = None,
                         carry_beta: float | None = None,
                         input_gain: float | None = None,
                         leak_lambda: float | None = None) -> torch.Tensor:
        # D3-aligned: driven = mesh + carry*x [+ gain*input]; x_next = (1-leak)*x + leak*driven
        cb = CARRY_BETA if carry_beta is None else float(carry_beta)
        ig = INPUT_GAIN if input_gain is None else float(input_gain)
        ll = LEAK_LAMBDA if leak_lambda is None else float(leak_lambda)
        driven = mesh_out + cb * x_prev
        if input_vec is not None:
            driven = driven + ig * input_vec
        x_next = (1.0 - ll) * x_prev + ll * driven
        return apply_reservoir_norm(x_next)

    def gate_a1_check(steps_telem):
        # Accepts step records ({"telemetry": {...}} — D3/POC shape) or bare
        # telemetry dicts. None-safe: a non-finite step carries rms/entropy=None
        # and must read as FAIL data, never crash the gate itself.
        # Thresholds match D3 exactly.
        tels = [s.get("telemetry", s) for s in steps_telem]
        all_finite = all(t.get("finite", False) for t in tels)
        all_rms_ok = all(
            isinstance(t.get("rms"), (int, float)) and 0.5 <= t["rms"] <= 3.0
            for t in tels
        )
        def _eratio(t):
            e = t.get("entropy")
            return (e / math.log(729)) if isinstance(e, (int, float)) else None
        all_ent_ok = all(
            (_eratio(t) is not None) and (_eratio(t) < 0.90)
            for t in tels
        )
        return {
            "all_finite":              all_finite,
            "all_rms_in_range":        all_rms_ok,
            "all_entropy_below_threshold": all_ent_ok,
        }

    def run_stream(seq: list, label: str) -> tuple[torch.Tensor, list]:
        x = torch.zeros(BATCH_SIZE, 729, device=device)
        recs = []
        for tau, byte in enumerate(seq):
            inp  = encode_byte(byte)
            mesh = mesh_forward(inp)
            x    = reservoir_update(x, mesh, inp)
            if perturb_at is not None and label == perturb_stream and tau == int(perturb_at):
                # A.2-style perturbation (11.5 recovery probes)
                eps = torch.randn_like(x) * (0.15 * float(x.square().mean().sqrt().item()))
                x = x + eps
            recs.append({"tau": tau, "stream": label, "byte": byte, "telemetry": _telemetry(x)})
        return x, recs

    # ── 6. Run both streams ───────────────────────────────────────────────────
    state_A, telem_A = run_stream(STREAM_A, "A")
    state_B, telem_B = run_stream(STREAM_B, "B")

    all_telem = telem_A + telem_B
    gate       = gate_a1_check(all_telem)
    gate_status = ("GATE_A1_NUMERICAL_STABILITY_PASS"
                   if all(gate.values()) else "GATE_A1_NUMERICAL_STABILITY_FAIL")

    # ── 7. B.1 separation ────────────────────────────────────────────────────
    # Re-run step-by-step for per-step separation.
    # NOTE: perturbation must ALSO fire here — this loop recomputes states
    # independently of run_stream, so a run_stream-only perturbation would
    # leave separation (and the recovery metric) untouched.
    xA = torch.zeros(BATCH_SIZE, 729, device=device)
    xB = torch.zeros(BATCH_SIZE, 729, device=device)
    sep_by_step = []
    states_A, states_B = [], []
    for tau_b1, (byte_a, byte_b) in enumerate(zip(STREAM_A, STREAM_B)):
        iA = encode_byte(byte_a); mA = mesh_forward(iA); xA = reservoir_update(xA, mA, iA)
        iB = encode_byte(byte_b); mB = mesh_forward(iB); xB = reservoir_update(xB, mB, iB)
        if perturb_at is not None and tau_b1 == int(perturb_at):
            eps = torch.randn_like(xA) * (0.15 * float(xA.square().mean().sqrt().item()))
            xA = xA + eps
        if COLLECT_STATES:
            states_A.append(xA.detach().cpu().tolist())
            states_B.append(xB.detach().cpu().tolist())
        cos = torch.nn.functional.cosine_similarity(xA.mean(0, keepdim=True),
                                                    xB.mean(0, keepdim=True)).item()
        sep_by_step.append(round(1.0 - cos, 6))

    b1 = {
        "separation_by_step": sep_by_step,
        "final_separation":   sep_by_step[-1],
        "mean_separation":    sum(sep_by_step) / len(sep_by_step),
    }
    if COLLECT_STATES:
        b1["states_A"] = states_A
        b1["states_B"] = states_B

    # ── 8. Fading memory diagnostics ─────────────────────────────────────────
    history = []
    x_mem   = torch.zeros(BATCH_SIZE, 729, device=device)
    probe_seq = [0x55, 0xAA] * (NUM_STEPS * 2)
    for b in probe_seq:
        inp   = encode_byte(b)
        mesh  = mesh_forward(inp)
        x_mem = reservoir_update(x_mem, mesh, inp)
        history.append(x_mem.detach().clone())

    def mc_lag(lag: int) -> float:
        pairs = [(history[i], history[i + lag]) for i in range(len(history) - lag)]
        if not pairs: return 0.0
        xs = torch.stack([p[0].mean(0) for p in pairs])
        ys = torch.stack([p[1].mean(0) for p in pairs])
        xm, ym = xs.mean(0), ys.mean(0)
        num = ((xs - xm) * (ys - ym)).sum()
        den = ((xs - xm).pow(2).sum() * (ys - ym).pow(2).sum()).sqrt() + 1e-8
        return (num / den).item()

    lag1 = mc_lag(1)
    fmd  = {
        "lag1_cosine_mean":       lag1,
        "memory_capacity_lag_1":  mc_lag(1),
        "memory_capacity_lag_2":  mc_lag(2),
        "memory_capacity_lag_3":  mc_lag(3),
        "memory_capacity_lag_4":  mc_lag(4),
    }

    # ── 9. Assemble report ────────────────────────────────────────────────────
    ts     = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_id = f"{ts}_epoch2brain"

    report.update({
        "run_id":       run_id,
        "gpu":          torch.cuda.get_device_name(0) if torch.cuda.is_available() else "cpu",
        "torch":        torch.__version__,
        "reservoir_config": {
            "CARRY_BETA":   CARRY_BETA,
            "INPUT_GAIN":   INPUT_GAIN,
            "LEAK_LAMBDA":  LEAK_LAMBDA,
            "NORM_MODE":    NORM_MODE,
            "NUM_STEPS":    NUM_STEPS,
        },
        "mesh_w_op_norm":  report.get("mesh_w_op_norm", 1.0),
        "steps":             all_telem,
        "gate_a1":           gate,
        "gate_a1_status":    gate_status,
        "b1":                b1,
        "fading_memory_diagnostics": fmd,
        "elapsed_s":         round(time.monotonic() - t_start, 4),
    })

    # ── 10. Write to springboard volume ──────────────────────────────────────
    out_dir = Path(f"/springboard/runs/epoch2_brain/{run_id}")
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "report.json").write_text(json.dumps(report, indent=2))
    VOL_SPRING.commit()

    print(json.dumps({
        "run_id":          run_id,
        "gate_a1_status":  gate_status,
        "final_separation": b1["final_separation"],
        "lag1":            fmd["lag1_cosine_mean"],
        "encoder_mode":    report.get("encoder_mode"),
        "coord_adapter":   report.get("coord_adapter"),
        "elapsed_s":       report["elapsed_s"],
    }, indent=2))
    return report


@app.function(
    image=CPU_IMAGE,
    cpu=4.0,
    memory=16384,
    timeout=900,
    max_containers=10,
    volumes={
        "/weights/epoch2": VOL_EPOCH2,
        "/weights/mesh":   VOL_MESH,
        "/weights/trees":  VOL_TREES,
        "/springboard":    VOL_SPRING,
    },
)
def run_epoch2_brain(carry_beta: float | None = None,
                     leak_lambda: float | None = None,
                     input_gain: float | None = None,
                     norm_mode: str | None = None,
                     bridge_seed: int | None = None):
    """Modal entry. Params via function args for sweep compatibility (no sidecar).

    Thin wrapper over _epoch2_brain_impl: the impl is callable in-process
    from other containers (CPU sweeps) without an RPC back to Modal.

    Higher math (pole, spectral radius bounds, MC theory) is in RESERVOIR_SYMBOLIC.wl.
    """
    return _epoch2_brain_impl(carry_beta=carry_beta,
                               leak_lambda=leak_lambda,
                               input_gain=input_gain,
                               norm_mode=norm_mode,
                               bridge_seed=bridge_seed)


def run_b1_probe_with_explicit_params(carry_beta=None, input_gain=None, leak_lambda=None,
                                      norm_mode=None, injection_point=None, run_id=None,
                                      bridge_seed=None):
    """
    Sweep-compatible entry point.
    Sets params from args (bypasses sidecar) and runs the probe.
    Returns the report dict.
    """
    # Calls the plain impl in-process inside the sweep container (no RPC back
    # to Modal; the installed Modal Function proxy exposes no .fn attribute).
    return _epoch2_brain_impl(
        carry_beta=carry_beta,
        leak_lambda=leak_lambda,
        input_gain=input_gain,
        norm_mode=norm_mode,
        bridge_seed=bridge_seed,
    )


def run_probe_stress(carry_beta=None, input_gain=None, leak_lambda=None,
                     norm_mode=None, num_steps=None, perturb_at=None,
                     perturb_stream=None, bridge_seed=42,
                     collect_states=None):
    """11.5 stress entry: long horizon + A.2-style perturbation (in-process, no RPC).
    collect_states=True records the per-step 729-d B.1 states in the report
    (11.8(c) task-floor probes)."""
    return _epoch2_brain_impl(
        carry_beta=carry_beta,
        leak_lambda=leak_lambda,
        input_gain=input_gain,
        norm_mode=norm_mode,
        bridge_seed=bridge_seed,
        num_steps=num_steps,
        perturb_at=perturb_at,
        perturb_stream=perturb_stream,
        collect_states=collect_states,
    )


@app.local_entrypoint()
def main():
    run_epoch2_brain.remote()