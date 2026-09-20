# Task-Floor Confirmation Protocol — 11.8(c) (checklist)
Date: 2026-09-20 · Question: does separation ≥ 0.158 (the tph edge
perturbation trough) carry enough signal for class DISCRIMINATION during
the worst-case recovery window? This is the empirical obligation that gates
`separation_preserved` (the one remaining Lean sorry) and the 11.6 interface.

## Protocol (v1 — stream-discrimination instantiation)

**Classes**: B.1 streams A (0x55,0xAA,…,period 2) vs B (0x55,0xAA,0xFF,0x00,…,
period 4) — the two drive classes the whole model line measures. The binaural
L/R audio task re-instantiates this protocol with audio drives when the
readout lands; the floor number transfers only if v1 confirms.

**Trajectories** (per arm, seeded 42, horizon 100):
- CLEAN: no perturbation.
- PERTURBED: A.2-style perturbation (randn·0.15·rms) into stream A at step 50.

**Arms/cells**: tph edge (0.20, 0.10, 0.60) — the 0.158-floor source, 31-step
recovery; epoch2_brain edge — the scale-asymmetry contrast (cosine
separation ~1e-3).

**Readout**: ridge linear probe (λ=1) on 729-d reservoir states, trained on
CLEAN pre-window states (steps 10–45; burn-in 0–9 excluded), labels A/B,
pooled over batch. Linear probe = the minimal readout the interface would
ship; no training on perturbed data.

**Metrics** (perturbed trajectory): accuracy in three windows —
pre-window [10, 49], recovery window [51, 50+recovery], post-recovery.
Binary chance = 50%.

**Decision rule**:
- tph edge recovery-window accuracy ≥ 0.90 → floor 0.158 CONFIRMED
  (`separation_preserved` instantiation δ=0.158 becomes a proof obligation).
- < 0.90 → floor NOT confirmed at 0.158; the 11.6 interface needs either a
  raised floor, per-arm normalization, or a stronger readout — decision
  returns to the ledger.
- epoch2_brain is REPORTED, not gated: if its accuracy is high despite
  ~1e-3 cosine separation, that means linear separability in 729-d exceeds
  what cosine separation measures — the binding constraint for the interface
  is readout separability, not the cosine floor (a key finding either way).

**Honesty notes**: the 0.158 threshold is a COSINE-distance floor; the probe
tests whether it implies READOUT separability. Gate A.1 is recorded per run;
artifacts are timestamped, archived, versioned; nothing deleted.
