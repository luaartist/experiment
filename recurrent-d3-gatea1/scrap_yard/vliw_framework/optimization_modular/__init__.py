"""
Modular VLIW Optimization Package

This package contains the modularized version of perf_takehome.py with:
- Signature tracking for SIMD lane analysis
- Temporal folding for cycle compression
- Elite cache persistence across runs
- Adaptive stagger controller with ledger system
- Core VLIW kernel builder

Module Structure:
-----------------
constants.py        - Shared constants (VLEN, SLOT_LIMITS, HASH_STAGES, etc.)
signature.py        - SignatureTracker for SIMD lane dependency analysis
temporal.py         - TemporalFolder for cycle compression optimization
elite_cache.py      - File-based persistence for elite stagger patterns
stagger_controller.py - AdaptiveStaggerController with ledger system
kernel_builder.py   - Core KernelBuilder class for VLIW packing
kernel_body.py      - build_kernel function for main kernel construction
pipelined_kernel.py - build_pipelined_kernel for software-pipelined version
testing.py          - Test utilities and test cases

Usage:
------
    from modular import KernelBuilder, AdaptiveStaggerController
    from modular import do_kernel_test, quick_test
    from modular.constants import VLEN, SLOT_LIMITS, HASH_STAGES
"""

# Constants module
from .constants import (
    # Type aliases
    Engine,
    # ISA constants
    SLOT_LIMITS,
    VLEN,
    N_CORES,
    SCRATCH_SIZE,
    BASE_ADDR_TID,
    # Hash constants
    HASH_STAGES,
    NUM_HASH_STAGES,
    # Performance constants
    BASELINE,
    TARGETS,
    # Stagger constants
    KNOWN_GOOD_STAGGERS,
    STAGGER_MUTATION_RANGE,
    STAGGER_MUTATION_PROBABILITY,
    # Signature constants
    LANE_TO_ENGINE,
    # Utility functions
    cdiv,
    mask32,
)

# Signature module
from .signature import (
    SignatureType,
    TemporalSignature,
    LaneSignature,
    SignatureTracker,
    SignatureDatabase,
    TEMPORAL_ORBIT_GROUPS,
)

# Temporal module
from .temporal import TemporalFolder

# Elite cache module
from .elite_cache import (
    load_elite_pool,
    save_elite_pool,
    clear_cache,
    get_cache_stats,
    EliteCacheManager,
)

# Stagger controller module
from .stagger_controller import AdaptiveStaggerController

# Kernel builder module
from .kernel_builder import KernelBuilder

# Kernel body module (build_kernel function)
try:
    from .kernel_body import build_kernel
    _KERNEL_BODY_AVAILABLE = True
except ImportError:
    _KERNEL_BODY_AVAILABLE = False
    def build_kernel(*args, **kwargs):
        raise ImportError("kernel_body module not available")

# Pipelined kernel module
try:
    from .pipelined_kernel import build_pipelined_kernel
    _PIPELINED_KERNEL_AVAILABLE = True
except ImportError:
    _PIPELINED_KERNEL_AVAILABLE = False
    def build_pipelined_kernel(*args, **kwargs):
        raise ImportError("pipelined_kernel module not available")

# Testing module (optional - may fail if frozen_problem not available)
try:
    from .testing import (
        do_kernel_test,
        do_kernel_test_pipelined,
        VLIWTests,
        SpeedTests,
        run_tests,
        quick_test,
    )
    _TESTING_AVAILABLE = True
except ImportError:
    _TESTING_AVAILABLE = False
    # Define stubs
    def do_kernel_test(*args, **kwargs):
        raise ImportError("Testing module requires frozen_problem.py in path")

    def do_kernel_test_pipelined(*args, **kwargs):
        raise ImportError("Testing module requires frozen_problem.py in path")

    def quick_test(*args, **kwargs):
        raise ImportError("Testing module requires frozen_problem.py in path")

    def run_tests():
        raise ImportError("Testing module requires frozen_problem.py in path")

    VLIWTests = None
    SpeedTests = None


__version__ = "2.0.0"
__author__ = "VLIW Optimization Team"


__all__ = [
    # Version info
    "__version__",
    "__author__",

    # Constants
    "Engine",
    "SLOT_LIMITS",
    "VLEN",
    "N_CORES",
    "SCRATCH_SIZE",
    "BASE_ADDR_TID",
    "HASH_STAGES",
    "NUM_HASH_STAGES",
    "BASELINE",
    "TARGETS",
    "KNOWN_GOOD_STAGGERS",
    "STAGGER_MUTATION_RANGE",
    "STAGGER_MUTATION_PROBABILITY",
    "LANE_TO_ENGINE",
    "cdiv",
    "mask32",

    # Signature tracking
    "SignatureType",
    "TemporalSignature",
    "LaneSignature",
    "SignatureTracker",
    "SignatureDatabase",
    "TEMPORAL_ORBIT_GROUPS",

    # Temporal folding
    "TemporalFolder",

    # Elite cache
    "load_elite_pool",
    "save_elite_pool",
    "clear_cache",
    "get_cache_stats",
    "EliteCacheManager",

    # Stagger controller
    "AdaptiveStaggerController",

    # Kernel builder
    "KernelBuilder",

    # Kernel construction
    "build_kernel",
    "build_pipelined_kernel",

    # Testing
    "do_kernel_test",
    "do_kernel_test_pipelined",
    "VLIWTests",
    "SpeedTests",
    "run_tests",
    "quick_test",
]
