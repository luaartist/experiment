"""
VLIW Optimization Constants Module

Centralized constants shared across all modules. This avoids circular imports
and ensures consistent values throughout the codebase.

Based on the frozen_problem.py ISA specification.
"""

from typing import Literal

# ============================================================================
# ISA CONSTANTS (from frozen_problem.py)
# ============================================================================

# Engine types for VLIW instructions
Engine = Literal["alu", "valu", "load", "store", "flow", "debug"]

# Slot limits per engine per cycle (VLIW constraint)
SLOT_LIMITS: dict[str, int] = {
    "alu": 12,      # 12 scalar ALU slots
    "valu": 6,      # 6 vector ALU slots
    "load": 2,      # 2 load slots (BOTTLENECK)
    "store": 2,     # 2 store slots
    "flow": 1,      # 1 flow control slot
    "debug": 64,    # 64 debug slots (no cycle cost)
}

# Vector length for SIMD operations
VLEN: int = 8

# Number of cores (simplified to 1 in current version)
N_CORES: int = 1

# Scratch space size (like registers/L1 cache)
SCRATCH_SIZE: int = 1536

# Base address for thread ID in tracing
BASE_ADDR_TID: int = 100000


# ============================================================================
# HASH CONSTANTS (from the kernel algorithm)
# ============================================================================

# Hash function stages: (op1, val1, op2, op3, val3)
# Each stage computes: val = (val op1 val1) op2 (val op3 val3)
HASH_STAGES: list[tuple[str, int, str, str, int]] = [
    ("+", 0x7ED55D16, "+", "<<", 12),
    ("^", 0xC761C23C, "^", ">>", 19),
    ("+", 0x165667B1, "+", "<<", 5),
    ("+", 0xD3A2646C, "^", "<<", 9),
    ("+", 0xFD7046C5, "+", "<<", 3),
    ("^", 0xB55A4F09, "^", ">>", 16),
]

# Number of hash stages
NUM_HASH_STAGES: int = len(HASH_STAGES)


# ============================================================================
# PERFORMANCE BASELINES
# ============================================================================

# Baseline cycle count for speedup comparison
BASELINE: int = 147734

# Target cycle counts from submission_tests.py
TARGETS: dict[str, int] = {
    "baseline": 147734,
    "updated_starting_point": 18532,
    "opus4_many_hours": 2164,
    "opus45_casual": 1790,
    "opus45_2hr": 1579,
    "sonnet45_many_hours": 1548,
    "opus45_11hr": 1487,
    "opus45_improved_harness": 1363,
}


# ============================================================================
# STAGGER OPTIMIZATION CONSTANTS
# ============================================================================

# Known good stagger patterns discovered through optimization
KNOWN_GOOD_STAGGERS: list[list[int]] = [
    [0, 0, 0, 0, 0, 0, 0, 0],  # Baseline: all same stage
    [0, 0, 1, 1, 2, 2, 3, 3],  # Paired: 2 batches per stage
    [0, 1, 2, 3, 0, 1, 2, 3],  # Interleaved: alternating
    [0, 0, 0, 0, 1, 1, 1, 1],  # Split: two groups
    [0, 1, 0, 1, 0, 1, 0, 1],  # Alternating pairs
]

# Stagger mutation parameters
STAGGER_MUTATION_RANGE: int = 2  # Max change per position
STAGGER_MUTATION_PROBABILITY: float = 0.3  # Probability of mutating each position


# ============================================================================
# SIGNATURE TRACKING CONSTANTS
# ============================================================================

# Lane-to-engine mapping for signature analysis
LANE_TO_ENGINE: dict[int, str] = {
    0: 'load',
    1: 'load',
    2: 'load',
    3: 'valu',
    4: 'valu',
    5: 'alu',
    6: 'flow',
    7: 'store',
}


# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================

def cdiv(a: int, b: int) -> int:
    """Ceiling division: (a + b - 1) // b"""
    return (a + b - 1) // b


def mask32(x: int) -> int:
    """Mask to 32-bit unsigned integer."""
    return x % (2**32)


# ============================================================================
# EXPORTS
# ============================================================================

__all__ = [
    # Type aliases
    'Engine',
    # ISA constants
    'SLOT_LIMITS',
    'VLEN',
    'N_CORES',
    'SCRATCH_SIZE',
    'BASE_ADDR_TID',
    # Hash constants
    'HASH_STAGES',
    'NUM_HASH_STAGES',
    # Performance constants
    'BASELINE',
    'TARGETS',
    # Stagger constants
    'KNOWN_GOOD_STAGGERS',
    'STAGGER_MUTATION_RANGE',
    'STAGGER_MUTATION_PROBABILITY',
    # Signature constants
    'LANE_TO_ENGINE',
    # Utility functions
    'cdiv',
    'mask32',
]
