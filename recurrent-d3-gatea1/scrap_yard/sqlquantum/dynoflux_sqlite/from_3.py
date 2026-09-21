import datetime
from typing import Dict, List, Any, Optional, Tuple, Union

# Import the DynoFluxDatabase class
from dynoflux_database import DynoFluxDatabase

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
