import DynamicFluxSeed
import PointCloudBlowup
import WarningExchangeConnector
import SU3TorusConnector
import ContinuumMassGapProgram

namespace DynamicFluxClayBridge

noncomputable section

open MillenniumYangMills
open MillenniumYangMillsDefs

/-!
# DynamicFlux to Clay Bridge

This module makes the archive formula

`G'(t) = S - alpha * G(t) + deltaM + U - F`

face the Clay endpoint as a typed bridge, not as a standalone proof.

The formula contributes a control law for render-derived point-cloud data,
an obligation surface for the warning connector, and a fold/switch surface for
the SU(3)/torus connector.  The final Clay endpoint is still the standard
`YangMillsExistenceAndMassGap` endpoint, so the bridge closes only when the
usual reconstruction, Wightman, spectral, and finite-mass witnesses are supplied.
-/

/-- Syntactic components of the recovered DynamicFlux seed law. -/
inductive DynamicFluxTerm where
  | sourceTerm
  | growthState
  | dampingTerm
  | metadataDelta
  | unknownInteraction
  | switchProjector
deriving DecidableEq, Repr

/-- Lean proof surfaces touched by the DynamicFlux seed law. -/
inductive LeanBridgeSurface where
  | seedLaw
  | pointCloudBlowup
  | entropyControl
  | warningObligation
  | torusFold
  | continuumEndpointFeed
  | clayEndpoint
deriving DecidableEq, Repr

/-- Machine-readable component map for audit tooling and formula matching. -/
structure ComponentBridge where
  term : DynamicFluxTerm
  surfaces : List LeanBridgeSurface
  description : String
deriving Repr

/-- The formula-to-Lean map: each term names the proof surfaces it can constrain. -/
def componentMap : List ComponentBridge :=
  [ { term := .sourceTerm
      surfaces := [.seedLaw]
      description := "S is a seed-law source coefficient, not an endpoint theorem." },
    { term := .growthState
      surfaces := [.seedLaw, .pointCloudBlowup]
      description := "G(t) is the evolving scale used to drive point-cloud blowup." },
    { term := .dampingTerm
      surfaces := [.seedLaw, .entropyControl]
      description := "alpha * G(t) is the dissipative term tracked by entropy monotonicity." },
    { term := .metadataDelta
      surfaces := [.seedLaw, .warningObligation]
      description := "deltaM is the finite update term that becomes an explicit warning obligation." },
    { term := .unknownInteraction
      surfaces := [.seedLaw, .warningObligation, .continuumEndpointFeed]
      description := "U marks external interactions that must be discharged by endpoint obligations." },
    { term := .switchProjector
      surfaces := [.seedLaw, .pointCloudBlowup, .torusFold, .warningObligation]
      description := "F is the stop/projector surface linked to null sectors and torus folds." } ]

/-- Direct lookup used by formula-match tooling. -/
def surfacesFor : DynamicFluxTerm -> List LeanBridgeSurface
  | .sourceTerm => [.seedLaw]
  | .growthState => [.seedLaw, .pointCloudBlowup]
  | .dampingTerm => [.seedLaw, .entropyControl]
  | .metadataDelta => [.seedLaw, .warningObligation]
  | .unknownInteraction => [.seedLaw, .warningObligation, .continuumEndpointFeed]
  | .switchProjector => [.seedLaw, .pointCloudBlowup, .torusFold, .warningObligation]

/-- The switch term is the formula-side handle for the torus/fold connector. -/
theorem switchProjector_reaches_torusFold :
    LeanBridgeSurface.torusFold ∈ surfacesFor .switchProjector := by
  simp [surfacesFor]

/-- Point-cloud blowup driven by the render-specialized DynamicFlux law. -/
def controlledBlowup
    (t : ℝ) (cloud : Finset PointCloudBlowup.ColoredPoint) :
    Finset PointCloudBlowup.ColoredPoint :=
  PointCloudBlowup.blowupSequence (DynamicFluxSeed.flavorRenderEvolution t) cloud

/-- DynamicFlux-driven blowup inherits the point-cloud non-collapse bound. -/
theorem controlledBlowup_nonCollapse
    (t : ℝ) (cloud : Finset PointCloudBlowup.ColoredPoint) :
    (controlledBlowup t cloud).card >= cloud.card / 2 := by
  simpa [controlledBlowup] using
    PointCloudBlowup.nonCollapse (DynamicFluxSeed.flavorRenderEvolution t) cloud

