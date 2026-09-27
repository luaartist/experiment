#!/usr/bin/env python3
"""
POC-2: TPH forward (model-001.safetensors from 156_epoch2 volume).

Technical:
- Loads TPHForCausalLM from safetensors.
- Uses last hidden state (or folder_layers output) projected to 729 via small Linear (std=0.02).
- Same reservoir, Gate A.1, B.1, fading memory as other POCs.
- Params via explicit function args.

Higher math in RESERVOIR_SYMBOLIC.wl (Wolfram). No advanced math in Python.
Only technical wording.
"""

import json
import time
import hashlib
from datetime import datetime, timezone
from pathlib import Path

import modal

app = modal.App("poc-tph-forward")

VOL_WEIGHTS = modal.Volume.from_name("156_epoch2")
VOL_MESH = modal.Volume.from_name("Quantum_Mesh")
VOL_SPRING = modal.Volume.from_name("Quantum_PT")

IMAGE = (
    modal.Image.debian_slim(python_version="3.11")
    .pip_install("torch==2.4.1", "safetensors", "numpy")
)

# Defaults (overridable via args)
CARRY_BETA = 0.35
INPUT_GAIN = 0.60
LEAK_LAMBDA = 0.35
NORM_MODE = "rms_only"
TARGET_RMS = 2.35
NUM_STEPS = 10
BATCH_SIZE = 4

# 11.8(c) task-floor probes set this via run_probe_stress(collect_states=True):
# the B.1 loop then records the per-step 729-d states in the report.
COLLECT_STATES = False

