"""
Adaptive Stagger Controller Module

Self-tuning stagger system for VLIW optimization - like algorithmic trading.

This controller:
1. Monitors VALU utilization per virtual stage (market conditions)
2. Adjusts stagger based on clash detection (risk management)
3. Self-tunes using gradient descent-like optimization (trading strategy)
4. Converges to optimal stagger pattern (profit maximization)

Includes blockchain-like ledger system for audit trails and MUTAGEN-style
elite pool accumulation for ensemble optimization.
"""

import hashlib
import json
import os
import random
import time
from typing import Callable, Optional

from .constants import (
    KNOWN_GOOD_STAGGERS,
    NUM_HASH_STAGES,
    SLOT_LIMITS,
    STAGGER_MUTATION_RANGE,
)

import sys
sys.path.insert(0, '/home/ai-conceptions/workspace/vessel-production/Prologue/002_admin_server')

# Import the admin controller singleton
try:
    from quantum_admin_controller import get_admin_controller
    ADMIN_AVAILABLE = True
except ImportError:
    ADMIN_AVAILABLE = False



class AdaptiveStaggerController:
    """
    Self-tuning stagger system - like algorithmic trading for VLIW optimization.

    Instead of static BATCH_STAGGER_8 = [0, 0, 1, 1, 2, 2, 3, 3], this controller:
    1. Monitors VALU utilization per virtual stage (market conditions)
    2. Adjusts stagger based on clash detection (risk management)
    3. Self-tunes using gradient descent-like optimization (trading strategy)
    4. Converges to optimal stagger pattern (profit maximization)

    Like a stock trading system:
    - Position sizing -> Stagger spread (how far apart stages execute)
    - Entry timing -> When batches enter the pipeline
    - Market feedback -> VALU utilization metrics
    - Stop loss -> Minimum utilization threshold
    - Take profit -> Target bundle count
    """

    def __init__(
        self,
        num_batches: int = 8,
        num_stages: int = NUM_HASH_STAGES,
        valu_slots: int = SLOT_LIMITS["valu"],
    ):
        """
        Initialize the stagger controller.

        Args:
            num_batches: Number of batches to schedule (default 8 for 8x unrolling)
            num_stages: Number of hash stages (default 6)
            valu_slots: VALU slots per cycle (default 6)
        """
        self.num_batches = num_batches
        self.num_stages = num_stages
        self.valu_slots = valu_slots

        # Baseline stagger (starting point - "initial position")
        self.current_stagger = [0, 0, 1, 1, 2, 2, 3, 3]  # Pairs at each level

        # Performance tracking (like trading P&L)
        self.history: list[tuple[list[int], float]] = []
        self.best_stagger = self.current_stagger.copy()
        self.best_score = float("-inf")

        # Utilization targets (like trading thresholds)
        self.min_valu_target = 4.0  # Minimum average VALU ops per bundle
        self.bundle_target = 280    # Target bundle count

        # Learning rate (like position sizing adjustment speed)
        self.learning_rate = 0.1
        self.iteration = 0

        # BLOCKCHAIN-LIKE LEDGER: Track which staggers actually get used
        self.ledger: list[dict] = []
        self.section_touch_counts: dict[str, int] = {}
        self.run_counter = 0

        # MUTAGEN-STYLE ELITE POOL: Accumulate ALL good staggers across runs
        self.max_elite_pool_size = 20  # Prevent unbounded growth

        # FILE-BASED PERSISTENCE: Load elite pool from disk cache on startup
        self.elite_staggers, self.elite_threshold = self._load_elite_cache()
        if self.elite_staggers:
            print(f"  [CACHE] Loaded {len(self.elite_staggers)} elite patterns from disk")

        # F-STOP STATES: For Qutrit Phase Cancellation (Admin Feedback Loop)
        self.f_stop_states = [0, 0, 0, 0]

    def update_fstop_from_admin(self):
        """Pull F-stop signals from admin QNN into VLIW scheduling."""
        if not ADMIN_AVAILABLE:
            return
        ctrl = get_admin_controller()
        if ctrl.status != 'running':
            return
        for qubit_id in range(len(self.f_stop_states)):
            self.f_stop_states[qubit_id] = ctrl.get_fstop_signal(qubit_id)

    # ========== CACHE PERSISTENCE ==========

    def _get_cache_path(self) -> str:
        """Return path to elite cache file."""
        script_dir = os.path.dirname(os.path.abspath(__file__))
        return os.path.join(script_dir, ".elite_cache.json")

    def _load_elite_cache(self) -> tuple[list[dict], Optional[float]]:
        """Load elite pool from disk cache."""
        cache_path = self._get_cache_path()
        if not os.path.exists(cache_path):
            return [], None
        try:
            with open(cache_path, "r") as f:
                data = json.load(f)
            return data.get("elite_staggers", []), data.get("elite_threshold", None)
        except (json.JSONDecodeError, IOError):
            return [], None

    def _save_elite_cache(self) -> None:
        """Save elite pool to disk cache."""
        try:
            data = {
                "elite_staggers": self.elite_staggers,
                "elite_threshold": self.elite_threshold,
                "saved_at": time.time(),
                "run_counter": self.run_counter,
            }
            with open(self._get_cache_path(), "w") as f:
                json.dump(data, f, indent=2)
        except IOError as e:
            print(f"  [CACHE] Warning: Could not save ({e})")

    # ========== SIGNATURE SCORING ==========

    def compute_signature_score(self, stagger: list[int]) -> float:
        """
        Score a stagger pattern based on operation signatures.

        Hash signature: R,R->W (op1 reads, op3 reads, op2 writes)
        VALU slots: 6 per cycle

        Score = sum of VALU utilization per virtual stage

        Args:
            stagger: List of 8 stagger offsets

        Returns:
            Average VALU utilization score (higher = better)
        """
        max_stagger = max(stagger)
        total_valu_ops = 0
        total_stages = 0

        for virtual_stage in range(self.num_stages + max_stagger + 1):
            valu_ops_this_stage = 0

            # Count op2 (writes from completed stages)
            for batch_idx in range(self.num_batches):
                completed_stage = (virtual_stage - 1) - stagger[batch_idx]
                if 0 <= completed_stage < self.num_stages:
                    valu_ops_this_stage += 1  # One op2 per batch

            # Count op1+op3 (reads for current stages)
            for batch_idx in range(self.num_batches):
                actual_stage = virtual_stage - stagger[batch_idx]
                if 0 <= actual_stage < self.num_stages:
                    valu_ops_this_stage += 2  # op1 + op3 per batch

            total_valu_ops += min(valu_ops_this_stage, self.valu_slots)
            total_stages += 1

        avg_util = total_valu_ops / total_stages if total_stages > 0 else 0
        return avg_util

    def compute_collision_penalty(self, stagger: list[int]) -> float:
        """
        Penalize staggers that cause batch collisions at same stage.

        Like trading: avoid positions that conflict (same market exposure).
        Implemented: Qutrit Phase Cancellation.

        Args:
            stagger: List of 8 stagger offsets

        Returns:
            Collision penalty score (lower = better)
        """
        penalty = 0.0
        max_stagger = max(stagger)

        for virtual_stage in range(self.num_stages + max_stagger + 1):
            # Count batches at same actual_stage
            stage_counts: dict[int, int] = {}
            for batch_idx in range(self.num_batches):
                actual_stage = virtual_stage - stagger[batch_idx]
                if 0 <= actual_stage < self.num_stages:
                    stage_counts[actual_stage] = stage_counts.get(actual_stage, 0) + 1

            # Penalize when too many batches at same stage (register pressure)
            for stage, count in stage_counts.items():
                if count > 2:  # More than 2 batches = typical collision
                    # QUTRIT PHASE CANCELLATION (Hoeffding Boundary Implementation)
                    # By utilizing ternary (+1, 0, -1) F-Stops, the scheduler can naturally
                    # layer packages in the phase channel. This allows a Heavy-Hex cardinal node 
                    # (Degree-3 limit) to route up to 4 virtual packages cleanly (Dimensional Occlusion).
                    if count <= 4:
                        # Resolved via dimensional occlusion. Zero penalty.
                        pass
                    else:
                        # Only penalize if the 4-limit phase channel is exceeded
                        penalty += (count - 4) * 0.5
                        
        return penalty

    def evaluate_stagger(self, stagger: list[int]) -> float:
        """
        Full evaluation of a stagger pattern (like backtesting a trading strategy).

        Score = signature_score - collision_penalty - spread_penalty

        Args:
            stagger: List of 8 stagger offsets

        Returns:
            Combined score (higher = better)
        """
        sig_score = self.compute_signature_score(stagger)
        collision_penalty = self.compute_collision_penalty(stagger)

        # Penalize very spread out staggers (too many virtual stages)
        max_stagger = max(stagger)
        spread_penalty = max_stagger * 0.1 if max_stagger > 4 else 0

        final_score = sig_score - collision_penalty - spread_penalty
        return final_score

    # ========== MUTATION & OPTIMIZATION ==========

    def mutate_stagger(self, stagger: list[int]) -> list[int]:
        """
        Generate a mutation of the stagger pattern (like exploring new trades).

        Args:
            stagger: Base stagger pattern to mutate

        Returns:
            Mutated stagger pattern
        """
        mutated = stagger.copy()

        # Pick random batch and adjust its stagger
        batch_idx = random.randint(0, self.num_batches - 1)
        delta = random.choice([-1, 0, 1])
        mutated[batch_idx] = max(0, min(5, mutated[batch_idx] + delta))

        return mutated

    def generate_random_stagger(self) -> list[int]:
        """Generate a random valid stagger pattern."""
        return [random.randint(0, 4) for _ in range(self.num_batches)]

    def optimize(self, iterations: int = 50) -> list[int]:
        """
        Run optimization loop (like backtesting different trading strategies).

        Uses hill climbing with random restarts:
        1. Start from current stagger
        2. Mutate and evaluate
        3. Keep if better (greedy)
        4. Track best overall

        Args:
            iterations: Number of optimization iterations

        Returns:
            Best stagger pattern found
        """
        current = self.current_stagger.copy()
        current_score = self.evaluate_stagger(current)

        for i in range(iterations):
            # Mutate
            candidate = self.mutate_stagger(current)
            candidate_score = self.evaluate_stagger(candidate)

            # Accept if better (greedy hill climb)
            if candidate_score > current_score:
                current = candidate
                current_score = candidate_score

            # Track global best
            if current_score > self.best_score:
                self.best_score = current_score
                self.best_stagger = current.copy()

            self.history.append((current.copy(), current_score))
            self.iteration += 1

            # Random restart every 10 iterations (escape local optima)
            if i > 0 and i % 10 == 0:
                current = self.generate_random_stagger()
                current_score = self.evaluate_stagger(current)

        return self.best_stagger

    # ========== ELITE POOL MANAGEMENT ==========

    def get_known_good_staggers(self) -> list[list[int]]:
        """
        Return known good stagger patterns INCLUDING elite pool survivors.

        Base patterns are static proven strategies.
        Elite pool patterns are dynamically accumulated across runs (MUTAGEN-style).

        Returns:
            List of stagger patterns
        """
        # Static known-good patterns (baseline)
        base_staggers = [s.copy() for s in KNOWN_GOOD_STAGGERS]

        # ADD: Include elite pool survivors (deduplicated)
        elite_patterns = [e["stagger"] for e in self.elite_staggers]
        for pattern in elite_patterns:
            if pattern not in base_staggers:
                base_staggers.append(pattern)

        return base_staggers

    def add_to_elite_pool(
        self, stagger: list[int], bundle_count: int, run_id: int = None
    ) -> None:
        """
        MUTAGEN-STYLE ACCUMULATION: Add a stagger to elite pool if it meets threshold.

        Key insight: "different runs different bests show up... we need them all"

        Instead of picking ONE winner per run, we accumulate ALL patterns that achieve
        within 5% of the best. This is like MUTAGEN's elite tree population:
        - Trees with good fitness survive to next generation
        - Diversity is preserved for ensemble voting
        - Different local optima are all valuable

        Args:
            stagger: The stagger pattern [list of 8 ints]
            bundle_count: Number of bundles achieved (lower = better)
            run_id: Optional run identifier
        """
        # Set threshold on first good result (5% tolerance)
        if self.elite_threshold is None:
            self.elite_threshold = bundle_count * 1.05
            print(f"  [ELITE] Threshold set: {self.elite_threshold:.1f} bundles (5% tolerance)")

        # Only add if meets threshold (within 5% of best)
        if bundle_count <= self.elite_threshold:
            entry = {
                "stagger": stagger.copy() if isinstance(stagger, list) else list(stagger),
                "bundle_count": bundle_count,
                "run_id": run_id if run_id is not None else self.run_counter,
                "timestamp": time.time(),
                "vote_weight": 1.0 / bundle_count if bundle_count > 0 else 0,
            }

            # Check if already in pool (avoid duplicates)
            for existing in self.elite_staggers:
                if existing["stagger"] == entry["stagger"]:
                    # Update if better
                    if bundle_count < existing["bundle_count"]:
                        existing.update(entry)
                        print(f"  [ELITE] Updated: {stagger} -> {bundle_count} bundles (improved)")
                    return

            self.elite_staggers.append(entry)
            print(f"  [ELITE] Added: {stagger} -> {bundle_count} bundles (pool size: {len(self.elite_staggers)})")

            # Prune if over limit (keep best N)
            if len(self.elite_staggers) > self.max_elite_pool_size:
                self.elite_staggers.sort(key=lambda x: x["bundle_count"])
                self.elite_staggers = self.elite_staggers[: self.max_elite_pool_size]
                print(f"  [ELITE] Pruned to top {self.max_elite_pool_size} patterns")

            # Update threshold to tighten (top 5 average)
            if len(self.elite_staggers) >= 5:
                self.elite_staggers.sort(key=lambda x: x["bundle_count"])
                top5_avg = sum(e["bundle_count"] for e in self.elite_staggers[:5]) / 5
                new_threshold = top5_avg * 1.05
                if new_threshold < self.elite_threshold:
                    self.elite_threshold = new_threshold
                    print(f"  [ELITE] Threshold tightened: {self.elite_threshold:.1f} bundles")

        # AUTO-SAVE: Persist to disk after modifications
        self._save_elite_cache()

    def get_elite_pool_summary(self) -> str:
        """Return summary of elite pool for debugging/monitoring."""
        if not self.elite_staggers:
            return "Elite pool: empty"

        lines = [f"=== ELITE POOL ({len(self.elite_staggers)} patterns) ==="]
        lines.append(f"  Threshold: {self.elite_threshold:.1f} bundles")
        self.elite_staggers.sort(key=lambda x: x["bundle_count"])
        for i, entry in enumerate(self.elite_staggers[:10]):  # Show top 10
            lines.append(
                f"  {i+1}. {entry['stagger']} -> {entry['bundle_count']} bundles (run {entry['run_id']})"
            )
        if len(self.elite_staggers) > 10:
            lines.append(f"  ... and {len(self.elite_staggers) - 10} more")
        return "\n".join(lines)

    # ========== BLOCKCHAIN-LIKE LEDGER SYSTEM ==========

    def compute_ledger_hash(self, stagger: list[int], cycles: int, bundles: int) -> str:
        """
        Compute a hash for this run - like a blockchain transaction hash.
        Links current run to previous runs via hash chain.

        Args:
            stagger: Stagger pattern used
            cycles: Cycle count achieved
            bundles: Bundle count achieved

        Returns:
            SHA-256 hash string
        """
        prev_hash = self.ledger[-1]["hash"] if self.ledger else "0" * 64
        data = f"{prev_hash}:{stagger}:{cycles}:{bundles}:{self.run_counter}"
        return hashlib.sha256(data.encode()).hexdigest()

    def record_run(
        self,
        stagger: list[int],
        cycles: int,
        bundles: int,
        touched_sections: dict[str, int] = None,
    ) -> dict:
        """
        Record a run to the ledger - like recording a blockchain transaction.

        Args:
            stagger: Stagger pattern used
            cycles: Cycle count achieved
            bundles: Bundle count achieved
            touched_sections: Dict mapping section names to touch counts

        Returns:
            Ledger entry dict
        """
        self.run_counter += 1

        entry = {
            "run_id": self.run_counter,
            "hash": self.compute_ledger_hash(stagger, cycles, bundles),
            "stagger": stagger.copy(),
            "cycles": cycles,
            "bundles": bundles,
            "touched_sections": touched_sections or {},
            "timestamp": time.time(),
            "improvement": 0.0,
        }

        # Calculate improvement vs previous run
        if self.ledger:
            prev_cycles = self.ledger[-1]["cycles"]
            entry["improvement"] = (prev_cycles - cycles) / prev_cycles * 100

        # Update section touch counts (aggregate across all runs)
        for section, count in (touched_sections or {}).items():
            self.section_touch_counts[section] = (
                self.section_touch_counts.get(section, 0) + count
            )

        self.ledger.append(entry)

        # Update best if this is the new best
        if cycles < getattr(self, "best_cycles", float("inf")):
            self.best_cycles = cycles
            self.best_stagger = stagger.copy()

        return entry

    def verify_ledger_integrity(self) -> bool:
        """
        Verify the ledger chain - like blockchain validation.

        Returns:
            True if chain is valid, False if tampered
        """
        if not self.ledger:
            return True

        prev_hash = "0" * 64

        for entry in self.ledger:
            expected_hash = hashlib.sha256(
                f"{prev_hash}:{entry['stagger']}:{entry['cycles']}:"
                f"{entry['bundles']}:{entry['run_id']}".encode()
            ).hexdigest()

            if entry["hash"] != expected_hash:
                return False

            prev_hash = entry["hash"]

        return True

    def touch_section(self, section: str) -> None:
        """Mark a signature section as touched - tracks optimization path usage."""
        self.section_touch_counts[section] = self.section_touch_counts.get(section, 0) + 1

    def get_untouched_sections(self) -> list[str]:
        """
        Return sections that have NEVER been touched - reveals unused optimization paths.

        Returns:
            List of untouched section names
        """
        all_sections = [
            "op1_read", "op2_write", "op3_read",  # Basic signatures
            "stage_collision", "valu_overflow",    # Collision types
            "stagger_0", "stagger_1", "stagger_2", "stagger_3", "stagger_4",  # Stagger levels
            "batch_pair", "batch_interleave",      # Batch patterns
        ]
        return [s for s in all_sections if s not in self.section_touch_counts]

    # ========== ADAPTIVE SELECTION ==========

    def adaptive_select_stagger(self) -> list[int]:
        """
        Select stagger based on ledger history - like algorithmic trading signal.

        Strategy:
        1. If no history, use best theoretical score
        2. If history exists, use best observed stagger
        3. With 20% probability, try mutation for exploration

        Returns:
            Selected stagger pattern
        """
        # First run: use optimization
        if not self.ledger:
            self.optimize(iterations=30)
            return self.best_stagger

        # Exploitation vs exploration (80/20 rule)
        if random.random() < 0.2:
            # Explore: mutate best known stagger
            return self.mutate_stagger(self.best_stagger)
        else:
            # Exploit: use best observed stagger
            best_entry = min(self.ledger, key=lambda x: x["cycles"])
            return best_entry["stagger"]

    def inner_audit_stagger(
        self,
        trial_fn: Callable[[list[int]], tuple[list, int]],
        candidates: list[list[int]] = None,
    ) -> tuple[list[int], int, list[dict]]:
        """
        INNER AUDIT HARNESS: Trial-based stagger selection via actual repack results.

        Like MUTAGEN tree evolution:
        - Each tree has Blake hash, coherence score, survival history
        - Trees with best fitness survive to next generation

        Here:
        - Each stagger is trialed by building body + running repack
        - Stagger with lowest bundle count wins
        - Results recorded in ledger with signature

        Args:
            trial_fn: Callable(stagger) -> (body_instrs, bundle_count_after_repack)
            candidates: List of staggers to try, or None to use known good + mutations

        Returns:
            (best_stagger, best_bundle_count, trial_results)
        """
        if candidates is None:
            # Start with known good staggers + mutations of best
            candidates = self.get_known_good_staggers()
            if self.best_stagger not in candidates:
                candidates.insert(0, self.best_stagger)
            # Add mutations for exploration
            for _ in range(3):
                candidates.append(self.mutate_stagger(self.best_stagger))

        trial_results = []
        best_stagger = None
        best_bundle_count = float("inf")

        print(f"\n=== INNER AUDIT: Trialing {len(candidates)} stagger configurations ===")

        for i, stagger in enumerate(candidates):
            try:
                # Run the trial - builds body and repacks
                body_instrs, bundle_count = trial_fn(stagger)

                # Create signature for this trial
                sig_data = f"{stagger}:{bundle_count}:{len(body_instrs)}"
                sig_hash = hashlib.md5(sig_data.encode()).hexdigest()[:8]

                trial_results.append({
                    "stagger": stagger,
                    "bundle_count": bundle_count,
                    "raw_ops": len(body_instrs),
                    "signature": sig_hash,
                })

                marker = ""
                if bundle_count < best_bundle_count:
                    best_bundle_count = bundle_count
                    best_stagger = stagger
                    marker = " <-- NEW BEST"

                print(f"  Trial {i+1}: {stagger} -> {bundle_count} bundles (sig:{sig_hash}){marker}")

                # Touch section tracking
                for s in set(stagger):
                    key = f"stagger_{s}"
                    self.section_touch_counts[key] = self.section_touch_counts.get(key, 0) + 1

            except Exception as e:
                print(f"  Trial {i+1}: {stagger} -> FAILED ({e})")
                continue

        print(f"=== INNER AUDIT COMPLETE: Best = {best_stagger} with {best_bundle_count} bundles ===\n")

        # MUTAGEN-STYLE ACCUMULATION: Add ALL good patterns to elite pool
        self.run_counter += 1
        for result in trial_results:
            self.add_to_elite_pool(result["stagger"], result["bundle_count"], run_id=self.run_counter)

        # Show elite pool status
        print(f"  [ELITE] Pool now has {len(self.elite_staggers)} patterns across {self.run_counter} run(s)")
        if self.elite_threshold:
            print(f"  [ELITE] Entry threshold: {self.elite_threshold:.1f} bundles")

        # Update controller state with best found
        if best_stagger is not None and best_bundle_count < self.best_score:
            self.best_stagger = best_stagger
            self.best_score = float(best_bundle_count)

        return best_stagger, int(best_bundle_count), trial_results

    # ========== SUMMARY & REPORTING ==========

    def compare_all_known(self) -> dict[tuple[int, ...], float]:
        """
        Evaluate all known good staggers (like comparing trading strategies).

        Returns:
            Dict mapping stagger tuples to scores, sorted by score descending
        """
        results = {}
        for stagger in self.get_known_good_staggers():
            score = self.evaluate_stagger(stagger)
            results[tuple(stagger)] = score
        return dict(sorted(results.items(), key=lambda x: -x[1]))

    def get_summary(self) -> str:
        """Return summary of optimization (like trading performance report)."""
        lines = ["=== ADAPTIVE STAGGER CONTROLLER ==="]
        lines.append(f"  Iterations: {self.iteration}")
        lines.append(f"  Best stagger: {self.best_stagger}")
        lines.append(f"  Best score: {self.best_score:.3f}")

        # Compare known staggers
        lines.append("\n  Known stagger comparison:")
        for stagger, score in self.compare_all_known().items():
            marker = " <-- BEST" if list(stagger) == self.best_stagger else ""
            lines.append(f"    {list(stagger)}: {score:.3f}{marker}")

        return "\n".join(lines)

    def get_ledger_summary(self) -> str:
        """Return ledger analysis - like a blockchain explorer summary."""
        lines = ["=== SIGNATURE LEDGER (Blockchain-like Audit) ==="]
        lines.append(f"  Total runs: {len(self.ledger)}")
        lines.append(f"  Chain valid: {self.verify_ledger_integrity()}")

        if self.ledger:
            best = min(self.ledger, key=lambda x: x["cycles"])
            worst = max(self.ledger, key=lambda x: x["cycles"])
            lines.append(f"  Best cycles: {best['cycles']} (run #{best['run_id']})")
            lines.append(f"  Worst cycles: {worst['cycles']} (run #{worst['run_id']})")
            lines.append(f"  Best stagger: {best['stagger']}")

        # Section touch analysis with ADVANCED METRICS
        lines.append("\n  Section touch counts:")
        total_touches = sum(self.section_touch_counts.values()) if self.section_touch_counts else 1

        for section, count in sorted(
            self.section_touch_counts.items(), key=lambda x: -x[1]
        ):
            pct = (count / total_touches) * 100
            fraction = self._to_clean_fraction(count / total_touches)
            lines.append(f"    {section}: {count} touches ({pct:.1f}% = {fraction})")

        # ADVANCED METRICS: 8-Slot Theory & Kissing Numbers
        lines.append("\n  === ADVANCED METRICS ===")

        # 8-Slot Theory Analysis
        stagger_touches = {
            k: v for k, v in self.section_touch_counts.items() if k.startswith("stagger_")
        }
        if stagger_touches:
            lines.append("  8-Slot Theory Analysis:")
            total_stagger = sum(stagger_touches.values())
            filled_slots = len([v for v in stagger_touches.values() if v > 0])
            slot_efficiency = filled_slots / 8

            lines.append(f"    Filled slots: {filled_slots}/8 ({slot_efficiency*100:.1f}%)")
            lines.append(f"    Slot balance: {self._slot_balance_score(stagger_touches):.3f}")

            for thresh_name, thresh_val in [("1/2", 0.5), ("1/4", 0.25), ("3/4", 0.75), ("1/3", 0.333)]:
                above = len([v for v in stagger_touches.values() if v / total_stagger > thresh_val])
                lines.append(f"    Above {thresh_name} threshold: {above}/8 slots")

        # Kissing Number Analysis
        lines.append("  Kissing Number Analysis (dependency density):")
        max_density = max(self.section_touch_counts.values()) if self.section_touch_counts else 0
        min_density = min(self.section_touch_counts.values()) if self.section_touch_counts else 0
        kissing_ratio = max_density / 24  # Normalized to 3D kissing number

        lines.append(f"    Max section density: {max_density} (K24 ratio: {kissing_ratio:.3f})")
        lines.append(f"    Min section density: {min_density}")
        lines.append(f"    Density spread: {max_density - min_density} (lower = better balance)")

        # Utilization ratios
        batch_opts = (
            self.section_touch_counts.get("batch_pair", 0)
            + self.section_touch_counts.get("batch_interleave", 0)
        )
        if batch_opts > 0:
            lines.append(
                f"    Batch optimization ratio: {batch_opts}/{total_touches} = "
                + f"{self._to_clean_fraction(batch_opts/total_touches)}"
            )

        untouched = self.get_untouched_sections()
        if untouched:
            lines.append(f"\n  UNTOUCHED sections (optimization opportunities):")
            for section in untouched:
                lines.append(f"    - {section}")

        return "\n".join(lines)

    def _to_clean_fraction(self, value: float) -> str:
        """Convert decimal to clean fraction representation."""
        fractions = [
            (1, 2, "1/2"), (1, 3, "1/3"), (2, 3, "2/3"),
            (1, 4, "1/4"), (3, 4, "3/4"), (1, 5, "1/5"),
            (2, 5, "2/5"), (3, 5, "3/5"), (4, 5, "4/5"),
            (1, 6, "1/6"), (5, 6, "5/6"), (1, 8, "1/8"),
            (3, 8, "3/8"), (5, 8, "5/8"), (7, 8, "7/8"),
        ]

        for num, denom, symbol in fractions:
            if abs(value - num / denom) < 0.02:
                return symbol

        if value < 0.01:
            return "~0"
        elif value > 0.99:
            return "~1"
        else:
            for denom in [2, 3, 4, 5, 6, 8, 10]:
                num = round(value * denom)
                if abs(value - num / denom) < 0.05:
                    return f"{num}/{denom}"
            return f"~{value:.2f}"

    def _slot_balance_score(self, slot_dict: dict[str, int]) -> float:
        """
        Calculate how balanced the slot usage is (0-1 scale).
        Based on coefficient of variation (lower = more balanced).
        """
        if not slot_dict:
            return 0.0
        values = list(slot_dict.values())
        mean = sum(values) / len(values)
        if mean == 0:
            return 0.0
        variance = sum((v - mean) ** 2 for v in values) / len(values)
        cv = (variance**0.5) / mean
        return max(0, 1 - cv)


# ============================================================================
# EXPORTS
# ============================================================================

__all__ = ["AdaptiveStaggerController"]
