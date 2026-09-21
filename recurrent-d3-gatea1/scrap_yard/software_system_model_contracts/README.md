# SoftwareSystemModel Contract Snapshot

Cloned from the local `vessel-production/SoftwareSystemModel` repository.
These are reference contracts for the competition sidecar; the experiment does
not claim to recompile Lean from this branch.

- `Reservoir/T3DriveStateSeparation.lean` — reservoir distance/contractivity.
- `Trading/OrderSieve.lean` — bounded safety predicate.
- `Storage/AppendLedger.lean` — append-only commit length invariant.
- `Topology/DagOrdering.lean` — dependency ordering.
- `CorePipelineChain.lean` — typed end-to-end composition and ledger monotonicity.

Runtime mappings:

- `FadingMemoryReservoir` / `arc_spatial_orphans.py` → Reservoir + Mutagen.
- `action_sieve()` → Compartment 11 safety predicate, restricted to observed
  fatal action signatures so it does not guess hidden game rules.
- `trial_log.json`, `metrics.csv`, `aggregates.csv` → append-oriented evidence
  outputs; no existing trial files are overwritten by the runner.
- `arc_batch_runner.py` → CorePipelineChain-shaped orchestration.
