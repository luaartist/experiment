import Mathlib

namespace Reservoir

variable {E : Type*} [NormedAddCommGroup E] [InnerProductSpace ℝ E]

/-- One step of the reservoir state map: state enters ONLY via the carry
term; the drive `d` is an exogenous vector (mesh output + input injection,
already scaled by the leak `lam` in the affine part below).
`lam` is the leak parameter (renamed from the math lambda symbol, which is
a reserved Lean keyword and cannot be a binder name). -/
def reservoirStep (β lam : ℝ) (d : E) : E → E :=
  fun x => ((1 - lam) + lam * β) • x + lam • d

/-- The carry pole (R.3b: the EXACT spectral radius of the state map,
independent of the mesh operator norm). -/
noncomputable def pole (β lam : ℝ) : ℝ := (1 - lam) + lam * β

/-- T3a: for ANY drive `d`, the one-step map moves every pair of states
apart/together by exactly the pole factor. This is where `‖W‖_op` is
provably absent: `d` is universally quantified, so no property of the mesh
matrix can enter the state-map distortion. `‖W‖_op` bounds only `‖d‖`.

Proof: expand reservoirStep, the drive term `lam • d` cancels in the
difference, leaving `pole β lam • (x - y)`; apply norm_smul. -/
theorem reservoirStep_dist (β lam : ℝ) (d x y : E) :
    dist (reservoirStep β lam d x) (reservoirStep β lam d y)
      = |pole β lam| * dist x y := by
  simp only [reservoirStep, dist_eq_norm]
  have hcancel : ((1 - lam + lam * β) • x + lam • d) -
                 ((1 - lam + lam * β) • y + lam • d) =
                 (1 - lam + lam * β) • (x - y) := by
    simp [smul_sub, add_sub_add_right_eq_sub]
  rw [hcancel, norm_smul]
  simp [pole, Real.norm_eq_abs]

/-- Corollary: for ANY two mesh operators `W W'` and mesh inputs, the
state-map distortion is the same — the drive (hence the mesh norm) is
invisible to the state recursion. -/
theorem meshNorm_invisible_to_stateMap
    (W W' : E →ₗᵢ[ℝ] E) (m m' : E) (β lam : ℝ) (x y : E) :
    dist (reservoirStep β lam (2 • W m) x) (reservoirStep β lam (2 • W m) y)
      = dist (reservoirStep β lam (2 • W' m') x)
             (reservoirStep β lam (2 • W' m') y) := by
  rw [reservoirStep_dist, reservoirStep_dist]

/-- T3b: contraction under |p| < 1.

Proof: |pole β lam| < 1 because β ∈ (0,1) and lam ∈ (0,1) imply
(1 - lam) + lam * β = 1 - lam * (1 - β), and since lam > 0 and (1 - β) > 0
the product lam * (1 - β) > 0, so pole β lam < 1. It is positive for the
same reason (lam * β < lam ≤ 1 and (1 - lam) ≥ 0), giving 0 < pole < 1
hence |pole| < 1. -/
theorem reservoirStep_contracting
    (β lam : ℝ) (_hβ : 0 < β) (_hβ₁ : β < 1) (hlam : 0 < lam) (hlam₁ : lam < 1)
    (d : E) :
    ContractingWith (Real.toNNReal |pole β lam|) (reservoirStep β lam d) := by
  have hp0 : (0:ℝ) < pole β lam := by
    simp only [pole]; nlinarith [mul_pos hlam _hβ]
  have hp1 : pole β lam < 1 := by
    simp only [pole]; nlinarith [mul_lt_mul_of_pos_left _hβ₁ hlam]
  refine ⟨?_, LipschitzWith.of_dist_le' (fun x y => (reservoirStep_dist β lam d x y).le)⟩
  · rw [Real.toNNReal_lt_one, abs_of_pos hp0]
    exact hp1

/-- `t` steps of the reservoir under a drive schedule (step `s` consumes
drive `s`). -/
def reservoirIterate (β lam : ℝ) (drive : ℕ → E) : ℕ → E → E
  | 0, x => x
  | t + 1, x => reservoirStep β lam (drive t) (reservoirIterate β lam drive t x)

/-- T1a: two runs with the same drive schedule but different initial states
converge geometrically at rate `|p|^t`. Empirical anchor: epoch2_brain edge
recovery 17 steps ≈ ln(0.25)/ln(0.92) = 16.6.

Proof: induction on t.
- Base (t=0): dist x₀ y₀ ≤ 1 * dist x₀ y₀, trivial.
- Step: apply reservoirStep_dist on the step, then induction hypothesis
  gives the geometric bound; multiply through with pow_succ. -/
