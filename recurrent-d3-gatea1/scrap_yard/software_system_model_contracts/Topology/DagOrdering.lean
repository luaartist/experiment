/-!
# SoftwareSystemModel.Topology.DagOrdering
# Compartment 3.1: Service Microservice Graph & DAG Edge Relations
-/

namespace SoftwareSystemModel.Topology.DagOrdering

/-- System Microservice Node Identifiers. -/
inductive ServiceNode where
  | IngressGateway
  | AuthValidator
  | FeatureExtractor
  | MutagenTournament
  | GpuDispatcher
  | TensorEngine
  | LedgerSink
deriving DecidableEq, Repr

/-- Canonical directed pipeline edge relation. -/
def PipelineEdge : ServiceNode → ServiceNode → Prop
  | .IngressGateway,    .AuthValidator      => True
  | .AuthValidator,     .FeatureExtractor   => True
  | .FeatureExtractor,  .MutagenTournament  => True
  | .MutagenTournament, .GpuDispatcher      => True
  | .GpuDispatcher,     .TensorEngine       => True
  | .TensorEngine,      .LedgerSink         => True
  | _,                  _                   => False

instance (u v : ServiceNode) : Decidable (PipelineEdge u v) :=
  match u, v with
  | .IngressGateway,    .AuthValidator      => isTrue True.intro
  | .AuthValidator,     .FeatureExtractor   => isTrue True.intro
  | .FeatureExtractor,  .MutagenTournament  => isTrue True.intro
  | .MutagenTournament, .GpuDispatcher      => isTrue True.intro
  | .GpuDispatcher,     .TensorEngine       => isTrue True.intro
  | .TensorEngine,      .LedgerSink         => isTrue True.intro
  | .IngressGateway,    .IngressGateway     => isFalse False.elim
  | .IngressGateway,    .FeatureExtractor   => isFalse False.elim
  | .IngressGateway,    .MutagenTournament  => isFalse False.elim
  | .IngressGateway,    .GpuDispatcher      => isFalse False.elim
  | .IngressGateway,    .TensorEngine       => isFalse False.elim
  | .IngressGateway,    .LedgerSink         => isFalse False.elim
  | .AuthValidator,     .IngressGateway     => isFalse False.elim
  | .AuthValidator,     .AuthValidator      => isFalse False.elim
  | .AuthValidator,     .MutagenTournament  => isFalse False.elim
  | .AuthValidator,     .GpuDispatcher      => isFalse False.elim
  | .AuthValidator,     .TensorEngine       => isFalse False.elim
  | .AuthValidator,     .LedgerSink         => isFalse False.elim
  | .FeatureExtractor,  .IngressGateway     => isFalse False.elim
  | .FeatureExtractor,  .AuthValidator      => isFalse False.elim
  | .FeatureExtractor,  .FeatureExtractor   => isFalse False.elim
  | .FeatureExtractor,  .GpuDispatcher      => isFalse False.elim
  | .FeatureExtractor,  .TensorEngine       => isFalse False.elim
  | .FeatureExtractor,  .LedgerSink         => isFalse False.elim
  | .MutagenTournament, .IngressGateway     => isFalse False.elim
  | .MutagenTournament, .AuthValidator      => isFalse False.elim
  | .MutagenTournament, .FeatureExtractor   => isFalse False.elim
  | .MutagenTournament, .MutagenTournament  => isFalse False.elim
  | .MutagenTournament, .TensorEngine       => isFalse False.elim
  | .MutagenTournament, .LedgerSink         => isFalse False.elim
  | .GpuDispatcher,     .IngressGateway     => isFalse False.elim
  | .GpuDispatcher,     .AuthValidator      => isFalse False.elim
  | .GpuDispatcher,     .FeatureExtractor   => isFalse False.elim
  | .GpuDispatcher,     .MutagenTournament  => isFalse False.elim
  | .GpuDispatcher,     .GpuDispatcher      => isFalse False.elim
  | .GpuDispatcher,     .LedgerSink         => isFalse False.elim
  | .TensorEngine,      .IngressGateway     => isFalse False.elim
  | .TensorEngine,      .AuthValidator      => isFalse False.elim
  | .TensorEngine,      .FeatureExtractor   => isFalse False.elim
  | .TensorEngine,      .MutagenTournament  => isFalse False.elim
  | .TensorEngine,      .GpuDispatcher      => isFalse False.elim
  | .TensorEngine,      .TensorEngine       => isFalse False.elim
  | .LedgerSink,        _                   => isFalse False.elim

end SoftwareSystemModel.Topology.DagOrdering
