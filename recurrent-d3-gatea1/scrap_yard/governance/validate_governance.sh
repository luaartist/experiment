#!/bin/bash
#
# VLIW Governance Validation Script
# ==================================
#
# Validates compliance with the 7-phase governance protocol:
#   1. Checks for undocumented orphans
#   2. Verifies baseline kernel exists
#   3. Validates hardware fingerprint alignment
#   4. Checks for missing documentation
#   5. Reports governance status
#
# Usage:
#   ./validate_governance.sh [CYCLE_SIGNATURES.json]
#
# Exit codes:
#   0 - All checks passed
#   1 - Governance violation found
#   2 - Configuration error
#

set -euo pipefail

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Default paths
DEFAULT_SIGS_FILE="/home/ai-conceptions/workspace/.priv/vliw_lab/CYCLE_SIGNATURES.json"
DEFAULT_BACKUPS_DIR="/home/ai-conceptions/workspace/.priv/vliw_lab/backups"
DEFAULT_WORKING_DIR="/home/ai-conceptions/workspace/00_Anthropic_Takehome/11_submission_1328"

# Parse arguments
SIGS_FILE="${1:-$DEFAULT_SIGS_FILE}"
BACKUPS_DIR="${2:-$DEFAULT_BACKUPS_DIR}"
WORKING_DIR="${3:-$DEFAULT_WORKING_DIR}"

# Counters
PASS_COUNT=0
FAIL_COUNT=0
WARN_COUNT=0

echo "╔════════════════════════════════════════════════════════════╗"
echo "║            VLIW GOVERNANCE VALIDATION                      ║"
echo "╚════════════════════════════════════════════════════════════╝"
echo ""
echo "Configuration:"
echo "  Signatures: $SIGS_FILE"
echo "  Backups:    $BACKUPS_DIR"
echo "  Working:    $WORKING_DIR"
echo ""

# Check if jq is available
if ! command -v jq &> /dev/null; then
    echo -e "${RED}ERROR: jq is required but not installed${NC}"
    exit 2
fi

# Check if signatures file exists
if [ ! -f "$SIGS_FILE" ]; then
    echo -e "${RED}ERROR: CYCLE_SIGNATURES.json not found: $SIGS_FILE${NC}"
    exit 2
fi

echo "═══════════════════════════════════════════════════════════"
echo "CHECK 1: Undocumented Orphans"
echo "───────────────────────────────────────────────────────────"

# Find orphans without documented hypotheses
ORPHAN_COUNT=$(jq '[.milestones | to_entries[] | select(.value.status == "orphan")] | length' "$SIGS_FILE" 2>/dev/null || echo "0")

if [ "$ORPHAN_COUNT" -gt 0 ]; then
    echo "Found $ORPHAN_COUNT orphan kernel(s):"

    # Check each orphan for documentation
    UNDOCUMENTED=0
    while IFS= read -r orphan_info; do
        name=$(echo "$orphan_info" | jq -r '.key')
        delta=$(echo "$orphan_info" | jq -r '.value.delta')
        notes=$(echo "$orphan_info" | jq -r '.value.notes // "none"')
        interpretation=$(echo "$orphan_info" | jq -r '.value.interpretation // "none"')

        # Check if properly documented
        if [[ "$interpretation" == "none" || "$interpretation" == "null" ]]; then
            echo -e "  ${YELLOW}⚠ $name: Δ$delta cycles - MISSING INTERPRETATION${NC}"
            ((UNDOCUMENTED++))
        else
            echo -e "  ${GREEN}✓ $name: Δ$delta cycles - documented${NC}"
        fi
    done < <(jq -c '.milestones | to_entries[] | select(.value.status == "orphan")' "$SIGS_FILE")

    if [ "$UNDOCUMENTED" -gt 0 ]; then
        echo -e "\n${RED}❌ FAIL: $UNDOCUMENTED orphan(s) missing interpretation${NC}"
        echo ""
        echo "REQUIRED ACTION:"
        echo "  Each orphan must have 'interpretation' field explaining why it failed."
        echo "  Add interpretation to CYCLE_SIGNATURES.json for each orphan."
        ((FAIL_COUNT++))
    else
        echo -e "\n${GREEN}✓ PASS: All orphans properly documented${NC}"
        ((PASS_COUNT++))
    fi
else
    echo -e "${GREEN}✓ PASS: No orphan kernels found${NC}"
    ((PASS_COUNT++))
fi

echo ""
echo "═══════════════════════════════════════════════════════════"
echo "CHECK 2: Baseline Kernel Verification"
echo "───────────────────────────────────────────────────────────"

