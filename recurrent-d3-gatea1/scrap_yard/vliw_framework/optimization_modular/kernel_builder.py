"""
Kernel Builder Module

Core VLIW kernel construction with data dependency tracking and signature tracing.

This module handles:
- VLIW instruction packing with slot limits
- Data dependency analysis (RAW/WAR hazards)
- Instruction repack optimization
- Signature tracking for debugging
"""

import hashlib
from typing import Any

from .constants import SLOT_LIMITS, VLEN, SCRATCH_SIZE
from .signature import SignatureTracker
from .temporal import TemporalFolder
from .stagger_controller import AdaptiveStaggerController

# Import DebugInfo from frozen_problem
try:
    from frozen_problem import DebugInfo
except ImportError:
    # Fallback definition if frozen_problem not available
    from dataclasses import dataclass

    @dataclass
    class DebugInfo:
        scratch_map: dict


class KernelBuilder:
    """
    VLIW Kernel Builder with data dependency tracking and optimization.

    Key features:
    - VLIW packing respecting slot limits
    - RAW/WAR hazard detection
    - Iterative repack optimization
    - Signature tracking for all 8 SIMD lanes
    - Temporal folding for cycle compression
    - Adaptive stagger control
    """

    def __init__(self):
        """Initialize the kernel builder with empty state."""
        self.instrs: list[dict] = []
        self.scratch: dict[str, int] = {}
        self.scratch_debug: dict[int, tuple[str, int]] = {}
        self.scratch_ptr: int = 0
        self.const_map: dict[int, int] = {}
        self.vconst_map: dict[int, int] = {}

        # Signature tracking for all 8 SIMD lanes
        self.sig_tracker = SignatureTracker()

        # Temporal folder for cycle compression
        self.temporal_folder = TemporalFolder()
        self.bundle_cycle = 0

        # Adaptive stagger controller
        self.stagger_controller = AdaptiveStaggerController()

    def debug_info(self) -> DebugInfo:
        """Return debug info for the machine simulator."""
        return DebugInfo(scratch_map=self.scratch_debug)

    # ========== SIGNATURE & ANALYSIS METHODS ==========

    def get_signature_summary(self) -> str:
        """Return signature tracking summary for all 8 lanes."""
        self.sig_tracker.detect_entanglement()
        self.sig_tracker.detect_temporal_clashes()
        return self.sig_tracker.get_summary()

    def get_temporal_summary(self) -> str:
        """Return temporal folding analysis summary."""
        return self.temporal_folder.get_summary()

    def get_full_analysis(self) -> str:
        """Return complete signature + temporal analysis."""
        lines = []
        lines.append(self.get_signature_summary())
        lines.append("")
        lines.append(self.get_temporal_summary())

        # Add clash mitigation hints
        hints = self.sig_tracker.get_clash_mitigation_hints()
        if hints:
            lines.append("\n=== CLASH MITIGATION HINTS ===")
            for hint in hints:
                lines.append(f"  {hint}")
        return "\n".join(lines)

    def hash_instructions(self, instrs: list, label: str = "") -> str:
        """
        Create a deterministic signature hash of an instruction list.
        Used to track what changes between build passes.

        Args:
            instrs: List of instruction bundles
            label: Optional label for logging

        Returns:
            MD5 hash string (12 chars)
        """
        sig_parts = []
        for i, bundle in enumerate(instrs):
            for engine in sorted(bundle.keys()):
                for slot in bundle[engine]:
                    sig_parts.append(f"{i}:{engine}:{slot}")
        sig_str = "|".join(sig_parts)
        sig_hash = hashlib.md5(sig_str.encode()).hexdigest()[:12]
        if label:
            print(f"[SIG:{label}] {len(instrs)} bundles, hash={sig_hash}")
        return sig_hash

    def diff_instructions(self, before: list, after: list, label: str = "") -> bool:
        """
        Compare two instruction lists and report what changed.

        Args:
            before: Original instruction list
            after: Modified instruction list
            label: Optional label for logging

        Returns:
            True if same operations (possibly reordered), False if changed
        """
        before_ops = []
        after_ops = []

        for i, bundle in enumerate(before):
            for engine in sorted(bundle.keys()):
                for slot in bundle[engine]:
                    before_ops.append((i, engine, slot))

        for i, bundle in enumerate(after):
            for engine in sorted(bundle.keys()):
                for slot in bundle[engine]:
                    after_ops.append((i, engine, slot))

        # Check if same operations exist (order-independent)
        before_set = set((e, str(s)) for _, e, s in before_ops)
        after_set = set((e, str(s)) for _, e, s in after_ops)

        added = after_set - before_set
        removed = before_set - after_set

        if added or removed:
            print(f"[DIFF:{label}] OPERATIONS CHANGED!")
            for op in removed:
                print(f"  REMOVED: {op}")
            for op in added:
                print(f"  ADDED: {op}")
            return False

        # Check if bundle positions changed
        moved = 0
        for i, (bi, be, bs) in enumerate(before_ops):
            ai, ae, as_ = after_ops[i] if i < len(after_ops) else (None, None, None)
            if bi != ai:
                moved += 1

        if moved > 0:
            print(f"[DIFF:{label}] {moved} ops changed bundle position (expected for repack)")
        else:
            print(f"[DIFF:{label}] No changes")

        return True

    # ========== DEPENDENCY ANALYSIS ==========

    def _get_slot_dependencies(self, engine: str, slot: tuple) -> tuple[set, set]:
        """
        Extract which scratch addresses a slot WRITES (dest) and READS (sources).

        VLIW rule: "Effects don't take place until END of cycle"
        So we can't READ a value that's being WRITTEN in the same cycle.

        Args:
            engine: Engine type (alu, valu, load, store, flow, debug)
            slot: Slot tuple (opcode, operands...)

        Returns:
            (writes: set of addresses, reads: set of addresses)
        """
        op = slot[0]
        writes: set[int] = set()
        reads: set[int] = set()

        if engine == "alu":
            # Scalar ALU: (op, dest, src1, src2)
            if len(slot) >= 2:
                writes.add(slot[1])  # dest
            if len(slot) >= 3:
                reads.add(slot[2])   # src1
            if len(slot) >= 4:
                reads.add(slot[3])   # src2

        elif engine == "valu":
            # Vector ALU: operates on VLEN addresses
            if len(slot) >= 2:
                for i in range(VLEN):
                    writes.add(slot[1] + i)  # dest[0..VLEN-1]
            if len(slot) >= 3:
                for i in range(VLEN):
                    reads.add(slot[2] + i)   # src1[0..VLEN-1]
            if len(slot) >= 4:
                for i in range(VLEN):
                    reads.add(slot[3] + i)   # src2[0..VLEN-1]

        elif engine == "load":
            if op == "const":
                # (const, dest, value) - writes dest, reads nothing
                writes.add(slot[1])
            elif op == "load":
                # (load, dest, addr_scratch)
                writes.add(slot[1])
                reads.add(slot[2])
            elif op == "vload":
                # (vload, dest, addr_scratch) - vector dest
                for i in range(VLEN):
                    writes.add(slot[1] + i)
                reads.add(slot[2])

        elif engine == "store":
            if op == "store":
                # (store, addr_scratch, src)
                reads.add(slot[1])
                reads.add(slot[2])
            elif op == "vstore":
                # (vstore, addr_scratch, src) - vector src
                reads.add(slot[1])
                for i in range(VLEN):
                    reads.add(slot[2] + i)

        elif engine == "flow":
            if op == "select":
                # (select, dest, cond, a, b)
                writes.add(slot[1])
                if len(slot) >= 3:
                    reads.add(slot[2])  # cond
                if len(slot) >= 4:
                    reads.add(slot[3])  # a
                if len(slot) >= 5:
                    reads.add(slot[4])  # b
            elif op == "vselect":
                # Vector select
                for i in range(VLEN):
                    writes.add(slot[1] + i)
                if len(slot) >= 3:
                    for i in range(VLEN):
                        reads.add(slot[2] + i)  # cond
                if len(slot) >= 4:
                    for i in range(VLEN):
                        reads.add(slot[3] + i)  # a
                if len(slot) >= 5:
                    for i in range(VLEN):
                        reads.add(slot[4] + i)  # b
            # pause, jump, cond_jump don't have scratch dependencies

        elif engine == "debug":
            # Debug comparisons read from scratch BEFORE writes are applied
            if op == "compare":
                reads.add(slot[1])
            elif op == "vcompare":
                for i in range(VLEN):
                    reads.add(slot[1] + i)

        return writes, reads

    # ========== VLIW BUILD METHOD ==========

    def build(
        self,
        slots: list[tuple[str, tuple]],
        vliw: bool = True,
        trace_deps: bool = False,
    ) -> list[dict]:
        """
        VLIW packing with DATA DEPENDENCY TRACKING + SIGNATURE TRACING.

        VLIW rule: "Effects don't take place until END of cycle"
        So if slot A WRITES to addr X, and slot B READS from addr X,
        they CANNOT be in the same bundle - B would read stale value.

        Args:
            slots: List of (engine, slot_tuple) pairs
            vliw: If True, pack into bundles; if False, one slot per bundle
            trace_deps: If True, log dependency decisions

        Returns:
            List of instruction bundles (dicts mapping engine -> slot list)
        """
        if not vliw:
            # Original behavior - one slot per bundle (always safe)
            return [{engine: [slot]} for engine, slot in slots]

        instrs = []
        current_bundle: dict = {}
        slot_counts = {e: 0 for e in SLOT_LIMITS}
        writes_this_cycle: set = set()
        bundle_id = 0

        for slot_idx, (engine, slot) in enumerate(slots):
            limit = SLOT_LIMITS.get(engine, 1)

            # Get this slot's dependencies
            writes, reads = self._get_slot_dependencies(engine, slot)

            # Check for data dependency violation
            conflict_addrs = reads & writes_this_cycle
            has_dependency = bool(conflict_addrs)

            # Check if slot fits in current bundle
            exceeds_limit = slot_counts[engine] >= limit

            # Signature trace: Log dependency decisions
            if trace_deps and (has_dependency or exceeds_limit):
                print(f"[SIG] Slot {slot_idx} ({engine}, {slot[0]}): FORCE NEW BUNDLE")
                if has_dependency:
                    print(f"       DEP CONFLICT: reads={reads} & writes={writes_this_cycle} = {conflict_addrs}")
                if exceeds_limit:
                    print(f"       SLOT LIMIT: {engine} count={slot_counts[engine]} >= limit={limit}")

            # Force new bundle if dependency violation OR slot limit exceeded
            if has_dependency or exceeds_limit:
                if current_bundle:
                    instrs.append(current_bundle)
                    bundle_id += 1
                current_bundle = {}
                slot_counts = {e: 0 for e in SLOT_LIMITS}
                writes_this_cycle = set()

            # Add slot to bundle
            if engine not in current_bundle:
                current_bundle[engine] = []
            current_bundle[engine].append(slot)
            slot_counts[engine] += 1
            writes_this_cycle.update(writes)

            if trace_deps:
                print(f"[SIG] Slot {slot_idx} ({engine}, {slot[0]}) -> Bundle {bundle_id}, writes_now={writes_this_cycle}")

        # Emit final bundle
        if current_bundle:
            instrs.append(current_bundle)

        if trace_deps:
            print(f"[SIG] Total bundles: {len(instrs)} from {len(slots)} slots")

        return instrs

    # ========== REPACK OPTIMIZATION ==========

    def analyze_and_repack(self, instrs: list, trace: bool = False) -> tuple[list, int]:
        """
        Post-build optimization: Pull independent operations backward into earlier cycles.

        Algorithm:
        1. Build cumulative write/read maps for each bundle
        2. For each bundle with available slots, scan later bundles for candidates
        3. Candidate is valid if: fits slot limit AND no RAW/WAR dependency
        4. Move qualifying operations backward, remove from source
        5. Clean up empty bundles

        Args:
            instrs: List of instruction bundles
            trace: If True, log moves

        Returns:
            (repacked_instrs, move_count)
        """
        if not instrs:
            return instrs, 0

        # Build write AND read history for each bundle
        writes_by_bundle = []
        reads_by_bundle = []
        for bundle in instrs:
            writes: set = set()
            reads: set = set()
            for engine, slots in bundle.items():
                for slot in slots:
                    slot_writes, slot_reads = self._get_slot_dependencies(engine, slot)
                    writes.update(slot_writes)
                    reads.update(slot_reads)
            writes_by_bundle.append(writes)
            reads_by_bundle.append(reads)

        moved_count = 0

        # Scan bundles looking for opportunities
        for target_idx in range(len(instrs) - 1):
            target_bundle = instrs[target_idx]

            # Calculate available slots in target
            available = {}
            for engine, limit in SLOT_LIMITS.items():
                current = len(target_bundle.get(engine, []))
                if current < limit:
                    available[engine] = limit - current

            if not available:
                continue

            # Scan later bundles for candidates
            for source_idx in range(target_idx + 1, len(instrs)):
                source_bundle = instrs[source_idx]

                # Compute intervening writes/reads
                intervening_writes: set = set()
                intervening_reads: set = set()
                for mid_idx in range(target_idx + 1, source_idx):
                    intervening_writes.update(writes_by_bundle[mid_idx])
                    intervening_reads.update(reads_by_bundle[mid_idx])

                # Forbidden addresses
                forbidden_reads = writes_by_bundle[target_idx] | intervening_writes | writes_by_bundle[source_idx]
                forbidden_writes = reads_by_bundle[target_idx] | intervening_reads | reads_by_bundle[source_idx]

                # Check each slot in source bundle
                for engine in list(source_bundle.keys()):
                    if engine not in available or available[engine] <= 0:
                        continue

                    slots_to_move = []
                    for slot in source_bundle[engine]:
                        slot_writes, slot_reads = self._get_slot_dependencies(engine, slot)

                        # RAW safe: must NOT read any address written between target and source
                        # WAR safe: must NOT write any address read between target and source
                        raw_safe = not (slot_reads & forbidden_reads)
                        war_safe = not (slot_writes & forbidden_writes)

                        if raw_safe and war_safe:
                            slots_to_move.append(slot)
                            if len(slots_to_move) >= available[engine]:
                                break

                    # Move qualifying slots
                    for slot in slots_to_move:
                        if engine not in target_bundle:
                            target_bundle[engine] = []
                        target_bundle[engine].append(slot)
                        available[engine] -= 1

                        # Update tracking
                        slot_writes, slot_reads = self._get_slot_dependencies(engine, slot)
                        writes_by_bundle[target_idx].update(slot_writes)
                        reads_by_bundle[target_idx].update(slot_reads)

                        # Remove from source
                        source_bundle[engine].remove(slot)
                        if not source_bundle[engine]:
                            del source_bundle[engine]

                        moved_count += 1

                        if trace:
                            print(f"[REPACK] Moved {engine} op from bundle {source_idx} to {target_idx}")

        # Remove empty bundles
        repacked = [b for b in instrs if b]

        if trace or moved_count > 0:
            print(f"[REPACK] Moved {moved_count} operations, {len(instrs)} -> {len(repacked)} bundles")

        return repacked, moved_count

    def iterative_repack(
        self, instrs: list, trace: bool = False, max_iterations: int = 20
    ) -> list:
        """
        Run analyze_and_repack iteratively until convergence.

        This catches opportunities that single-pass repack misses:
        - After moving op A to bundle X, new empty slots appear in bundle Y
        - After removing empty bundles, bundle indices shift

        Args:
            instrs: List of instruction bundles
            trace: If True, log progress
            max_iterations: Maximum repack passes

        Returns:
            Optimally repacked instruction list
        """
        current = instrs
        total_moved = 0
        iteration = 0
        prev_bundle_count = len(instrs)

        while iteration < max_iterations:
            iteration += 1
            repacked, moved = self.analyze_and_repack(current, trace=False)
            total_moved += moved

            # Converge if no moves OR bundle count isn't decreasing
            if moved == 0 or len(repacked) >= prev_bundle_count:
                if moved > 0:
                    current = repacked
                break

            prev_bundle_count = len(repacked)
            current = repacked

        if trace or total_moved > 0:
            print(f"[ITERATIVE REPACK] {iteration} passes, moved {total_moved} total, {len(instrs)} -> {len(current)} bundles")

        return current

    # ========== INSTRUCTION EMISSION ==========

    def add(self, engine: str, slot: tuple) -> None:
        """
        Add a single instruction slot as a new bundle.

        Args:
            engine: Engine type
            slot: Slot tuple
        """
        self.instrs.append({engine: [slot]})

    # ========== SCRATCH ALLOCATION ==========

    def alloc_scratch(self, name: str = None, length: int = 1) -> int:
        """
        Allocate scratch space (like register allocation).

        Args:
            name: Optional name for debugging
            length: Number of words to allocate

        Returns:
            Starting address of allocated space
        """
        addr = self.scratch_ptr
        if name is not None:
            self.scratch[name] = addr
            self.scratch_debug[addr] = (name, length)
        self.scratch_ptr += length
        assert self.scratch_ptr <= SCRATCH_SIZE, "Out of scratch space"
        return addr

    def alloc_scratch_vec(self, name: str = None) -> int:
        """
        Allocate VLEN-sized vector scratch space.

        Args:
            name: Optional name for debugging

        Returns:
            Starting address of allocated vector
        """
        return self.alloc_scratch(name, VLEN)

    def scratch_const(self, val: int, name: str = None) -> int:
        """
        Allocate and initialize a scalar constant.

        Args:
            val: Constant value
            name: Optional name for debugging

        Returns:
            Address of constant
        """
        if val not in self.const_map:
            addr = self.alloc_scratch(name)
            self.add("load", ("const", addr, val))
            self.const_map[val] = addr
        return self.const_map[val]

    def scratch_const_vec(self, val: int, name: str = None) -> int:
        """
        Allocate vector constant (broadcast scalar to VLEN elements).

        Args:
            val: Scalar value to broadcast
            name: Optional name for debugging

        Returns:
            Address of vector constant
        """
        if val not in self.vconst_map:
            scalar_addr = self.scratch_const(val)
            vec_addr = self.alloc_scratch_vec(name)
            self.add("valu", ("vbroadcast", vec_addr, scalar_addr))
            self.vconst_map[val] = vec_addr
        return self.vconst_map[val]


# ============================================================================
# EXPORTS
# ============================================================================

__all__ = ["KernelBuilder"]
