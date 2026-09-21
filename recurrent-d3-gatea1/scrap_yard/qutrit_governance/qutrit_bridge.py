#!/usr/bin/env python3
"""
Qutrit Bridge - Pentaverse Pipeline Stage 1

This script acts as the first stage in the Pentaverse pipeline.
It inspects incoming data packets and, if specified, converts the data
from a binary representation into a ternary (qutrit) representation.
"""

import sys
import json

def convert_to_qutrit(data: list) -> list:
    """Converts a list of numbers (0-1) to a ternary representation (-1, 0, 1)."""
    # [LEGACY PIPELINE - HASHED OUT FOR ROLLBACK]
    # qutrit_data = []
    # for value in data:
    #     if value > 0.66:
    #         qutrit_data.append(1)
    #     elif value < 0.33:
    #         qutrit_data.append(-1)
    #     else:
    #         qutrit_data.append(0)
    # return qutrit_data

    # [NEW ARCHITECTURE PIPELINE: BITNET DIRECT TERNARY]
    # The new pipeline assumes incoming data might either be raw 0-1 values (fallback)
    # or it is already a hardware-native [-1, 0, 1] tensor injected from the 5D router.
    qutrit_data = []
    for value in data:
        if value in [-1, 0, 1]:
            qutrit_data.append(int(value)) # Direct injection from BitNet weights
        else:
            # Fallback for untransformed data streams
            if value >= 0.5: qutrit_data.append(1)
            elif value <= -0.5: qutrit_data.append(-1)
            else: qutrit_data.append(0)
            
    return qutrit_data

def main():
    """Main function to read, process, and output data for the pipeline."""
    try:
        input_data_json = sys.stdin.read()
        data_packet = json.loads(input_data_json)

        payload = data_packet.get("payload", {})
        
        # Check for the qutrit_mode flag
        if payload.get("qutrit_mode") is True:
            print("[INFO] Qutrit mode detected. Converting raw_data.", file=sys.stderr)
            raw_data = payload.get("raw_data", [])
            if raw_data:
                # Overwrite the raw_data with the new qutrit representation
                payload["raw_data"] = convert_to_qutrit(raw_data)
                payload["data_representation"] = "qutrit"
                payload["qubits"] = len(payload["raw_data"]) # Update qubits to reflect qutrit count
                payload["qutrit_count"] = len(payload["raw_data"]) # Add qutrit_count for clarity
        else:
            print("[INFO] Qubit mode detected. Passing data through.", file=sys.stderr)
            payload["data_representation"] = "qubit"

        # Pass the (potentially modified) packet to the next stage
        json.dump(data_packet, sys.stdout)
        sys.stdout.write('\n')

    except json.JSONDecodeError:
        # Write errors to stderr to avoid breaking the pipe
        print("[ERROR] qutrit_bridge: Invalid JSON received from stdin.", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"[ERROR] qutrit_bridge: An unexpected error occurred: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
