# Implementation Plan: IPFS-hash_locker Repository Setup

Set up and publish the new [IPFS-hash_locker](https://github.com/luaartist/IPFS-hash_locker.git) repository at `c:\Users\walla\source\repos\luaartist\IPFS-hash_locker`. This repository packages the complete cryptographic and decentralized storage workflow:
1. Encrypting files/PDFs/zip archives using AES-256-GCM / quantum signatures.
2. Uploading encrypted packages to IPFS / IPFS-compatible endpoints and acquiring CIDs.
3. Downloading packages from IPFS via CID.
4. Decrypting payloads and recovering/verifying SHA-256 & BLAKE2b checksums against provenance anchors and embedded headers.
5. PDF metadata extraction and visual inspection via PyMuPDF.

---

## User Review Required

> [!NOTE]
> We verified that your SSH authentication with GitHub (`git@github.com:luaartist/IPFS-hash_locker.git`) is fully active. The repository will be initialized locally in `c:\Users\walla\source\repos\luaartist\IPFS-hash_locker` and pushed to the `main` branch on GitHub.

---

## Proposed Repository Architecture & Files

The repository will be organized with a clean, modular structure:

```
IPFS-hash_locker/
├── ipfs_locker/
│   ├── __init__.py
│   ├── crypto.py             # AES-256-GCM encryption/decryption & key derivation
│   ├── hasher.py             # SHA-256, BLAKE2b, and dynamic ##hash metadata handlers
│   ├── ipfs_client.py        # IPFS upload, download by CID, and node connection
│   ├── pdf_processor.py      # PyMuPDF / OpenCV PDF extraction, rendering & metadata reader
│   ├── provenance.py         # Blockchain timestamp protocol: TS = Hash(doc) + time + S*(U/alpha)
│   └── cli.py                # Unified CLI (lock, unlock, verify, upload, download)
├── scripts/
│   ├── add_hash_metadata.ps1 # PowerShell inline and companion .hash metadata tool
│   ├── verify_hash.ps1       # PowerShell hash integrity verification tool
│   └── ipfs_network.js       # Node.js IPFS peer & pubsub quantum-signed announcements
├── docs/
│   ├── IPFS_QUANTUM_DISCOVERY_SESSION.md # Historical discovery & patent documentation
│   ├── ARCHITECTURE.md                  # Detailed design and crypto flow
│   └── IP_PROTECTION_STRATEGY.md        # Cryptographic IP protection & ledger strategy
├── tests/
│   ├── test_crypto.py        # Unit tests for encryption/decryption roundtrip
│   ├── test_hasher.py        # Unit tests for SHA-256/BLAKE hashing & recovery
│   └── test_pdf.py           # Unit tests for PDF metadata parsing
├── examples/
│   ├── sample_lock_and_upload.py # End-to-end example script
│   └── sample_download_and_verify.py
├── .gitignore
├── requirements.txt
├── package.json
├── LICENSE
└── README.md
```

---

## Proposed Changes

### [Component: ipfs_locker Core Library]

#### [NEW] `ipfs_locker/__init__.py`
- Package exports for `HashLocker`, `IPFSClient`, `PDFProcessor`, `ProvenanceEngine`.

#### [NEW] `ipfs_locker/crypto.py`
- Implements AES-256-GCM encryption and decryption with PBKDF2/Argon2 key derivation and random 96-bit nonce generation.
- Handles direct zip/archive stream encryption and decryption.

#### [NEW] `ipfs_locker/hasher.py`
- Implements SHA-256, BLAKE2b, and Murmur hashing.
- Handles parsing and validating embedded `##hash <SHA256>` comments in code/text files as well as companion `.hash` checksum files.

#### [NEW] `ipfs_locker/ipfs_client.py`
- Interacts with local IPFS nodes (RPC `http://127.0.0.1:5001` or public gateways).
- Handles uploading encrypted payload zips/PDFs, obtaining CIDs, downloading by CID, and verifying downloaded multi-hashes.

#### [NEW] `ipfs_locker/pdf_processor.py`
- Implements PyMuPDF (`fitz`) and OpenCV wrapper to inspect PDF metadata dictionaries, extract pages/images, compute page-level and document-level hashes.

#### [NEW] `ipfs_locker/provenance.py`
- Implements the timestamp formula from your discovery session:
  $$\text{TS} = \text{Hash}(\text{document}) + \text{currentTime} + S \cdot \left(\frac{U}{\alpha}\right)$$
  $$\text{AnchorID} = \text{TS} \cdot \Delta_M \pmod{\text{ThresholdBarrier}}$$

#### [NEW] `ipfs_locker/cli.py`
- Command-line interface providing subcommands:
  - `ipfs-locker lock <file/dir>` (encrypt + hash + create bundle)
  - `ipfs-locker unlock <encrypted_zip>` (decrypt + verify hash)
  - `ipfs-locker upload <file>` (lock + upload to IPFS)
  - `ipfs-locker download <cid>` (download + decrypt + recover hash)
  - `ipfs-locker verify <file> [--hash <expected>]` (verify checksum & provenance)

---

### [Component: Automation Scripts & Node Integration]

#### [NEW] `scripts/add_hash_metadata.ps1`
- PowerShell utility migrating the discovered hash metadata script for batch file tagging.

#### [NEW] `scripts/verify_hash.ps1`
- PowerShell automated validator for CI/CD or local checks.

#### [NEW] `scripts/ipfs_network.js`
- Node.js script using `ipfs-http-client` for peer-to-peer pubsub announcements and quantum-signed data transfer.

---

### [Component: Documentation & Configuration]

#### [NEW] `docs/IPFS_QUANTUM_DISCOVERY_SESSION.md`
- Original documentation recording the discovery session, researcher nodes, and patent notes.

#### [NEW] `docs/ARCHITECTURE.md` & `docs/IP_PROTECTION_STRATEGY.md`
- Explains the cryptographic architecture, ITAR compliance considerations, and ledger provenance model.

#### [NEW] `README.md`
- Comprehensive guide with badges, quickstart, CLI examples, Python API examples, and architecture overview.

#### [NEW] `requirements.txt`, `.gitignore`, `LICENSE`
- Standard Python package specifications (`cryptography`, `pymupdf`, `ipfshttpclient`, `requests`, `pytest`).

---

## Verification Plan

### Automated Tests
- Run `pytest tests/` in the new repo directory:
  1. `test_crypto.py`: Test encryption and decryption of a sample PDF and ZIP file. Verify plaintexts match exactly.
  2. `test_hasher.py`: Test SHA-256 calculation, companion `.hash` generation, and header injection/verification.
  3. `test_pdf.py`: Test PDF metadata extraction and hash recovery.
  4. `test_provenance.py`: Test formula timestamp anchor calculation.

### Git & Push Verification
- `git remote -v`: Confirm origin is `git@github.com:luaartist/IPFS-hash_locker.git`.
- `git status` / `git log`: Verify clean commit history.
- `git push -u origin main`: Verify successful push to GitHub.
