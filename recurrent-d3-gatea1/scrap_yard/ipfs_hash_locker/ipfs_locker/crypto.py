"""
Cryptographic module for IPFS Hash Locker (Hardened Phase 1).
Implements:
- Argon2id (m=64MB, t=3, p=4) primary KDF
- HKDF-SHA256 Session Key Fanout for zero-overhead chunk streaming
- AES-256-GCM (RFC 5116)
- AES-256-GCM-SIV (RFC 8452 Nonce-Misuse-Resistant)
- ChaCha20-Poly1305 (RFC 8439)
- Seamless backward compatibility with legacy PBKDF2-HMAC-SHA256
"""

import os
import json
import zipfile
import io
import struct
from pathlib import Path
from typing import Tuple, Optional, Union, List, Dict, Any

from cryptography.hazmat.primitives.ciphers.aead import AESGCM, AESGCMSIV, ChaCha20Poly1305
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.backends import default_backend
from cryptography.exceptions import InvalidTag
from enum import IntEnum
from dataclasses import dataclass, asdict

class CipherEnum(IntEnum):
    """Strictly typed cipher byte-identifiers (Referee C-I3-01)."""
    AES_GCM = 0x01
    CHACHA20_POLY1305 = 0x02
    AES_GCM_SIV = 0x03

class KdfEnum(IntEnum):
    """Strictly typed KDF byte-identifiers."""
    ARGON2ID = 0x01
    PBKDF2 = 0x02
    RAW = 0x03

class ParamEnum(IntEnum):
    """Frozen parameter profiles to prevent drift."""
    DEFAULT_V1 = 0x01  # Argon2: m=65536, t=3, p=4, v=0x13, salt=16, tag=16

@dataclass
class CryptoParams:
    """Cryptographic parameter envelope parameterized for Lean 4 formal verification."""
    salt_size: int = 16
    nonce_size: int = 12
    tag_size: int = 16               # Referee C1: Explicit TAG_SIZE for Lean 4
    key_size: int = 32               # 256-bit
    argon2_memory_cost: int = 65536  # 64 MiB
    argon2_iterations: int = 3       # t=3
    argon2_lanes: int = 4            # p=4
    argon2_version: int = 0x13       # Referee C4: Explicit Argon2 version
    pbkdf2_iterations: int = 200_000 # Legacy fallback isolated to specific version headers

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

FROZEN_PARAMS: Dict[ParamEnum, CryptoParams] = {
    ParamEnum.DEFAULT_V1: CryptoParams(
        salt_size=16,
        nonce_size=12,
        tag_size=16,
        key_size=32,
        argon2_memory_cost=65536,
        argon2_iterations=3,
        argon2_lanes=4,
        argon2_version=0x13,
        pbkdf2_iterations=200_000,
    )
}


def generate_key(params: Optional[CryptoParams] = None) -> bytes:
    """Generate a random 256-bit (32-byte) key."""
    params = params or CryptoParams()
    return os.urandom(params.key_size)


def derive_key_argon2id(
    passphrase: str,
    salt: bytes,
    params: Optional[CryptoParams] = None,
) -> bytes:
    """
    Derive a 256-bit key using Argon2id.
    Hardened against GPU/ASIC parallel brute-force attacks.
    """
    params = params or CryptoParams()
    if params.argon2_version != 0x13:
        raise ValueError("Argon2id backend is hard-wired to version 0x13 (1.3).")
    kdf = Argon2id(
        salt=salt,
        length=params.key_size,
        iterations=params.argon2_iterations,
        lanes=params.argon2_lanes,
        memory_cost=params.argon2_memory_cost,
    )
    return kdf.derive(passphrase.encode("utf-8"))


def derive_key_pbkdf2(
    passphrase: str,
    salt: bytes,
    params: Optional[CryptoParams] = None,
) -> bytes:
    """Derive a 256-bit key using legacy PBKDF2-HMAC-SHA256."""
    params = params or CryptoParams()
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=params.key_size,
        salt=salt,
        iterations=params.pbkdf2_iterations,
        backend=default_backend(),
    )
    return kdf.derive(passphrase.encode("utf-8"))


def derive_key(passphrase: Union[str, bytes], salt: bytes, kdf_type: KdfEnum = KdfEnum.ARGON2ID, params: Optional[CryptoParams] = None) -> bytes:
    """
    Derive a 256-bit key using the configured KDF.
    """
    if kdf_type == KdfEnum.ARGON2ID:
        if not isinstance(passphrase, str):
            raise ValueError("KDF specified in header but raw bytes provided.")
        return derive_key_argon2id(passphrase, salt, params)
    elif kdf_type == KdfEnum.PBKDF2:
        if not isinstance(passphrase, str):
            raise ValueError("KDF specified in header but raw bytes provided.")
        return derive_key_pbkdf2(passphrase, salt, params)
    elif kdf_type == KdfEnum.RAW:
        if not isinstance(passphrase, bytes):
            raise ValueError("RAW kdf specified but passphrase string provided.")
        return passphrase
    else:
        raise ValueError(f"Unsupported KDF type byte: {kdf_type}")


