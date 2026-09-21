"""
DynoFlux SQLite Framework

This package provides SQLite database functionality for the DynoFlux project,
designed to be used in Jupyter Notebooks without requiring a VNC connection.
"""

from .database import DynoFluxDatabase
from .visualization import DynoFluxVisualizer
from .explorer import DynoFluxExplorer
from .pattern import Pattern5D
from .integration import (
    IndexerDatabaseIntegration,
    PatternDatabaseIntegration,
    GovernanceDatabaseIntegration
)

__version__ = "1.0.0"
