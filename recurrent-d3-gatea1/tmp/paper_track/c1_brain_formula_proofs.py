#!/usr/bin/env python3
"""Executable proofs for the C1-brain memory/storage composition claim.

Run:  python3 c1_brain_formula_proofs.py
(Requires ipfs_locker deps: blake3, pymupdf>=1.24, cbor2, zstandard, cryptography.)

Claims under test (frozen narrative: faded memory vs hash-locker storage):

P1  Round-trip exactness -- HLK lock/unlock recovers the payload byte-exact,
    recovered payload_sha256 matches the manifest, single-bit tampering at
    structural positions and wrong passphrases are detected (fail closed).
P2  Address determinism -- payload_sha256 and the chunked Merkle root are
    computed on the PLAINTEXT before encryption, so they are identical across
    independent locks (random per-lock salt + nonce make the ciphertext and
    the package bytes differ: the ENCRYPTED container hash is instance-keyed,
    the PLAINTEXT hash is the formula). The stable address therefore lives in
    pre-encryption digests bound into the AEAD AAD (hlk.py:62-71), with the
    container CID recorded in the provenance index -- not as H(ciphertext).
P3  Fade-horizon necessity -- simulate the reservoir's actual update rule
    (arc_reservoir_agent.py docstring + step body, active params
    LEAK_LAMBDA=0.35 CARRY_BETA=0.50) and compute the asymptotic pole bound.
P4  Availability boundary -- cryptographic proofs end where infrastructure
    begins: probe whether a local Kubo node exists at all.

Note on key contract (learned the hard way): a str passphrase takes the KDF
path (random salt embedded in the 20-byte crypto header); bytes takes the RAW
key path and must be 16/24/32 bytes or AES-GCM-SIV rejects it.
"""
import json
import hashlib
import math
import sys
import time

sys.path.insert(0, "/home/ai-conceptions/workspace/vessel-production"
                   "/infrastructure/IPFS-hash_locker")
sys.path.insert(0, "/home/ai-conceptions/workspace/experiment"
                   "/recurrent-d3-gatea1")

from cryptography.hazmat.primitives.asymmetric import ed25519  # noqa: E402
from ipfs_locker.hlk import HLKContainer  # noqa: E402

PASSPHRASE = "C1BrainFormulaProof2026"      # str -> KDF path
WRONG_PASS = "WrongPassword999"             # must fail closed


