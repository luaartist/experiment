"""
DynoFlux SQLite Explorer Module

This module provides an interactive explorer for the DynoFlux SQLite database.
"""

from ipywidgets import widgets
from IPython.display import display, clear_output
import pandas as pd
import sqlite3
import json
import os

class DynoFluxExplorer:
    """Interactive database explorer for Jupyter Notebooks"""
    
    def __init__(self, db_path=None):
        """Initialize the explorer"""
        self.db_path = db_path or os.path.join("/workspace/Storage_01/DynoFlux_Data", "dynoflux.db")
        if not os.path.exists(self.db_path):
            raise FileNotFoundError(f"Database file not found: {self.db_path}")
        
        # Create widgets
        self.table_dropdown = widgets.Dropdown(
            options=['files', 'patterns', 'governance_events'],
            description='Table:',
            value='files'
        )
        
        self.search_text = widgets.Text(
            description='Search:',
            placeholder='Enter search term'
        )
        
        self.limit_slider = widgets.IntSlider(
            value=10,
            min=1,
            max=100,
            step=5,
            description='Limit:',
            continuous_update=False
        )
        
        self.search_button = widgets.Button(
            description='Search',
            button_style='primary'
        )
        
        self.output = widgets.Output()
        
        # Set up event handlers
        self.search_button.on_click(self.on_search_button_clicked)
        
        # Display widgets
        display(widgets.HBox([self.table_dropdown, self.search_text]))
        display(widgets.HBox([self.limit_slider, self.search_button]))
        display(self.output)
    
    def on_search_button_clicked(self, b):
        """Handle search button click"""
        with self.output:
            clear_output()
            table = self.table_dropdown.value
            search = self.search_text.value
            limit = self.limit_slider.value
            
            try:
                results = self.search_table(table, search, limit)
                if results.empty:
                    print(f"No results found in table '{table}' for search term '{search}'")
                else:
                    print(f"Found {len(results)} results in table '{table}' for search term '{search}'")
                    display(results)
            except Exception as e:
                print(f"Error: {str(e)}")
    
    def search_table(self, table, search, limit):
        """Search a table in the database"""
        with sqlite3.connect(self.db_path) as conn:
            if table == 'files':
                query = f"""
                SELECT * FROM files
                WHERE path LIKE ? OR filename LIKE ? OR directory LIKE ?
                ORDER BY modified_at DESC
                LIMIT ?
                """
                params = (f"%{search}%", f"%{search}%", f"%{search}%", limit)
            elif table == 'patterns':
                query = f"""
                SELECT id, effectiveness, usage_count, created_at, last_used_at, 
                       parent_id, generation, metadata
                FROM patterns
                WHERE id LIKE ? OR metadata LIKE ?
                ORDER BY created_at DESC
                LIMIT ?
                """
                params = (f"%{search}%", f"%{search}%", limit)
            elif table == 'governance_events':
                query = f"""
                SELECT * FROM governance_events
                WHERE event_type LIKE ? OR severity LIKE ? OR component LIKE ? OR description LIKE ?
                ORDER BY timestamp DESC
                LIMIT ?
                """
                params = (f"%{search}%", f"%{search}%", f"%{search}%", f"%{search}%", limit)
            else:
                raise ValueError(f"Unknown table: {table}")
            
            df = pd.read_sql_query(query, conn, params=params)
            
            # Convert timestamps to readable dates
            for col in df.columns:
                if col.endswith('_at'):
                    df[col] = pd.to_datetime(df[col], unit='s')
            
            # Parse JSON columns
            for col in ['metadata', 'parameters']:
                if col in df.columns:
                    df[col] = df[col].apply(lambda x: json.loads(x) if x else None)
            
            return df
