"""
DynoFlux SQLite Database Module

This module provides the core SQLite database functionality for the DynoFlux project.
"""

import os
import sqlite3
import json
import hashlib
import datetime
import mimetypes
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple, Union

class DynoFluxDatabase:
    """SQLite database interface for DynoFlux"""
    
    def __init__(self, db_path=None):
        """Initialize the database connection"""
        self.db_path = db_path or os.path.join("/workspace/Storage_01/DynoFlux_Data", "dynoflux.db")
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self._initialize_db()
    
    def _initialize_db(self):
        """Create the necessary tables if they don't exist"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Create files table
            cursor.execute('''
            CREATE TABLE IF NOT EXISTS files (
                id INTEGER PRIMARY KEY,
                path TEXT UNIQUE NOT NULL,
                filename TEXT NOT NULL,
                directory TEXT NOT NULL,
                extension TEXT,
                size INTEGER,
                mime_type TEXT,
                hash TEXT,
                created_at REAL,
                modified_at REAL,
                indexed_at REAL,
                metadata TEXT
            )
            ''')
            
            # Create patterns table
            cursor.execute('''
            CREATE TABLE IF NOT EXISTS patterns (
                id INTEGER PRIMARY KEY,
                pattern_data BLOB NOT NULL,
                effectiveness REAL DEFAULT 0.0,
                usage_count INTEGER DEFAULT 0,
                created_at REAL,
                last_used_at REAL,
                parent_id INTEGER,
                generation INTEGER DEFAULT 0,
                metadata TEXT,
                FOREIGN KEY (parent_id) REFERENCES patterns(id)
            )
            ''')
            
            # Create governance_events table
            cursor.execute('''
            CREATE TABLE IF NOT EXISTS governance_events (
                id INTEGER PRIMARY KEY,
                event_type TEXT NOT NULL,
                severity TEXT NOT NULL,
                timestamp REAL NOT NULL,
                component TEXT,
                description TEXT,
                parameters TEXT,
                resolution TEXT
            )
            ''')
            
            # Create indexes
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_files_path ON files(path)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_files_extension ON files(extension)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_files_directory ON files(directory)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_patterns_effectiveness ON patterns(effectiveness DESC)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_governance_events_type ON governance_events(event_type)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_governance_events_severity ON governance_events(severity)')
            
            conn.commit()
    
    def index_file(self, file_path: str) -> bool:
        """Index a file and store its metadata"""
        path_obj = Path(file_path)
        
        if not path_obj.exists() or not path_obj.is_file():
            return False
        
        # Get file metadata
        stats = path_obj.stat()
        
        # Calculate file hash (for larger files, consider hashing only part of the file)
        file_hash = None
        if stats.st_size < 10 * 1024 * 1024:  # Only hash files smaller than 10MB
            with open(file_path, 'rb') as f:
                file_hash = hashlib.md5(f.read()).hexdigest()
        
        # Get MIME type
        mime_type, _ = mimetypes.guess_type(file_path)
        
        # Prepare metadata
        metadata = {
            "indexed_by": "DynoFlux Database",
            "version": "1.0"
        }
        
        # Store in database
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
            INSERT OR REPLACE INTO files 
            (path, filename, directory, extension, size, mime_type, hash, 
             created_at, modified_at, indexed_at, metadata)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                str(path_obj),
                path_obj.name,
                str(path_obj.parent),
                path_obj.suffix.lower() if path_obj.suffix else None,
                stats.st_size,
                mime_type,
                file_hash,
                stats.st_ctime,
                stats.st_mtime,
                datetime.datetime.now().timestamp(),
                json.dumps(metadata)
            ))
            conn.commit()
        
        return True
    
    def index_directory(self, directory_path: str, recursive: bool = True) -> int:
        """Index all files in a directory"""
        path_obj = Path(directory_path)
        
        if not path_obj.exists() or not path_obj.is_dir():
            return 0
        
        count = 0
        
        # Get all files
        if recursive:
            files = path_obj.glob('**/*')
        else:
            files = path_obj.glob('*')
        
        # Index each file
        for file_path in files:
            if file_path.is_file():
                if self.index_file(str(file_path)):
                    count += 1
        
        return count
    
    def search_files(self, query: str, limit: int = 100) -> List[Dict[str, Any]]:
        """Search for files based on various criteria"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            # Prepare search query
            search_query = '''
            SELECT * FROM files 
            WHERE path LIKE ? OR filename LIKE ? OR directory LIKE ?
            ORDER BY modified_at DESC
            LIMIT ?
            '''
            
            # Execute search
            cursor.execute(search_query, (
                f"%{query}%",
                f"%{query}%",
                f"%{query}%",
                limit
            ))
            
            # Return results
            return [dict(row) for row in cursor.fetchall()]
    
    def store_pattern(self, pattern_data: bytes, effectiveness: float = 0.0, 
                     parent_id: Optional[int] = None, metadata: Optional[Dict[str, Any]] = None) -> int:
        """Store a pattern in the database"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Prepare metadata
            metadata_json = json.dumps(metadata) if metadata else None
            
            # Get generation
            generation = 0
            if parent_id is not None:
                cursor.execute('SELECT generation FROM patterns WHERE id = ?', (parent_id,))
                result = cursor.fetchone()
                if result:
                    generation = result[0] + 1
            
            # Insert pattern
            cursor.execute('''
            INSERT INTO patterns
            (pattern_data, effectiveness, usage_count, created_at, last_used_at, parent_id, generation, metadata)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                pattern_data,
                effectiveness,
                0,
                datetime.datetime.now().timestamp(),
                datetime.datetime.now().timestamp(),
                parent_id,
                generation,
                metadata_json
            ))
            
            conn.commit()
            return cursor.lastrowid
    
    def get_pattern(self, pattern_id: int) -> Optional[Dict[str, Any]]:
        """Get a pattern from the database"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute('SELECT * FROM patterns WHERE id = ?', (pattern_id,))
            row = cursor.fetchone()
            
            if row:
                result = dict(row)
                if result.get('metadata'):
                    result['metadata'] = json.loads(result['metadata'])
                return result
            
            return None
    
    def log_governance_event(self, event_type: str, severity: str, description: str, 
                           component: Optional[str] = None, parameters: Optional[Dict[str, Any]] = None, 
                           resolution: Optional[str] = None) -> int:
        """Log a governance event"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Prepare parameters
            parameters_json = json.dumps(parameters) if parameters else None
            
            cursor.execute('''
            INSERT INTO governance_events
            (event_type, severity, timestamp, component, description, parameters, resolution)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                event_type,
                severity,
                datetime.datetime.now().timestamp(),
                component,
                description,
                parameters_json,
                resolution
            ))
            
            conn.commit()
            return cursor.lastrowid
