# Import the visualization and explorer classes
from dynoflux_visualizer import DynoFluxVisualizer
from dynoflux_explorer import DynoFluxExplorer

# Create a visualizer instance
visualizer = DynoFluxVisualizer()

# Create dashboard
visualizer.create_dashboard()

# Create an interactive explorer
explorer = DynoFluxExplorer()