def derive_session_key(
    master_key: bytes,
    chunk_index: int,
    context: bytes = b"ipfs-hash-locker-v1-session",
    info_prefix: bytes = b"chunk-key",
    params: Optional[CryptoParams] = None,
) -> bytes:
    """
    Derive a single chunk session subkey in O(1) using HKDF-SHA256 and fixed binary extraction (I2OSP).
    Referee C3 resolution: Eliminates O(N^2) quadratic fanout DoS vulnerability.
    """
    params = params or CryptoParams()
    # Fixed-width 8-byte big-endian encoding (I2OSP) for exact injective matching
    chunk_bytes = chunk_index.to_bytes(8, byteorder='big')
    
    hkdf = HKDF(
        algorithm=hashes.SHA256(),
        length=params.key_size,
        salt=None,
        info=context + b":" + info_prefix + b"-" + chunk_bytes,
        backend=default_backend(),
    )
    return hkdf.derive(master_key)


def get_cipher_engine(cipher_id: CipherEnum, key: bytes):
    """Factory for authenticated encryption cipher engines using strictly typed IDs."""
    if cipher_id == CipherEnum.AES_GCM:
        return AESGCM(key)
    elif cipher_id == CipherEnum.AES_GCM_SIV:
        return AESGCMSIV(key)
    elif cipher_id == CipherEnum.CHACHA20_POLY1305:
        return ChaCha20Poly1305(key)
    else:
        raise ValueError(f"Unsupported cipher ID: {cipher_id}")


class SessionCryptoEngine:
    """
    High-throughput session manager.
    Runs Argon2id once at session start, then fans out HKDF-SHA256 subkeys per chunk.
    """

    def __init__(
        self,
        key_or_passphrase: Union[bytes, str],
        cipher_id: CipherEnum = CipherEnum.AES_GCM,
        kdf_id: KdfEnum = KdfEnum.ARGON2ID,
        param_id: ParamEnum = ParamEnum.DEFAULT_V1,
        session_salt: Optional[bytes] = None,
    ):
        self.cipher_id = cipher_id
        self.kdf_id = kdf_id
        self.param_id = param_id
        try:
            self.params = FROZEN_PARAMS[param_id]
        except KeyError:
            raise ValueError(f"Unknown param_id {param_id}. Fail closed.")
        
        if isinstance(key_or_passphrase, str):
            self.salt = session_salt or os.urandom(16)
            self.master_key = derive_key(key_or_passphrase, self.salt, kdf_type=self.kdf_id, params=self.params)
        else:
            self.kdf_id = KdfEnum.RAW
            self.salt = b"\x00" * 16  # Force zero salt for RAW
            self.master_key = key_or_passphrase

    def get_session_header(self) -> bytes:
        """Returns the 20-byte strict binary header for this session."""
        return struct.pack("!BBBB16s", 1, self.cipher_id.value, self.kdf_id.value, self.param_id.value, self.salt)

    def get_chunk_key(self, chunk_index: int) -> bytes:
        return derive_session_key(self.master_key, chunk_index, params=self.params)

    def encrypt_chunk(self, data: bytes, chunk_index: int, associated_data: Optional[bytes] = None) -> bytes:
        chunk_key = self.get_chunk_key(chunk_index)
        engine = get_cipher_engine(self.cipher_id, chunk_key)
        nonce = os.urandom(12)
        
        # AAD Binding: Bind 20-byte session header and chunk index
        chunk_bytes = chunk_index.to_bytes(8, byteorder='big')
        header = self.get_session_header()
        aad = header + chunk_bytes
        if associated_data:
            aad += associated_data
            
        ciphertext = engine.encrypt(nonce, data, aad)
        return header + nonce + ciphertext

    def decrypt_chunk(self, encrypted_chunk: bytes, chunk_index: int, associated_data: Optional[bytes] = None) -> bytes:
        # Minimum chunk size: 20 (header) + 12 (nonce) + 16 (tag)
        if len(encrypted_chunk) < 48:
            raise ValueError("Encrypted chunk is truncated.")
            
        header = encrypted_chunk[:20]
        version, cipher_val, kdf_val, param_val, salt = struct.unpack("!BBBB16s", header)
        if version != 1:
            raise ValueError("Unsupported or missing version header. Fail closed.")
        try:
            cipher_id = CipherEnum(cipher_val)
            kdf_id = KdfEnum(kdf_val)
            param_id = ParamEnum(param_val)
            params = FROZEN_PARAMS[param_id]
        except (ValueError, KeyError):
            raise ValueError("Unknown cryptographic ID in header. Fail closed.")
            
        # C-I3-05: Session chunks MUST match the established session header exactly
        if header != self.get_session_header():
            raise ValueError("Chunk header mismatch with session header. Fail closed.")
            
        nonce = encrypted_chunk[20:32]
        ciphertext = encrypted_chunk[32:]
        chunk_key = self.get_chunk_key(chunk_index)
        engine = get_cipher_engine(self.cipher_id, chunk_key)
        
        # Reconstruct AAD Binding with session header
        chunk_bytes = chunk_index.to_bytes(8, byteorder='big')
        aad = header + chunk_bytes
        if associated_data:
            aad += associated_data
            
        return engine.decrypt(nonce, ciphertext, aad)


