# Go Gate Orchestrator (`go_gate`)

Baseline single-entry-point HTTP daemon and control plane for the reservoir-assisted ARC / TPH evaluation pipeline.

Adapted directly from the `vessel-production/Go_Red` architecture and the `Coinbase L2 / TPH Sniper` risk engine, this Go service provides a durable, compiled baseline that insulates upstream model updates from downstream evaluations.

## Endpoints

- **`GET /health`**: Returns engine status, `regulator_state` (false = RUN, true = HALT), `total_ticks`, `current_flux`, `trip_count`, and cumulative candidate leaderboard.
- **`POST /v1/tick`**: Ingests a model tick event payload (`TickPayload`):
  - Calculates DynamicFlux differential evolution: $G'(t) = S - \alpha \cdot G(t) + \Delta M + U - F$
  - Enforces F-stop regulator kill-switch (0=RUN, 1=HALT) when loss barrier is exceeded.
  - Automatically applies a $10\times$ penalty ($0.1$) to candidate scores during HALT states.
  - Ingests extensible VLIW 5D slots (`coord_5d`, `instruction_slot_id`, `vliw_architecture_map`, `slot_occupancy`, `telemetry_tags`).
  - Immutably computes a SHA256 digest of the raw payload and appends a structured entry to `gate_audit.jsonl`.

## Build and Run

```bash
cd /home/ai-conceptions/workspace/experiment/recurrent-d3-gatea1/implementation/go_gate
go build -o bin/orchestrator cmd/orchestrator/main.go
./bin/orchestrator -port 8444 -audit_log /path/to/audit.jsonl
```