/-- Entropy of a point cloud after DynamicFlux-driven blowup. -/
def dynamicFluxEntropy
    (t : ℝ) (cloud : Finset PointCloudBlowup.ColoredPoint) : ℝ :=
  PointCloudBlowup.discreteEntropy (controlledBlowup t cloud)

/-- Entropy monotonicity is inherited once the DynamicFlux scale is ordered. -/
theorem dynamicFluxEntropy_monotone_of_flux_order
    {t1 t2 : ℝ} (cloud : Finset PointCloudBlowup.ColoredPoint)
    (hFlux : DynamicFluxSeed.flavorRenderEvolution t1 <=
      DynamicFluxSeed.flavorRenderEvolution t2) :
    dynamicFluxEntropy t2 cloud <= dynamicFluxEntropy t1 cloud := by
  simpa [dynamicFluxEntropy, controlledBlowup] using
    PointCloudBlowup.monotoneEntropyUnderFlow
      (DynamicFluxSeed.flavorRenderEvolution t1)
      (DynamicFluxSeed.flavorRenderEvolution t2)
      cloud hFlux

/-- Warning artifact emitted by the formula bridge. -/
def dynamicFluxWarningArtifact : WarningExchangeConnector.WarningExchangeArtifact :=
  WarningExchangeConnector.buildArtifact
    [ WarningExchangeConnector.WarningClass.importClosureGap,
      WarningExchangeConnector.WarningClass.endpointChainGap ]

/-- The endpoint obligation emitted by the warning-exchange component. -/
def endpointBridgeObligation : WarningExchangeConnector.ProofObligation where
  tag := "endpoint-bridge"
  description := "connect source theorem surface to Millennium endpoint"

theorem dynamicFluxWarning_has_endpoint_bridge :
    ∃ o, o ∈ dynamicFluxWarningArtifact.obligations ∧ o.tag = "endpoint-bridge" := by
  refine ⟨endpointBridgeObligation, ?_, rfl⟩
  simp [dynamicFluxWarningArtifact, WarningExchangeConnector.buildArtifact,
    WarningExchangeConnector.exchange, endpointBridgeObligation]

/-- Minimal bidirectional topology from seed formula to endpoint feed. -/
def dynamicFluxTopology : WarningExchangeConnector.ConnectorTopology where
  nodes :=
    [ "DynamicFluxSeed",
      "PointCloudBlowup",
      "WarningExchangeConnector",
      "SU3TorusConnector",
      "ContinuumMassGapProgram",
      "MillenniumCore" ]
  edges :=
    [ { src := "DynamicFluxSeed", dst := "PointCloudBlowup" },
      { src := "PointCloudBlowup", dst := "DynamicFluxSeed" },
      { src := "DynamicFluxSeed", dst := "WarningExchangeConnector" },
      { src := "WarningExchangeConnector", dst := "DynamicFluxSeed" },
      { src := "WarningExchangeConnector", dst := "ContinuumMassGapProgram" },
      { src := "ContinuumMassGapProgram", dst := "WarningExchangeConnector" },
      { src := "DynamicFluxSeed", dst := "SU3TorusConnector" },
      { src := "SU3TorusConnector", dst := "DynamicFluxSeed" },
      { src := "ContinuumMassGapProgram", dst := "MillenniumCore" },
      { src := "MillenniumCore", dst := "ContinuumMassGapProgram" } ]

/-- Two-step path from the formula seed through warnings into continuum endpoint packaging. -/
def seedWarningContinuumPath : WarningExchangeConnector.CrossPath where
  src := "DynamicFluxSeed"
  mid := "WarningExchangeConnector"
  dst := "ContinuumMassGapProgram"

theorem seedWarningContinuumPath_realized :
    WarningExchangeConnector.realizesCrossPath dynamicFluxTopology seedWarningContinuumPath := by
  simp [seedWarningContinuumPath, dynamicFluxTopology,
    WarningExchangeConnector.realizesCrossPath, WarningExchangeConnector.hasEdge]

theorem seed_warning_bidirectional :
    WarningExchangeConnector.bidirectionalFor
      dynamicFluxTopology "DynamicFluxSeed" "WarningExchangeConnector" := by
  simp [dynamicFluxTopology, WarningExchangeConnector.bidirectionalFor,
    WarningExchangeConnector.hasEdge]

