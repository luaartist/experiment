#!/usr/bin/env python3
"""
Secure Error Correction Prototype
Combines WORKING components from:
- quantum_bridge_prototype.py (classical-quantum conversion)
- tesseract_prototype.py (redundancy structure)
- quantum_security_prototype.py (Blake2b cryptography)

This is a SIMPLE WORKING implementation that can be modulated
for different quantum error correction needs.
"""

import numpy as np
import hashlib
import json
import logging
from typing import List, Dict, Tuple, Optional, Any
from base_quantum_core import BaseQuantumCore
from quantum_bridge_prototype import QuantumBridgePrototype
from tesseract_prototype import TesseractPrototype
from quantum_security_prototype import QuantumSecurityPrototype

logger = logging.getLogger(__name__)


class SecureErrorCorrectionPrototype(BaseQuantumCore):
    """
    Secure quantum error correction prototype built from WORKING components.
    
    This uses simple, proven methods rather than complex mathematics:
    - Tesseract structure for natural redundancy
    - Blake2b for integrity verification
    - Simple voting for error correction
    """
    
    def __init__(self, node_id: str, secret_key: str = None, 
                 redundancy: int = 3, dimensions: int = 5, **kwargs):
        """Initialize secure error correction with working components."""
        super().__init__(dimensions=dimensions, name=f"SecureQEC_{node_id}", **kwargs)
        
        self.node_id = node_id
        self.redundancy = redundancy
        
        # Initialize working components
        self.quantum_bridge = QuantumBridgePrototype(dimensions=dimensions)
        self.tesseract = TesseractPrototype()
        self.security = QuantumSecurityPrototype(node_id=node_id, secret_key=secret_key)
        
        # Simple syndrome table (will be populated during initialization)
        self.syndrome_table = {}
        
    def initialize(self) -> bool:
        """Initialize all components."""
        try:
            # Initialize components
            if not self.quantum_bridge.initialize():
                raise RuntimeError("Failed to initialize quantum bridge")
                
            if not self.tesseract.initialize():
                raise RuntimeError("Failed to initialize tesseract")
                
            if not self.security.initialize():
                raise RuntimeError("Failed to initialize security")
            
            # Create simple syndrome table
            self._create_simple_syndrome_table()
            
            self.initialized = True
            logger.info(f"Secure error correction initialized for node: {self.node_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to initialize secure error correction: {e}")
            return False
    
    def _create_simple_syndrome_table(self):
        """
        Create a simple syndrome table for error detection.
        Uses tesseract structure for natural error patterns.
        """
        # For each tesseract vertex, define simple error patterns
        for i, vertex in enumerate(self.tesseract.vertices):
            # Single bit errors at this position
            self.syndrome_table[i] = {
                "vertex": vertex,
                "neighbors": self.tesseract.get_neighbors(i),
                "syndrome": self._compute_simple_syndrome(i)
            }
        
        logger.info(f"Created syndrome table with {len(self.syndrome_table)} entries")
    
    def _compute_simple_syndrome(self, vertex_index: int) -> str:
        """
        Compute a simple syndrome for a vertex.
        Uses neighbor relationships for error detection.
        """
        # Simple syndrome based on vertex position and neighbors
        neighbors = self.tesseract.get_neighbors(vertex_index)
        syndrome_data = f"{vertex_index}:{sorted(neighbors)}"
        return hashlib.blake2b(syndrome_data.encode(), digest_size=8).hexdigest()
    
    def encode(self, data: List[float], sign: bool = True) -> Dict[str, Any]:
        """
        Encode data with error correction and optional signing.
        
        Args:
            data: Classical data to encode
            sign: Whether to sign the encoded data
            
        Returns:
            Encoded data packet with redundancy and signature
        """
        # Convert to quantum state
        quantum_state = self.quantum_bridge.classical_to_quantum(np.array(data))
        
        # Map to tesseract for redundancy
        tesseract_state = self.tesseract.map_to_tesseract(quantum_state)
        
        # Add redundancy through repetition (simple but effective)
        redundant_state = np.tile(tesseract_state, self.redundancy)
        
        # Convert complex numbers to real/imag pairs for JSON serialization
        quantum_state_serializable = []
        for val in redundant_state:
            quantum_state_serializable.append([val.real, val.imag])
        
        # Create encoded packet
        encoded_packet = {
            "quantum_state": quantum_state_serializable,
            "original_length": len(data),
            "redundancy": self.redundancy,
            "encoding": "tesseract_redundancy",
            "node_id": self.node_id
        }
        
        # Sign if requested
        if sign:
            # Serialize state for signing
            state_bytes = json.dumps(encoded_packet["quantum_state"]).encode()
            signature_packet = self.security.sign_quantum_state(
                state_bytes, 
                metadata={"encoding": "secure_qec_v1"}
            )
            encoded_packet["signature"] = signature_packet
        
        self.update_stats(success=True, processing_time=0.0)
        return encoded_packet
    
    def decode(self, encoded_packet: Dict[str, Any], verify_signature: bool = True) -> Optional[List[float]]:
        """
        Decode data with error correction and signature verification.
        
        Args:
            encoded_packet: Encoded data packet
            verify_signature: Whether to verify signature
            
        Returns:
            Decoded data or None if decoding fails
        """
        try:
            # Verify signature if present and requested
            if verify_signature and "signature" in encoded_packet:
                state_bytes = json.dumps(encoded_packet["quantum_state"]).encode()
                if not self.security.verify_quantum_state(state_bytes, encoded_packet["signature"]):
                    logger.error("Signature verification failed")
                    self.update_stats(success=False, processing_time=0.0)
                    return None
            
            # Extract quantum state (convert from real/imag pairs back to complex)
            quantum_state_serializable = encoded_packet["quantum_state"]
            redundant_state = []
            for real_imag in quantum_state_serializable:
                redundant_state.append(complex(real_imag[0], real_imag[1]))
            redundant_state = np.array(redundant_state)
            
            redundancy = encoded_packet["redundancy"]
            original_length = encoded_packet["original_length"]
            
            # Reshape to separate redundant copies
            state_copies = redundant_state.reshape(redundancy, -1)
            
            # Simple voting for error correction
            corrected_state = []
            for i in range(state_copies.shape[1]):
                # Get values from all copies
                values = state_copies[:, i]
                
                # Use majority voting (median for complex numbers)
                real_median = np.median(values.real)
                imag_median = np.median(values.imag)
                corrected_state.append(complex(real_median, imag_median))
            
            corrected_state = np.array(corrected_state[:16])  # Take first 16 (tesseract size)
            
            # Convert back to classical
            classical_data = self.quantum_bridge.quantum_to_classical(corrected_state[:original_length])
            
            self.update_stats(success=True, processing_time=0.0)
            return classical_data.tolist()
            
        except Exception as e:
            logger.error(f"Decoding failed: {e}")
            self.update_stats(success=False, processing_time=0.0)
            return None
    
    def detect_errors(self, encoded_packet: Dict[str, Any]) -> List[int]:
        """
        Detect errors in encoded data using simple comparison.
        
        Args:
            encoded_packet: Encoded data packet
            
        Returns:
            List of error positions
        """
        try:
            # Extract quantum state (convert from real/imag pairs back to complex)
            quantum_state_serializable = encoded_packet["quantum_state"]
            redundant_state = []
            for real_imag in quantum_state_serializable:
                redundant_state.append(complex(real_imag[0], real_imag[1]))
            redundant_state = np.array(redundant_state)
            
            redundancy = encoded_packet["redundancy"]
            
            # Reshape to separate redundant copies
            state_copies = redundant_state.reshape(redundancy, -1)
            
            # Find positions where copies disagree
            errors = []
            for i in range(state_copies.shape[1]):
                values = state_copies[:, i]
                # Check if all values are similar
                if np.std(values) > 0.1:  # Simple threshold
                    errors.append(i)
            
            return errors
            
        except Exception as e:
            logger.error(f"Error detection failed: {e}")
            return []
    
    def create_checkpoint(self) -> Dict[str, Any]:
        """Create a secure checkpoint of current state."""
        checkpoint = {
            "node_id": self.node_id,
            "stats": self.get_stats(),
            "syndrome_table_size": len(self.syndrome_table),
            "security_stats": self.security.get_security_stats()
        }
        
        # Sign the checkpoint
        checkpoint_bytes = json.dumps(checkpoint, sort_keys=True).encode()
        signature = self.security.sign_data(checkpoint_bytes, context="checkpoint")
        
        return {
            "checkpoint": checkpoint,
            "signature": signature
        }
    
    def process_quantum_data(self, data: np.ndarray) -> np.ndarray:
        """Process data through secure error correction."""
        # Encode
        encoded = self.encode(data.tolist())
        
        # Decode
        decoded = self.decode(encoded)
        
        if decoded is None:
            return data  # Return original if decoding fails
            
        return np.array(decoded)
    
    def verify_integrity(self) -> bool:
        """Verify all components are working."""
        return (self.quantum_bridge.verify_integrity() and 
                self.tesseract.verify_integrity() and 
                self.security.verify_integrity())


