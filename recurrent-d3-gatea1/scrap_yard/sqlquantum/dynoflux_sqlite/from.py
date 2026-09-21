# Import the DynoFluxDatabase class
from dynoflux_database import DynoFluxDatabase

# Create a database instance
db = DynoFluxDatabase()

# Index a directory
indexed_files = db.index_directory('/workspace/DynoFlux_AI_Implementation')
print(f"Indexed {indexed_files} files")

# Search for files
results = db.search_files('python')
print(f"Found {len(results)} Python-related files")

# Display the first 5 results
for i, result in enumerate(results[:5]):
    print(f"{i+1}. {result['filename']} ({result['size']} bytes)")
    
# Log a governance event
event_id = db.log_governance_event(
    event_type='SYSTEM_STARTUP',
    severity='INFO',
    description='System initialized successfully',
    component='Jupyter_SQLite_Framework',
    parameters={'version': '1.0'}
)
print(f"Logged governance event with ID: {event_id}")
