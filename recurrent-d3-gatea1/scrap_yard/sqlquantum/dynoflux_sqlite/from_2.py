import numpy as np
import pickle
import io
from typing import Dict, List, Any, Optional, Tuple, Union

# Import the DynoFluxDatabase class
from dynoflux_database import DynoFluxDatabase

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

class PatternDatabaseIntegration:
    """Integration between pattern recognition and SQLite database"""
    
    def __init__(self, db_path=None):
        """Initialize the integration"""
        self.db = DynoFluxDatabase(db_path)
    
    def store_pattern(self, pattern, effectiveness=0.0, parent_id=None, metadata=None):
        """Store a pattern in the database"""
        # Convert pattern to bytes
        pattern_data = pattern.to_bytes()
        
        # Store in database
        pattern_id = self.db.store_pattern(
            pattern_data=pattern_data,
            effectiveness=effectiveness,
            parent_id=parent_id,
            metadata=metadata
        )
        
        return pattern_id
    
    def get_pattern(self, pattern_id):
        """Get a pattern from the database"""
        # Get from database
        pattern_data = self.db.get_pattern(pattern_id)
        
        if pattern_data:
            # Convert bytes to pattern
            pattern = Pattern5D.from_bytes(pattern_data['pattern_data'])
            return pattern, pattern_data
        
        return None, None
    
    def evolve_patterns(self, num_generations=5, population_size=10, mutation_factor=0.1):
        """Evolve patterns through multiple generations"""
        # Create initial population
        population = []
        for i in range(population_size):
            # Create random pattern
            coordinates = np.random.normal(0, 1, size=(5,))
            pattern = Pattern5D(coordinates)
            
            # Store in database
            pattern_id = self.store_pattern(
                pattern=pattern,
                effectiveness=0.0,
                metadata={'generation': 0, 'index': i}
            )
            
            population.append((pattern, pattern_id))
        
        # Evolve through generations
        for generation in range(1, num_generations + 1):
            print(f"Evolving generation {generation}...")
            
            # Create new population
            new_population = []
            
            for i in range(population_size):
                # Select two parents
                parent1_idx = np.random.randint(0, len(population))
                parent2_idx = np.random.randint(0, len(population))
                
                parent1, parent1_id = population[parent1_idx]
                parent2, parent2_id = population[parent2_idx]
                
                # Combine parents
                child = parent1.combine_with(parent2)
                
                # Mutate child
                child = child.create_mutation(mutation_factor)
                
                # Calculate effectiveness (example: distance from origin)
                effectiveness = 1.0 / (1.0 + np.linalg.norm(child.get_coordinates()))
                
                # Store in database
                child_id = self.store_pattern(
                    pattern=child,
                    effectiveness=effectiveness,
                    parent_id=parent1_id,
                    metadata={'generation': generation, 'index': i}
                )
                
                new_population.append((child, child_id))
            
            # Replace population
            population = new_population
        
        return population
