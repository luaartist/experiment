
## SoftwareSystemModel / ARC integration (2026-09-21)

- `arc_spatial_orphans.py` is the ARC-specific Mutagen sidecar. It is separate
  from the cloned static `detect_orphans.py`, which scans source reachability.
  The spatial detector scores temporal frame variance multiplied by one minus
  the maximum correlation with recent 729-d state coordinates.
- `action_sieve()` is the runtime Compartment-11 guard. It only blocks an action
  signature after the same signature produced an observed `GAME_OVER` in the
  current trial; it does not infer hidden game rules.
- `metrics.csv` now records VLIW slots: primary action, speculative probe,
  orphan target, recovery phase, and sieve changes.
- `trial_log.json` / batch aggregates now record orphan count, sieve count, and
  fatal signatures. The append-oriented trial structure remains non-overwriting.
- Formal contract snapshots are under `scrap_yard/software_system_model_contracts/`:
  reservoir T3 separation, OrderSieve, AppendLedger, DAG ordering, and
  CorePipelineChain.

### Verified 4-game directed batch

`ls20,su15,sb26,tn36` at 20 steps each: 4/4 completed without runtime errors;
all remained `NOT_FINISHED` with zero Level 1 completions. Orphan detections:
18, 7, 8, 18 respectively. Escape activations: 0, 8, 9, 2 respectively.
The sieve remained at zero because no previously observed fatal signature was
encountered in this clean batch. This is telemetry, not a claim of task-solving.
