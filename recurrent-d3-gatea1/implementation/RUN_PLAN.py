"""Plan the runs: preregistered ARC run matrix + go_gate + quant smoke.

Level 0 - unit tests (local, already green: 111 passed):
    cd implementation && python3 -m pytest tests/ -q

Level 1 - go_gate baseline entry point (local):
    cd implementation/go_gate && go build -o bin/orchestrator cmd/orchestrator/main.go
    ./bin/orchestrator -port 8444 -audit_log /tmp/gate_audit.jsonl &
    curl -s localhost:8444/health
    curl -s -X POST localhost:8444/v1/tick -H 'Content-Type: application/json' \
      -d '{"tick_id":1,"timestamp":0,"model_id":"smoke","step_loss":0.05,
           "entropy_shannon":2.1,"spectral_gap":0.85,"activations_norm":1.2,
           "candidate_scores":{"arithmetic_head":0.95,"quimb_forensics":0.70},
           "delta_m":0.0,"u_novelty":0.0}'

Level 2 - quant smoke (local, host-agnostic core):
    cd implementation && python3 -m quant_core.run --node model-001 \
      --points ../729_FLAVOR_MATHEMATICAL_PROFILES/complete_evolution/evolution_data.json \
      --out /tmp/quant_smoke_test --max-points 22
    # verified: 20 pts processed, round_trip_error_max ~1e-16, 12 syndromes

Level 3 - ARC harness runs (local fixtures ONLY for debugging, NEVER competition evidence):
    cd implementation && python3 -m arc_phase1_cli --data-root <fixture> --split train --baseline
    # per competition_policy: local fixture/slice is NOT competition evidence.
    # Competition evidence requires: Modal cloud, full corpus, manifests.

Level 4 - Modal full-corpus competition runs (the real runs):
    # adapters/modal_app.py is INFRASTRUCTURE ONLY (dry-run by default).
    # Configure VOL_DATA_NAME / VOL_MODEL_NAME / GPU, then:
    cd implementation && modal run adapters/modal_app.py --execute
    # Required artifacts: corpus_manifest.json, model_manifest.json, kaggle_submission.json
    # adapters/kaggle_entry.py is the offline Kaggle mirror (no modal/network).

Run order for this session:
  1. Level 0 re-run (confirm still green after latest push).
  2. Level 1 go_gate build + health + 1 tick + audit log check.
  3. Level 2 quant smoke (already verified once; re-run to /tmp/quant_smoke_plan).
  4. Level 3 synthetic ARC fixture: no-reservoir search vs reservoir-guided
     ranking on a frozen family set, identical budgets (per experiments.md arms 2-3).
  5. Write RUN_PLAN_RESULTS.md with hashes, configs, pass/fail per checklist.md.
  6. Modal/Kaggle full-corpus runs remain TODO until volumes + corpus attached.
"""