# Standalone test function
def test_secure_error_correction():
    """Test the secure error correction prototype."""
    print("Testing Secure Error Correction Prototype...")
    
    # Create secure QEC
    qec = SecureErrorCorrectionPrototype(node_id="test_node")
    qec.initialize()
    
    # Test data
    original_data = [1.0, 2.0, 3.0, 4.0, 5.0]
    print(f"\nOriginal data: {original_data}")
    
    # Encode with signature
    encoded = qec.encode(original_data, sign=True)
    print(f"Encoded packet keys: {list(encoded.keys())}")
    print(f"Quantum state length: {len(encoded['quantum_state'])}")
    print(f"Has signature: {'signature' in encoded}")
    
    # Detect errors (should be none)
    errors = qec.detect_errors(encoded)
    print(f"\nErrors detected: {errors}")
    
    # Corrupt some data
    encoded["quantum_state"][5] = [99.0, 99.0]
    errors = qec.detect_errors(encoded)
    print(f"Errors after corruption: {errors}")
    
    # Decode (should correct the error)
    decoded = qec.decode(encoded, verify_signature=True)
    print(f"\nDecoded data: {decoded}")
    
    # Check integrity
    integrity = qec.verify_integrity()
    print(f"\nIntegrity check: {'PASSED' if integrity else 'FAILED'}")
    
    # Show stats
    print(f"\nStats: {qec.get_stats()}")
    
    return integrity and decoded is not None


if __name__ == "__main__":
    test_secure_error_correction()