#!/usr/bin/env bash
# C1-v2 arm orchestrator -- commands frozen in
# tmp/paper_track/C1_V2_PREREGISTRATION.md ("Frozen launch commands").
# Sequential by design: one arm at a time, hard stop if an arm fails.
set -u
cd "$(dirname "$0")/.." || exit 2

BUDGET="--steps-from-baseline --baseline-fraction 2.0 --steps 342"

run_arm() {  # $1 = log path, rest = runner args
  local log="$1"; shift
  echo "[orchestrator] $(date -u +%FT%TZ) START $* -> $log"
  python3 arc_batch_runner.py $BUDGET --agent "$1" >"$log" 2>&1
  local rc=$?
  echo "[orchestrator] $(date -u +%FT%TZ) EXIT=$rc $*"
  return $rc
}

run_arm /tmp/c1v2_arm1.log null             || exit 1
run_arm /tmp/c1v2_arm2.log reservoir        || exit 1
run_arm /tmp/c1v2_arm3.log reservoir_profile || exit 1
echo "[orchestrator] $(date -u +%FT%TZ) ALL THREE ARMS COMPLETE"