STREAM_A = [0x55, 0xAA] * (NUM_STEPS // 2)
STREAM_B = [0x55, 0xAA, 0xFF, 0x00] * (NUM_STEPS // 4)


def _load_tph(state_path: Path):
    import torch
    from safetensors.torch import load_file
    import sys
    sys.path.insert(0, str(state_path.parent))
    from configuration_tph import TPHConfig
    from modeling_tph import TPHForCausalLM

    state = load_file(str(state_path))
    vocab, hidden = state["token_embedding.weight"].shape
    layers = {int(k.split(".")[1]) for k in state if k.startswith("folder_layers.") and k.split(".")[1].isdigit()}
    num_layers = max(layers) + 1 if layers else 0
    pos_len = state["position_embedding.weight"].shape[0]

    cfg = TPHConfig(vocab_size=vocab, hidden_dim=hidden, max_position_embeddings=pos_len, num_folder_layers=num_layers)
    model = TPHForCausalLM(cfg)
    model.load_state_dict(state, strict=False, assign=True)
    model.eval()
    return model, hidden


def _poc_tph_impl(carry_beta: float | None = None,
                  leak_lambda: float | None = None,
                  input_gain: float | None = None,
                  norm_mode: str | None = None,
                  num_steps: int | None = None,
                  perturb_at: int | None = None,
                  perturb_stream: str | None = None,
                  collect_states: bool | None = None):
    import torch
    import torch.nn as nn
    from safetensors.torch import load_file
    from pathlib import Path

    device = torch.device("cpu")
    if carry_beta is not None: global CARRY_BETA; CARRY_BETA = float(carry_beta)
    if leak_lambda is not None: global LEAK_LAMBDA; LEAK_LAMBDA = float(leak_lambda)
    if input_gain is not None: global INPUT_GAIN; INPUT_GAIN = float(input_gain)
    if norm_mode is not None: global NORM_MODE; NORM_MODE = norm_mode

    # 11.5 long-horizon override: rebuild the streams from the new length.
    global NUM_STEPS, STREAM_A, STREAM_B
    if num_steps is not None:
        NUM_STEPS = int(num_steps)
        STREAM_A = [0x55, 0xAA] * (NUM_STEPS // 2)
        STREAM_B = [0x55, 0xAA, 0xFF, 0x00] * (NUM_STEPS // 4)

    global COLLECT_STATES
    if collect_states is not None:
        COLLECT_STATES = bool(collect_states)

    t0 = time.monotonic()
    report = {}

    # Load TPH
    ckpt = Path("/weights/model-001.safetensors")
    assert ckpt.exists(), f"Missing TPH checkpoint: {ckpt}"
    tph_model, hidden = _load_tph(ckpt)
    tph_model.to(device).eval()
    report["tph_hidden"] = hidden
    report["tph_keys"] = len(tph_model.state_dict())

    # 729 bridge (documented, small init; fixed seed for reproducibility — R.3)
    torch.manual_seed(42)
    proj = nn.Linear(hidden, 729, bias=False).to(device)
    torch.nn.init.normal_(proj.weight, 0.0, 0.02)
    proj.eval()

    def encode_byte(b: int) -> torch.Tensor:
        # Minimal drive: use token id as input to TPH, take last hidden, project
        ids = torch.full((BATCH_SIZE, 1), int(b) % 50000, dtype=torch.long, device=device)
        with torch.inference_mode():
            # The 156_epoch2 modeling_tph.py exposes token_embedding /
            # position_embedding / folder_layers directly on TPHForCausalLM
            # (no inner .model); support both layouts.
            core = getattr(tph_model, "model", tph_model)
            x = core.token_embedding(ids) + core.position_embedding[:1]
            for layer in core.folder_layers:
                x = layer(x)
            h = x[:, -1, :]
            return proj(h)

    # Minimal mesh (identity for POC fairness)
    def mesh_forward(x: torch.Tensor) -> torch.Tensor:
        return torch.tanh(x)

    # Mesh operator norm (for Jacobian bound in RESERVOIR_SYMBOLIC.wl).
    # This POC uses a parameter-free tanh; local gain ~1. Report 1.0.
    # Real arms (Epoch2 mesh_W etc.) will report the measured spectral norm of their drive matrix.
    mesh_w_op_norm = 1.0
    report["mesh_w_op_norm"] = mesh_w_op_norm

    def apply_reservoir_norm(x: torch.Tensor, mode: str | None = None,
                             target_rms: float = 2.35) -> torch.Tensor:
        # D3-aligned norm modes: rms_only / standard_norm / unnormalized.
        m = mode or NORM_MODE
        if m == "unnormalized":
            return x
        elif m == "rms_only":
            rms = torch.sqrt(torch.mean(x ** 2, dim=-1, keepdim=True) + 1e-8)
            return x * (target_rms / (rms + 1e-8))
        else:  # standard_norm (destructive; kept for parity with D3)
            return (x - x.mean(-1, keepdim=True)) / (x.std(-1, keepdim=True) + 1e-8)

    def _telemetry(x: torch.Tensor) -> dict:
        # None-safe: non-finite steps carry rms/entropy=None so the gate reads FAIL data.
        finite = bool(x.isfinite().all().item())
        if finite:
            rms = float(x.pow(2).mean().sqrt().item())
            ent = float(-(x.softmax(-1) * x.softmax(-1).clamp(min=1e-9).log()).sum(-1).mean().item())
        else:
            rms, ent = None, None
        return {"finite": finite, "rms": rms, "entropy": ent}

    def reservoir_update(x_prev, mesh_out, inp=None,
                         carry_beta=None, input_gain=None, leak_lambda=None):
        # D3-aligned: driven = mesh + carry*x [+ gain*input]; x_next = (1-leak)*x + leak*driven
        cb = CARRY_BETA if carry_beta is None else float(carry_beta)
        ig = INPUT_GAIN if input_gain is None else float(input_gain)
        ll = LEAK_LAMBDA if leak_lambda is None else float(leak_lambda)
        driven = mesh_out + cb * x_prev
        if inp is not None:
            driven = driven + ig * inp
        x_next = (1.0 - ll) * x_prev + ll * driven
        return apply_reservoir_norm(x_next)

    def run_stream(seq, label):
        x = torch.zeros(BATCH_SIZE, 729, device=device)
        telem = []
        for tau, b in enumerate(seq):
            inp = encode_byte(b)
            m = mesh_forward(inp)
            x = reservoir_update(x, m, inp)
            if perturb_at is not None and label == perturb_stream and tau == int(perturb_at):
                # A.2-style perturbation (11.5 recovery probes)
                eps = torch.randn_like(x) * (0.15 * float(x.square().mean().sqrt().item()))
                x = x + eps
            t = _telemetry(x)
            telem.append({
                "tau": tau, "stream": label, "byte": b, "telemetry": t,
            })
        return x, telem

    # Streams
    _, telem_a = run_stream(STREAM_A, "A")
    _, telem_b = run_stream(STREAM_B, "B")
    all_telem = telem_a + telem_b

    def gate_check(telem):
        # None-safe Gate A.1 (thresholds match D3 exactly): a non-finite step
        # carries rms/entropy=None and must read as FAIL, never crash the gate.
        # Entropy ceiling is the ratio over log-vocab (729).
        def _ent_ok(s):
            e = s["telemetry"].get("entropy")
            return isinstance(e, (int, float)) and (e / __import__("math").log(729)) < 0.90
        def _rms_ok(s):
            r = s["telemetry"].get("rms")
            return isinstance(r, (int, float)) and 0.5 <= r <= 3.0
        return {
            "all_finite": all(s["telemetry"].get("finite", False) for s in telem),
            "all_rms_in_range": all(_rms_ok(s) for s in telem),
            "all_entropy_below_threshold": all(_ent_ok(s) for s in telem),
        }

    gate = gate_check(all_telem)
    gate_status = "GATE_A1_NUMERICAL_STABILITY_PASS" if all(gate.values()) else "GATE_A1_NUMERICAL_STABILITY_FAIL"

    # B.1 separation (simple).
    # NOTE: perturbation must ALSO fire here — this loop recomputes states
    # independently of run_stream, so a run_stream-only perturbation would
    # leave separation (and the recovery metric) untouched.
    xA = torch.zeros(BATCH_SIZE, 729, device=device)
    xB = torch.zeros(BATCH_SIZE, 729, device=device)
    seps = []
    states_A, states_B = [], []
    for tau_b1, (ba, bb) in enumerate(zip(STREAM_A, STREAM_B)):
        ia = encode_byte(ba); ma = mesh_forward(ia); xA = reservoir_update(xA, ma, ia)
        ib = encode_byte(bb); mb = mesh_forward(ib); xB = reservoir_update(xB, mb, ib)
        if perturb_at is not None and tau_b1 == int(perturb_at):
            eps = torch.randn_like(xA) * (0.15 * float(xA.square().mean().sqrt().item()))
            xA = xA + eps
        if COLLECT_STATES:
            states_A.append(xA.detach().cpu().tolist())
            states_B.append(xB.detach().cpu().tolist())
        cos = torch.nn.functional.cosine_similarity(xA.mean(0, keepdim=True), xB.mean(0, keepdim=True)).item()
        seps.append(round(1.0 - cos, 6))

    b1 = {"separation_by_step": seps, "final_separation": seps[-1], "mean_separation": sum(seps)/len(seps)}
    if COLLECT_STATES:
        b1["states_A"] = states_A
        b1["states_B"] = states_B

    # Fading memory (lag)
    hist = []
    xm = torch.zeros(BATCH_SIZE, 729, device=device)
    for b in [0x55, 0xAA] * (NUM_STEPS * 2):
        i = encode_byte(b); m = mesh_forward(i); xm = reservoir_update(xm, m, i)
        hist.append(xm.detach().clone())

    def mc(lag):
        if len(hist) <= lag: return 0.0
        xs = torch.stack([h.mean(0) for h in hist[:-lag]])
        ys = torch.stack([h.mean(0) for h in hist[lag:]])
        xm_, ym_ = xs.mean(0), ys.mean(0)
        num = ((xs - xm_) * (ys - ym_)).sum()
        den = ((xs - xm_).pow(2).sum() * (ys - ym_).pow(2).sum()).sqrt() + 1e-8
        return float((num / den).item())

    fmd = {
        "lag1_cosine_mean": mc(1),
        "memory_capacity_lag_1": mc(1),
        "memory_capacity_lag_2": mc(2),
        "memory_capacity_lag_3": mc(3),
        "memory_capacity_lag_4": mc(4),
    }

    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    rid = f"{ts}_poc_tph"
    report.update({
        "run_id": rid,
        "gpu": "cpu",
        "torch": torch.__version__,
        "steps": all_telem,
        "gate_a1": gate,
        "reservoir_config": {"CARRY_BETA": CARRY_BETA, "INPUT_GAIN": INPUT_GAIN, "LEAK_LAMBDA": LEAK_LAMBDA, "NORM_MODE": NORM_MODE, "NUM_STEPS": NUM_STEPS},
        "gate_a1_status": gate_status,
        "b1": b1,
        "fading_memory_diagnostics": fmd,
        "elapsed_s": round(time.monotonic() - t0, 4),
    })

    out = Path(f"/springboard/runs/poc_tph/{rid}")
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(report, indent=2))
    VOL_SPRING.commit()

    print(json.dumps({"run_id": rid, "gate_a1_status": gate_status, "final_separation": b1["final_separation"], "lag1": fmd["lag1_cosine_mean"]}, indent=2))
    return report


@app.function(
    image=IMAGE,
    cpu=2.0,
    memory=8192,
    timeout=600,
    volumes={
        "/weights": VOL_WEIGHTS,
        "/mesh": VOL_MESH,
        "/springboard": VOL_SPRING,
    },
)
def run_poc_tph(carry_beta: float | None = None,
                leak_lambda: float | None = None,
                input_gain: float | None = None,
                norm_mode: str | None = None):
    """Modal entry. Thin wrapper over _poc_tph_impl (in-process callable from sweep containers)."""
    return _poc_tph_impl(carry_beta=carry_beta, leak_lambda=leak_lambda,
                         input_gain=input_gain, norm_mode=norm_mode)


def run_b1_probe_with_explicit_params(carry_beta=None, input_gain=None, leak_lambda=None,
                                       norm_mode=None, injection_point=None, run_id=None):
    # injection_point/run_id accepted for sweep-driver parity; TPH arm is mesh_direct + container run_id.
    # Calls the plain impl in-process inside the sweep container (no RPC back to Modal).
    return _poc_tph_impl(carry_beta=carry_beta, leak_lambda=leak_lambda,
                         input_gain=input_gain, norm_mode=norm_mode)


def run_probe_stress(carry_beta=None, input_gain=None, leak_lambda=None,
                     norm_mode=None, num_steps=None, perturb_at=None, perturb_stream=None,
                     collect_states=None):
    """11.5 stress entry: long horizon + A.2-style perturbation (in-process, no RPC).
    collect_states=True records the per-step 729-d B.1 states in the report
    (11.8(c) task-floor probes)."""
    return _poc_tph_impl(carry_beta=carry_beta, leak_lambda=leak_lambda,
                         input_gain=input_gain, norm_mode=norm_mode,
                         num_steps=num_steps, perturb_at=perturb_at,
                         perturb_stream=perturb_stream,
                         collect_states=collect_states)


@app.local_entrypoint()
def main():
    run_poc_tph.remote()
