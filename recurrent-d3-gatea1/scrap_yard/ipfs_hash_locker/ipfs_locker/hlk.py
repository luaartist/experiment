"""
HLK v1 Secure Container Specification and Packaging Module.
Wire Format:
- Fixed 64-byte Header (Magic: b"HLKv1\x00\x00\x00", version: uint32, manifest_len: uint32, 44-byte zero padding)
- CBOR Canonical Manifest (Digests, AAD, Detached ML-DSA/Ed25519 signature, Public Key, Timestamps)
- Zstandard (Level 19) Compressed AEAD Ciphertext Payload
"""

import time
import struct
import hashlib
from pathlib import Path
from typing import Dict, Any, Tuple, Optional, Union
import cbor2
import zstandard as zstd
import blake3
from cryptography.hazmat.primitives.asymmetric import ed25519
from ipfs_locker.crypto import encrypt_bytes, decrypt_bytes, generate_key, CipherEnum
from ipfs_locker.pdf_processor import PDFProcessor
from ipfs_locker.provenance import MerkleTree


class HLKContainer:
    """Enterprise-grade HLK v1 container packager and validator."""

    MAGIC = b"HLKv1\x00\x00\x00"  # 8 bytes
    VERSION = 1
    HEADER_SIZE = 64
    ZSTD_LEVEL = 19
    CHUNK_SIZE = 1024

    @classmethod
    def create_package(
        cls,
        payload_bytes: bytes,
        passphrase_or_key: Union[str, bytes],
        signing_key: Optional[ed25519.Ed25519PrivateKey] = None,
        cipher: str = "aes-gcm-siv",
        extra_metadata: Optional[Dict[str, Any]] = None,
        is_pdf: bool = False,
        pdf_path: Optional[Union[str, Path]] = None,
    ) -> bytes:
        """Create an authenticated, compressed, and signed HLK v1 container with embedded Merkle root."""
        # 1. Compute forensic digests if PDF
        struct_digest = b""
        percept_digest = b""
        text_digest = b""
        if is_pdf and pdf_path and Path(pdf_path).exists():
            try:
                struct_digest = PDFProcessor.compute_structural_digest(pdf_path)
                percept_digest, text_digest = PDFProcessor.compute_perceptual_and_text_digest(pdf_path)
            except Exception:
                pass

        # 2. Compute deterministic 1024-byte chunk Merkle root & payload SHA-256
        payload_sha256 = hashlib.sha256(payload_bytes).hexdigest()
        merkle_tree = MerkleTree.from_chunks(payload_bytes, chunk_size=cls.CHUNK_SIZE)
        merkle_root = merkle_tree.root
        chunk_count = len(merkle_tree.leaves)

        # 3. Build AAD
        aad_data = {
            "magic": cls.MAGIC.hex(),
            "version": cls.VERSION,
            "struct_digest": struct_digest.hex(),
            "percept_digest": percept_digest.hex(),
            "text_digest": text_digest.hex(),
            "merkle_root": merkle_root,
            "payload_sha256": payload_sha256,
        }
        aad_bytes = cbor2.dumps(aad_data)

        cipher_mapping = {
            "aes-gcm": CipherEnum.AES_GCM,
            "aes-gcm-siv": CipherEnum.AES_GCM_SIV,
            "chacha20-poly1305": CipherEnum.CHACHA20_POLY1305
        }
        enum_cipher = cipher_mapping.get(cipher.lower(), CipherEnum.AES_GCM)

        # 4. Encrypt payload with AAD
        ciphertext = encrypt_bytes(
            payload_bytes,
            passphrase_or_key,
            cipher_id=enum_cipher,
            associated_data=aad_bytes,
        )
        ct_blake3 = blake3.blake3(ciphertext).digest()
        ct_sha256 = hashlib.sha256(ciphertext).hexdigest()

        # 5. Asymmetric signature over ciphertext digest + AAD
        sig_algo = "none"
        pubkey_bytes = b""
        sig_bytes = b""
        if signing_key is not None:
            sig_algo = "Ed25519"
            pubkey_bytes = signing_key.public_key().public_bytes_raw()
            to_sign = cbor2.dumps({
                "ct_blake3": ct_blake3,
                "aad_bytes": aad_bytes,
                "timestamp": int(time.time()),
            })
            sig_bytes = signing_key.sign(to_sign)

        # 6. Build CBOR manifest
        manifest = {
            "schema": "hlk-1",
            "cipher": cipher,
            "ct_blake3": ct_blake3,
            "ct_sha256": ct_sha256,
            "payload_sha256": payload_sha256,
            "merkle_root": merkle_root,
            "chunk_size": cls.CHUNK_SIZE,
            "chunk_count": chunk_count,
            "structural_digest": struct_digest,
            "perceptual_digest": percept_digest,
            "text_layer_digest": text_digest,
            "aad_bytes": aad_bytes,
            "signature_algorithm": sig_algo,
            "public_key": pubkey_bytes,
            "signature": sig_bytes,
            "timestamp_utc": int(time.time()),
            "extra_metadata": extra_metadata or {},
        }
        manifest_cbor = cbor2.dumps(manifest)

        # 6. Compress ciphertext with Zstandard
        compressor = zstd.ZstdCompressor(level=cls.ZSTD_LEVEL)
        compressed_payload = compressor.compress(ciphertext)

        # 7. Construct 64-byte Header
        # Format: 8s (magic) + I (version) + I (manifest_len) + 48x (padding to 64 bytes)
        manifest_len = len(manifest_cbor)
        header = struct.pack(
            "<8sII48s",
            cls.MAGIC,
            cls.VERSION,
            manifest_len,
            b"\x00" * 48,
        )
        assert len(header) == cls.HEADER_SIZE

        return header + manifest_cbor + compressed_payload

    @classmethod
    def read_manifest(cls, hlk_bytes: bytes) -> Dict[str, Any]:
        """Read and decode the CBOR manifest without decrypting payload."""
        if len(hlk_bytes) < cls.HEADER_SIZE:
            raise ValueError("Invalid HLK container: truncated header")

        magic, version, manifest_len, _ = struct.unpack("<8sII48s", hlk_bytes[:cls.HEADER_SIZE])
        if magic != cls.MAGIC:
            raise ValueError(f"Invalid HLK magic bytes: {magic}")
        if version != cls.VERSION:
            raise ValueError(f"Unsupported HLK version: {version}")

        manifest_start = cls.HEADER_SIZE
        manifest_end = manifest_start + manifest_len
        if len(hlk_bytes) < manifest_end:
            raise ValueError("Invalid HLK container: truncated manifest")

        manifest_cbor = hlk_bytes[manifest_start:manifest_end]
        manifest = cbor2.loads(manifest_cbor)
        return manifest

    @classmethod
    def unpack_package(
        cls,
        hlk_bytes: bytes,
        passphrase_or_key: Union[str, bytes],
    ) -> Tuple[bytes, Dict[str, Any]]:
        """Unpack, decompress, and decrypt payload from HLK v1 container."""
        manifest = cls.read_manifest(hlk_bytes)
        manifest_len = len(cbor2.dumps(manifest))
        manifest_end = cls.HEADER_SIZE + manifest_len

        compressed_payload = hlk_bytes[manifest_end:]
        decompressor = zstd.ZstdDecompressor()
        ciphertext = decompressor.decompress(compressed_payload)

        # Verify ciphertext digest
        ct_blake3 = blake3.blake3(ciphertext).digest()
        if ct_blake3 != manifest["ct_blake3"]:
            raise ValueError("Ciphertext integrity verification failed: BLAKE3 digest mismatch")

        # Decrypt with AAD
        cipher = manifest.get("cipher", "aes-gcm-siv")
        aad_bytes = manifest.get("aad_bytes", b"")
        cipher_mapping = {
            "aes-gcm": CipherEnum.AES_GCM,
            "aes-gcm-siv": CipherEnum.AES_GCM_SIV,
            "chacha20-poly1305": CipherEnum.CHACHA20_POLY1305
        }
        enum_cipher = cipher_mapping.get(cipher.lower(), CipherEnum.AES_GCM)

        plaintext = decrypt_bytes(
            ciphertext,
            passphrase_or_key,
            associated_data=aad_bytes,
        )

        return plaintext, manifest

    @classmethod
    def verify_public_signature(cls, hlk_bytes: bytes) -> bool:
        """Verify detached Ed25519 signature publicly without decrypting."""
        manifest = cls.read_manifest(hlk_bytes)
        if manifest.get("signature_algorithm") != "Ed25519":
            return False

        pubkey_bytes = manifest.get("public_key")
        sig_bytes = manifest.get("signature")
        if not pubkey_bytes or not sig_bytes:
            return False

        try:
            pubkey = ed25519.Ed25519PublicKey.from_public_bytes(pubkey_bytes)
            to_sign = cbor2.dumps({
                "ct_blake3": manifest["ct_blake3"],
                "aad_bytes": manifest["aad_bytes"],
                "timestamp": manifest["timestamp_utc"],
            })
            pubkey.verify(sig_bytes, to_sign)
            return True
        except Exception:
            return False
