"""
Testing Module for VLIW Optimization

Contains test utilities and test runner functions for kernel correctness
and performance verification.
"""

import random
import unittest
from typing import Optional

from .constants import BASELINE, N_CORES, VLEN

# Import problem definitions
try:
    from frozen_problem import (
        Machine,
        Tree,
        Input,
        build_mem_image,
        reference_kernel,
        reference_kernel2,
    )
except ImportError:
    raise ImportError(
        "frozen_problem.py must be in the Python path. "
        "Run from the VLIW_OPTIMIZATION directory."
    )


def do_kernel_test(
    forest_height: int,
    rounds: int,
    batch_size: int,
    seed: int = 123,
    trace: bool = False,
    prints: bool = False,
    kernel_builder=None,
) -> int:
    """
    Test the VLIW kernel against the reference implementation.

    Args:
        forest_height: Height of the tree (determines n_nodes = 2^(h+1) - 1)
        rounds: Number of tree traversal rounds
        batch_size: Number of parallel traversals
        seed: Random seed for reproducibility
        trace: If True, generate trace file for Perfetto
        prints: If True, print debug output
        kernel_builder: Optional pre-built KernelBuilder instance

    Returns:
        Cycle count achieved
    """
    from .kernel_builder import KernelBuilder

    print(f"{forest_height=}, {rounds=}, {batch_size=}")
    random.seed(seed)

    # Generate problem instance
    forest = Tree.generate(forest_height)
    inp = Input.generate(forest, batch_size, rounds)
    mem = build_mem_image(forest, inp)

    # Build kernel
    if kernel_builder is None:
        kb = KernelBuilder()
        # Import build_kernel from kernel_body module if available
        try:
            from .kernel_body import build_kernel
            build_kernel(kb, forest.height, len(forest.values), len(inp.indices), rounds)
        except ImportError:
            # Fallback: use the method on KernelBuilder if it exists
            if hasattr(kb, 'build_kernel'):
                kb.build_kernel(forest.height, len(forest.values), len(inp.indices), rounds)
            else:
                raise ImportError("build_kernel not available - kernel_body module required")
    else:
        kb = kernel_builder

    # Print signature tracking summary
    if prints:
        print("\n" + kb.get_signature_summary() + "\n")

    # Run simulation
    value_trace = {}
    machine = Machine(
        mem,
        kb.instrs,
        kb.debug_info(),
        n_cores=N_CORES,
        value_trace=value_trace,
        trace=trace,
    )
    machine.prints = prints

    # Compare against reference
    for i, ref_mem in enumerate(reference_kernel2(mem, value_trace)):
        machine.run()
        inp_values_p = ref_mem[6]

        if prints:
            print(machine.mem[inp_values_p : inp_values_p + len(inp.values)])
            print(ref_mem[inp_values_p : inp_values_p + len(inp.values)])

        assert (
            machine.mem[inp_values_p : inp_values_p + len(inp.values)]
            == ref_mem[inp_values_p : inp_values_p + len(inp.values)]
        ), f"Incorrect result on round {i}"

        inp_indices_p = ref_mem[5]
        if prints:
            print(machine.mem[inp_indices_p : inp_indices_p + len(inp.indices)])
            print(ref_mem[inp_indices_p : inp_indices_p + len(inp.indices)])

    print("CYCLES: ", machine.cycle)
    print("Speedup over baseline: ", BASELINE / machine.cycle)

    # Record run in ledger
    bundles = len(kb.instrs)
    kb.stagger_controller.record_run(
        stagger=kb.stagger_controller.best_stagger,
        cycles=machine.cycle,
        bundles=bundles,
        touched_sections={
            "op1_read": bundles,
            "op2_write": bundles,
            "op3_read": bundles,
        },
    )

    # Print summaries
    print("\n" + kb.stagger_controller.get_summary())
    print("\n" + kb.stagger_controller.get_ledger_summary())

    return machine.cycle


