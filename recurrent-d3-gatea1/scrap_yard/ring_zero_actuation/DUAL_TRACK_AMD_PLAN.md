# THE DUAL-TRACK AMD INFILTRATION PLAN
**Date**: April 7, 2026
**Objective**: Force Wolfram Engine to utilize the AMD MI300X (gfx942) without being halted by proprietary NVIDIA CUDA toolkit validations.

---

## CONTEXT: THE ENOENT RABBIT HOLE 🕳️
When Wolfram attempts to load `CUDALink` (`InstallCUDA`), it aggressively checks the filesystem for specific cache files, libraries, and compiler validation loops. The long list of `ENOENT` (No such file or directory) errors logged from `strace` proves that Wolfram isn't just looking for `libcuda.so`—it actively hunts for inner Paclet configurations (`FindCUDAToolkit.mx`, `libProcessLink.so`, etc.).

If we try to fix every single `ENOENT` by manually placing dummy `.mx` files and `.so` stubs, we will get lost in a never-ending whack-a-mole rabbit hole. We need structured containment.

---

## TRACK 1: THE IMMEDIATE PRODUCTION BRIDGE
**Goal: Provide instant, stable Neural Network hardware acceleration on AMD.**

*Why?* Because Wolfram Engine sandboxes its environment, but allows direct external tunnel bindings to Python. The Linux OS natively recognizes the MI300X through ROCm/HIP, and PyTorch taps into this perfectly.

### Steps to Maintain Track 1:
1. Use the pre-built script: `pytorch_wolfram_demo.wl`
2. **Mechanism**: `StartExternalSession[<|"System" -> "Python", "Executable" -> "/usr/bin/python3"|>]` ensures Wolfram borrows the system's ROCm-accelerated Python rather than downloading an isolated `uv` virtual environment.
3. **Actionable Use Case**: Any intense matrix or neural net calculations must be formatted as PyTorch payloads, evaluated through this tunnel, and the tensors returned cleanly.
4. **Backup**: If PyTorch overhead introduces latency, fallback to `vliw_opencl_hash_pure.py` directly bridging OpenCL (`rusticl`).

---

## TRACK 2: THE FLOATING JIT "MITOGEN GANK" 
**Goal: Architect a hostless, in-memory holy interceptor that fully spoofs `CUDALink` so Wolfram grants native support.**

*Why?* To intercept CUDA calls dynamically on the fly, feeding Wolfram exactly what it wants to hear without writing a million fake `.so` Linux stubs on the hard drive. 

### Phase A: The Memory Shield (Addressing the Stank)
Wolfram dynamically links `CUDADriverInterface.so` and demands specific symbols like `cuDeviceTotalMem_v2` or the dynamic linker violently kills the process (`_exit(127)`).
*   **Resolution Done**: We successfully loaded `proxy_cuda.so` with dummy exports to squash the dynamic linker crash. The process now stabilizes instead of aborting.

### Phase B: The Force Ingestion
Wolfram's next obstacle is running a test CUDA payload to see if the hardware responds.
*   **The Mitogen Gank**: We use the compiler playground (`ingest_v2.c` and `atomic_snapshot`) to sandbox this step. 
*   **Mechanism**:
    1. We run `libholyc_jit.so` persistently in memory (The Floating OS).
    2. We use `LD_PRELOAD` to hook Wolfram's compiler launch commands.
    3. When Wolfram tries to validate the CUDA hardware, the execution is hijacked by the JIT. We load an Atomic COW snapshot (`test_dystopia.c`), so if the payload acts "stank" (segfaults), we catch it, mutate the memory flag to `CUDAQ = True`, and gracefully return.

### Strategic Guidelines
*   **Rule of Engagement**: DO NOT attempt to write out missing `.m` or `.mx` files seen in `strace` manually.
*   **Rule of Execution**: Rely on Track 1 for actual machine learning operations today. Use Track 2 exclusively as the R&D playground to map the HolyC virtual machine to AMD registers.

---
*END OF PLAN. SECURE THE TUNNELS.*
