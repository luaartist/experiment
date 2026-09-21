# Staggered Store Fix Notes
**Date**: 2026-01-25
**Before**: 1328 cycles
**After**: 1327 cycles (1 cycle improvement)
**Status**: All 9 tests PASS

---

## Problem Identified
- Store 0 utilization: 2.4%
- Store 1 utilization: 0%
- Root cause: All 8 stores shared ONE address register (`tmp_store_addr`)
- This forced sequential execution - couldn't use both STORE slots

## Fix Applied

### 1. Dual Address Registers (line 820)
```python
# BEFORE:
tmp_store_addr = self.alloc_scratch("tmp_store_addr")

# AFTER:
tmp_store_addr_idx = self.alloc_scratch("tmp_store_addr_idx")  # For idx stores
tmp_store_addr_val = self.alloc_scratch("tmp_store_addr_val")  # For val stores
```

### 2. Staggered "Kissing Padding" Pattern (emit_store_block)
Based on bidirectional feeding patterns from TempleOS kernel manager:

```
Cycle N:   ALU → addr_idx           (compute idx address)
Cycle N+1: ALU → addr_val + STORE1  (addr_idx settled, store while computing val)
Cycle N+2: STORE2                   (addr_val settled, store it)
```

Key insight: Operations "kiss" at the boundary without colliding - one settles before the next uses it.

### 3. Same Pattern Applied to Final Store Section (lines 1138-1156)

---

## Why Only 1 Cycle Improvement?

**Visualizer Confirmed (1327 cycles)**:
- STORE utilization: 2.4% (UNCHANGED from before)
- STORE phase: cycles 1326-1327 (only 2 cycles at end)
- Both store channels now technically available but NOT being filled in parallel

**Root Cause Identified**: Data dependency chain, NOT address register conflict
- Stores depend on round computation completing first
- All stores queue at end because their SOURCE DATA isn't ready until rounds finish
- The dual registers allow parallel stores, but the scheduler sees no opportunity
- Stores are SERIALIZED by data dependencies, not by address register WAW hazards

**The 1 Cycle Saved**: Likely from reduced register pressure or minor scheduling improvement

**Next Steps to Get More Cycles**:
1. **Interleave stores INTO rounds** - store results of round N while computing round N+1
2. **Pipeline stores with computation** - overlap store latency with next round's ALU work
3. **Router Integration** - spread operations across underutilized slots proactively

---

## Files Modified
- `perf_takehome.py` - Main implementation

## Backup Location
- `backups/perf_takehome_1327_staggered_stores_YYYYMMDD_HHMMSS.py`

## Reference Files Consulted
- `/workspace/TempleOS/capture_layer/core/templeos_kernel_manager.py` - step() pattern
- `/workspace/TempleOS/capture_layer/core/bidirectional_function_registry.py` - Direction enum, conflict resolution
