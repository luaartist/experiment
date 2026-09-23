#!/usr/bin/env python3
"""Offline packet router: slice, address, route, verify -- Kubo never online.

Maps the four-layer automation layout onto code that exists + P1-P5 proofs:
  storage : HLK containers stored as packets on LocalFSBackend (registry
            already registers "local"; protocol decouples Kubo/Modal/S3).
  address : payload_sha256 -- P2-stable across locks -- plus 1024B leaves.
  packet  : the ENCRYPTED package sliced into ordered 1024B packets,
            content-keyed (dedup); reassembled then P1-verified by AEAD.
            Prefix = INDEX, full hash = PROOF: dynamic unique prefix (git
            short-SHA style) then unconditional payload_sha256 verify, so
            a prefix collision is a perf issue, never a correctness issue.
  routing : exploit-before-explore on sha256(canonical(board)): hit ->
            stored (action, reward); miss -> explore, then remember.
  version : new file bytes -> new payload_sha256; byte-detection at
            chunk granularity = leaf-set diff (only files hashed are read).
Run: python3 offline_packet_router.py
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, "/home/ai-conceptions/workspace/vessel-production"
                   "/infrastructure/IPFS-hash_locker")
from ipfs_locker.hlk import HLKContainer            # noqa: E402
from ipfs_locker.storage import StorageRegistry     # noqa: E402

PASSPHRASE = "OfflineRouterProof2026"
ROOT = Path("/tmp/offline_router_store")
CHUNK = 1024


def board_hash(board: dict) -> str:
    canon = json.dumps(board, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canon.encode()).hexdigest()


def leaf_list(data: bytes) -> list[str]:
    if not data:
        return [hashlib.sha256(b"").hexdigest()]
    return [hashlib.sha256(data[i:i + CHUNK]).hexdigest()
            for i in range(0, len(data), CHUNK)]


class OfflineRouter:
    """Content-addressed packet store + exploit table. Zero network."""

    def __init__(self, root: Path):
        self.root = root
        root.mkdir(parents=True, exist_ok=True)
        self.backend = StorageRegistry.get_backend("local", root_dir=root)
        self.index = self._load("index.json")
        self.triples = self._load("triples.json")

    def _load(self, name: str) -> dict:
        p = self.root / name
        return json.loads(p.read_text()) if p.exists() else {}

    def _flush(self) -> None:
        (self.root / "index.json").write_text(json.dumps(self.index, indent=1))
        (self.root / "triples.json").write_text(json.dumps(self.triples, indent=1))

    def put(self, payload: bytes, meta: dict | None = None) -> str:
        pkg = HLKContainer.create_package(payload, PASSPHRASE)
        addr = hashlib.sha256(payload).hexdigest()
        pk = leaf_list(pkg)
        for i in range(0, len(pkg), CHUNK):
            pkt = pkg[i:i + CHUNK]
            self.backend.put("packets/" + hashlib.sha256(pkt).hexdigest(),
                             io.BytesIO(pkt))
        self.index[addr] = {"payload_leaves": leaf_list(payload),
                            "packet_leaves": pk, "meta": meta or {},
                            "packet_bytes": len(pkg)}
        self._flush()
        return addr

    def resolve(self, prefix: str) -> str:
        hits = [a for a in self.index if a.startswith(prefix)]
        if len(hits) != 1:
            raise KeyError("prefix %r -> %d hits (want 1)"
                           % (prefix, len(hits)))
        return hits[0]

    def unique_prefix(self, addr: str, min_len: int = 6) -> str:
        n = min_len
        while n < 64:
            if sum(1 for a in self.index if a.startswith(addr[:n])) == 1:
                return addr[:n]
            n += 1
        return addr

    def get(self, addr: str) -> bytes:
        rec = self.index[addr]  # unknown address fails closed
        raw = b"".join(
            self.backend.get("packets/" + h).read()
            for h in rec["packet_leaves"])
        payload, _man = HLKContainer.unpack_package(raw, PASSPHRASE)
        if hashlib.sha256(payload).hexdigest() != addr:
            raise ValueError("address proof failed")
        return payload

    def remember(self, bh: str, action, reward, note: str = "") -> None:
        self.triples.setdefault(bh, []).append([action, reward, note])
        self._flush()

    def recall(self, bh: str):
        """Exploit hit = last stored (action, reward); None = explore."""
        return self.triples.get(bh, [None])[-1]


def main() -> int:
    shutil.rmtree(ROOT, ignore_errors=True)
    body = os.urandom(2048)  # incompressible -> package spans >1 packet
    head1 = json.dumps({"game": "cd82", "v": 1,
                        "cells": [0, 1, 0, 1], "pad": "_" * 90},
                       sort_keys=True, separators=(",", ":")).encode()
    payload1 = head1 + body
    bh_a = board_hash({"game": "cd82", "cells": [0, 1, 0, 1]})

    r1 = OfflineRouter(ROOT)
    addr1 = r1.put(payload1, meta={"game": "cd82", "kind": "trajectory"})
    p1 = r1.unique_prefix(addr1)
    r1.remember(bh_a, action=3, reward=1.0, note="first hit")

    # reload purely from disk: a "next game" process, still zero network
    r2 = OfflineRouter(ROOT)
    addr_r = r2.resolve(p1)
    back = r2.get(addr_r)
    trip = r2.recall(bh_a)
    miss = r2.recall(board_hash({"game": "ft09"}))

    # version: one same-length byte change -> new address, leaf-level detect
    head2 = head1.replace(b'"v":1', b'"v":2')
    payload2 = head2 + body
    addr2 = r2.put(payload2, meta={"kind": "trajectory-v2"})
    l1, l2 = set(leaf_list(payload1)), set(leaf_list(payload2))
    v1_only, v2_only = len(l1 - l2), len(l2 - l1)

    # tamper one stored packet -> reassembly must fail closed (P1)
    rec = r2.index[addr1]
    mid = rec["packet_leaves"][len(rec["packet_leaves"]) // 2]
    pkt_path = Path(r2.backend.get_uri("packets/" + mid)[len("file://"):])
    orig = pkt_path.read_bytes()
    pkt_path.write_bytes(bytes([orig[0] ^ 0xFF]) + orig[1:])
    try:
        r2.get(addr1)
        detected = False
    except Exception:
        detected = True
    pkt_path.write_bytes(orig)
    restored = r2.get(addr1) == payload1

    checks = {
        "resolve_unique_prefix": addr_r == addr1,
        "roundtrip_exact_after_reload": back == payload1,
        "triple_durable_across_reload": trip == [3, 1.0, "first hit"],
        "miss_routes_to_explore": miss is None,
        "new_version_new_address": addr2 != addr1,
        "byte_detect_leaf_diff": v1_only >= 1 and v2_only >= 1,
        "tamper_detected": detected,
        "restore_verified": restored,
        "multi_packet_slice": len(rec["packet_leaves"]) >= 2,
    }
    print("prefix %s (len=%d) -> index=lookup, full hash=proof"
          % (p1, len(p1)))
    print("version %s -> %s | leaf diff v1-only=%d v2-only=%d"
          % (addr1[:12], addr2[:12], v1_only, v2_only))
    print("packets=%d (%d bytes) exploit=%s explore_miss=%s"
          % (len(rec["packet_leaves"]), rec["packet_bytes"], trip, miss))
    print("kubo contacted: never (offline == same address space)")
    for k, v in checks.items():
        print(("  OK  " if v else " FAIL ") + k)
    ok = all(checks.values())
    print("VERDICT:",
          "OFFLINE ROUTER PROVEN" if ok else "ROUTER PROOF FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())