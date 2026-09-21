# Import the integration classes
from indexer_database_integration import IndexerDatabaseIntegration
from pattern_database_integration import PatternDatabaseIntegration, Pattern5D
from governance_database_integration import GovernanceDatabaseIntegration

# Create integration instances
indexer_integration = IndexerDatabaseIntegration()
pattern_integration = PatternDatabaseIntegration()
governance_integration = GovernanceDatabaseIntegration()

# Synchronize database with workspace indexer
indexed_files = indexer_integration.sync_with_indexer()
print(f"Synchronized {indexed_files} files")

# Log the indexing event
governance_integration.log_file_indexing('/workspace', indexed_files)

# Evolve patterns
population = pattern_integration.evolve_patterns(
    num_generations=5,
    population_size=10,
    mutation_factor=0.1
)

# Calculate average effectiveness
avg_effectiveness = sum(p[0].calculate_distance(Pattern5D()) for p in population) / len(population)

# Log the evolution event
governance_integration.log_pattern_evolution(5, 10, avg_effectiveness)

# Get governance timeline
timeline = governance_integration.get_governance_timeline()
print(f"Governance timeline has {len(timeline)} events")

# Check for violations
violations = governance_integration.check_governance_violations()
if violations:
    print(f"Found {len(violations)} governance violations")
    for violation in violations:
        print(f"- {violation['event_type']} ({violation['severity']}): {violation['description']}")
else:
    print("No governance violations found")
