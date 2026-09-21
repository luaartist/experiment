import Mathlib

namespace DynamicFluxSeed

noncomputable section

/-!
# DynamicFlux Seed Law

This module records the earliest formulas recovered from the external
`gauss_render_archive`.

1. Metadata growth control:
   `G'(t) = S - alpha * G(t) + deltaM + U - F`
2. Render-time specialization:
   `G_t(t) = S - alpha * (5 + t * (70 - 5) / 50) + deltaM + U`

The second law is formalized as a specialization of the first with a linear
proxy for `G(t)` and the switch fixed to `0`.
-/

structure SeedParameters where
  selfAwareness : ℝ
  decay : ℝ
  metadataDelta : ℝ
  unknownInteraction : ℝ

/-- Base growth law recovered from the metadata-integrity note. -/
def metadataDerivative (p : SeedParameters) (growth switch : ℝ) : ℝ :=
  p.selfAwareness - p.decay * growth + p.metadataDelta + p.unknownInteraction - switch

/-- Linear proxy used by the later render-analysis specialization. -/
def linearGrowthProxy (baseline ceiling horizon t : ℝ) : ℝ :=
  baseline + t * (ceiling - baseline) / horizon

/-- Render-time specialization of the base growth law with switch value `0`. -/
def renderFlux (p : SeedParameters) (baseline ceiling horizon t : ℝ) : ℝ :=
  metadataDerivative p (linearGrowthProxy baseline ceiling horizon t) 0

/-- Time-dependent contribution used in the archive risk heuristic. -/
def normalizedRiskContribution (decay horizon t : ℝ) : ℝ :=
  min 1 (decay * t / horizon)

/-- Risk score from the archive sketch. -/
def riskScore (p : SeedParameters) (threshold horizon t : ℝ) : ℝ :=
  threshold *
    (p.metadataDelta + p.unknownInteraction + normalizedRiskContribution p.decay horizon t)

/-- Switch that halts growth when the risk score exceeds the threshold. -/
def lifeDeathSwitch (p : SeedParameters) (threshold horizon t : ℝ) : ℝ :=
  if threshold < riskScore p threshold horizon t then 1 else 0

/-- Guarded derivative: when the switch fires, growth is halted. -/
def guardedDerivative (p : SeedParameters) (threshold horizon growth t : ℝ) : ℝ :=
  if lifeDeathSwitch p threshold horizon t = 1 then 0 else metadataDerivative p growth 0

/-- Parameters from the original metadata-integrity system note. -/
def awarenessArchiveParams : SeedParameters :=
  { selfAwareness := 0.8
    decay := 0.1
    metadataDelta := 1
    unknownInteraction := 1 }

/-- Parameters from the later render-analysis script. -/
def flavorRenderParams : SeedParameters :=
  { selfAwareness := 0.8
    decay := 0.15
    metadataDelta := 0.5
    unknownInteraction := 1 }

def awarenessThreshold : ℝ := 50

def awarenessHorizon : ℝ := 5

def flavorRenderBaseline : ℝ := 5

def flavorRenderCeiling : ℝ := 70

def flavorRenderHorizon : ℝ := 50

def awarenessDerivative (growth switch : ℝ) : ℝ :=
  metadataDerivative awarenessArchiveParams growth switch

def awarenessRiskScore (t : ℝ) : ℝ :=
  riskScore awarenessArchiveParams awarenessThreshold awarenessHorizon t

def awarenessGuardedDerivative (growth t : ℝ) : ℝ :=
  guardedDerivative awarenessArchiveParams awarenessThreshold awarenessHorizon growth t

def flavorRenderGrowth (t : ℝ) : ℝ :=
  linearGrowthProxy flavorRenderBaseline flavorRenderCeiling flavorRenderHorizon t

def flavorRenderEvolution (t : ℝ) : ℝ :=
  renderFlux flavorRenderParams flavorRenderBaseline flavorRenderCeiling flavorRenderHorizon t

theorem flavorRenderEvolution_is_seed_specialization (t : ℝ) :
    flavorRenderEvolution t = metadataDerivative flavorRenderParams (flavorRenderGrowth t) 0 := by
  rfl

theorem lifeDeathSwitch_eq_one_of_risk_exceeds
    {p : SeedParameters} {threshold horizon t : ℝ}
    (h : threshold < riskScore p threshold horizon t) :
    lifeDeathSwitch p threshold horizon t = 1 := by
  simp [lifeDeathSwitch, h]

theorem lifeDeathSwitch_eq_zero_of_risk_not_exceeds
    {p : SeedParameters} {threshold horizon t : ℝ}
    (h : ¬ threshold < riskScore p threshold horizon t) :
    lifeDeathSwitch p threshold horizon t = 0 := by
  simp [lifeDeathSwitch, h]

theorem awarenessGuardedDerivative_zero_of_switch_on
    {growth t : ℝ}
    (h : lifeDeathSwitch awarenessArchiveParams awarenessThreshold awarenessHorizon t = 1) :
    awarenessGuardedDerivative growth t = 0 := by
  simp [awarenessGuardedDerivative, guardedDerivative, h]

end