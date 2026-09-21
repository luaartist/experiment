# Agency loop + ATMR framing (2026-09-21)

Closes the three missing cognitive bridges and records the ATMR musical-scale
convergence as the next framing.

## Built & verified

- `arc_spectral_agency.py` — `AgencySpectralScanner`:
  - `W_action` efference-copy projection (action → 729-d drive),
  - `W_state_pred = p_pole * I` self-model,
  - agency residual `eps = || x_t - xhat_{t|t-1} ||`,
  - truncated-SVD Koopman/DMD scan over a 16-step state window,
  - 5D aperture f-stop (1.4 open / 5.6 balanced / 22.0 locked).
- `arc_reservoir_agent.py` reinforced:
  - `step(drive, action_id)` accepts the efference copy (`EFFERENCE_GAIN=0.15`),
  - `qutrit_reward = R_env + Δorphan_score + I(Δθ>0.005)·0.1`,
  - WIP defects 1, 2, 3 resolved (`start` timer, `semantic_cards` export,
    `bridge.current_plan` replaces `locals()`).
- Real-game results (20 steps): `ls20` and `tn36` run `errors==[]`;
  `qutrit_total_reward` is now > 0 before any level completes.

## ATMR as convergence framing (next)

The Council report (`~/Downloads/Council-Report.md`) separates *value* vs
*trace* vs *verified trace*. ATMR provides the goal-post that turns the
reservoir's continuous phase/waveform into a **structured return channel**:

```
phase_velocity Δθ  ─►  phase angle θ  ─►  musical-scale degree
waveform energy ||x||  ─►  loudness envelope  ─►  lettering/numbering bucket
Koopman phase coherence  ─►  harmonic convergence  ─►  "goal post" anchor
```

Idea: map the Bloch phase `θ = atan2(x1, x0)` to a 12- or 31-tone scale
(aligning `STAGGER_WINDOW=31` and the VLIW hold), so the agent's trajectory
*converges toward a scale note* the way a tuner locks a pitch. The lettering/
numbering (A, B, C… / 0–7 actions) becomes the *alphabet of the emission*, and
"having data come back structured the way we want" equals the certificate-grid
of the ATMR harness — a small checker over a bounded, hash-frozen trace.

Do NOT claim a derivation yet: per the Council report, the scale-mapping is a
**hypothesis carrier** (like JEPA), to be frozen/hashed before inspection, and
only the Lean checker can certify it.

## TODO (next push)

1. `arc_band.py` — phase→scale-degree quantizer (31-tone, aligned to stagger).
2. Ring-zero weight swap: `best.ckpt` (PyTorch Lightning) is the tree model,
   NOT a bare `.pt`; a converter is required before `W_spatial`/`W_in` swap.
3. Lean checker stub for the ATMR certificate trace (value/trace/verified-trace).
