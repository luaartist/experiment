"""
DynoFlux SQLite Visualization Module

This module provides visualization tools for the DynoFlux SQLite database.
"""

import matplotlib.pyplot as plt
import pandas as pd
import numpy as np
import seaborn as sns
from IPython.display import display, HTML
import sqlite3
import json
import os
from typing import Dict, List, Any, Optional, Tuple, Union

class DynoFluxVisualizer:
    """Visualization tools for DynoFlux SQLite database"""
    
    def __init__(self, db_path=None):
        """Initialize the visualizer"""
        self.db_path = db_path or os.path.join("/workspace/Storage_01/DynoFlux_Data", "dynoflux.db")
        if not os.path.exists(self.db_path):
            raise FileNotFoundError(f"Database file not found: {self.db_path}")
    
    def get_file_statistics(self) -> pd.DataFrame:
        """Get file statistics from the database"""
        with sqlite3.connect(self.db_path) as conn:
            query = """
            SELECT 
                extension,
                COUNT(*) as count,
                AVG(size) as avg_size,
                MIN(size) as min_size,
                MAX(size) as max_size,
                SUM(size) as total_size
            FROM files
            GROUP BY extension
            ORDER BY count DESC
            """
            return pd.read_sql_query(query, conn)
    
    def plot_file_extensions(self):
        """Plot file extensions distribution"""
        stats = self.get_file_statistics()
        
        # Filter out None/empty extensions
        stats = stats[stats['extension'].notna() & (stats['extension'] != '')]
        
        # Take top 10 extensions by count
        top_extensions = stats.head(10)
        
        plt.figure(figsize=(12, 6))
        
        # Plot extension counts
        plt.subplot(1, 2, 1)
        sns.barplot(x='extension', y='count', data=top_extensions)
        plt.title('File Count by Extension')
        plt.xticks(rotation=45)
        plt.xlabel('Extension')
        plt.ylabel('Count')
        
        # Plot extension sizes
        plt.subplot(1, 2, 2)
        sns.barplot(x='extension', y='total_size', data=top_extensions)
        plt.title('Total Size by Extension (bytes)')
        plt.xticks(rotation=45)
        plt.xlabel('Extension')
        plt.ylabel('Total Size (bytes)')
        
        plt.tight_layout()
        plt.show()
    
    def get_file_timeline(self) -> pd.DataFrame:
        """Get file timeline data"""
        with sqlite3.connect(self.db_path) as conn:
            query = """
            SELECT 
                datetime(modified_at, 'unixepoch') as modified_date,
                COUNT(*) as file_count
            FROM files
            GROUP BY strftime('%Y-%m-%d', modified_at, 'unixepoch')
            ORDER BY modified_date
            """
            df = pd.read_sql_query(query, conn)
            df['modified_date'] = pd.to_datetime(df['modified_date'])
            return df
    
    def plot_file_timeline(self):
        """Plot file modification timeline"""
        timeline = self.get_file_timeline()
        
        plt.figure(figsize=(12, 6))
        plt.plot(timeline['modified_date'], timeline['file_count'], marker='o')
        plt.title('File Modifications Over Time')
        plt.xlabel('Date')
        plt.ylabel('Number of Files Modified')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.xticks(rotation=45)
        plt.tight_layout()
        plt.show()
    
    def get_directory_statistics(self) -> pd.DataFrame:
        """Get directory statistics"""
        with sqlite3.connect(self.db_path) as conn:
            query = """
            SELECT 
                directory,
                COUNT(*) as file_count,
                SUM(size) as total_size
            FROM files
            GROUP BY directory
            ORDER BY file_count DESC
            """
            return pd.read_sql_query(query, conn)
    
    def plot_directory_treemap(self):
        """Plot directory structure as a treemap"""
        try:
            import plotly.express as px
        except ImportError:
            print("Please install plotly: pip install plotly")
            return
        
        stats = self.get_directory_statistics()
        
        # Take top 20 directories by file count
        top_dirs = stats.head(20)
        
        # Create treemap
        fig = px.treemap(
            top_dirs,
            path=['directory'],
            values='file_count',
            color='total_size',
            color_continuous_scale='Viridis',
            title='Directory Structure by File Count and Size'
        )
        
        fig.update_layout(margin=dict(t=50, l=25, r=25, b=25))
        fig.show()
    
    def get_pattern_statistics(self) -> pd.DataFrame:
        """Get pattern statistics"""
        with sqlite3.connect(self.db_path) as conn:
            query = """
            SELECT 
                generation,
                COUNT(*) as pattern_count,
                AVG(effectiveness) as avg_effectiveness,
                AVG(usage_count) as avg_usage
            FROM patterns
            GROUP BY generation
            ORDER BY generation
            """
            return pd.read_sql_query(query, conn)
    
    def plot_pattern_evolution(self):
        """Plot pattern evolution over generations"""
        stats = self.get_pattern_statistics()
        
        if stats.empty:
            print("No pattern data available")
            return
        
        plt.figure(figsize=(12, 6))
        
        # Plot pattern count by generation
        plt.subplot(1, 2, 1)
        plt.bar(stats['generation'], stats['pattern_count'])
        plt.title('Pattern Count by Generation')
        plt.xlabel('Generation')
        plt.ylabel('Count')
        
        # Plot effectiveness by generation
        plt.subplot(1, 2, 2)
        plt.plot(stats['generation'], stats['avg_effectiveness'], marker='o', color='green')
        plt.title('Average Effectiveness by Generation')
        plt.xlabel('Generation')
        plt.ylabel('Average Effectiveness')
        plt.grid(True, linestyle='--', alpha=0.7)
        
        plt.tight_layout()
        plt.show()
    
    def get_governance_statistics(self) -> pd.DataFrame:
        """Get governance event statistics"""
        with sqlite3.connect(self.db_path) as conn:
            query = """
            SELECT 
                event_type,
                severity,
                COUNT(*) as event_count
            FROM governance_events
            GROUP BY event_type, severity
            ORDER BY event_count DESC
            """
            return pd.read_sql_query(query, conn)
    
    def plot_governance_events(self):
        """Plot governance events"""
        stats = self.get_governance_statistics()
        
        if stats.empty:
            print("No governance event data available")
            return
        
        plt.figure(figsize=(12, 6))
        
        # Create a pivot table for the heatmap
        pivot = stats.pivot_table(
            index='event_type', 
            columns='severity', 
            values='event_count',
            fill_value=0
        )
        
        # Plot heatmap
        sns.heatmap(pivot, annot=True, cmap='YlOrRd', fmt='g')
        plt.title('Governance Events by Type and Severity')
        plt.tight_layout()
        plt.show()
    
    def create_dashboard(self):
        """Create a comprehensive dashboard"""
        # File statistics
        print("=== File Statistics ===")
        stats = self.get_file_statistics()
        display(stats.head(10))
        
        # Plot file extensions
        self.plot_file_extensions()
        
        # Plot file timeline
        self.plot_file_timeline()
        
        # Directory statistics
        print("\n=== Directory Statistics ===")
        dir_stats = self.get_directory_statistics()
        display(dir_stats.head(10))
        
        # Plot directory treemap
        self.plot_directory_treemap()
        
        # Pattern statistics
        print("\n=== Pattern Statistics ===")
        pattern_stats = self.get_pattern_statistics()
        display(pattern_stats)
        
        # Plot pattern evolution
        self.plot_pattern_evolution()
        
        # Governance statistics
        print("\n=== Governance Statistics ===")
        gov_stats = self.get_governance_statistics()
        display(gov_stats)
        
        # Plot governance events
        self.plot_governance_events()
