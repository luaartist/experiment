"""
Signature Tracking System - Based on Multi-Kernel Quantum Architecture

Like the 6 Wolfram kernel types (V, C, F, 5D, D, T), we track 8 SIMD lane types.
Each lane has a signature that tracks its operation type and dependencies.
"""
from collections import defaultdict
from enum import Enum

# Import VLEN from problem module
try:
    from problem import VLEN
except ImportError:
    VLEN = 8  # Default for standalone testing


class SignatureType(Enum):
    """8 signature types for VLEN=8 SIMD lanes (like 6 Wolfram kernels + 2)"""
    IDX_LOAD = "I"      # Lane 0: Load batch indices from memory
    VAL_LOAD = "V"      # Lane 1: Load batch values from memory
    GATHER = "G"        # Lane 2: Gather node values from forest (indirect)
    XOR = "X"           # Lane 3: XOR val with node_val
    HASH = "H"          # Lane 4: Hash computation (6 stages)
    ALU = "A"           # Lane 5: Arithmetic (%, ==, *, +)
    FLOW = "F"          # Lane 6: Flow control (vselect)
    STORE = "S"         # Lane 7: Store back to memory


class TemporalSignature(Enum):
    """
    Temporal sub-signatures for finer-grained scheduling (like Fibonacci orbits).
    """
    # Temporal phase 0: Initial loads
    LOAD_PHASE_0 = "L0"
    LOAD_PHASE_1 = "L1"

    # Temporal phase 1: Gather
    GATHER_PHASE = "GP"

    # Temporal phase 2: Hash pipeline
    HASH_STAGE_01 = "H01"
    HASH_STAGE_23 = "H23"
    HASH_STAGE_45 = "H45"

    # Temporal phase 3: Navigation
    NAV_MOD = "NM"
    NAV_MUL = "NX"
    NAV_ADD = "N+"
    NAV_WRAP = "NW"

    # Temporal phase 4: Flow control
    FLOW_SELECT = "FS"

    # Temporal phase 5: Final store
    STORE_IDX = "SI"
    STORE_VAL = "SV"


# Map temporal signatures to compatible groups (like Fibonacci orbit decomposition)
TEMPORAL_ORBIT_GROUPS = {
    0: {TemporalSignature.LOAD_PHASE_0, TemporalSignature.FLOW_SELECT},
    1: {TemporalSignature.LOAD_PHASE_1, TemporalSignature.GATHER_PHASE},
    2: {TemporalSignature.HASH_STAGE_01, TemporalSignature.NAV_MOD},
    3: {TemporalSignature.HASH_STAGE_23},
    4: {TemporalSignature.HASH_STAGE_45, TemporalSignature.NAV_MUL, TemporalSignature.NAV_ADD},
    5: {TemporalSignature.NAV_WRAP, TemporalSignature.STORE_IDX, TemporalSignature.STORE_VAL},
}


class LaneSignature:
    """Track signature for one SIMD lane through the pipeline"""
    def __init__(self, lane_id: int, sig_type: SignatureType):
        self.lane_id = lane_id
        self.sig_type = sig_type
        self.writes = set()
        self.reads = set()
        self.entangled = set()
        self.operations = []
        self.cycle_timeline = []
        self.first_cycle = None
        self.last_cycle = None

    def add_operation(self, op_name: str, writes: set, reads: set, cycle: int = None):
        """Track an operation and its dependencies with optional timing"""
        self.writes.update(writes)
        self.reads.update(reads)
        self.operations.append((op_name, writes, reads))
        if cycle is not None:
            self.cycle_timeline.append((cycle, op_name, writes, reads))
            if self.first_cycle is None or cycle < self.first_cycle:
                self.first_cycle = cycle
            if self.last_cycle is None or cycle > self.last_cycle:
                self.last_cycle = cycle

    def get_signature_string(self) -> str:
        return f"[{self.sig_type.value}:{self.lane_id}]"

    def get_timing_string(self) -> str:
        if self.first_cycle is not None and self.last_cycle is not None:
            return f"[cycles {self.first_cycle}-{self.last_cycle}]"
        return "[no timing]"


