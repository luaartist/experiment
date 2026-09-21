"""
Software-Pipelined Kernel Module for VLIW Optimization

Contains the build_pipelined_kernel function that implements ping-pong buffering
for iteration-level overlap, maximizing VALU utilization during load/store phases.

Key insight: VALU utilization is only ~48% because during LOAD and STORE phases,
the VALU unit sits idle. The solution is ping-pong buffering:
- While LOADING iteration N+1's data, COMPUTE on iteration N
- While STORING iteration N's results, LOAD iteration N+1
"""

from typing import TYPE_CHECKING

from .constants import HASH_STAGES, VLEN

if TYPE_CHECKING:
    from .kernel_builder import KernelBuilder


def build_pipelined_kernel(
    kb: "KernelBuilder",
    forest_height: int,
    n_nodes: int,
    batch_size: int,
    rounds: int,
) -> None:
    """
    Build a software-pipelined kernel with ping-pong buffering.

    This implementation uses two sets of registers (SET_A and SET_B) to enable
    overlapping of load, compute, and store phases across iterations.

    Structure:
    - PROLOGUE: Load first iteration into SET_A, compute it, prefetch into SET_B
    - STEADY STATE: STORE(SET_A) || SWAP || LOAD(SET_B) || COMPUTE(SET_A)
    - EPILOGUE: Compute and store the last iteration

    Args:
        kb: KernelBuilder instance to build the kernel on
        forest_height: Height of the tree
        n_nodes: Number of nodes in the tree
        batch_size: Number of parallel traversals
        rounds: Number of tree traversal rounds

    Note:
        This function modifies the KernelBuilder's instrs list in-place.
    """
    # ========================================================================
    # HELPER SHORTCUTS
    # ========================================================================
    alloc = kb.alloc_scratch
    alloc_vec = kb.alloc_scratch_vec
    const = kb.scratch_const
    const_vec = kb.scratch_const_vec
    add = kb.add

    # ========================================================================
    # SCALAR TEMPORARIES
    # ========================================================================
    tmp1 = alloc("tmp1")
    tmp2 = alloc("tmp2")

    # Vector temporaries (shared between sets)
    tmp1_vec = alloc_vec("tmp1_vec")
    tmp2_vec = alloc_vec("tmp2_vec")
    tmp3_vec = alloc_vec("tmp3_vec")

    # ========================================================================
    # SCRATCH SPACE INITIALIZATION
    # ========================================================================
    init_vars = [
        "rounds", "n_nodes", "batch_size", "forest_height",
        "forest_values_p", "inp_indices_p", "inp_values_p"
    ]
    for v in init_vars:
        alloc(v, 1)
    addr_regs = [alloc(f"init_addr_{i}") for i in range(len(init_vars))]
    for i, addr_reg in enumerate(addr_regs):
        add("load", ("const", addr_reg, i))
    for v, addr_reg in zip(init_vars, addr_regs):
        add("load", ("load", kb.scratch[v], addr_reg))

    # ========================================================================
    # CONSTANTS
    # ========================================================================
    zero_const = const(0)
    one_const = const(1)
    two_const = const(2)
    zero_vec = const_vec(0)
    one_vec = const_vec(1)
    two_vec = const_vec(2)

    # Hash constants (loop-invariant)
    hash_val1_vecs = [const_vec(val1) for _, val1, _, _, _ in HASH_STAGES]
    hash_val3_vecs = [const_vec(val3) for _, _, _, _, val3 in HASH_STAGES]
    n_nodes_vec = const_vec(n_nodes)

    # Loop counters
    round_counter = alloc("round_counter")
    batch_counter = alloc("batch_counter")
    next_batch = alloc("next_batch")
    exit_cond = alloc("exit_cond")

    # Loop constants
    rounds_limit = const(rounds)
    batch_limit = const(batch_size)
    vlen_const = const(VLEN)
    vlen8_const = const(VLEN * 8)

    # ========================================================================
    # PING-PONG BUFFERS: Two sets of idx/val vectors
    # ========================================================================
    # SET_A: Active computation set (8 batches)
    idx_A = [alloc_vec(f"idx_A_{i}") for i in range(8)]
    val_A = [alloc_vec(f"val_A_{i}") for i in range(8)]

    # SET_B: Prefetch set (8 batches)
    idx_B = [alloc_vec(f"idx_B_{i}") for i in range(8)]
    val_B = [alloc_vec(f"val_B_{i}") for i in range(8)]

    # Shared temporaries for computation
    node_val_vecs = [alloc_vec(f"node_val_{i}") for i in range(8)]
    tmp1_vecs = [alloc_vec(f"tmp1_v_{i}") for i in range(8)]
    tmp2_vecs = [alloc_vec(f"tmp2_v_{i}") for i in range(8)]
    tmp3_vecs = [alloc_vec(f"tmp3_v_{i}") for i in range(8)]

    # Address temporaries - SEPARATE sets for STORE and LOAD
    addr_tmps = [alloc(f"addr_tmp_{i}") for i in range(16)]
    load_addr_tmps = [alloc(f"load_addr_{i}") for i in range(16)]
    gather_addrs = [[alloc(f"ga_{b}_{i}") for i in range(VLEN)] for b in range(8)]

    # Batch offset constants
    batch_offsets = [const(VLEN * i) for i in range(8)]

    # ========================================================================
    # INITIAL PAUSE
    # ========================================================================
    kb.instrs.append({"flow": [("pause",)]})

    # ========================================================================
    # OUTER LOOP (rounds)
    # ========================================================================
    add("load", ("const", round_counter, 0))
    outer_loop_start = len(kb.instrs)
    add("alu", ("<", tmp1, round_counter, rounds_limit))
    add("alu", ("-", exit_cond, one_const, tmp1))
    outer_exit_idx = len(kb.instrs)
    add("flow", ("cond_jump", exit_cond, 9999))

    add("load", ("const", batch_counter, 0))

    # ========================================================================
    # PROLOGUE: Load, compute, and prefetch setup
    # ========================================================================
    prologue = []

    # STEP 1: Load iteration 0 into SET_A
    for bi in range(8):
        prologue.append(("alu", ("+", load_addr_tmps[bi], kb.scratch["inp_indices_p"], batch_counter)))
        prologue.append(("alu", ("+", load_addr_tmps[bi], load_addr_tmps[bi], batch_offsets[bi])))
    for bi in range(8):
        prologue.append(("load", ("vload", idx_A[bi], load_addr_tmps[bi])))
    for bi in range(8):
        prologue.append(("alu", ("+", load_addr_tmps[bi+8], kb.scratch["inp_values_p"], batch_counter)))
        prologue.append(("alu", ("+", load_addr_tmps[bi+8], load_addr_tmps[bi+8], batch_offsets[bi])))
    for bi in range(8):
        prologue.append(("load", ("vload", val_A[bi], load_addr_tmps[bi+8])))

    # STEP 2: Gather + Hash + Navigation on iteration 0
    _add_gather_ops(prologue, kb, idx_A, gather_addrs, node_val_vecs)
    _add_xor_ops(prologue, val_A, node_val_vecs)
    _add_hash_ops(prologue, val_A, tmp1_vecs, tmp2_vecs, hash_val1_vecs, hash_val3_vecs)
    _add_navigation_ops(prologue, idx_A, val_A, tmp1_vecs, tmp3_vecs, two_vec, zero_vec, n_nodes_vec)

    # STEP 3: Prefetch iteration 1 into SET_B
    add("alu", ("+", next_batch, batch_counter, vlen8_const))
    for bi in range(8):
        prologue.append(("alu", ("+", load_addr_tmps[bi], kb.scratch["inp_indices_p"], next_batch)))
        prologue.append(("alu", ("+", load_addr_tmps[bi], load_addr_tmps[bi], batch_offsets[bi])))
    for bi in range(8):
        prologue.append(("load", ("vload", idx_B[bi], load_addr_tmps[bi])))
    for bi in range(8):
        prologue.append(("alu", ("+", load_addr_tmps[bi+8], kb.scratch["inp_values_p"], next_batch)))
        prologue.append(("alu", ("+", load_addr_tmps[bi+8], load_addr_tmps[bi+8], batch_offsets[bi])))
    for bi in range(8):
        prologue.append(("load", ("vload", val_B[bi], load_addr_tmps[bi+8])))

    prologue_instrs = kb.build(prologue, vliw=True, trace_deps=False)
    kb.instrs.extend(prologue_instrs)

    # ========================================================================
    # INNER LOOP: Interleaved delayed-store pattern
    # ========================================================================
    inner_loop_start = len(kb.instrs)

    add("alu", ("+", batch_counter, batch_counter, vlen8_const))
    add("alu", ("+", next_batch, batch_counter, vlen8_const))
    add("alu", ("<", tmp1, next_batch, batch_limit))
    add("alu", ("-", exit_cond, one_const, tmp1))
    inner_exit_idx = len(kb.instrs)
    add("flow", ("cond_jump", exit_cond, 9999))

    # Build interleaved body
    body = []
    prev_batch = alloc("prev_batch")
    body.append(("alu", ("-", prev_batch, batch_counter, vlen8_const)))

    # PHASE 1-3: STORE + SWAP + LOAD interleaved
    _add_interleaved_store_swap_load(
        body, kb, prev_batch, next_batch,
        addr_tmps, load_addr_tmps, batch_offsets,
        idx_A, val_A, idx_B, val_B, tmp1_vecs, tmp2_vecs
    )

    # PHASE 4-7: LOAD val + GATHER + XOR + HASH + NAV
    for bi in range(8):
        body.append(("alu", ("+", load_addr_tmps[bi+8], kb.scratch["inp_values_p"], next_batch)))
        body.append(("alu", ("+", load_addr_tmps[bi+8], load_addr_tmps[bi+8], batch_offsets[bi])))
    for bi in range(8):
        body.append(("load", ("vload", val_B[bi], load_addr_tmps[bi+8])))
        for vi in range(VLEN):
            body.append(("alu", ("+", gather_addrs[bi][vi], kb.scratch["forest_values_p"], idx_A[bi] + vi)))

    _add_gather_loads(body, gather_addrs, node_val_vecs)
    _add_xor_ops(body, val_A, node_val_vecs)
    _add_hash_ops(body, val_A, tmp1_vecs, tmp2_vecs, hash_val1_vecs, hash_val3_vecs)
    _add_navigation_ops(body, idx_A, val_A, tmp1_vecs, tmp3_vecs, two_vec, zero_vec, n_nodes_vec)

    body_instrs = kb.build(body, vliw=True, trace_deps=False)
    body_instrs = kb.iterative_repack(body_instrs, trace=True)

    # Diagnostic output
    print("\n[PIPELINED BUNDLE ANALYSIS] First 10 bundles:")
    for i, bundle in enumerate(body_instrs[:10]):
        slot_counts = {e: len(bundle.get(e, [])) for e in ['alu', 'valu', 'load', 'store', 'flow']}
        active = [f"{e}:{slot_counts[e]}" for e in ['alu', 'valu', 'load', 'store'] if slot_counts[e] > 0]
        print(f"  Bundle {i}: {' | '.join(active)}")
    print()

    kb.instrs.extend(body_instrs)
    add("flow", ("jump", inner_loop_start))
    inner_loop_end = len(kb.instrs)

    # ========================================================================
    # EPILOGUE: Handle delayed stores and last iteration
    # ========================================================================
    epilogue = []

    # Store pending result from SET_A
    epilogue.append(("alu", ("-", prev_batch, batch_counter, vlen8_const)))
    for bi in range(8):
        epilogue.append(("alu", ("+", addr_tmps[bi], kb.scratch["inp_indices_p"], prev_batch)))
        epilogue.append(("alu", ("+", addr_tmps[bi], addr_tmps[bi], batch_offsets[bi])))
    for bi in range(8):
        epilogue.append(("store", ("vstore", addr_tmps[bi], idx_A[bi])))
    for bi in range(8):
        epilogue.append(("alu", ("+", addr_tmps[bi+8], kb.scratch["inp_values_p"], prev_batch)))
        epilogue.append(("alu", ("+", addr_tmps[bi+8], addr_tmps[bi+8], batch_offsets[bi])))
    for bi in range(8):
        epilogue.append(("store", ("vstore", addr_tmps[bi+8], val_A[bi])))

    # Swap: SET_A = SET_B
    for bi in range(8):
        epilogue.append(("valu", ("+", idx_A[bi], idx_B[bi], zero_vec)))
        epilogue.append(("valu", ("+", val_A[bi], val_B[bi], zero_vec)))

    # Compute last iteration
    _add_gather_ops(epilogue, kb, idx_A, gather_addrs, node_val_vecs)
    _add_xor_ops(epilogue, val_A, node_val_vecs)
    _add_hash_ops(epilogue, val_A, tmp1_vecs, tmp2_vecs, hash_val1_vecs, hash_val3_vecs)
    _add_navigation_ops(epilogue, idx_A, val_A, tmp1_vecs, tmp3_vecs, two_vec, zero_vec, n_nodes_vec)

    # Store final result
    for bi in range(8):
        epilogue.append(("alu", ("+", addr_tmps[bi], kb.scratch["inp_indices_p"], batch_counter)))
        epilogue.append(("alu", ("+", addr_tmps[bi], addr_tmps[bi], batch_offsets[bi])))
    for bi in range(8):
        epilogue.append(("store", ("vstore", addr_tmps[bi], idx_A[bi])))
    for bi in range(8):
        epilogue.append(("alu", ("+", addr_tmps[bi], kb.scratch["inp_values_p"], batch_counter)))
        epilogue.append(("alu", ("+", addr_tmps[bi], addr_tmps[bi], batch_offsets[bi])))
    for bi in range(8):
        epilogue.append(("store", ("vstore", addr_tmps[bi], val_A[bi])))

    epilogue_instrs = kb.build(epilogue, vliw=True, trace_deps=False)
    epilogue_instrs = kb.iterative_repack(epilogue_instrs, trace=True)
    kb.instrs.extend(epilogue_instrs)

    # ========================================================================
    # OUTER LOOP FOOTER
    # ========================================================================
    add("alu", ("+", round_counter, round_counter, one_const))
    add("flow", ("jump", outer_loop_start))

    outer_loop_end = len(kb.instrs)

    # Backpatch jumps
    kb.instrs[inner_exit_idx]["flow"][0] = ("cond_jump", exit_cond, inner_loop_end)
    kb.instrs[outer_exit_idx]["flow"][0] = ("cond_jump", exit_cond, outer_loop_end)

    # Final pause
    kb.instrs.append({"flow": [("pause",)]})


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def _add_gather_ops(body, kb, idx_vecs, gather_addrs, node_val_vecs):
    """Add gather address calculation and loads."""
    for bi in range(8):
        for vi in range(VLEN):
            body.append(("alu", ("+", gather_addrs[bi][vi], kb.scratch["forest_values_p"], idx_vecs[bi] + vi)))
    for bi in range(8):
        for vi in range(VLEN):
            body.append(("load", ("load", node_val_vecs[bi] + vi, gather_addrs[bi][vi])))