def encrypt_bytes(
    data: bytes,
    key_or_passphrase: Union[bytes, str],
    cipher_id: CipherEnum = CipherEnum.AES_GCM,
    kdf_id: KdfEnum = KdfEnum.ARGON2ID,
    param_id: ParamEnum = ParamEnum.DEFAULT_V1,
    associated_data: Optional[bytes] = None,
) -> bytes:
    """
    Encrypt plaintext bytes using specified AEAD cipher.
    Returns: header (20 bytes) + nonce (12 bytes) + ciphertext + tag.
    """
    try:
        params = FROZEN_PARAMS[param_id]
    except KeyError:
        raise ValueError(f"Unknown param_id {param_id}. Fail closed.")
        
    if isinstance(key_or_passphrase, str):
        salt = os.urandom(16)
        key = derive_key(key_or_passphrase, salt, kdf_type=kdf_id, params=params)
    else:
        kdf_id = KdfEnum.RAW
        salt = b"\x00" * 16
        key = key_or_passphrase

    # C-I3-01: 20-byte strict binary header
    header = struct.pack("!BBBB16s", 1, cipher_id.value, kdf_id.value, param_id.value, salt)
    nonce = os.urandom(12)
    engine = get_cipher_engine(cipher_id, key)
    
    # C-I3-04: Full 20-byte header is the AAD
    aad = header
    if associated_data:
        aad += associated_data
        
    ciphertext = engine.encrypt(nonce, data, aad)
    return header + nonce + ciphertext


def decrypt_bytes(
    encrypted_data: bytes,
    key_or_passphrase: Union[bytes, str],
    associated_data: Optional[bytes] = None,
    params: Optional[CryptoParams] = None,
) -> bytes:
    """
    Decrypt AEAD ciphertext with strict normative parsing (C-I3-02).
    Expects: header (20 bytes) + nonce (12 bytes) + ciphertext + tag.
    """
    params = params or CryptoParams()
    
    # C-I3-04: Minimum wire length is 20 (header) + 12 (nonce) + 16 (tag) = 48 bytes
    if len(encrypted_data) < 48:
        raise ValueError("Encrypted data is too short. Minimum wire length is 48 bytes.")

    header = encrypted_data[:20]
    version, cipher_val, kdf_val, param_val, salt = struct.unpack("!BBBB16s", header)
    
    if version != 1:
        raise ValueError("Unsupported or missing version header. Fail closed.")
        
    try:
        cipher_id = CipherEnum(cipher_val)
        kdf_id = KdfEnum(kdf_val)
        param_id = ParamEnum(param_val)
        params = FROZEN_PARAMS[param_id]
    except (ValueError, KeyError):
        raise ValueError("Unknown cryptographic ID in header. Fail closed.")
        
    nonce = encrypted_data[20:32]
    ciphertext = encrypted_data[32:]

    # C-I3-02 Parse-then-select: enforce params solely from param_id
    key = derive_key(key_or_passphrase, salt, kdf_type=kdf_id, params=params)
        
    engine = get_cipher_engine(cipher_id, key)
    
    # AAD Binding Reconstruction
    aad = header
    if associated_data:
        aad += associated_data
        
    return engine.decrypt(nonce, ciphertext, aad)


def encrypt_file(
    input_path: Union[str, Path],
    output_path: Union[str, Path],
    key_or_passphrase: Union[bytes, str],
    cipher: CipherEnum = CipherEnum.AES_GCM,
    params: Optional[CryptoParams] = None,
) -> str:
    """Encrypt a file and write to output_path."""
    input_path = Path(input_path)
    output_path = Path(output_path)
    data = input_path.read_bytes()
    encrypted = encrypt_bytes(data, key_or_passphrase, cipher_id=cipher, params=params)
    output_path.write_bytes(encrypted)
    return str(output_path)


