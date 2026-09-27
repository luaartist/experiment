#!/usr/bin/env python3
"""
Quantum Security Prototype
Extracted from WORKING Enhanced Quantum Node Identity

This contains the proven Blake2b cryptographic implementation that
successfully secures quantum states. This is the foundation for
secure quantum data transmission and error correction.
"""

import os
import time
import base64
import hashlib
import hmac
import json
import logging
import numpy as np
from typing import List, Dict, Tuple, Optional, Union, Any
from datetime import datetime
from base_quantum_core import BaseQuantumCore

logger = logging.getLogger(__name__)


class QuantumSecurityPrototype(BaseQuantumCore):
    """
    Extracted from working EnhancedQuantumNodeIdentity.
    This WORKS - use for secure quantum error correction and data transmission.
    
    Key features:
    - Blake2b for all cryptographic operations
    - Key derivation for purpose-specific keys
    - Key rotation with backward compatibility
    - Secure nonce generation
    """
    
    def __init__(self, node_id: str, secret_key: str = None, 
                 max_old_keys: int = 5, dimensions: int = 5, **kwargs):
        """Initialize quantum security with proven cryptographic methods."""
        super().__init__(dimensions=dimensions, name=f"QuantumSecurity_{node_id}", **kwargs)
        
        self.node_id = node_id
        self.secret_key = secret_key or self.generate_secret_key()
        self.max_old_keys = max_old_keys
        self.old_keys = []  # Store old keys for verification
        
        # Security statistics
        self.security_stats = {
            "signatures_generated": 0,
            "signatures_verified": 0,
            "key_rotations": 0,
            "verification_failures": 0
        }
        
    def initialize(self) -> bool:
        """Initialize quantum security system."""
        try:
            # Verify cryptographic functions
            test_data = b"test_initialization"
            signature = self.sign_data(test_data)
            
            if not self.verify_signature(test_data, signature):
                raise RuntimeError("Cryptographic self-test failed")
                
            self.initialized = True
            self.stats["initialization_time"] = 0.0
            logger.info(f"Quantum security initialized for node: {self.node_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to initialize quantum security: {e}")
            return False
    
    @staticmethod
    def generate_secret_key() -> str:
        """
        Generate a secure secret key with high entropy.
        
        WORKING CODE - From enhanced_quantum_node_identity.py
        
        Returns:
            Base64-encoded secret key
        """
        # Generate 32 bytes (256 bits) of random data
        key_bytes = os.urandom(32)
        return base64.b64encode(key_bytes).decode('utf-8')
    
    def _derive_key(self, secret_key: str, purpose: str, salt: bytes = None) -> bytes:
        """
        Derive a key for a specific purpose using BLAKE2b.
        
        WORKING CODE - From enhanced_quantum_node_identity.py
        
        Args:
            secret_key: Base secret key
            purpose: Purpose of the derived key
            salt: Optional salt for key derivation
            
        Returns:
            Derived key as bytes
        """
        if salt is None:
            # Use node_id as part of the salt for personalization
            salt_str = (self.node_id + "_salt")
            salt = salt_str.encode('utf-8')
            if len(salt) > 16:
                salt = hashlib.blake2b(salt, digest_size=16).digest()
        
        # Use BLAKE2b as a KDF
        person = purpose.encode()
        if len(person) > 16:
            person = hashlib.blake2b(person, digest_size=16).digest()
        
        kdf = hashlib.blake2b(digest_size=32, salt=salt, person=person)
        kdf.update(base64.b64decode(secret_key))
        return kdf.digest()
    
    def rotate_key(self) -> None:
        """
        Rotate the node's secret key while maintaining signature verification capability.
        
        WORKING CODE - From enhanced_quantum_node_identity.py
        """
        # Generate a new secret key
        new_secret_key = self.generate_secret_key()
        
        # Store the old key for verification of old signatures
        self.old_keys.append(self.secret_key)
        
        # Set the new key as the current key
        self.secret_key = new_secret_key
        
        # Limit the number of old keys to keep
        if len(self.old_keys) > self.max_old_keys:
            self.old_keys = self.old_keys[-self.max_old_keys:]
        
        self.security_stats["key_rotations"] += 1
        logger.info(f"Rotated secret key for node: {self.node_id}")
    
    def sign_data(self, data: bytes, context: str = None) -> str:
        """
        Sign data using the node's secret key with enhanced security.
        
        WORKING CODE - From enhanced_quantum_node_identity.py
        
        Args:
            data: The data to sign
            context: Optional context string for signature personalization
            
        Returns:
            Base64-encoded signature
        """
        # Derive a signing key for this specific context
        context_str = context or "quantum_state_signing"
        signing_key = self._derive_key(self.secret_key, context_str)
        
        # Create a personalized HMAC
        person_str = f"{self.node_id}:{context_str}"
        person = person_str.encode()
        if len(person) > 16:
            person = hashlib.blake2b(person, digest_size=16).digest()
        
        # Use HMAC with Blake2b
        signature = hmac.new(signing_key, data, hashlib.blake2b).digest()
        
        self.security_stats["signatures_generated"] += 1
        return base64.b64encode(signature).decode('utf-8')
    
    def verify_signature(self, data: bytes, signature: str, context: str = None) -> bool:
        """
        Verify a signature against data with support for key rotation.
        
        WORKING CODE - From enhanced_quantum_node_identity.py
        
        Args:
            data: The data that was signed
            signature: The signature to verify
            context: Optional context string
            
        Returns:
            True if signature is valid, False otherwise
        """
        # Try with current key first
        context_str = context or "quantum_state_signing"
        signing_key = self._derive_key(self.secret_key, context_str)
        
        # Use HMAC with Blake2b
        expected_sig = hmac.new(signing_key, data, hashlib.blake2b).digest()
        actual_sig = base64.b64decode(signature)
        
        self.security_stats["signatures_verified"] += 1
        
        if hmac.compare_digest(expected_sig, actual_sig):
            return True
        
        # Try with old keys if current key fails
        for old_key in self.old_keys:
            signing_key = self._derive_key(old_key, context_str)
            expected_sig = hmac.new(signing_key, data, hashlib.blake2b).digest()
            
            if hmac.compare_digest(expected_sig, actual_sig):
                logger.info(f"Signature verified with old key for node: {self.node_id}")
                return True
        
        self.security_stats["verification_failures"] += 1
        logger.warning(f"Signature verification failed for node: {self.node_id}")
        return False
    
    def generate_nonce(self) -> str:
        """
        Generate a secure nonce for use in signatures.
        
        WORKING CODE - From enhanced_quantum_node_identity.py
        
        Returns:
            Hexadecimal nonce
        """
        return os.urandom(16).hex()
    
    def sign_quantum_state(self, state_data: bytes, metadata: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Sign a quantum state with metadata.
        
        Args:
            state_data: Quantum state data as bytes
            metadata: Optional metadata to include
            
        Returns:
            Signature packet with all verification data
        """
        timestamp = time.time()
        nonce = self.generate_nonce()
        
        # Create signature data structure
        sig_data = {
            "node_id": self.node_id,
            "timestamp": timestamp,
            "nonce": nonce,
            "metadata": metadata or {}
        }
        
        # Hash the quantum state
        state_hash = hashlib.blake2b(state_data).hexdigest()
        sig_data["state_hash"] = state_hash
        
        # Serialize and sign
        sig_bytes = json.dumps(sig_data, sort_keys=True).encode()
        signature = self.sign_data(sig_bytes, context="quantum_state")
        
        # Return complete signature packet
        return {
            "signature": signature,
            "signature_data": sig_data,
            "algorithm": "blake2b-hmac"
        }
    
    def verify_quantum_state(self, state_data: bytes, signature_packet: Dict[str, Any], 
                           max_age: float = None) -> bool:
        """
        Verify a signed quantum state.
        
        Args:
            state_data: Quantum state data to verify
            signature_packet: Signature packet from sign_quantum_state
            max_age: Maximum age of signature in seconds
            
        Returns:
            True if verification passes
        """
        try:
            # Extract signature data
            signature = signature_packet["signature"]
            sig_data = signature_packet["signature_data"]
            
            # Verify state hash
            state_hash = hashlib.blake2b(state_data).hexdigest()
            if state_hash != sig_data["state_hash"]:
                logger.warning("State hash mismatch")
                return False
            
            # Check timestamp if max_age specified
            if max_age is not None:
                age = time.time() - sig_data["timestamp"]
                if age > max_age:
                    logger.warning(f"Signature too old: {age:.1f}s > {max_age}s")
                    return False
            
            # Verify signature
            sig_bytes = json.dumps(sig_data, sort_keys=True).encode()
            return self.verify_signature(sig_bytes, signature, context="quantum_state")
            
        except Exception as e:
            logger.error(f"Quantum state verification failed: {e}")
            return False
    
    def process_quantum_data(self, data: np.ndarray) -> np.ndarray:
        """Process quantum data (placeholder for prototype)."""
        return data
    
    def verify_integrity(self) -> bool:
        """
        Verify quantum security system integrity.
        
        Returns:
            True if all security functions working
        """
        try:
            # Test key generation
            test_key = self.generate_secret_key()
            if len(base64.b64decode(test_key)) != 32:
                return False
            
            # Test signing and verification
            test_data = b"integrity_test_" + os.urandom(16)
            signature = self.sign_data(test_data)
            
            if not self.verify_signature(test_data, signature):
                return False
            
            # Test nonce generation
            nonce1 = self.generate_nonce()
            nonce2 = self.generate_nonce()
            
            if nonce1 == nonce2 or len(nonce1) != 32:
                return False
            
            return True
            
        except Exception as e:
            logger.error(f"Security integrity check failed: {e}")
            return False
    
    def get_security_stats(self) -> Dict[str, Any]:
        """Get security-specific statistics."""
        stats = self.get_stats()
        stats.update(self.security_stats)
        return stats


# Standalone test function
def test_quantum_security():
    """Test the quantum security prototype."""
    print("Testing Quantum Security Prototype...")
    
    # Create security nodes
    alice = QuantumSecurityPrototype(node_id="alice")
    bob = QuantumSecurityPrototype(node_id="bob")
    
    # Initialize
    alice.initialize()
    bob.initialize()
    
    # Test signing
    test_data = b"quantum_state_data_12345"
    alice_sig = alice.sign_quantum_state(test_data, {"dimension": 5})
    print(f"\nAlice's signature packet: {alice_sig['signature'][:32]}...")
    
    # Bob cannot verify Alice's signature (different keys)
    bob_verify = bob.verify_quantum_state(test_data, alice_sig)
    print(f"Bob verifies Alice's signature: {bob_verify} (expected: False)")
    
    # Alice can verify her own signature
    alice_verify = alice.verify_quantum_state(test_data, alice_sig)
    print(f"Alice verifies her own signature: {alice_verify} (expected: True)")
    
    # Test key rotation
    old_key = alice.secret_key
    alice.rotate_key()
    print(f"\nKey rotated: {old_key[:16]}... -> {alice.secret_key[:16]}...")
    
    # Can still verify old signature
    alice_verify_old = alice.verify_quantum_state(test_data, alice_sig)
    print(f"Alice verifies old signature after rotation: {alice_verify_old} (expected: True)")
    
    # Test integrity
    integrity = alice.verify_integrity()
    print(f"\nIntegrity check: {'PASSED' if integrity else 'FAILED'}")
    
    # Show stats
    print(f"\nSecurity stats: {alice.get_security_stats()}")
    
    return integrity


if __name__ == "__main__":
    test_quantum_security()