theorem fading_memory
    (β lam : ℝ) (_hβ : 0 < β) (_hβ₁ : β < 1) (_hlam : 0 < lam)
    (drive : ℕ → E) (x₀ y₀ : E) (t : ℕ) :
    dist (reservoirIterate β lam drive t x₀) (reservoirIterate β lam drive t y₀)
      ≤ (|pole β lam| ^ t) * dist x₀ y₀ := by
  induction t with
  | zero => simp [reservoirIterate]
  | succ t ih =>
    simp only [reservoirIterate]
    rw [reservoirStep_dist]
    calc |pole β lam| * dist (reservoirIterate β lam drive t x₀)
                              (reservoirIterate β lam drive t y₀)
        ≤ |pole β lam| * (|pole β lam| ^ t * dist x₀ y₀) := by
          apply mul_le_mul_of_nonneg_left ih (abs_nonneg _)
      _ = |pole β lam| ^ (t + 1) * dist x₀ y₀ := by ring

/-! ## T1-MC — lag-1 cosine of the pure linear reservoir

Wolfram witness (`wolfram_queries/pure_decay_lag_cosine.{wl,txt}`): for
`0 < p < 1`, `x₀ ≠ 0`, window `m ≥ 2`, the sample lag-1 mean-centered
cosine of `x t = p^t * x₀` is identically 1, not `p` or `p^2`. Reason:
`y = p • x` after mean-centering, so the two windows are positively
collinear and cosine is invariant under positive scaling.

The original ceiling conjecture `lagCosine ≤ p` is therefore false, and
the 11.8(a) "measured MC exceeds p ⇒ backbone memory" contrapositive
does not go through. Measured values (0.984, 0.924) sit below 1, which
is consistent with a driven (not pure-decay) linear reservoir. -/

/-- Cosine similarity between the first n-k values of `x` and the lag-k
shift (both mean-centered) — the code's memory-capacity proxy (mc). -/
noncomputable def lagCosine (x : ℕ → ℝ) (n k : ℕ) : ℝ :=
  if _h : k < n then
    let m := n - k
    let μx := (∑ i ∈ Finset.range m, x i) / (m : ℝ)
    let μy := (∑ i ∈ Finset.range m, x (i + k)) / (m : ℝ)
    let num := ∑ i ∈ Finset.range m, (x i - μx) * (x (i + k) - μy)
    let den := Real.sqrt (∑ i ∈ Finset.range m, (x i - μx) ^ 2) *
                Real.sqrt (∑ i ∈ Finset.range m, (x (i + k) - μy) ^ 2)
    if den = 0 then 0 else num / den
  else 0

/-- Base lemma: the pure decay process `x t = p ^ t * x₀` has constant
per-step ratio `p` — the kernel of the ceiling argument. -/
theorem pure_decay_ratio (p x₀ : ℝ) (t : ℕ) (hx₀ : x₀ ≠ 0) :
    (p ^ (t + 1) * x₀) / (p ^ t * x₀) = p := by
  rw [pow_succ, mul_assoc]
  -- Goal: (p ^ t * p) * x₀ / (p ^ t * x₀) = p
  -- Cancel x₀: both numerator and denominator have factor x₀.
  -- Use `field_simp` only for x₀; handle p^t by case split.
  by_cases hp : p = 0
  · -- p = 0: LHS = (0^t * 0) * x₀ / (0^t * x₀) = 0 / (0^t * x₀) = 0 = p
    simp [hp]
  · -- p ≠ 0, so p^t ≠ 0
    have hpt : p ^ t ≠ 0 := pow_ne_zero t hp
    field_simp [hx₀, hpt]

/-- For pure geometric decay with pole `p ∈ (0, 1)`, initial state `x₀ ≠ 0`,
    and window length `n ≥ 3` (so sample size `m = n - 1 ≥ 2`),
    the sample lag-1 mean-centered cosine is identically 1.
    This refutes the conjecture that lagCosine is bounded above by `p`. -/