def _add_gather_loads(body, gather_addrs, node_val_vecs):
    """Add gather loads only (addresses already calculated)."""
    for bi in range(8):
        for vi in range(VLEN):
            body.append(("load", ("load", node_val_vecs[bi] + vi, gather_addrs[bi][vi])))


def _add_xor_ops(body, val_vecs, node_val_vecs):
    """Add XOR operations for all 8 batches."""
    for bi in range(8):
        body.append(("valu", ("^", val_vecs[bi], val_vecs[bi], node_val_vecs[bi])))


def _add_hash_ops(body, val_vecs, tmp1_vecs, tmp2_vecs, hash_val1_vecs, hash_val3_vecs):
    """Add hash operations for all 8 batches."""
    for hi, (op1, val1, op2, op3, val3) in enumerate(HASH_STAGES):
        for bi in range(8):
            body.append(("valu", (op1, tmp1_vecs[bi], val_vecs[bi], hash_val1_vecs[hi])))
            body.append(("valu", (op3, tmp2_vecs[bi], val_vecs[bi], hash_val3_vecs[hi])))
        for bi in range(8):
            body.append(("valu", (op2, val_vecs[bi], tmp1_vecs[bi], tmp2_vecs[bi])))


def _add_navigation_ops(body, idx_vecs, val_vecs, tmp1_vecs, tmp3_vecs, two_vec, zero_vec, n_nodes_vec):
    """Add navigation operations for all 8 batches."""
    for bi in range(8):
        body.append(("valu", ("%", tmp1_vecs[bi], val_vecs[bi], two_vec)))
        body.append(("valu", ("*", idx_vecs[bi], idx_vecs[bi], two_vec)))
    for bi in range(8):
        body.append(("valu", ("==", tmp1_vecs[bi], tmp1_vecs[bi], zero_vec)))
    for bi in range(8):
        body.append(("valu", ("-", tmp3_vecs[bi], two_vec, tmp1_vecs[bi])))
    for bi in range(8):
        body.append(("valu", ("+", idx_vecs[bi], idx_vecs[bi], tmp3_vecs[bi])))
    for bi in range(8):
        body.append(("valu", ("<", tmp1_vecs[bi], idx_vecs[bi], n_nodes_vec)))
    for bi in range(8):
        body.append(("valu", ("*", idx_vecs[bi], idx_vecs[bi], tmp1_vecs[bi])))