def decrypt_file(
    input_path: Union[str, Path],
    output_path: Union[str, Path],
    key_or_passphrase: Union[bytes, str],
    params: Optional[CryptoParams] = None,
) -> str:
    """Decrypt a file and write to output_path."""
    input_path = Path(input_path)
    output_path = Path(output_path)
    data = input_path.read_bytes()
    decrypted = decrypt_bytes(data, key_or_passphrase, params=params)
    output_path.write_bytes(decrypted)
    return str(output_path)


def package_and_encrypt_bundle(
    files_to_pack: list,
    output_zip_enc: Union[str, Path],
    key_or_passphrase: Union[bytes, str],
    cipher: CipherEnum = CipherEnum.AES_GCM,
    metadata: Optional[dict] = None,
    params: Optional[CryptoParams] = None,
) -> Tuple[str, dict]:
    """
    Pack multiple files into an in-memory zip archive, inject manifest.json,
    encrypt the entire zip with specified cipher (default AES-256-GCM + Argon2id),
    and save as output_zip_enc.
    """
    zip_buffer = io.BytesIO()
    manifest = {}

    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for item in files_to_pack:
            item_path = Path(item)
            if item_path.is_file():
                zf.write(item_path, arcname=item_path.name)
                import hashlib
                manifest[item_path.name] = hashlib.sha256(item_path.read_bytes()).hexdigest()

        if metadata is None:
            metadata = {}
        metadata["file_hashes"] = manifest
        metadata["cipher"] = cipher.value
        metadata["kdf"] = "argon2id" if isinstance(key_or_passphrase, str) else "raw-key"
        zf.writestr("manifest.json", json.dumps(metadata, indent=2))

    zip_bytes = zip_buffer.getvalue()
    encrypted_bytes = encrypt_bytes(zip_bytes, key_or_passphrase, cipher_id=cipher)

    output_path = Path(output_zip_enc)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(encrypted_bytes)
    return str(output_path), metadata


def unpack_and_decrypt_bundle(
    input_zip_enc: Union[str, Path],
    output_dir: Union[str, Path],
    key_or_passphrase: Union[bytes, str],
    params: Optional[CryptoParams] = None,
) -> dict:
    """
    Decrypt an encrypted zip bundle and extract files into output_dir.
    Returns the manifest dictionary containing original file hashes.
    Includes strict Zip Slip and Zip Bomb mitigations (C-I3-03).
    """
    input_path = Path(input_zip_enc)
    output_dir = Path(output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    encrypted_bytes = input_path.read_bytes()
    decrypted_zip_bytes = decrypt_bytes(encrypted_bytes, key_or_passphrase, params=params)

    zip_buffer = io.BytesIO(decrypted_zip_bytes)
    manifest = {}

    MAX_FILES = 10000
    MAX_SIZE = 1024 * 1024 * 1024  # 1 GB

    with zipfile.ZipFile(zip_buffer, "r") as zf:
        infolist = zf.infolist()
        if len(infolist) > MAX_FILES:
            raise ValueError(f"Zip bomb detected: exceeds max file count of {MAX_FILES}")
            
        total_size = 0
        for info in infolist:
            total_size += info.file_size
            if total_size > MAX_SIZE:
                raise ValueError(f"Zip bomb detected: exceeds max uncompressed size of {MAX_SIZE} bytes")
                
            member = info.filename
            
            # 1. Reject absolute paths
            if member.startswith("/") or member.startswith("\\") or ":" in member:
                raise ValueError(f"Absolute path detected: {member}")
                
            # 2. Normalize and check traversals
            normalized = member.replace("\\", "/")
            if ".." in normalized.split("/"):
                raise ValueError(f"Path traversal detected: {member}")
                
            # 3. Check symlinks (upper 4 bits of external_attr is 0xA for symlink)
            if (info.external_attr >> 16) & 0o120000 == 0o120000:
                raise ValueError(f"Symlinks are not allowed in bundles: {member}")
                
            dest = (output_dir / normalized).resolve()
            
            # 4. Final safety check against target directory
            if not dest.is_relative_to(output_dir):
                raise ValueError(f"Extraction path escapes target directory: {dest}")
                
            if info.is_dir():
                dest.mkdir(parents=True, exist_ok=True)
            else:
                dest.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(info) as src, open(dest, "wb") as dst:
                    bytes_written = 0
                    while True:
                        chunk = src.read(65536)
                        if not chunk:
                            break
                        bytes_written += len(chunk)
                        if bytes_written > info.file_size or bytes_written > MAX_SIZE:
                            raise ValueError("Zip bomb detected: actual inflated size exceeds declared size or budget")
                        dst.write(chunk)
                    
                    if bytes_written != info.file_size:
                        raise ValueError(f"Zip size mismatch: expected {info.file_size}, got {bytes_written}")

        if "manifest.json" in zf.namelist():
            manifest = json.loads(zf.read("manifest.json").decode("utf-8"))

    return manifest