class SignatureTracker:
    """
    Track all 8 SIMD lanes through the pipeline.

    Like Quantum Core Coordination: Q(c) = Σ K_i(t) · L_i · E_ij
    """
    def __init__(self):
        self.lanes = {}
        self.current_stage = None
        self.stage_history = []
        self.current_cycle = 0
        self.cycle_clashes = {}
        self.clash_hotspots = []

    def start_stage(self, stage_name: str):
        self.current_stage = stage_name
        self.stage_history.append(stage_name)

    def advance_cycle(self, cycle: int = None):
        if cycle is not None:
            self.current_cycle = cycle
        else:
            self.current_cycle += 1

    def track_lane(self, lane_id: int, sig_type: SignatureType,
                   writes: set = None, reads: set = None, op_name: str = None,
                   cycle: int = None):
        if lane_id not in self.lanes:
            self.lanes[lane_id] = LaneSignature(lane_id, sig_type)

        lane = self.lanes[lane_id]
        if writes or reads:
            op_cycle = cycle if cycle is not None else self.current_cycle
            lane.add_operation(op_name or self.current_stage,
                              writes or set(), reads or set(), op_cycle)

    def detect_entanglement(self):
        """Find lanes that share dependencies"""
        for i in range(VLEN):
            for j in range(i + 1, VLEN):
                if i in self.lanes and j in self.lanes:
                    lane_i = self.lanes[i]
                    lane_j = self.lanes[j]
                    shared = (lane_i.reads & lane_j.writes) | (lane_j.reads & lane_i.writes)
                    if shared:
                        lane_i.entangled.add(j)
                        lane_j.entangled.add(i)

    def detect_temporal_clashes(self):
        """Find clashes that happen at the same cycle"""
        self.cycle_clashes = {}
        for lane_id, lane in self.lanes.items():
            for (cycle, op_name, writes, reads) in lane.cycle_timeline:
                if cycle not in self.cycle_clashes:
                    self.cycle_clashes[cycle] = {'writes': {}, 'reads': {}}
                for addr in writes:
                    if addr not in self.cycle_clashes[cycle]['writes']:
                        self.cycle_clashes[cycle]['writes'][addr] = []
                    self.cycle_clashes[cycle]['writes'][addr].append(lane_id)
                for addr in reads:
                    if addr not in self.cycle_clashes[cycle]['reads']:
                        self.cycle_clashes[cycle]['reads'][addr] = []
                    self.cycle_clashes[cycle]['reads'][addr].append(lane_id)

        clash_counts = []
        for cycle, data in self.cycle_clashes.items():
            conflicts = 0
            for addr, writers in data['writes'].items():
                if addr in data['reads']:
                    conflicts += len(writers) * len(data['reads'][addr])
            if conflicts > 0:
                clash_counts.append((cycle, conflicts))
        self.clash_hotspots = sorted(clash_counts, key=lambda x: -x[1])[:5]

    def get_clash_mitigation_hints(self) -> list:
        hints = []
        for cycle, conflicts in self.clash_hotspots:
            hints.append(f"Cycle {cycle}: {conflicts} conflicts - consider reordering")
        return hints

    def get_summary(self) -> str:
        lines = [f"=== SIGNATURE TRACKER: {len(self.stage_history)} stages ==="]
        for lane_id in sorted(self.lanes.keys()):
            lane = self.lanes[lane_id]
            ent_str = ",".join(str(e) for e in sorted(lane.entangled)) if lane.entangled else "none"
            timing_str = lane.get_timing_string()
            lines.append(f"  Lane {lane_id} {lane.get_signature_string()} {timing_str}: "
                        f"writes={len(lane.writes)}, reads={len(lane.reads)}, "
                        f"entangled=[{ent_str}]")

        if self.clash_hotspots:
            lines.append(f"\n  === CLASH HOTSPOTS (top {len(self.clash_hotspots)}) ===")
            for cycle, conflicts in self.clash_hotspots:
                lines.append(f"    Cycle {cycle}: {conflicts} conflicts - reorder candidate")

        return "\n".join(lines)

    def touch_section(self, section: str):
        if not hasattr(self, 'section_touch_counts'):
            self.section_touch_counts = {}
        self.section_touch_counts[section] = self.section_touch_counts.get(section, 0) + 1


class SignatureDatabase:
    """
    Precomputed compatibility matrix for O(1) scheduling decisions.
    """
    CONFLICTS = {
        0: {2, 5, 7},
        1: {3, 4, 5, 7},
        2: {0, 3, 5, 6},
        3: {1, 2, 4, 5, 7},
        4: {1, 3, 5, 6, 7},
        5: {0, 1, 2, 3, 4, 6, 7},
        6: {2, 4, 5, 7},
        7: {0, 1, 3, 4, 5, 6},
    }

    INDEPENDENT_SETS = [
        frozenset({0, 1, 6}),
        frozenset({0, 3, 6}),
        frozenset({2, 7}),
        frozenset({2, 4}),
        frozenset({5}),
    ]

    @classmethod
    def can_run_together(cls, lane_a: int, lane_b: int) -> bool:
        if lane_a == lane_b:
            return True
        return lane_b not in cls.CONFLICTS.get(lane_a, set())

    @classmethod
    def get_compatible_lanes(cls, lane_id: int) -> set:
        all_lanes = set(range(8))
        conflicts = cls.CONFLICTS.get(lane_id, set())
        return all_lanes - conflicts - {lane_id}

    @classmethod
    def find_best_independent_set(cls, required_lanes: set) -> frozenset:
        best = frozenset()
        for iset in cls.INDEPENDENT_SETS:
            if required_lanes <= iset and len(iset) > len(best):
                best = iset
        return best

    @classmethod
    def get_scheduling_priority(cls) -> list:
        return [5, 7, 4, 3, 2, 1, 0, 6]