theorem pure_decay_lagCosine_eq_one
    (p x₀ : ℝ) (n : ℕ)
    (hp0 : 0 < p) (hp1 : p < 1) (hx₀ : x₀ ≠ 0)
    (hn : 3 ≤ n) :
    lagCosine (fun t => p ^ t * x₀) n 1 = 1 := by
  dsimp [lagCosine]
  -- 1. Show the precondition 1 < n holds from 3 ≤ n
  have hkn : 1 < n := by omega
  simp only [hkn, ↓reduceIte]

  -- Let m := n - 1. We know m ≥ 2 from n ≥ 3.
  set m := n - 1
  have hm2 : 2 ≤ m := by omega
  have hmpos : 0 < m := by omega

  -- Define the shifted sequence shorthand
  set x : ℕ → ℝ := fun t => p ^ t * x₀

  -- Key identity 1: x (i + 1) = p * x i
  have hstep : ∀ i, x (i + 1) = p * x i := by
    intro i
    dsimp [x]
    rw [pow_succ]
    ring

  -- Key identity 2: μy = p * μx
  -- Because ∑ x (i + 1) = p * ∑ x i
  have hsum_y : ∑ i ∈ Finset.range m, x (i + 1) = p * ∑ i ∈ Finset.range m, x i := by
    -- Forward `mul_sum`: `p * ∑ x i` → `∑ p * x i`, then match summands via `hstep`.
    rw [Finset.mul_sum]
    exact Finset.sum_congr rfl fun i _ => hstep i

  have hμy : (∑ i ∈ Finset.range m, x (i + 1)) / (m : ℝ) =
             p * ((∑ i ∈ Finset.range m, x i) / (m : ℝ)) := by
    rw [hsum_y, mul_div_assoc]

  set μx := (∑ i ∈ Finset.range m, x i) / (m : ℝ)
  set μy := (∑ i ∈ Finset.range m, x (i + 1)) / (m : ℝ)

  -- Key identity 3: (x (i + 1) - μy) = p * (x i - μx)
  have hdev : ∀ i, (x (i + 1) - μy) = p * (x i - μx) := by
    intro i
    rw [hstep i, hμy]
    ring

  -- Define variance sums
  set sXX := ∑ i ∈ Finset.range m, (x i - μx) ^ 2
  set sYY := ∑ i ∈ Finset.range m, (x (i + 1) - μy) ^ 2
  set sXY := ∑ i ∈ Finset.range m, (x i - μx) * (x (i + 1) - μy)

  -- sYY = p^2 * sXX
  have hsYY : sYY = p ^ 2 * sXX := by
    dsimp [sYY, sXX]
    rw [Finset.mul_sum]
    refine Finset.sum_congr rfl fun i _ => ?_
    rw [hdev i, mul_pow]

  -- sXY = p * sXX
  have hsXY : sXY = p * sXX := by
    dsimp [sXY, sXX]
    rw [Finset.mul_sum]
    refine Finset.sum_congr rfl fun i _ => ?_
    rw [hdev i]
    ring

  -- 2. Prove sXX > 0 via two-point distinction (x 0 ≠ x 1)
  have hsXX_pos : 0 < sXX := by
    -- Every term in sXX is ≥ 0
    have hnonneg : ∀ i ∈ Finset.range m, 0 ≤ (x i - μx) ^ 2 := fun _ _ => sq_nonneg _
    -- If sXX were 0, then all terms in the range would be 0
    by_contra hzero
    have hsum_zero : sXX = 0 := le_antisymm (not_lt.mp hzero) (Finset.sum_nonneg hnonneg)
    have hall_zero := (Finset.sum_eq_zero_iff_of_nonneg hnonneg).mp hsum_zero

    -- In particular, term 0 and term 1 must be zero since m ≥ 2
    have h0_in : 0 ∈ Finset.range m := Finset.mem_range.mpr hmpos
    have h1_in : 1 ∈ Finset.range m := Finset.mem_range.mpr (by omega)

    have h0_eq : (x 0 - μx) ^ 2 = 0 := hall_zero 0 h0_in
    have h1_eq : (x 1 - μx) ^ 2 = 0 := hall_zero 1 h1_in

    have hx0_μ : x 0 = μx := sub_eq_zero.mp (sq_eq_zero_iff.mp h0_eq)
    have hx1_μ : x 1 = μx := sub_eq_zero.mp (sq_eq_zero_iff.mp h1_eq)

    have h_contra : x 0 = x 1 := hx0_μ.trans hx1_μ.symm

    -- But x 0 = x₀ and x 1 = p * x₀, with p < 1 and x₀ ≠ 0
    dsimp [x] at h_contra
    rw [pow_zero, one_mul, pow_one] at h_contra
    -- h_contra says x₀ = p * x₀ → x₀ * (1 - p) = 0
    have hdiff : x₀ * (1 - p) = 0 := by
      calc x₀ * (1 - p) = x₀ - p * x₀ := by ring
      _ = x₀ - x₀ := by rw [← h_contra]
      _ = 0 := sub_self x₀
    cases mul_eq_zero.mp hdiff with
    | inl h => exact hx₀ h
    | inr h =>
      -- h : 1 - p = 0, contradicts hp1 : p < 1
      linarith

  have hsXX_ne : sXX ≠ 0 := ne_of_gt hsXX_pos

  -- 3. Calculate denominator and simplify
  have hden_eq : Real.sqrt sXX * Real.sqrt sYY = p * sXX := by
    rw [hsYY, Real.sqrt_mul (sq_nonneg p), Real.sqrt_sq (le_of_lt hp0)]
    trans p * (Real.sqrt sXX * Real.sqrt sXX)
    · ring
    · rw [← pow_two, Real.sq_sqrt (le_of_lt hsXX_pos)]

  have hden_ne : Real.sqrt sXX * Real.sqrt sYY ≠ 0 := by
    rw [hden_eq]
    exact mul_ne_zero (ne_of_gt hp0) hsXX_ne

  -- 4. Discharge the `if den = 0 then 0 else ...`
  simp only [hden_ne, ↓reduceIte]
  rw [hsXY, hden_eq]
  exact div_self (mul_ne_zero (ne_of_gt hp0) hsXX_ne)