theorem torus_branch_tag_available :
    SU3TorusConnector.hasConnectorTag "CONNECTOR_TAG::torus-branch-compat" := by
  simp [SU3TorusConnector.hasConnectorTag, SU3TorusConnector.connectorTags]

/-- Canonical obligation map discharged by the bridge itself. -/
structure DynamicFluxClayObligationMap where
  seed_specialization :
    ∀ t : ℝ,
      DynamicFluxSeed.flavorRenderEvolution t =
        DynamicFluxSeed.metadataDerivative DynamicFluxSeed.flavorRenderParams
          (DynamicFluxSeed.flavorRenderGrowth t) 0
  pointcloud_noncollapse :
    ∀ (t : ℝ) (cloud : Finset PointCloudBlowup.ColoredPoint),
      (controlledBlowup t cloud).card >= cloud.card / 2
  entropy_monotone :
    ∀ {t1 t2 : ℝ} (cloud : Finset PointCloudBlowup.ColoredPoint),
      DynamicFluxSeed.flavorRenderEvolution t1 <=
        DynamicFluxSeed.flavorRenderEvolution t2 ->
      dynamicFluxEntropy t2 cloud <= dynamicFluxEntropy t1 cloud
  endpoint_warning :
    ∃ o, o ∈ dynamicFluxWarningArtifact.obligations ∧ o.tag = "endpoint-bridge"
  clay_path_realized :
    WarningExchangeConnector.realizesCrossPath dynamicFluxTopology seedWarningContinuumPath
  seed_warning_bidirectional :
    WarningExchangeConnector.bidirectionalFor
      dynamicFluxTopology "DynamicFluxSeed" "WarningExchangeConnector"
  torus_branch_tag :
    SU3TorusConnector.hasConnectorTag "CONNECTOR_TAG::torus-branch-compat"

/-- The bridge obligations that follow directly from the current Lean modules. -/
def canonicalObligationMap : DynamicFluxClayObligationMap where
  seed_specialization := DynamicFluxSeed.flavorRenderEvolution_is_seed_specialization
  pointcloud_noncollapse := controlledBlowup_nonCollapse
  entropy_monotone := fun cloud hFlux =>
    dynamicFluxEntropy_monotone_of_flux_order cloud hFlux
  endpoint_warning := dynamicFluxWarning_has_endpoint_bridge
  clay_path_realized := seedWarningContinuumPath_realized
  seed_warning_bidirectional := seed_warning_bidirectional
  torus_branch_tag := torus_branch_tag_available

/--
Full proof vessel: DynamicFlux supplies the bridge obligations, while the real
Clay endpoint remains supplied by the standard backward endpoint obligations.
-/
structure DynamicFluxToClayProofVessel
    (G : Type) [CompactSimpleGaugeGroup G] where
  obligationMap : DynamicFluxClayObligationMap
  endpointObligations : BackwardEndpointObligations G
  warningConnector : WarningExchangeConnector.EndpointWarningExchangeConnector G
  torusConnector : SU3TorusConnector.SU3TorusEndpointConnector G

/-- Build the vessel from the genuine backward endpoint checklist. -/
def DynamicFluxToClayProofVessel.ofEndpointObligations
    {G : Type} [CompactSimpleGaugeGroup G]
    (B : BackwardEndpointObligations G) :
    DynamicFluxToClayProofVessel G where
  obligationMap := canonicalObligationMap
  endpointObligations := B
  warningConnector :=
    { artifact := dynamicFluxWarningArtifact
      endpointWitness := B.proves_target }
  torusConnector := SU3TorusConnector.ofEndpoint B.proves_target

theorem DynamicFluxToClayProofVessel.proves_target_via_endpoint
    {G : Type} [CompactSimpleGaugeGroup G]
    (V : DynamicFluxToClayProofVessel G) :
    YangMillsExistenceAndMassGap G :=
  V.endpointObligations.proves_target

theorem DynamicFluxToClayProofVessel.proves_target_via_warning
    {G : Type} [CompactSimpleGaugeGroup G]
    (V : DynamicFluxToClayProofVessel G) :
    YangMillsExistenceAndMassGap G :=
  V.warningConnector.proves_target

theorem DynamicFluxToClayProofVessel.proves_target_via_torus
    {G : Type} [CompactSimpleGaugeGroup G]
    (V : DynamicFluxToClayProofVessel G) :
    YangMillsExistenceAndMassGap G :=
  V.torusConnector.proves_target

end

end DynamicFluxClayBridge