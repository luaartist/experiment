"""arc_spectral_agency.py: Efference Copy, Agency Residuals, and Koopman Spectral Scanning.

Bridges the three missing cognitive links for the ARC-AGI-3 reservoir body:

  Bridge 1 — Efference Copy & Agency Residual
      d_t = W_frame g_t + W_action a_{t-1}
      agency residual eps_t = || x_t - xhat_{t|t-1} ||   ("did my click land?")

  Bridge 2 — Koopman / DMD Spectral Scan
      Sliding-window Dynamic Mode Decomposition over the 729-d state history to
      classify periodic orbit vs. dead zone vs. directed navigation.

  Bridge 3 — 5D Aperture (f-stop) as Cognitive Attention
      f/1.4 (open) when trapped; f/22 (closed) when purposefully navigating.

Pure NumPy; no external deps. Safe to import on the fast reflex path.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple

import numpy as np


@dataclass
class SpectralSignature:
    dominant_eigenvalue: complex
    spectral_radius: float
    phase_coherence: float
    is_periodic_attractor: bool
    agency_surprise: float
    aperture_f_stop: float

    def as_dict(self) -> dict:
        return {
            "dominant_eigenvalue": f"{self.dominant_eigenvalue.real:.4f}{self.dominant_eigenvalue.imag:+.4f}j",
            "spectral_radius": round(self.spectral_radius, 5),
            "phase_coherence": round(self.phase_coherence, 5),
            "is_periodic_attractor": bool(self.is_periodic_attractor),
            "agency_surprise": round(self.agency_surprise, 5),
            "aperture_f_stop": self.aperture_f_stop,
        }


class AgencySpectralScanner:
    """Efference-copy projector + agency residual + Koopman spectral scan."""

    def __init__(
        self,
        state_dim: int = 729,
        action_dim: int = 7,
        window_size: int = 16,
        p_pole: float = 0.92,
        seed: int = 42,
    ) -> None:
        self.state_dim = state_dim
        self.action_dim = action_dim
        self.window_size = window_size
        self.p_pole = p_pole

        rng = np.random.default_rng(seed)
        # Efference copy projection: maps discrete action into state-space drive.
        self.W_action = (rng.standard_normal((state_dim, action_dim)) * 0.05).astype(np.float32)

        # Internal linear transition predictor: xhat_{t+1} = p_pole * x_t + leak * W_action @ a_t
        self.W_state_pred = (np.eye(state_dim) * p_pole).astype(np.float32)

        self.state_buffer: List[np.ndarray] = []
        self.last_predicted_state: Optional[np.ndarray] = None

    def compute_action_drive(self, action: Optional[int]) -> np.ndarray:
        """One-hot efference copy projected into the 729-d drive space."""
        one_hot = np.zeros(self.action_dim, dtype=np.float32)
        if action is not None and 0 <= action < self.action_dim:
            one_hot[action] = 1.0
        return self.W_action @ one_hot

    def record_transition_and_evaluate(
        self,
        current_state: np.ndarray,
        taken_action: Optional[int],
    ) -> Tuple[float, SpectralSignature]:
        """Record a state, measure agency residual, and scan the Koopman spectrum.

        Order matters: the residual compares the *arrived* state against the
        prediction made on the previous call; then we predict the next state.
        """
        # 1. Agency Residual (self-prediction error vs. prior expectation)
        if self.last_predicted_state is not None:
            agency_surprise = float(np.linalg.norm(current_state - self.last_predicted_state))
        else:
            agency_surprise = 0.0

        # 2. Slide the trajectory buffer
        self.state_buffer.append(np.asarray(current_state, dtype=np.float32))
        if len(self.state_buffer) > self.window_size:
            self.state_buffer.pop(0)

        # 3. Predict the next state from current state + chosen action (efference)
        action_drive = self.compute_action_drive(taken_action)
        self.last_predicted_state = (self.W_state_pred @ current_state + 0.08 * action_drive).astype(
            np.float32
        )

        # 4. Koopman / DMD spectral scan
        signature = self._scan_spectrum(agency_surprise)
        return agency_surprise, signature

    def _scan_spectrum(self, agency_surprise: float) -> SpectralSignature:
        if len(self.state_buffer) < 4:
            return SpectralSignature(complex(1.0, 0.0), 1.0, 0.0, False, agency_surprise, 5.6)

        # Snapshot matrices: X1 = [x_0 .. x_{K-1}], X2 = [x_1 .. x_K]
        X = np.column_stack(self.state_buffer)  # (729, K)
        X1 = X[:, :-1]
        X2 = X[:, 1:]

        # Truncated SVD for a stable reduced Koopman operator.
        U, s, Vt = np.linalg.svd(X1, full_matrices=False)
        r = min(len(s), 4)
        U_r = U[:, :r]
        s_r_inv = np.diag(1.0 / np.maximum(s[:r], 1e-6))
        V_r = Vt[:r, :].T

        # Reduced Koopman operator: A_tilde = U_r^T X2 V_r Sigma^{-1}
        A_tilde = U_r.T @ X2 @ V_r @ s_r_inv
        eigenvalues = np.linalg.eigvals(A_tilde)

        mags = np.abs(eigenvalues)
        idx = int(np.argmax(mags))
        dom_eig = eigenvalues[idx]
        dom_mag = float(mags[idx])
        dom_phase = float(np.angle(dom_eig))

        is_periodic = bool((0.95 <= dom_mag <= 1.05) and (abs(dom_phase) > 0.05))

        # 5D aperture: open when trapped, close when navigating on surprise.
        if is_periodic or dom_mag < 0.2:
            f_stop = 1.4
        elif agency_surprise > 0.5:
            f_stop = 22.0
        else:
            f_stop = 5.6

        return SpectralSignature(
            dominant_eigenvalue=dom_eig,
            spectral_radius=dom_mag,
            phase_coherence=abs(dom_phase),
            is_periodic_attractor=is_periodic,
            agency_surprise=agency_surprise,
            aperture_f_stop=f_stop,
        )
