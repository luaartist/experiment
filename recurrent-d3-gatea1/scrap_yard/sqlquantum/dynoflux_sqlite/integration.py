"""
DynoFlux SQLite Integration Module

This module provides integration between the SQLite database and other DynoFlux components.
"""

import os
import sys
import json
import datetime
import numpy as np
import sqlite3
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple, Union

# Import local modules
from .database import DynoFluxDatabase
from .pattern import Pattern5D

# Try to import the workspace indexer
try:
    sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
    from Tools.dynoflux_indexer import run_indexing, get_latest_index, search_indexes
    INDEXER_AVAILABLE = True
except ImportError:
    INDEXER_AVAILABLE = False

class IndexerDatabaseIntegration:
    """Integration between workspace indexer and SQLite database"""
    
    def __init__(self, db_path=None):
        """Initialize the integration"""
        self.db = DynoFluxDatabase(db_path)
        if not INDEXER_AVAILABLE:
            print("Warning: Workspace indexer not available. Some functionality will be limited.")
    
    def import_index_to_database(self, index_dir=None):
        """Import workspace index into the database"""
        if not INDEXER_AVAILABLE:
            print("Error: Workspace indexer not available.")
            return 0
            
        # Get the latest index if not specified
        if index_dir is None:
            latest_index = get_latest_index()
            if not latest_index:
                print("No workspace index found. Running indexing...")
                latest_index = run_indexing(verbose=True)
            
            index_dir = latest_index["output_directory"]
        
        print(f"Importing index from {index_dir}...")
        
        # Read the raw file index
        raw_index_path = os.path.join(index_dir, "01_raw_file_index.md")
        if not os.path.exists(raw_index_path):
            raise FileNotFoundError(f"Raw file index not found: {raw_index_path}")
        
        # Parse the raw file index
        files = []
        with open(raw_index_path, 'r') as f:
            lines = f.readlines()
            for line in lines:
                line = line.strip()
                if line.startswith('- '):
                    file_path = line[2:].strip()
                    files.append(file_path)
        
        # Import files into the database
        count = 0
        for file_path in files:
            full_path = os.path.join("/workspace", file_path)
            if os.path.exists(full_path) and os.path.isfile(full_path):
                if self.db.index_file(full_path):
                    count += 1
        
        print(f"Imported {count} files into the database")
        return count
    
    def sync_with_indexer(self):
        """Synchronize database with workspace indexer"""
        if not INDEXER_AVAILABLE:
            print("Error: Workspace indexer not available.")
            return 0
            
        # Run indexing
        print("Running workspace indexing...")
        index_result = run_indexing(verbose=True)
        
        # Import index to database
        print("Importing index to database...")
        count = self.import_index_to_database(index_result["output_directory"])
        
        # Log synchronization event
        self.db.log_governance_event(
            event_type='INDEXER_SYNC',
            severity='INFO',
            description=f'Synchronized database with workspace indexer',
            component='IndexerDatabaseIntegration',
            parameters={'files_imported': count}
        )
        
        return count
    
    def search_files(self, query, use_indexer=True, use_database=True):
        """Search for files using both indexer and database"""
        results = {
            'indexer': [],
            'database': []
        }
        
        # Search using indexer
        if use_indexer and INDEXER_AVAILABLE:
            print("Searching with workspace indexer...")
            indexer_results = search_indexes(query)
            results['indexer'] = indexer_results
        
        # Search using database
        if use_database:
            print("Searching with database...")
            database_results = self.db.search_files(query)
            results['database'] = database_results
        
        return results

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

class GovernanceDatabaseIntegration:
    """Integration between governance system and SQLite database"""
    
    def __init__(self, db_path=None):
        """Initialize the integration"""
        self.db = DynoFluxDatabase(db_path)
    
    def log_system_event(self, event_type, description, severity='INFO', component=None, parameters=None):
        """Log a system event"""
        return self.db.log_governance_event(
            event_type=event_type,
            severity=severity,
            description=description,
            component=component,
            parameters=parameters
        )
    
    def log_pattern_creation(self, pattern_id, effectiveness, parent_id=None):
        """Log pattern creation event"""
        return self.db.log_governance_event(
            event_type='PATTERN_CREATION',
            severity='INFO',
            description=f'Pattern {pattern_id} created with effectiveness {effectiveness}',
            component='PatternRecognition',
            parameters={
                'pattern_id': pattern_id,
                'effectiveness': effectiveness,
                'parent_id': parent_id
            }
        )
    
    def log_pattern_evolution(self, generation, population_size, avg_effectiveness):
        """Log pattern evolution event"""
        return self.db.log_governance_event(
            event_type='PATTERN_EVOLUTION',
            severity='INFO',
            description=f'Generation {generation} evolved with average effectiveness {avg_effectiveness}',
            component='PatternEvolution',
            parameters={
                'generation': generation,
                'population_size': population_size,
                'avg_effectiveness': avg_effectiveness
            }
        )
    
    def log_file_indexing(self, directory, file_count):
        """Log file indexing event"""
        return self.db.log_governance_event(
            event_type='FILE_INDEXING',
            severity='INFO',
            description=f'Indexed {file_count} files in {directory}',
            component='FileIndexer',
            parameters={
                'directory': directory,
                'file_count': file_count
            }
        )
    
    def get_governance_timeline(self):
        """Get governance events timeline"""
        with sqlite3.connect(self.db.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            query = """
            SELECT 
                event_type,
                severity,
                datetime(timestamp, 'unixepoch') as event_time,
                component,
                description
            FROM governance_events
            ORDER BY timestamp DESC
            LIMIT 100
            """
            
            cursor.execute(query)
            return [dict(row) for row in cursor.fetchall()]
    
    def check_governance_violations(self):
        """Check for governance violations"""
        with sqlite3.connect(self.db.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            query = """
            SELECT 
                *
            FROM governance_events
            WHERE severity IN ('WARNING', 'ERROR', 'CRITICAL')
            ORDER BY timestamp DESC
            """
            
            cursor.execute(query)
            return [dict(row) for row in cursor.fetchall()]