BASELINE_CYCLES=$(jq '.milestones.baseline.cycles // 0' "$SIGS_FILE")
BASELINE_FILE=$(jq -r '.milestones.baseline.file // "unknown"' "$SIGS_FILE")

echo "Expected baseline: $BASELINE_CYCLES cycles"
echo "Documented file:   $BASELINE_FILE"

# Check if baseline backup exists
if [ -d "$BACKUPS_DIR" ]; then
    BASELINE_BACKUPS=$(find "$BACKUPS_DIR" -name "*baseline*.py" 2>/dev/null | wc -l)

    if [ "$BASELINE_BACKUPS" -gt 0 ]; then
        echo -e "${GREEN}✓ PASS: Found $BASELINE_BACKUPS baseline backup(s)${NC}"
        find "$BACKUPS_DIR" -name "*baseline*.py" -exec basename {} \; | while read f; do
            echo "  - $f"
        done
        ((PASS_COUNT++))
    else
        echo -e "${RED}❌ FAIL: No baseline backup found in $BACKUPS_DIR${NC}"
        echo "REQUIRED ACTION: Create baseline backup before experiments"
        ((FAIL_COUNT++))
    fi
else
    echo -e "${YELLOW}⚠ WARNING: Backups directory not found: $BACKUPS_DIR${NC}"
    ((WARN_COUNT++))
fi

echo ""
echo "═══════════════════════════════════════════════════════════"
echo "CHECK 3: Hardware Fingerprint Alignment"
echo "───────────────────────────────────────────────────────────"

STORED_FP=$(jq -r '.hardware_fingerprint.fingerprint_hash // "unknown"' "$SIGS_FILE")
echo "Stored fingerprint: $STORED_FP"

