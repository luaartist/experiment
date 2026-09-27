#!/usr/bin/env python3
"""
Tesseract Prototype
Extracted from WORKING QuantumMultilayerTesseract

This contains the proven tesseract structure logic that successfully
creates 4D hypercube vertices and edges. Use this for building
stabilizer codes in error correction.
"""

import numpy as np
from typing import List, Tuple, Optional
import logging
from base_quantum_core import BaseQuantumCore

logger = logging.getLogger(__name__)


class TesseractPrototype(BaseQuantumCore):
    """
    Extracted from working QuantumMultilayerTesseract.
    This WORKS - use for error correction stabilizer codes.
    
    Key insight: The tesseract structure provides natural redundancy
    through its 16 vertices and 32 edges in 4D space.
    """
    
    def __init__(self, dimensions: int = 4, **kwargs):
        """Initialize tesseract with 4D structure."""
        super().__init__(dimensions=dimensions, name="TesseractPrototype", **kwargs)
        self.vertices = None
        self.edges = None
        self.tesseract_vertices = 16  # 2^4 for 4D hypercube
        
    def initialize(self) -> bool:
        """Initialize the tesseract structure."""
        try:
            self.vertices = self._create_tesseract_vertices()
            self.edges = self._create_tesseract_edges()
            self.initialized = True
            self.stats["initialization_time"] = 0.0
            logger.info(f"Tesseract initialized with {len(self.vertices)} vertices and {len(self.edges)} edges")
            return True
        except Exception as e:
            logger.error(f"Failed to initialize tesseract: {e}")
            return False
    
    def _create_tesseract_vertices(self) -> List[Tuple[int, int, int, int]]:
        """
        Create vertices of a 4D tesseract (hypercube).
        
        WORKING CODE - Extracted from quantum_multilayer_tesseract.py
        
        Returns:
            List of vertex coordinates as 4-tuples
        """
        return [tuple(int(i) for i in format(j, '04b')) for j in range(16)]
    
    def _create_tesseract_edges(self) -> List[Tuple[int, int]]:
        """
        Create edges of a 4D tesseract (hypercube).
        
        WORKING CODE - Extracted from quantum_multilayer_tesseract.py
        
        Returns:
            List of edge indices connecting vertices
        """
        edges = []
        for i in range(16):
            for j in range(i + 1, 16):
                # Count the number of differing bits
                diff_bits = sum(a != b for a, b in zip(self.vertices[i], self.vertices[j]))
                # If only one bit differs, it's an edge
                if diff_bits == 1:
                    edges.append((i, j))
        return edges
    
    def map_to_tesseract(self, data: np.ndarray) -> np.ndarray:
        """
        Map data to tesseract vertices.
        
        Args:
            data: Input data array
            
        Returns:
            Data mapped to 16 tesseract vertices
        """
        if not self.initialized:
            raise RuntimeError("Tesseract not initialized")
            
        # Ensure we have exactly 16 values
        if len(data) >= 16:
            # Take first 16 values
            mapped = data[:16].copy()
        else:
            # Pad with redundancy using tesseract symmetry
            mapped = np.zeros(16, dtype=data.dtype)
            for i in range(16):
                if i < len(data):
                    mapped[i] = data[i]
                else:
                    # Use tesseract edge connections for redundancy
                    # Find a vertex that's connected and has data
                    for edge_start, edge_end in self.edges:
                        if edge_end == i and edge_start < len(data):
                            mapped[i] = data[edge_start]
                            break
                        elif edge_start == i and edge_end < len(data):
                            mapped[i] = data[edge_end]
                            break
                    else:
                        # If no connected vertex has data, use modulo
                        mapped[i] = data[i % len(data)]
        
        return mapped
    
    def get_neighbors(self, vertex_index: int) -> List[int]:
        """
        Get neighboring vertices in the tesseract.
        
        Args:
            vertex_index: Index of the vertex (0-15)
            
        Returns:
            List of neighboring vertex indices
        """
        if not self.initialized:
            raise RuntimeError("Tesseract not initialized")
            
        neighbors = []
        for edge in self.edges:
            if edge[0] == vertex_index:
                neighbors.append(edge[1])
            elif edge[1] == vertex_index:
                neighbors.append(edge[0])
        
        return neighbors
    
    def process_quantum_data(self, data: np.ndarray) -> np.ndarray:
        """
        Process data through tesseract structure.
        
        Args:
            data: Input data
            
        Returns:
            Data mapped to tesseract structure
        """
        return self.map_to_tesseract(data)
    
    def verify_integrity(self) -> bool:
        """
        Verify tesseract structure integrity.
        
        Returns:
            True if structure is valid
        """
        try:
            # Check we have 16 vertices
            if len(self.vertices) != 16:
                return False
            
            # Check we have 32 edges (4D hypercube property)
            if len(self.edges) != 32:
                return False
            
            # Check each vertex has exactly 4 neighbors (4D property)
            for i in range(16):
                if len(self.get_neighbors(i)) != 4:
                    return False
            
            # Check vertex coordinates are valid
            for vertex in self.vertices:
                if len(vertex) != 4:
                    return False
                if not all(coord in [0, 1] for coord in vertex):
                    return False
            
            return True
            
        except Exception as e:
            logger.error(f"Integrity check failed: {e}")
            return False


# Standalone test function
def test_tesseract():
    """Test the tesseract prototype."""
    print("Testing Tesseract Prototype...")
    
    # Create tesseract
    tess = TesseractPrototype()
    tess.initialize()
    
    # Show structure
    print(f"Vertices: {len(tess.vertices)}")
    print(f"Edges: {len(tess.edges)}")
    print(f"First vertex: {tess.vertices[0]}")
    print(f"Last vertex: {tess.vertices[-1]}")
    
    # Test mapping
    test_data = np.array([1, 2, 3, 4, 5])
    mapped = tess.map_to_tesseract(test_data)
    print(f"\nInput data: {test_data}")
    print(f"Mapped to tesseract: {mapped}")
    
    # Test neighbors
    vertex_0_neighbors = tess.get_neighbors(0)
    print(f"\nVertex 0 neighbors: {vertex_0_neighbors}")
    
    # Verify integrity
    integrity = tess.verify_integrity()
    print(f"\nIntegrity check: {'PASSED' if integrity else 'FAILED'}")
    
    return integrity


if __name__ == "__main__":
    test_tesseract()