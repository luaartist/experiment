# 🔐 IPFS Hash Locker

**Sovereign cryptographic container, forensic integrity validator, and decentralized IPFS/Filecoin ledger.**

[![Tests](https://img.shields.io/badge/tests-28%20passed-brightgreen.svg)](tests/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python: 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](pyproject.toml)
[![Platforms](https://img.shields.io/badge/platform-Windows%20%7C%20Linux%20(Ubuntu)-lightgrey.svg)](windows/)

---

## 🌟 Key Capabilities

* **HLK v1 Wire Container**: Deterministic 64-byte binary header (`b"HLKv1\x00\x00\x00"`), canonical CBOR metadata, Ed25519 / ML-DSA detached signatures, and Zstandard Level 19 compressed AEAD ciphertext.
* **Dual-Layer Forensic PDF Engine**: Canonical COS object graph digest (BLAKE3) combined with deterministic 300 DPI grayscale rasterization and normalized text run digests.
* **Zero-Copy Tensor Hashing (`Blake3MmapHasher`)**: Multi-core memory-mapped zero-copy slicing for multi-gigabyte neural checkpoints (SafeTensors) without Python GIL bottlenecks.
* **OpenTimestamps & Merkle Roots**: 256-bit cryptographic Merkle tree anchors and Bitcoin block header commitments.
* **Pluggable Storage Backends**: Dynamic registry supporting LocalFS, Kubo IPFS RPC, CAR v1 streaming, and Filecoin integration.
* **Multi-Platform Native Support**: Dedicated Windows PowerShell adapters (`windows/`) alongside Linux/Ubuntu scripts and CLI.

---

## 📦 System Architecture & Repository Relationship

```
vessel-production (Parent Monorepo: /workspace/vessel-production)
│
├── infrastructure/
│   ├── IPFS-hash_locker/       <--- [This Project / Standalone Repo]
│   ├── Wine_setup_advanced/
│   └── Grok_Csharp_Services/
├── backend/
└── Prologue/
```

* **Standalone Repository**: [https://github.com/luaartist/IPFS-hash_locker](https://github.com/luaartist/IPFS-hash_locker)
* **Parent Vessel Repository**: [https://github.com/luaartist/vessel-production](https://github.com/luaartist/vessel-production)

---

## 🚀 Installation & Setup

### Prerequisites
* Python 3.10 or higher
* (Optional) IPFS Kubo Node 0.20+

### Windows Setup
```powershell
cd windows
.\win_setup.ps1
```

### Linux / Ubuntu / RunPod Setup
```bash
pip install -e .
```

---

## 💻 Command Line Interface (CLI)

```bash
# 1. Lock and encrypt into HLK v1 container
ipfs-locker hlk-lock doc.pdf model.safetensors -o output.hlk -k "Passphrase123"

# 2. Verify and unlock HLK container
ipfs-locker hlk-unlock output.hlk -o ./extracted -k "Passphrase123"

# 3. Verify multi-gigabyte neural tensor checkpoint
ipfs-locker tensor-verify /path/to/model.safetensors

# 4. Extract PDF dual-layer forensic hashes
ipfs-locker pdf-info document.pdf

# 5. Generate Merkle Tree timestamp anchor
ipfs-locker anchor file1.txt file2.pdf
```

---

## 🧪 Automated Test Suite

```bash
pytest -v
```

All 28 test cases across cryptographic engines, HLK containers, PDF forensics, tensor checkpoints, and storage backends run deterministically across both Windows and Linux.

---

## 📜 Iteration & Research Rigor

All development follows the formal [Research & Iteration Protocol](docs/RESEARCH_AND_ITERATION_PROTOCOL.md) using verified status tags:
* 🔴 **`[ACTION_REQUIRED: ACTIVE_REFINEMENT]`**
* ⚠️ **`[HANDWAVE_DETECTED: PENDING_FORMAL_RIGOR]`**
* 🟡 **`[INTEGRATION_PENDING: DECENTRALIZED_STORAGE]`**
* 🟢 **`[VERIFIED_CANONICAL]`**
* ❌ **`[EXHAUSTED_DISPROVEN]`**

See [ITERATION_LOG.md](ITERATION_LOG.md) for the complete ledger.