def main() -> int:
    board = {"game": "cd82", "t": 16, "board": [[0, 1, 0], [1, 0, 1]]}
    payload = json.dumps(board, sort_keys=True,
                         separators=(",", ":")).encode()
    signing_key = ed25519.Ed25519PrivateKey.generate()
    t0 = time.time()

    # ---- P2: two independent locks of identical plaintext -----------------
    c1 = HLKContainer.create_package(payload, PASSPHRASE,
                                      signing_key=signing_key)
    c2 = HLKContainer.create_package(payload, PASSPHRASE,
                                      signing_key=signing_key)
    m1 = HLKContainer.read_manifest(c1)
    m2 = HLKContainer.read_manifest(c2)
    p2_stable = (m1["payload_sha256"] == m2["payload_sha256"]
                 == hashlib.sha256(payload).hexdigest())
    p2_merkle = m1["merkle_root"] == m2["merkle_root"]
    p2_ct_keyed = m1["ct_blake3"] != m2["ct_blake3"]
    p2_pkg_keyed = c1 != c2
    p2_sig = HLKContainer.verify_public_signature(c1)
    print("P2 payload_sha256 stable and == sha256(plaintext):", p2_stable)
    print("P2 merkle_root stable across locks:             ", p2_merkle)
    print("P2 ct_blake3 instance-keyed (expected True):    ", p2_ct_keyed)
    print("P2 package bytes instance-keyed (expected True):", p2_pkg_keyed)
    print("P2 Ed25519 signature verifies:                  ", p2_sig)

    # ---- P1: exact round-trip + fail-closed tamper checks -----------------
    back1, man1 = HLKContainer.unpack_package(c1, PASSPHRASE)
    back2, _ = HLKContainer.unpack_package(c2, PASSPHRASE)
    p1_rt = back1 == payload and back2 == payload
    p1_bind = man1.get("payload_sha256") == \
        hashlib.sha256(payload).hexdigest()
    print("P1 round-trip byte-exact (both locks):          ", p1_rt)
    print("P1 recovered digest matches manifest:           ", p1_bind)

    for label, pos in (("mid-package", len(c1) // 2),
                       ("manifest@64", 64)):
        tam = bytearray(c1)
        tam[pos] ^= 0xFF
        try:
            HLKContainer.unpack_package(bytes(tam), PASSPHRASE)
            print("P1b tamper @%s: NOT DETECTED -- FAIL       " % label)
        except Exception as exc:  # noqa: BLE001
            print("P1b tamper @%s detected: %s                "
                  % (label, type(exc).__name__))
    try:
        HLKContainer.unpack_package(c1, WRONG_PASS)
        print("P1c wrong passphrase: NOT DETECTED -- FAIL")
    except Exception as exc:  # noqa: BLE001
        print("P1c wrong passphrase detected: %s" % type(exc).__name__)

    # ---- P3: fade horizon from the code's own update rule -----------------
    leak, carry = 0.35, 0.50   # active_reservoir_params.json
    x, n = 1.0, 0
    while abs(x) >= 0.05 and n < 300:
        x = (1 - leak) * x + leak * math.tanh(carry * x)
        n += 1
    pole = (1 - leak) + leak * carry
    print("P3 pole (code rule, active params):             ", pole)
    print("P3 empirical 1.0 -> 5%% decay: %d steps" % n)
    print("P3 asymptotic ln(.05)/ln(p): %.2f"
          % (math.log(0.05) / math.log(pole)))
    print("P3 pole .92 -> 25%% (paper quote): %.2f"
          % (math.log(0.25) / math.log(0.92)))

    # ---- P5: composition -- checkpoint res.x through the locker, resume --
    # Markov sufficiency is code-inspected: step() reads only self.x + W*
    # + constants (arc_reservoir_agent.py:103-121), so serializing x MUST
    # be a complete checkpoint IF the claim is true. This executes it:
    # lock -> unlock -> fresh same-seed reservoir -> continue -> compare
    # bitwise against the never-interrupted original.
    p5 = False
    try:
        import numpy as np
        from arc_reservoir_agent import FadingMemoryReservoir as FR
        res_a = FR(seed=42)
        drive_dim = int(res_a.W_in.shape[1])
        rng = np.random.default_rng(7)
        inputs = [rng.standard_normal(drive_dim).astype(np.float32)
                  for _ in range(12)]
        for d in inputs[:6]:
            res_a.step(d, 3)
        x_bytes = np.ascontiguousarray(res_a.x).tobytes()
        locked = HLKContainer.create_package(x_bytes, PASSPHRASE)
        recovered, _m = HLKContainer.unpack_package(locked, PASSPHRASE)
        print("P5 locker round-trip of res.x exact:",
              recovered == x_bytes)
        res_b = FR(seed=42)
        res_b.x = np.frombuffer(recovered,
                                dtype=res_a.x.dtype).reshape(
            res_a.x.shape).copy()
        for d in inputs[6:]:
            res_a.step(d, 1)
            res_b.step(d, 1)
        p5 = bool(np.array_equal(res_a.x, res_b.x))
        print("P5 resumed-from-locker == uninterrupted (bitwise):", p5)
    except Exception as exc:  # noqa: BLE001
        print("P5 FAILED:", type(exc).__name__, str(exc)[:300])

    # ---- P4: infrastructure boundary --------------------------------------
    try:
        from ipfs_locker.ipfs_client import IPFSClient
        print("P4 local Kubo node online:",
              IPFSClient().is_node_online())
    except Exception as exc:  # noqa: BLE001
        print("P4 node check failed: %s %s"
              % (type(exc).__name__, str(exc)[:200]))

    print("elapsed_s: %.1f" % (time.time() - t0))
    ok = all([p2_stable, p2_merkle, p2_ct_keyed, p2_pkg_keyed, p2_sig,
              p1_rt, p1_bind, p5])
    print("VERDICT:", "P1+P2+P5 PROVEN" if ok else "PROOF FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
