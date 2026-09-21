"""
Temporal Folding Engine - Like Epoch Enhancer for VLIW scheduling.

Dynamically adjusts timing when new operations are added, squeezing
compatible operations into the same cycle (temporal fold).
"""
from .signature import (
    SignatureDatabase,
    TemporalSignature,
    TEMPORAL_ORBIT_GROUPS
)


class TemporalFolder:
    """
    Temporal Folding Engine - Like Epoch Enhancer for VLIW scheduling.

    Based on Kissing Number insight:
    - Stage 1: Initial scheduling (Fibonacci-like distribution)
    - Stage 2: Optimization/folding to maximize cycles utilization
    """
    def __init__(self):
        self.schedule = {}
        self.fold_history = []
        self.slot_limits = {'load': 2, 'store': 2, 'flow': 1, 'alu': 12, 'valu': 6}
        self.temporal_usage = {}

    def _classify_lane(self, lane_id: int) -> str:
        """Map lane ID to hardware engine type."""
        lane_to_engine = {
            0: 'load', 1: 'load', 2: 'load',
            3: 'valu', 4: 'valu',
            5: 'alu', 6: 'flow', 7: 'store',
        }
        return lane_to_engine.get(lane_id, 'alu')

    def classify_temporal_signature(self, lane_id: int, op_name: str = None,
                                    stage_hint: int = None) -> TemporalSignature:
        """Classify an operation into a temporal signature based on lane and context."""
        if lane_id == 0 or lane_id == 1:
            return TemporalSignature.LOAD_PHASE_0
        elif lane_id == 2:
            return TemporalSignature.GATHER_PHASE
        elif lane_id == 3:
            return TemporalSignature.HASH_STAGE_01
        elif lane_id == 4:
            if stage_hint is not None:
                if stage_hint < 2:
                    return TemporalSignature.HASH_STAGE_01
                elif stage_hint < 4:
                    return TemporalSignature.HASH_STAGE_23
                else:
                    return TemporalSignature.HASH_STAGE_45
            return TemporalSignature.HASH_STAGE_01
        elif lane_id == 5:
            if op_name:
                if '%' in op_name or 'mod' in op_name.lower():
                    return TemporalSignature.NAV_MOD
                elif '*' in op_name or 'mul' in op_name.lower():
                    return TemporalSignature.NAV_MUL
                elif '+' in op_name or 'add' in op_name.lower():
                    return TemporalSignature.NAV_ADD
                elif 'wrap' in op_name.lower() or '>=' in op_name:
                    return TemporalSignature.NAV_WRAP
            return TemporalSignature.NAV_MOD
        elif lane_id == 6:
            return TemporalSignature.FLOW_SELECT
        elif lane_id == 7:
            if op_name and 'idx' in op_name.lower():
                return TemporalSignature.STORE_IDX
            return TemporalSignature.STORE_VAL
        return TemporalSignature.LOAD_PHASE_0

    def get_temporal_orbit(self, temp_sig: TemporalSignature) -> int:
        """Return which orbit group a temporal signature belongs to."""
        for orbit_id, sigs in TEMPORAL_ORBIT_GROUPS.items():
            if temp_sig in sigs:
                return orbit_id
        return -1

    def can_orbit_fold(self, target_cycle: int, temp_sig: TemporalSignature) -> bool:
        """Check if a temporal signature can be folded into target_cycle."""
        if target_cycle not in self.temporal_usage:
            return True

        my_orbit = self.get_temporal_orbit(temp_sig)
        for existing_sig in self.temporal_usage[target_cycle]:
            existing_orbit = self.get_temporal_orbit(existing_sig)
            if abs(my_orbit - existing_orbit) > 1:
                return False
        return True

    def _check_slot_capacity(self, cycle: int, lane_id: int) -> bool:
        """Check if adding this lane to this cycle exceeds hardware slot limits."""
        if cycle not in self.schedule:
            return True

        engine = self._classify_lane(lane_id)
        current_count = 0
        for item in self.schedule[cycle]:
            lid = item[0]
            if self._classify_lane(lid) == engine:
                current_count += 1
        return current_count < self.slot_limits[engine]

    def can_fold_into(self, target_cycle: int, lane_id: int,
                      temp_sig: TemporalSignature = None) -> bool:
        """Check if lane_id can be folded into target_cycle."""
        if target_cycle not in self.schedule:
            return True

        existing_lanes = {lid for lid, _, _ in self.schedule[target_cycle]}
        for existing_lane in existing_lanes:
            if not SignatureDatabase.can_run_together(lane_id, existing_lane):
                return False

        if not self._check_slot_capacity(target_cycle, lane_id):
            return False

        if temp_sig is not None:
            if not self.can_orbit_fold(target_cycle, temp_sig):
                return False

        return True

    def add_operation(self, lane_id: int, op_info: dict, preferred_cycle: int = None,
                      op_name: str = None, stage_hint: int = None) -> int:
        """Add an operation, attempting to fold it into an existing cycle."""
        temp_sig = self.classify_temporal_signature(lane_id, op_name, stage_hint)

        if preferred_cycle is None:
            preferred_cycle = max(self.schedule.keys(), default=-1) + 1

        for try_cycle in range(preferred_cycle):
            if self.can_fold_into(try_cycle, lane_id, temp_sig):
                if try_cycle not in self.schedule:
                    self.schedule[try_cycle] = set()
                    self.temporal_usage[try_cycle] = set()

                self.schedule[try_cycle].add((lane_id, temp_sig,
                    frozenset(op_info.items()) if isinstance(op_info, dict) else op_info))
                self.temporal_usage[try_cycle].add(temp_sig)

                self.fold_history.append({
                    'lane': lane_id,
                    'temp_sig': temp_sig.value,
                    'orbit': self.get_temporal_orbit(temp_sig),
                    'original': preferred_cycle,
                    'folded_to': try_cycle
                })
                return try_cycle

        if preferred_cycle not in self.schedule:
            self.schedule[preferred_cycle] = set()
            self.temporal_usage[preferred_cycle] = set()

        self.schedule[preferred_cycle].add((lane_id, temp_sig,
            frozenset(op_info.items()) if isinstance(op_info, dict) else op_info))
        self.temporal_usage[preferred_cycle].add(temp_sig)
        return preferred_cycle

    def get_fold_savings(self) -> int:
        """Return number of cycles saved through temporal folding."""
        return sum(1 for fold in self.fold_history if fold['original'] != fold['folded_to'])

    def get_schedule_density(self) -> float:
        """Return average operations per cycle."""
        if not self.schedule:
            return 0.0
        total_ops = sum(len(ops) for ops in self.schedule.values())
        return total_ops / len(self.schedule)

    def get_summary(self) -> str:
        """Return summary of temporal folding results."""
        lines = [f"=== TEMPORAL FOLDER: {len(self.schedule)} cycles ==="]
        lines.append(f"  Fold savings: {self.get_fold_savings()} cycles")
        lines.append(f"  Schedule density: {self.get_schedule_density():.2f} ops/cycle")
        lines.append(f"  Slot limits: load={self.slot_limits['load']}, "
                    f"store={self.slot_limits['store']}, flow={self.slot_limits['flow']}")
        for cycle in sorted(self.schedule.keys())[:5]:
            cycle_data = list(self.schedule[cycle])
            lanes = [item[0] for item in cycle_data]
            temp_sigs = [item[1].value if len(item) > 1 and hasattr(item[1], 'value') else '?' for item in cycle_data]
            lines.append(f"  Cycle {cycle}: lanes {sorted(lanes)} | sigs [{','.join(temp_sigs)}]")
        if len(self.schedule) > 5:
            lines.append(f"  ... and {len(self.schedule) - 5} more cycles")
        return "\n".join(lines)
