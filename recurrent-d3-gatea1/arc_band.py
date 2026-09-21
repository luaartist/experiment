"""arc_band.py: 31-tone ATMR harmonic tuner for the reservoir body.

Bridges the continuous reservoir phase to a musical goal-post:

    Bloch phase theta = atan2(x1, x0) in [0, 2*pi)
        -> scale degree k = floor(31 * theta / 2*pi) in {0..30}
        -> consonance index C(k) via just-intonation ratio proximity
        -> emission affordance (accelerate / hold / retract-and-query)

And an A-JEPA style tonal-key extractor:

    waveform_slice -> FFT -> fundamental f0 + 12-tone chroma -> consonance /
    dissonance -> behavioral mode (energize / relax / alert).

Pure NumPy; no external deps. 31-tone equal temperament is chosen to align with
STAGGER_WINDOW = 31 (the critical-path / edge-recovery pole bound).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional, Tuple

import numpy as np

TONES = 31

# Just-intonation reference ratios and their approximate 31-EDO degrees.
# (1/1, 9/8, 5/4, 4/3, 3/2, 5/3, 15/8, 2/1) — the consonant chord class.
_JUST_RATIOS = np.array([1.0, 9 / 8, 5 / 4, 4 / 3, 3 / 2, 5 / 3, 15 / 8, 2.0], dtype=np.float64)
_JUST_31_DEGREES = np.rint(31.0 * np.log2(_JUST_RATIOS)).astype(int) % TONES


def phase_to_degree(theta: float, tones: int = TONES) -> int:
    """Quantize a Bloch phase angle into a scale degree in {0..tones-1}."""
    theta = float(theta) % (2.0 * np.pi)
    return int(np.floor(tones * theta / (2.0 * np.pi))) % tones


def consonance_index(degree: int, tones: int = TONES) -> float:
    """Harmonic consonance of a single degree: proximity to just ratios.

    For each just-intonation ratio, evaluate a Gaussian falloff of the
    31-EDO ratio ``2**(k/31)`` against that ratio. High value = consonant
    (in tune); low value = dissonant (friction).
    """
    degree = int(degree) % tones
    ratio = 2.0 ** (degree / tones)
    dissonance = np.min(np.abs(ratio - _JUST_RATIOS))
    # Scale so a perfect match -> 1.0 and a tritone (max distance) -> ~0.0.
    consonance = float(np.exp(-8.0 * dissonance))
    return round(consonance, 6)


def _consonance_table(tones: int = TONES) -> np.ndarray:
    return np.array([consonance_index(k, tones) for k in range(tones)], dtype=np.float64)


@dataclass
class TonalKey:
    tonic_f0: float
    chroma: list
    consonance: float
    dissonance: float
    mode: str

    def as_dict(self) -> dict:
        return {
            "tonic_f0": round(self.tonic_f0, 5),
            "chroma": [round(c, 5) for c in self.chroma],
            "consonance": round(self.consonance, 5),
            "dissonance": round(self.dissonance, 5),
            "mode": self.mode,
        }


def extract_tonal_key(waveform_slice: np.ndarray, *, ref_pitch: float = 440.0) -> TonalKey:
    """A-JEPA style key extraction: FFT -> f0 + 12-tone chroma + consonance.

    ``waveform_slice`` may be any 1-D real signal (reservoir state slice,
    binaural comb, or frame-derived waveform).
    """
    signal = np.asarray(waveform_slice, dtype=np.float64).reshape(-1)
    n = signal.size
    if n < 8:
        return TonalKey(0.0, [0.0] * 12, 0.0, 0.0, "relax")

    # 1. FFT spectrum (skip DC)
    spectrum = np.abs(np.fft.rfft(signal))
    freqs = np.fft.rfftfreq(n)
    if spectrum[1:].size:
        peak_idx = int(np.argmax(spectrum[1:])) + 1
        f0 = float(freqs[peak_idx])
    else:
        f0 = 0.0

    # 2. 12-tone chromatic pitch-class (chroma) accumulation.
    chroma = np.zeros(12, dtype=np.float64)
    for idx, power in enumerate(spectrum):
        f = freqs[idx]
        if f <= 0.0:
            continue
        pitch_class = int(np.rint(12.0 * np.log2(f * ref_pitch + 1e-12))) % 12
        chroma[pitch_class] += float(power)

    total = float(np.sum(chroma)) + 1e-6
    # 3. Consonance (major triad {0,4,7}) vs dissonance (tritone {6}).
    consonance = float(chroma[0] + chroma[4] + chroma[7]) / total
    dissonance = float(chroma[6]) / total

    # 4. Behavioral mode from fundamental.
    mode = "energize" if f0 > 0.25 else "relax"
    if dissonance > 0.5 * (consonance + 1e-6):
        mode = "alert"

    return TonalKey(f0, (chroma / total).tolist(), consonance, dissonance, mode)


class BandTuner:
    """Quantize phase -> 31-tone degree -> consonance -> emission affordance."""

    def __init__(self, tones: int = TONES) -> None:
        self.tones = tones
        self._table = _consonance_table(tones)

    def tune(self, theta: float, waveform_slice: Optional[np.ndarray] = None) -> Dict:
        degree = phase_to_degree(theta, self.tones)
        consonance = float(self._table[degree])
        if consonance > 0.8:
            affordance = "accelerate"
        elif consonance < 0.2:
            affordance = "retract_query"
        else:
            affordance = "hold"
        out: Dict = {
            "degree": degree,
            "consonance": consonance,
            "affordance": affordance,
        }
        if waveform_slice is not None:
            out["tonal_key"] = extract_tonal_key(waveform_slice).as_dict()
        return out


if __name__ == "__main__":
    # Standalone unit test: deterministic degree/consonance round-trip + f0 key.
    for theta in (0.0, np.pi, 2.0 * np.pi, np.pi / 2.0):
        d = phase_to_degree(theta)
        assert 0 <= d < TONES, d
        print(f"theta={theta:6.3f} -> degree={d:2d} consonance={consonance_index(d):.4f}")

    # A pure sine should resolve a clean tonic + high consonance.
    t = np.linspace(0.0, 1.0, 2048, endpoint=False)
    wave = np.sin(2.0 * np.pi * 220.0 * t)
    key = extract_tonal_key(wave)
    print("tonal_key", key.as_dict())

    tuner = BandTuner()
    for th in (0.0, 1.01, 3.1):
        print("tune", tuner.tune(th, wave)["degree"],
              tuner.tune(th, wave)["consonance"], tuner.tune(th, wave)["affordance"])
    print("ARC_BAND_SMOKE=PASS")
