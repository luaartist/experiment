"""
DynoFlux SQLite Pattern Module

This module provides pattern representation and manipulation for the DynoFlux project.
"""

import numpy as np
import pickle
from typing import List, Optional, Tuple, Union

class Pattern5D:
    """5D pattern representation for DynoFlux"""
    
    def __init__(self, coordinates=None):
        """Initialize a 5D pattern"""
        self.coordinates = coordinates if coordinates is not None else np.zeros((5,))
    
    def set_coordinates(self, coordinates):
        """Set the coordinates of the pattern"""
        self.coordinates = np.array(coordinates)
    
    def get_coordinates(self):
        """Get the coordinates of the pattern"""
        return self.coordinates
    
    def calculate_distance(self, other_pattern):
        """Calculate the distance to another pattern"""
        return np.linalg.norm(self.coordinates - other_pattern.get_coordinates())
    
    def create_mutation(self, mutation_factor=0.1):
        """Create a mutated version of this pattern"""
        mutation = np.random.normal(0, mutation_factor, size=(5,))
        new_coordinates = self.coordinates + mutation
        return Pattern5D(new_coordinates)
    
    def combine_with(self, other_pattern, weight=0.5):
        """Combine this pattern with another pattern"""
        new_coordinates = (weight * self.coordinates + 
                          (1 - weight) * other_pattern.get_coordinates())
        return Pattern5D(new_coordinates)
    
    def to_bytes(self):
        """Convert the pattern to bytes for storage"""
        return pickle.dumps(self.coordinates)
    
    @classmethod
    def from_bytes(cls, data):
        """Create a pattern from bytes"""
        coordinates = pickle.loads(data)
        return cls(coordinates)
