#!/bin/bash
# HolyC -> AMD HIP/MI300x Compilation Bridge
# Wraps standard CC calls to compile directly to the MI300x GPU while extracting AST/Assembly for the 400-Tree Model

HIPCC="/usr/bin/hipcc"
OBJDUMP="/opt/rocm-7.0.0/lib/llvm/bin/llvm-objdump"

# MI300X uses gfx942
TARGET_ARCH="gfx942"

echo "[HIPCC BRIDGE] Intercepted compilation. Targeting $TARGET_ARCH..."

# 1. Standard compilation pass using HIPCC
$HIPCC --offload-arch=$TARGET_ARCH -I/opt/rocm/include -L/opt/rocm/lib "$@"

EXIT_CODE=$?
if [ $EXIT_CODE -ne 0 ]; then
    echo "[HIPCC BRIDGE] Compilation failed."
    exit $EXIT_CODE
fi

# 2. Heuristic to find the output target named in the args (-o <target>)
OUTPUT_BINARY="a.out"
for i in "$@"; do
    if [ "$PREV_WAS_O" == "1" ]; then
        OUTPUT_BINARY="$i"
        break
    fi
    if [ "$i" == "-o" ]; then
        PREV_WAS_O="1"
    fi
done

# 3. Generating Assembly Map for CHECKPOINT_1_MAPPING / 400-Tree Context
# If an output binary was generated, let's extract the raw AMDGCN instructions 
# so you can map the bytes directly to your 'Next Byte' predictor.
if [ -f "$OUTPUT_BINARY" ]; then
    echo "[HIPCC BRIDGE] Extracting AMDGCN (CDNA3) layout for $OUTPUT_BINARY..."
    
    # Dump section headers and disassembled instructions
    DUMP_FILE="${OUTPUT_BINARY}_amdgcn_map.txt"
    $OBJDUMP -d -h "$OUTPUT_BINARY" > "$DUMP_FILE" 2>/dev/null
    
    echo " -> Mapping logic saved to: $DUMP_FILE"
    echo " -> You can use this to reverse-engineer the 0x898800 SLASH_OP patterns for the AMD GPU!"
fi