# Try to compute current fingerprint
if [ -f "$WORKING_DIR/perf_takehome.py" ]; then
    # Extract fingerprint from Python file if available
    CURRENT_FP=$(python3 -c "
import sys
sys.path.insert(0, '$WORKING_DIR')
try:
    import perf_takehome as pt
    # Try to access hardware fingerprint
    if hasattr(pt, '_HARDWARE_FINGERPRINT'):
        print(pt._HARDWARE_FINGERPRINT)
    elif hasattr(pt, 'compute_hardware_fingerprint'):
        print(pt.compute_hardware_fingerprint())
    else:
        # Compute from slot limits
        import hashlib
        import json
        SLOT_LIMITS = {'alu': 12, 'valu': 6, 'load': 2, 'store': 2, 'flow': 1, 'debug': 64}
        fp_data = json.dumps(SLOT_LIMITS, sort_keys=True)
        print('sha256:' + hashlib.sha256(fp_data.encode()).hexdigest()[:12])
except Exception as e:
    print(f'error:{e}')
" 2>/dev/null || echo "error:import_failed")

    if [[ "$CURRENT_FP" == error:* ]]; then
        echo -e "${YELLOW}⚠ WARNING: Could not compute current fingerprint${NC}"
        echo "  Reason: ${CURRENT_FP#error:}"
        ((WARN_COUNT++))
    elif [[ "$STORED_FP" == "$CURRENT_FP" || "$STORED_FP" == "sha256:${CURRENT_FP#sha256:}" ]]; then
        echo "Current fingerprint:  $CURRENT_FP"
        echo -e "${GREEN}✓ PASS: Hardware fingerprints match${NC}"
        ((PASS_COUNT++))
    else
        echo "Current fingerprint:  $CURRENT_FP"
        echo -e "${RED}❌ FAIL: Hardware fingerprint MISMATCH${NC}"
        echo "REQUIRED ACTION: Hardware config changed - invalidate cached patterns"
        ((FAIL_COUNT++))
    fi
else
    echo -e "${YELLOW}⚠ WARNING: Working kernel not found at $WORKING_DIR/perf_takehome.py${NC}"
    ((WARN_COUNT++))
fi

echo ""
echo "═══════════════════════════════════════════════════════════"
echo "CHECK 4: Working Kernel Status"
echo "───────────────────────────────────────────────────────────"

# Find best working kernel
BEST_WORKING=$(jq -r '
  .milestones | to_entries[]
  | select(.value.status == "working")
  | "\(.value.cycles) \(.key)"
' "$SIGS_FILE" | sort -n | head -1)

if [ -n "$BEST_WORKING" ]; then
    BEST_CYCLES=$(echo "$BEST_WORKING" | cut -d' ' -f1)
    BEST_NAME=$(echo "$BEST_WORKING" | cut -d' ' -f2-)

    echo "Best working kernel: $BEST_NAME ($BEST_CYCLES cycles)"

    # Check delta from baseline
    DELTA=$((BEST_CYCLES - BASELINE_CYCLES))
    if [ "$DELTA" -lt 0 ]; then
        echo -e "${GREEN}✓ IMPROVEMENT: $DELTA cycles from baseline${NC}"
    elif [ "$DELTA" -eq 0 ]; then
        echo "  At baseline level"
    else
        echo -e "${YELLOW}⚠ REGRESSION: +$DELTA cycles from baseline${NC}"
    fi
    ((PASS_COUNT++))
else
    echo -e "${RED}❌ FAIL: No working kernels documented${NC}"
    ((FAIL_COUNT++))
fi

# Check target
TARGET_CYCLES=$(jq '.milestones.target.cycles // 0' "$SIGS_FILE")
if [ "$TARGET_CYCLES" -gt 0 ]; then
    GAP=$((BEST_CYCLES - TARGET_CYCLES))
    echo "Target: $TARGET_CYCLES cycles (gap: $GAP cycles)"
fi

echo ""
echo "═══════════════════════════════════════════════════════════"
echo "CHECK 5: Line Signature Coverage"
echo "───────────────────────────────────────────────────────────"

# Count milestones with line signatures
TOTAL_MILESTONES=$(jq '.milestones | length' "$SIGS_FILE")
WITH_SIGNATURES=$(jq '[.milestones | to_entries[] | select(.value.line_signatures | length > 0)] | length' "$SIGS_FILE")

echo "Milestones with line signatures: $WITH_SIGNATURES / $TOTAL_MILESTONES"

if [ "$WITH_SIGNATURES" -ge "$((TOTAL_MILESTONES / 2))" ]; then
    echo -e "${GREEN}✓ PASS: Adequate line signature coverage${NC}"
    ((PASS_COUNT++))
else
    echo -e "${YELLOW}⚠ WARNING: Low line signature coverage${NC}"
    echo "RECOMMENDED: Add line_signatures to remaining milestones"
    ((WARN_COUNT++))
fi

echo ""
echo "═══════════════════════════════════════════════════════════"
echo "CHECK 6: Inverse Analysis Documentation"
echo "───────────────────────────────────────────────────────────"

HAS_INVERSE=$(jq 'has("inverse_analysis")' "$SIGS_FILE")
if [ "$HAS_INVERSE" == "true" ]; then
    INVERSE_EXPERIMENTS=$(jq '[.inverse_analysis | to_entries[] | .value.experiment_candidates // [] | length] | add // 0' "$SIGS_FILE")
    echo "Inverse analysis present: Yes"
    echo "Documented experiment candidates: $INVERSE_EXPERIMENTS"
    echo -e "${GREEN}✓ PASS: Inverse analysis documented${NC}"
    ((PASS_COUNT++))
else
    echo -e "${YELLOW}⚠ WARNING: No inverse_analysis section found${NC}"
    echo "RECOMMENDED: Add inverse hypotheses for orphan experiments"
    ((WARN_COUNT++))
fi

echo ""
echo "╔════════════════════════════════════════════════════════════╗"
echo "║                    GOVERNANCE SUMMARY                       ║"
echo "╚════════════════════════════════════════════════════════════╝"
echo ""
echo -e "  ${GREEN}✓ PASSED:${NC}   $PASS_COUNT"
echo -e "  ${RED}❌ FAILED:${NC}   $FAIL_COUNT"
echo -e "  ${YELLOW}⚠ WARNINGS:${NC} $WARN_COUNT"
echo ""

if [ "$FAIL_COUNT" -gt 0 ]; then
    echo -e "${RED}═══════════════════════════════════════════════════════════${NC}"
    echo -e "${RED}        GOVERNANCE VALIDATION FAILED                         ${NC}"
    echo -e "${RED}═══════════════════════════════════════════════════════════${NC}"
    echo ""
    echo "Fix the issues above before proceeding with experiments."
    exit 1
elif [ "$WARN_COUNT" -gt 0 ]; then
    echo -e "${YELLOW}═══════════════════════════════════════════════════════════${NC}"
    echo -e "${YELLOW}        GOVERNANCE VALIDATION PASSED WITH WARNINGS          ${NC}"
    echo -e "${YELLOW}═══════════════════════════════════════════════════════════${NC}"
    echo ""
    echo "Consider addressing warnings for better compliance."
    exit 0
else
    echo -e "${GREEN}═══════════════════════════════════════════════════════════${NC}"
    echo -e "${GREEN}        GOVERNANCE VALIDATION PASSED                         ${NC}"
    echo -e "${GREEN}═══════════════════════════════════════════════════════════${NC}"
    echo ""
    echo "All governance checks passed. Ready for experiments."
    exit 0
fi
