"""
EEG → Audio JEPA Bridge

Maps EEG band features from eeg_monitor.py into the Audio JEPA clean model
(checkpoint_clean.pt) and returns the model's rhythm/prosody/emotion vectors
alongside the standard token and predicted-mel outputs.

How the mapping works
─────────────────────
EEG band     | JEPA model layer
─────────────────────────────────────────────────────────
delta (0.5-4)│ "slow" rhythm carrier  → rhythm (16 dims)
theta (4-8)  │ working-memory pacing  → prosody (32 dims)
alpha (8-12) │ idle/relaxation tone   → emotion (8 dims)
beta (12-30) │ active attention       → phonemes (44 dims)
gamma (30-50)│ binding/fast process   → acoustics (80 dims)
─────────────────────────────────────────────────────────

The bridge converts EEG features into a synthetic audio waveform
using the existing equalizer-bank sonification approach, then runs
the full Audio JEPA inference pipeline, and also directly maps the
band powers and feature scalars to each JEPA "folder" output for
comparison.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Dict, Optional

import numpy as np
import torch

# ── Allow importing clean model from the package ──────────────────────────────
_HERE = Path(__file__).parent
sys.path.insert(0, str(_HERE / "model_artifacts" / "audio_jepa_clean"))
from model import load_clean_model, waveform_to_mel   # type: ignore[import]

# ── Allow importing eeg_monitor from this package ────────────────────────────
from eeg_monitor import compute_eeg_features, BANDS


# ── Default paths ─────────────────────────────────────────────────────────────
DEFAULT_CHECKPOINT = _HERE / "model_artifacts" / "audio_jepa_clean" / "checkpoint_clean.pt"
MEL_SR   = 16000
MEL_HOP  = 256


# ─────────────────────────────────────────────────────────────────────────────
# Part 1: EEG → equalizer waveform
# ─────────────────────────────────────────────────────────────────────────────

def eeg_to_equalizer_waveform(
    eeg: np.ndarray,
    fs: float = 250.0,
    output_sr: int = MEL_SR,
    duration_sec: float = 4.0,
) -> tuple[np.ndarray, Dict[str, float]]:
    """
    Convert a multi-channel EEG array [channels, samples] into a 16 kHz
    audio waveform using the 128+1 equalizer-bank sonification approach.

    Each of the 128 sine-string carriers is amplitude-modulated by the
    corresponding EEG band channel envelope, so the model "hears" the
    EEG rhythm as a frequency-coded string ensemble.

    Returns
    -------
    waveform : float32 array [output_sr * duration_sec]
    features : EEG feature dict from compute_eeg_features
    """
    eeg = np.asarray(eeg, dtype=np.float64)
    if eeg.ndim == 1:
        eeg = eeg[np.newaxis, :]

    # Average across EEG channels → single signal
    mean_signal = eeg.mean(axis=0)
    features = compute_eeg_features(mean_signal, fs=fs)

    # ── Build 128+1 bank from the mean signal ──────────────────────────────
    # Use STFT to get 128 log-frequency envelope channels + 1 RMS reference
    N_FFT   = 512
    HOP     = max(1, len(mean_signal) // 256)
    window  = np.hanning(N_FFT)

    # STFT
    n_frames = (len(mean_signal) - N_FFT) // HOP + 1
    stft_mag = np.zeros((N_FFT // 2 + 1, n_frames))
    for i in range(n_frames):
        frame = mean_signal[i * HOP : i * HOP + N_FFT]
        if len(frame) < N_FFT:
            frame = np.pad(frame, (0, N_FFT - len(frame)))
        stft_mag[:, i] = np.abs(np.fft.rfft(frame * window))

    # Map 257 STFT bins → 128 log-spaced frequency channels
    n_ch = 128
    bin_lo = np.logspace(np.log10(1), np.log10(stft_mag.shape[0] - 1), n_ch + 1)
    channels = np.zeros((n_ch, n_frames))
    for k in range(n_ch):
        lo = int(bin_lo[k])
        hi = max(lo + 1, int(bin_lo[k + 1]))
        channels[k] = stft_mag[lo:hi].mean(axis=0)

    # Normalise each channel to [-1, 1]
    for k in range(n_ch):
        mx = np.abs(channels[k]).max()
        if mx > 1e-8:
            channels[k] /= mx

    # Reference channel: RMS across all STFT bins
    rms = np.sqrt((stft_mag ** 2).mean(axis=0))
    rms_max = rms.max()
    if rms_max > 1e-8:
        rms /= rms_max

    bank = np.vstack([channels, rms[np.newaxis, :]])  # [129, frames]

    # ── Sonify: 128 sine strings amplitude-modulated by channel envelopes ──
    n_out = int(output_sr * duration_sec)
    t = np.linspace(0, duration_sec, n_out, endpoint=False)
    # 128 carrier frequencies spanning 55 Hz – 7040 Hz (guitar-to-soprano range)
    freqs = np.geomspace(55.0, 7040.0, n_ch)

    waveform = np.zeros(n_out, dtype=np.float32)
    for k in range(n_ch):
        # Interpolate channel envelope to output length
        env = np.interp(
            np.linspace(0, 1, n_out),
            np.linspace(0, 1, n_frames),
            channels[k],
        ).astype(np.float32)
        # Reference (channel 128) as overall gain
        ref_env = np.interp(
            np.linspace(0, 1, n_out),
            np.linspace(0, 1, n_frames),
            rms,
        ).astype(np.float32)
        carrier = np.sin(2 * np.pi * freqs[k] * t).astype(np.float32)
        waveform += env * carrier * (0.5 + 0.5 * ref_env) / n_ch

    # Clip to safe audio range
    mx = np.abs(waveform).max()
    if mx > 1e-8:
        waveform = (waveform / mx * 0.85).astype(np.float32)

    return waveform, features


# ─────────────────────────────────────────────────────────────────────────────
# Part 2: Band features → JEPA speech-folder vectors (direct mapping)
# ─────────────────────────────────────────────────────────────────────────────

def features_to_folder_vectors(features: Dict[str, float]) -> Dict[str, np.ndarray]:
    """
    Directly map EEG scalar features to the JEPA speech-folder dimensions.
    This is a conceptual mapping – not the model's actual forward pass.

    rhythm  (16 dims) ← delta, theta band powers + derived rhythm features
    prosody (32 dims) ← theta, alpha, TBR, sample/spectral entropy
    emotion (8 dims)  ← alpha, beta, shannon entropy, TBR extremes
    """
    d = features.get("band_delta", 0.0)
    t = features.get("band_theta", 0.0)
    a = features.get("band_alpha", 0.0)
    b = features.get("band_beta",  0.0)
    g = features.get("band_gamma", 0.0)
    sh = features.get("shannon_entropy",  1.5) / 6.0   # normalise roughly
    sp = features.get("spectral_entropy", 2.0) / 6.0
    se = features.get("sample_entropy",   0.5)
    tbr = min(features.get("theta_beta_ratio", 1.0), 10.0) / 10.0
    apf = (features.get("alpha_peak_freq", 10.0) - 8.0) / 4.0  # 0-1 within 8-12 Hz

    # rhythm: 16-element vector capturing slow-wave and rhythm features
    rhythm = np.array([
        d, t, d + t, abs(d - t),
        d * 2, t * 2, (d + t) / 2, tbr,
        np.sin(d * np.pi), np.cos(t * np.pi),
        np.sin(tbr * np.pi), d ** 2,
        t ** 2, d * t, np.sqrt(d + 1e-8), np.sqrt(t + 1e-8),
    ], dtype=np.float32)

    # prosody: 32-element vector capturing pacing and intonation features
    prosody_base = [a, b, a + b, abs(a - b), a * b,
                    tbr, apf, sh, sp, se,
                    t, d, t + a, b + g,
                    np.sin(a * np.pi), np.cos(b * np.pi),
                    sh * tbr, sp * apf,
                    a ** 2, b ** 2, t * b, d * a,
                    np.sqrt(a + 1e-8), np.sqrt(b + 1e-8),
                    sh * a, sp * b, se * t, tbr * a,
                    apf * b, g, g * a, g * b]
    prosody = np.array(prosody_base[:32], dtype=np.float32)

    # emotion: 8-element vector capturing arousal/valence proxies
    emotion = np.array([
        a, sh, tbr, apf,
        a - b, a + b, sh * a, tbr * apf,
    ], dtype=np.float32)

    return {
        "rhythm":  rhythm,   # [16]
        "prosody": prosody,  # [32]
        "emotion": emotion,  # [8]
    }


# ─────────────────────────────────────────────────────────────────────────────
# Part 3: Full bridge run
# ─────────────────────────────────────────────────────────────────────────────

def run_eeg_jepa_bridge(
    eeg: np.ndarray,
    fs: float = 250.0,
    checkpoint: str | Path = DEFAULT_CHECKPOINT,
    device: str = "cpu",
    duration_sec: float = 4.0,
) -> Dict:
    """
    Full pipeline:
        EEG array → equalizer waveform → Audio JEPA → tokens/predicted_mel
                  → EEG features → folder vectors (rhythm/prosody/emotion)

    Parameters
    ----------
    eeg         : [channels, samples] EEG array
    fs          : EEG sampling rate (Hz)
    checkpoint  : path to checkpoint_clean.pt
    device      : 'cpu' or 'cuda'
    duration_sec: length of synthesised waveform fed to the model

    Returns
    -------
    dict with keys:
        eeg_features, folder_vectors,
        tokens_shape, tokens_mean, tokens_std,
        predicted_mel_shape, predicted_mel_mean, predicted_mel_std,
        bridge_waveform_std, collapse_flag
    """
    checkpoint = Path(checkpoint)
    if not checkpoint.exists():
        raise FileNotFoundError(f"Checkpoint not found: {checkpoint}")

    # Step 1: EEG → waveform + features
    t0 = time.time()
    waveform, features = eeg_to_equalizer_waveform(
        eeg, fs=fs, output_sr=MEL_SR, duration_sec=duration_sec
    )

    # Step 2: folder vectors from EEG features
    folder_vecs = features_to_folder_vectors(features)

    # Step 3: Audio JEPA forward pass
    model = load_clean_model(str(checkpoint), device)

    wav_tensor = torch.from_numpy(waveform).unsqueeze(0).to(device)  # [1, T]
    with torch.no_grad():
        out = model(wav_tensor)

    tokens     = out["tokens"].cpu().numpy()          # [1, 128, 80]
    pred_mel   = out["predicted_mel"].cpu().numpy()   # [1, T_mel, 80]

    tok_std  = float(tokens.std())
    collapse = tok_std < 0.05

    result = {
        "wall_time_s":          round(time.time() - t0, 3),
        "eeg_features":         {k: round(float(v), 6) for k, v in features.items()},
        "folder_vectors": {
            "rhythm":  folder_vecs["rhythm"].tolist(),
            "prosody": folder_vecs["prosody"].tolist(),
            "emotion": folder_vecs["emotion"].tolist(),
        },
        "tokens_shape":          list(tokens.shape),
        "tokens_mean":           round(float(tokens.mean()), 6),
        "tokens_std":            round(tok_std, 6),
        "predicted_mel_shape":   list(pred_mel.shape),
        "predicted_mel_mean":    round(float(pred_mel.mean()), 6),
        "predicted_mel_std":     round(float(pred_mel.std()), 6),
        "bridge_waveform_std":   round(float(waveform.std()), 6),
        "collapse_flag":         collapse,
        "checkpoint_path":       str(checkpoint),
        "device":                device,
    }
    return result, tokens, pred_mel, waveform, folder_vecs


# ─────────────────────────────────────────────────────────────────────────────
# CLI test
# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="EEG → Audio JEPA bridge (headless)")
    parser.add_argument("--eeg",        type=str,   default=None,
                        help="Path to .npy EEG array [channels, samples]")
    parser.add_argument("--fs",         type=float, default=250.0,
                        help="EEG sampling rate Hz (default 250)")
    parser.add_argument("--checkpoint", type=str,
                        default=str(DEFAULT_CHECKPOINT),
                        help="Path to checkpoint_clean.pt")
    parser.add_argument("--device",     type=str,   default="cpu")
    parser.add_argument("--duration",   type=float, default=4.0,
                        help="Duration of synthesised audio waveform (s)")
    args = parser.parse_args()

    if args.eeg:
        from eeg_monitor import load_eeg_array
        print(f"Loading EEG from {args.eeg}")
        eeg_data = load_eeg_array(args.eeg)
    else:
        # Synthetic 8-channel alpha + theta test signal
        print("No EEG file given — using synthetic 8-channel, 4-second signal")
        rng = np.random.default_rng(7)
        fs  = 250.0
        t   = np.linspace(0, 4, int(4 * fs))
        eeg_data = np.stack([
            np.sin(2 * np.pi * 10.0 * t)           # alpha 10 Hz
            + 0.5 * np.sin(2 * np.pi * 6.0 * t)    # theta 6 Hz
            + 0.1 * rng.standard_normal(len(t))
            for _ in range(8)
        ])

    result, tokens, pred_mel, waveform, folder_vecs = run_eeg_jepa_bridge(
        eeg_data,
        fs=args.fs,
        checkpoint=args.checkpoint,
        device=args.device,
        duration_sec=args.duration,
    )

    print("\n── EEG → Audio JEPA bridge result ──")
    print(json.dumps(result, indent=2))
    print(f"\nRhythm  [16]: {np.round(folder_vecs['rhythm'], 3)}")
    print(f"Prosody [32]: {np.round(folder_vecs['prosody'], 3)}")
    print(f"Emotion  [8]: {np.round(folder_vecs['emotion'], 3)}")
    print(f"\nTokens shape:   {tokens.shape}")
    print(f"Pred-mel shape: {pred_mel.shape}")
    print(f"\nCollapse: {result['collapse_flag']}")
    print(f"Wall time: {result['wall_time_s']} s")