def do_kernel_test_pipelined(
    forest_height: int,
    rounds: int,
    batch_size: int,
    seed: int = 123,
    trace: bool = False,
    prints: bool = False,
) -> int:
    """
    Test the software-pipelined kernel.

    Args:
        forest_height: Height of the tree
        rounds: Number of tree traversal rounds
        batch_size: Number of parallel traversals
        seed: Random seed for reproducibility
        trace: If True, generate trace file
        prints: If True, print debug output

    Returns:
        Cycle count achieved
    """
    from .kernel_builder import KernelBuilder

    print(f"{forest_height=}, {rounds=}, {batch_size=} [PIPELINED]")
    random.seed(seed)

    forest = Tree.generate(forest_height)
    inp = Input.generate(forest, batch_size, rounds)
    mem = build_mem_image(forest, inp)

    kb = KernelBuilder()

    # Import pipelined kernel builder
    try:
        from .pipelined_kernel import build_pipelined_kernel
        build_pipelined_kernel(kb, forest.height, len(forest.values), len(inp.indices), rounds)
    except ImportError:
        raise ImportError("pipelined_kernel module required for this test")

    value_trace = {}
    machine = Machine(
        mem,
        kb.instrs,
        kb.debug_info(),
        n_cores=N_CORES,
        value_trace=value_trace,
        trace=trace,
    )
    machine.prints = prints

    for i, ref_mem in enumerate(reference_kernel2(mem, value_trace)):
        machine.run()
        inp_values_p = ref_mem[6]
        assert (
            machine.mem[inp_values_p : inp_values_p + len(inp.values)]
            == ref_mem[inp_values_p : inp_values_p + len(inp.values)]
        ), f"Incorrect result on round {i}"

    print("CYCLES: ", machine.cycle)
    print("Speedup over baseline: ", BASELINE / machine.cycle)
    return machine.cycle


class VLIWTests(unittest.TestCase):
    """Unit tests for VLIW optimization."""

    def test_ref_kernels(self):
        """Test the reference kernels against each other."""
        random.seed(123)
        for i in range(10):
            f = Tree.generate(4)
            inp = Input.generate(f, 10, 6)
            mem = build_mem_image(f, inp)
            reference_kernel(f, inp)
            for _ in reference_kernel2(mem, {}):
                pass
            assert inp.indices == mem[mem[5] : mem[5] + len(inp.indices)]
            assert inp.values == mem[mem[6] : mem[6] + len(inp.values)]

    def test_kernel_trace(self):
        """Full-scale example for performance testing with trace output."""
        do_kernel_test(10, 16, 256, trace=True, prints=False)

    def test_kernel_cycles(self):
        """Test kernel and report cycle count."""
        do_kernel_test(10, 16, 256)


class SpeedTests(unittest.TestCase):
    """
    Speed benchmark tests.

    These tests verify performance thresholds based on known optimization levels.
    """

    @staticmethod
    def _get_cycles():
        """Get cached cycle count for the standard test case."""
        try:
            return do_kernel_test(10, 16, 256)
        except AssertionError:
            return BASELINE * 2  # Failed correctness

    def test_kernel_speedup(self):
        """Test that we beat baseline."""
        self.assertLess(self._get_cycles(), BASELINE)

    def test_kernel_updated_starting_point(self):
        """Test against updated starting point."""
        self.assertLess(self._get_cycles(), 18532)

    def test_opus4_many_hours(self):
        """Test against Opus 4 after many hours."""
        self.assertLess(self._get_cycles(), 2164)

    def test_opus45_casual(self):
        """Test against Opus 4.5 casual session."""
        self.assertLess(self._get_cycles(), 1790)

    def test_opus45_2hr(self):
        """Test against Opus 4.5 after 2 hours."""
        self.assertLess(self._get_cycles(), 1579)

    def test_sonnet45_many_hours(self):
        """Test against Sonnet 4.5 after many hours."""
        self.assertLess(self._get_cycles(), 1548)

    def test_opus45_11hr(self):
        """Test against Opus 4.5 after 11.5 hours."""
        self.assertLess(self._get_cycles(), 1487)

    def test_opus45_improved_harness(self):
        """Test against Opus 4.5 with improved harness."""
        self.assertLess(self._get_cycles(), 1363)


def run_tests():
    """Run all tests."""
    unittest.main(module=__name__, exit=False)


def quick_test(trace: bool = False, prints: bool = False) -> int:
    """
    Run a quick correctness and performance test.

    Args:
        trace: Generate trace file
        prints: Print debug output

    Returns:
        Cycle count
    """
    return do_kernel_test(10, 16, 256, trace=trace, prints=prints)


# ============================================================================
# EXPORTS
# ============================================================================

__all__ = [
    "do_kernel_test",
    "do_kernel_test_pipelined",
    "VLIWTests",
    "SpeedTests",
    "run_tests",
    "quick_test",
]