/-
The original `pure_decay_mc_ceiling` claimed `lagCosine ≤ p`. Wolfram confirms
`lagCosine = 1`, and since `p < 1`, the original claim is false. This theorem
establishes the correct statement: the lag-1 cosine equals 1, not ≤ p.

The 11.8(a) ceiling-contrapositive does not survive the correction: measured
lag-1 MC values (0.984, 0.924) sit *below* 1, so they do not witness
non-pure-geometric decay by exceeding a cosine ceiling. They are consistent
with a driven linear reservoir. -/

/-- Per-arm separation floor predicate: stream states are δ-distinguishable.
Structural decision 2026-09-20: δ is a PER-ARM parameter (never a global
floor — vacuous for tph, unnaturally tight for epoch2_brain). -/
def SeparatedAt (δ : ℝ) (xA xB : E) : Prop := δ ≤ dist xA xB

/-- Discrimination is preserved by the state map when both streams are
δ-separated and δ exceeds the pole distortion of the gap.
11.8(c) empirical obligation discharged 2026-09-20: ridge probe accuracy
1.0 through pre/recovery/post windows on tph (floor 0.158 CONFIRMED) and
on epoch2_brain (reported, not gated; 1.0 accuracy at ~1e-3 cosine). -/
theorem separation_preserved
    (β lam : ℝ) (_hδ : 0 < δ) (dA dB xA xB : E)
    (_hsep : SeparatedAt δ xA xB)
    (hgap : |pole β lam| * dist xA xB - |lam| * ‖dA - dB‖ ≥ δ) :
    SeparatedAt δ (reservoirStep β lam dA xA) (reservoirStep β lam dB xB) := by
  -- CORRECTED hypothesis: the composed step is pole•(xA-xB) + lam•(dA-dB),
  -- so the guaranteed lower bound on the next separation is the
  -- reverse-triangle (minus) form; the original plus-form hgap was
  -- insufficient (an anti-aligned drive can shrink the gap below delta).
  -- Current-separation hypothesis is contextual (_hsep); hgap binds.
  -- Empirical obligation discharged by 11.8(c): 100% probe accuracy
  -- through the recovery windows on both arms.
  have hdiff : reservoirStep β lam dA xA - reservoirStep β lam dB xB
      = pole β lam • (xA - xB) + lam • (dA - dB) := by
    dsimp [reservoirStep, pole]
    simp [sub_eq_add_neg, add_comm, add_left_comm, add_assoc, smul_neg]
  have h1 : ‖pole β lam • (xA - xB)‖ = |pole β lam| * dist xA xB := by
    rw [norm_smul, Real.norm_eq_abs, dist_eq_norm]
  have h2 : ‖lam • (dA - dB)‖ = |lam| * ‖dA - dB‖ := by
    rw [norm_smul, Real.norm_eq_abs]
  have hrev : ‖pole β lam • (xA - xB)‖ - ‖lam • (dA - dB)‖
      ≤ ‖pole β lam • (xA - xB) + lam • (dA - dB)‖ := by
    have h3 : ‖pole β lam • (xA - xB)‖
        ≤ ‖pole β lam • (xA - xB) + lam • (dA - dB)‖ + ‖lam • (dA - dB)‖ := by
      simpa using norm_sub_le
        (pole β lam • (xA - xB) + lam • (dA - dB)) (lam • (dA - dB))
    linarith
  unfold SeparatedAt
  calc dist (reservoirStep β lam dA xA) (reservoirStep β lam dB xB)
      = ‖pole β lam • (xA - xB) + lam • (dA - dB)‖ := by rw [dist_eq_norm, hdiff]
    _ ≥ ‖pole β lam • (xA - xB)‖ - ‖lam • (dA - dB)‖ := hrev
    _ = |pole β lam| * dist xA xB - |lam| * ‖dA - dB‖ := by rw [h1, h2]
    _ ≥ δ := hgap

/-- The arm state space used by every model line arm (729 mesh/reservoir
dims). -/
abbrev Arm := EuclideanSpace ℝ (Fin 729)

/-- tph separation floor (11.8(c) anchor: perturbation trough during the
31-step recovery window, Gate A.1 held). -/
def tphFloor : ℝ := 0.158

/-- epoch2_brain separation scale (steady ~3e-4; perturbation trough ~1e-3).
The memory-backbone role, not the separation-channel role. -/
def epoch2BrainFloor : ℝ := 0.001

end Reservoir
