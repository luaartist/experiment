# Lean 4 Theorem Statements — Draft (checklist 11.12)
Date: 2026-09-20 · STATUS: statement drafts only; proofs deferred until 11.5's
long-horizon data anchors the empirical claims. Target infrastructure:
Mathlib (`ContractingWith`, `lipschitzWith`, `inner_product_geometry`,
`Matrix.opNorm`); PhysLean/TorchLean for the physics-adjacent specializations.

Ground setup (shared by all three theorems):
- State space: `E = EuclideanSpace ℝ (Fin 729)` (finite-dim inner product space).
- Parameters: `β ∈ (0,1)` (carry), `λ ∈ (0,1)` (leak), `g ≥ 0` (input gain).
- Drive space: inputs `u_t ∈ E`, mesh map `W : E →ₗᵢ[ℝ] E` linear.
- Update (exactly the code's equation):
  `x_{t+1} = (1-λ)·x_t + λ·(d_t + β·x_t + g·u_t)`, where `d_t` is any
  drive signal with NO dependence on `x_t` (code-verified: `mesh_in`
  contains no state term in all four arms — R.3b).
- Pole: `p := (1-λ) + λ·β`.

## (T3) Drive-state separation lemma — the R.3b core (prove FIRST; T1 uses it)
**Statement.** For any drive sequence `d_t, u_t` independent of the state,
the state map `x ↦ x_{t+1}` is the affine contraction
`T(x) = ((1-λ) + λβ)·x + λ·(d_t + g·u_t)`, i.e.:
  `‖T(x) - T(y)‖ = |p| · ‖x - y‖` for all `x, y`.
Consequences to prove:
  (a) `T` is `|p|-Lipschitz`, hence `ContractingWith |p| E` when `|p| < 1`.
  (b) `‖W‖_op` (the operator norm of the mesh matrix) does NOT appear in the
      state-map Lipschitz constant — it only bounds the DRIVE magnitude
      `‖d_t‖ ≤ 2·‖W‖_op·‖m_t‖` (mesh_out = 2·tanh(m·Wᵀ)). Formally: for any
      bound `‖W‖_op ≤ K`, the contraction factor of `T` is still `|p|`.
  (c) Therefore if `|p| < 1` the reservoir has a unique attracting trajectory
      for any bounded drive, independent of `‖W‖_op` (Banach fixed point on
      the one-step map; iterate for the infinite-horizon statement).
Mathlib targets: `LipschitzWith`, `ContractingWith`, `Matrix.opNormBounds`,
`InnerProductGeometry`.

## (T1) Contraction ⟹ fading memory
**Statement.** If `|p| < 1`, then for two runs sharing the same drive but
different initial states `x₀ ≠ y₀`:
  `‖x_t - y_t‖ ≤ |p|^t · ‖x₀ - y₀‖`   (geometric forgetting of the initial
state — "fading memory" of the reservoir state).
Additionally (the linear-theory ceiling, 11.8(a)): for the LINEAR reservoir
(`d_t = 0`, white input statistics), the lag-k memory capacity satisfies
`MC_k ≤ p^{2k}`, hence total `MC ≤ p²/(1-p²)`. The empirical record shows
epoch2_brain/tph EXCEED this ceiling (11.8(a) finding) — the theorem must be
stated so that exceeding the ceiling formally requires a state-dependent or
memory-carrying drive, which is exactly the transformer backbone. I.e. prove
the contrapositive: if the drive has NO temporal dependence and the measured
`MC_1 > p²`, then the drive must be state/history-dependent — the
architectural-memory signature.
Mathlib targets: geometric decay (`pow_le_pow` chains), `ContractingWith.dist_...`,
probability/second-moment lemmas for the MC inequality (or state MC
deterministically via correlation of bounded sequences).

## (T2) Seed-stability (empirical-to-architectural inference)
**Statement (statistical, needs a model to be provable — drafted honestly).**
Let `mc(σ)` be the lag-1 memory capacity measured with bridge seed `σ`. If
  (i) the drive family has a common distribution across seeds and
  (ii) `|mc(σ) - mc(σ')| ≤ ε` for all observed seeds (measured: ε = 0.0012),
then the excess `mc(σ) - p²` is a property of the DRIVE DISTRIBUTION (the
architecture), not of a particular seed draw. In Lean this is best cast as:
a function constant on a seed family is determined by the family's shared
structure — i.e. prove a stability lemma: `∀σ σ', ‖bridge(σ) - bridge(σ')‖_F`
bounded ⟹ `|mc(σ) - mc(σ')| ≤ L·‖bridge(σ)-bridge(σ')‖_F` (Lipschitz
dependence of MC on the bridge), then instantiate with the measured
Frobenius-gap bound. **This theorem needs the bridge-Lipschitz lemma first —
flag it as the hardest of the three.**

## Suggested proof order
T3 (pure algebra + operator norm facts) → T1a (direct from T3's contraction)
→ T1-MC-ceiling (linear algebra + second moments) → T2 (needs the new
bridge-Lipschitz lemma; do last, or state it as a hypothesis with the
empirical evidence attached).

## Structural decision (2026-09-20): T3 carries a PER-ARM floor parameter
T3's separation statements are parameterized by δ_arm, NOT a global floor:
the abstract theorem holds for all δ > 0, with per-arm instantiations
(epoch2_brain δ ≈ 1e-4-scale separation; tph δ = 0.158 perturbation trough).
A uniform floor would be vacuous for tph and unnaturally tight for
epoch2_brain. The Lean scaffold (SoftwareSystemModel/Reservoir/
T3DriveStateSeparation.lean) takes δ as an explicit hypothesis of the
separation statements; concrete instantiations land as `sorry`-free lemmas
once the abstract proofs are done.

## Evidence cross-references
- R.3b derivation + verdicts: `RESERVOIR_SYMBOLIC.wl` (R.3/R.3b blocks),
  `springboard/runs/reservoir_sweeps/R3B_WOLFRAM_DERIVATION_20260920.txt`.
- Seed spread: `seed_sensitivity_epoch2_brain_20260920T113711Z.csv/.json`.
- MC ceiling numbers: checklist 11.8(a); corridor record `model_line_summary.json`.
- Long-horizon (once done): `stress_long_horizon_*.csv/.json` (11.5).