def _add_interleaved_store_swap_load(
    body, kb, prev_batch, next_batch,
    addr_tmps, load_addr_tmps, batch_offsets,
    idx_A, val_A, idx_B, val_B, tmp1_vecs, tmp2_vecs
):
    """Add interleaved STORE + SWAP + LOAD operations."""
    zero_vec = kb.scratch_const_vec(0)

    # Phase 1: Calculate STORE addresses + start SWAP
    for bi in range(8):
        body.append(("alu", ("+", addr_tmps[bi], kb.scratch["inp_indices_p"], prev_batch)))
        body.append(("alu", ("+", addr_tmps[bi], addr_tmps[bi], batch_offsets[bi])))
        body.append(("valu", ("+", tmp1_vecs[bi], idx_B[bi], zero_vec)))

    # Phase 2: STORE idx + continue SWAP + calc LOAD addresses
    for bi in range(8):
        body.append(("store", ("vstore", addr_tmps[bi], idx_A[bi])))
        body.append(("valu", ("+", tmp2_vecs[bi], val_B[bi], zero_vec)))
        body.append(("alu", ("+", load_addr_tmps[bi], kb.scratch["inp_indices_p"], next_batch)))
        body.append(("alu", ("+", load_addr_tmps[bi], load_addr_tmps[bi], batch_offsets[bi])))

    # Phase 3: STORE val + complete SWAP + start LOAD
    for bi in range(8):
        body.append(("alu", ("+", addr_tmps[bi+8], kb.scratch["inp_values_p"], prev_batch)))
        body.append(("alu", ("+", addr_tmps[bi+8], addr_tmps[bi+8], batch_offsets[bi])))
    for bi in range(8):
        body.append(("store", ("vstore", addr_tmps[bi+8], val_A[bi])))
        body.append(("valu", ("+", idx_A[bi], tmp1_vecs[bi], zero_vec)))
        body.append(("valu", ("+", val_A[bi], tmp2_vecs[bi], zero_vec)))
        body.append(("load", ("vload", idx_B[bi], load_addr_tmps[bi])))


# ============================================================================
# EXPORTS
# ============================================================================

__all__ = ["build_pipelined_kernel"]
