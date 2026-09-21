import os
import sys
import json
import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple, Union

# Add the parent directory to the Python path
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))

# Import the DynoFluxDatabase class
from dynoflux_database import DynoFluxDatabase

# Import the workspace indexer
from Tools.dynoflux_indexer import (
    run_indexing,
    get_latest_index,
    search_indexes
)

class IndexerDatabaseIntegration:
    """Integration between workspace indexer and SQLite database"""
    
    def __init__(self, db_path=None):
        """Initialize the integration"""
        self.db = DynoFluxDatabase(db_path)
    
    def import_index_to_database(self, index_dir=None):
        """Import workspace index into the database"""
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
        if use_indexer:
            print("Searching with workspace indexer...")
            indexer_results = search_indexes(query)
            results['indexer'] = indexer_results
        
        # Search using database
        if use_database:
            print("Searching with database...")
            database_results = self.db.search_files(query)
            results['database'] = database_results
        
        return results
