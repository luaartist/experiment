"""
Self-Learning Engine Module for DynoFlux Self-Learning AI

This module implements the SelfLearningEngine class for processing feedback,
evolving patterns, and implementing meta-learning capabilities in the
DynoFlux Self-Learning AI system.
"""

import numpy as np
from typing import Dict, List, Tuple, Union, Optional, Any, Callable
import json
import os
import uuid
import logging
import time
from enum import Enum
import random
from collections import deque

# Import local modules
try:
    from .pattern5d import Pattern5D
    from .symbolic_governance import SymbolicGovernance, ResponseLevel
except ImportError:
    # Fallback for standalone import
    import pattern5d
    import symbolic_governance
    Pattern5D = pattern5d.Pattern5D
    SymbolicGovernance = symbolic_governance.SymbolicGovernance
    ResponseLevel = symbolic_governance.ResponseLevel

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("self_learning_engine.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("SelfLearningEngine")

class FeedbackType(Enum):
    """Enumeration of feedback types."""
    POSITIVE = 1
    NEUTRAL = 0
    NEGATIVE = -1

class SelfLearningEngine:
    """
    Class for processing feedback, evolving patterns, and implementing meta-learning.
    
    The SelfLearningEngine class is responsible for the core learning capabilities
    of the DynoFlux Self-Learning AI system.
    """
    
    def __init__(self, 
                 governance: SymbolicGovernance = None,
                 config_path: str = None,
                 pattern_storage_dir: str = None):
        """
        Initialize the self-learning engine.
        
        Args:
            governance: SymbolicGovernance instance for safety
            config_path: Path to configuration file
            pattern_storage_dir: Directory for storing patterns
        """
        self.governance = governance or SymbolicGovernance()
        self.patterns = {}  # Dictionary of patterns by ID
        self.feedback_history = []  # History of feedback events
        self.learning_parameters = {}  # Learning parameters
        self.meta_learning_history = []  # History of meta-learning events
        self.engine_id = str(uuid.uuid4())
        self.pattern_storage_dir = pattern_storage_dir
        
        # Create pattern storage directory if it doesn't exist
        if self.pattern_storage_dir and not os.path.exists(self.pattern_storage_dir):
            os.makedirs(self.pattern_storage_dir)
        
        # Load configuration if provided
        if config_path and os.path.exists(config_path):
            self.load_config(config_path)
        else:
            self._initialize_default_config()
            
        logger.info(f"Self-Learning Engine initialized with ID {self.engine_id}")
    
    def _initialize_default_config(self) -> None:
        """Initialize default configuration for the learning engine."""
        # Default learning parameters
        self.learning_parameters = {
            "evolution": {
                "mutation_rate": 0.1,
                "mutation_scale": 0.1,
                "crossover_rate": 0.5,
                "selection_pressure": 0.7,
                "population_size": 100,
                "generations": 10
            },
            "feedback": {
                "positive_weight": 1.0,
                "neutral_weight": 0.0,
                "negative_weight": -1.0,
                "decay_rate": 0.01,
                "recency_weight": 0.7
            },
            "meta_learning": {
                "learning_rate": 0.01,
                "exploration_rate": 0.1,
                "parameter_bounds": {
                    "mutation_rate": [0.01, 0.5],
                    "mutation_scale": [0.01, 0.5],
                    "crossover_rate": [0.1, 0.9],
                    "selection_pressure": [0.1, 0.9]
                },
                "update_frequency": 10  # Update meta-parameters every N feedback events
            }
        }
        
        logger.info("Default configuration initialized")
    
    def load_config(self, config_path: str) -> None:
        """
        Load configuration from a file.
        
        Args:
            config_path: Path to configuration file
        """
        try:
            with open(config_path, 'r') as f:
                config = json.load(f)
            
            if 'learning_parameters' in config:
                self.learning_parameters = config['learning_parameters']
                
            logger.info(f"Configuration loaded from {config_path}")
        except Exception as e:
            logger.error(f"Error loading configuration: {e}")
            self._initialize_default_config()
    
    def save_config(self, config_path: str) -> None:
        """
        Save configuration to a file.
        
        Args:
            config_path: Path to save configuration to
        """
        config = {
            'learning_parameters': self.learning_parameters
        }
        
        try:
            with open(config_path, 'w') as f:
                json.dump(config, f, indent=2)
            logger.info(f"Configuration saved to {config_path}")
        except Exception as e:
            logger.error(f"Error saving configuration: {e}")
    
    def add_pattern(self, pattern: Pattern5D) -> str:
        """
        Add a pattern to the learning engine.
        
        Args:
            pattern: Pattern5D instance to add
            
        Returns:
            ID of the added pattern
        """
        # Check with governance
        params = {
            "complexity": len(pattern.points),
            "dimensions": pattern.points.shape[1] if len(pattern.points) > 0 else 0
        }
        response, reason = self.governance.evaluate_action("add_pattern", params)
        
        if response == ResponseLevel.BLOCK or response == ResponseLevel.EMERGENCY:
            logger.warning(f"Pattern addition blocked: {reason}")
            return None
        
        # Add the pattern
        self.patterns[pattern.pattern_id] = pattern
        
        # Save the pattern if storage directory is specified
        if self.pattern_storage_dir:
            pattern_path = os.path.join(self.pattern_storage_dir, f"{pattern.pattern_id}.json")
            pattern.save(pattern_path)
        
        logger.info(f"Pattern added: {pattern.name} (ID: {pattern.pattern_id})")
        return pattern.pattern_id
    
    def remove_pattern(self, pattern_id: str) -> bool:
        """
        Remove a pattern from the learning engine.
        
        Args:
            pattern_id: ID of the pattern to remove
            
        Returns:
            True if the pattern was removed, False otherwise
        """
        if pattern_id not in self.patterns:
            logger.warning(f"Pattern not found: {pattern_id}")
            return False
        
        # Remove the pattern
        pattern = self.patterns.pop(pattern_id)
        
        # Remove the pattern file if it exists
        if self.pattern_storage_dir:
            pattern_path = os.path.join(self.pattern_storage_dir, f"{pattern_id}.json")
            if os.path.exists(pattern_path):
                os.remove(pattern_path)
        
        logger.info(f"Pattern removed: {pattern.name} (ID: {pattern_id})")
        return True
    
    def get_pattern(self, pattern_id: str) -> Optional[Pattern5D]:
        """
        Get a pattern by ID.
        
        Args:
            pattern_id: ID of the pattern to get
            
        Returns:
            Pattern5D instance or None if not found
        """
        return self.patterns.get(pattern_id)
    
    def process_feedback(self, 
                        pattern_id: str, 
                        feedback_type: FeedbackType, 
                        feedback_value: float = None, 
                        feedback_source: str = None, 
                        metadata: Dict = None) -> bool:
        """
        Process feedback for a pattern.
        
        Args:
            pattern_id: ID of the pattern receiving feedback
            feedback_type: Type of feedback (positive, neutral, negative)
            feedback_value: Numeric feedback value (optional)
            feedback_source: Source of the feedback (optional)
            metadata: Additional metadata about the feedback (optional)
            
        Returns:
            True if feedback was processed successfully, False otherwise
        """
        if pattern_id not in self.patterns:
            logger.warning(f"Pattern not found for feedback: {pattern_id}")
            return False
        
        pattern = self.patterns[pattern_id]
        
        # Determine feedback value if not provided
        if feedback_value is None:
            if feedback_type == FeedbackType.POSITIVE:
                feedback_value = self.learning_parameters["feedback"]["positive_weight"]
            elif feedback_type == FeedbackType.NEUTRAL:
                feedback_value = self.learning_parameters["feedback"]["neutral_weight"]
            elif feedback_type == FeedbackType.NEGATIVE:
                feedback_value = self.learning_parameters["feedback"]["negative_weight"]
        
        # Record the feedback
        feedback_event = {
            'timestamp': time.time(),
            'pattern_id': pattern_id,
            'pattern_name': pattern.name,
            'feedback_type': feedback_type.name,
            'feedback_value': feedback_value,
            'feedback_source': feedback_source,
            'metadata': metadata or {}
        }
        
        self.feedback_history.append(feedback_event)
        
        # Update pattern effectiveness
        decay_rate = self.learning_parameters["feedback"]["decay_rate"]
        recency_weight = self.learning_parameters["feedback"]["recency_weight"]
        
        # Decay current effectiveness
        pattern.effectiveness *= (1 - decay_rate)
        
        # Add new feedback with recency weighting
        pattern.effectiveness += recency_weight * feedback_value
        
        # Record in pattern history
        pattern.history.append({
            'timestamp': time.time(),
            'event_type': 'feedback',
            'feedback_type': feedback_type.name,
            'feedback_value': feedback_value,
            'effectiveness': pattern.effectiveness
        })
        
        # Save the updated pattern
        if self.pattern_storage_dir:
            pattern_path = os.path.join(self.pattern_storage_dir, f"{pattern_id}.json")
            pattern.save(pattern_path)
        
        logger.info(f"Feedback processed for pattern {pattern.name}: {feedback_type.name} ({feedback_value})")
        
        # Check if we should update meta-learning parameters
        if len(self.feedback_history) % self.learning_parameters["meta_learning"]["update_frequency"] == 0:
            self._update_meta_learning_parameters()
        
        return True
    
    def evolve_patterns(self, 
                       num_generations: int = None, 
                       population_size: int = None) -> List[str]:
        """
        Evolve patterns through mutation and crossover.
        
        Args:
            num_generations: Number of generations to evolve (default: from config)
            population_size: Size of the population (default: from config)
            
        Returns:
            List of IDs of the evolved patterns
        """
        # Use default values from config if not provided
        if num_generations is None:
            num_generations = self.learning_parameters["evolution"]["generations"]
        
        if population_size is None:
            population_size = self.learning_parameters["evolution"]["population_size"]
        
        # Check with governance
        params = {
            "num_generations": num_generations,
            "population_size": population_size,
            "mutation_rate": self.learning_parameters["evolution"]["mutation_rate"]
        }
        response, reason = self.governance.evaluate_action("evolve_patterns", params)
        
        if response == ResponseLevel.BLOCK or response == ResponseLevel.EMERGENCY:
            logger.warning(f"Pattern evolution blocked: {reason}")
            return []
        
        # If we have no patterns, we can't evolve
        if not self.patterns:
            logger.warning("No patterns to evolve")
            return []
        
        # Select initial population based on effectiveness
        population = self._select_patterns(population_size)
        
        evolved_pattern_ids = []
        
        # Evolve for the specified number of generations
        for generation in range(num_generations):
            logger.info(f"Evolving generation {generation+1}/{num_generations}")
            
            # Create new population through mutation and crossover
            new_population = []
            
            # Elitism: Keep the best patterns
            elitism_count = max(1, int(population_size * 0.1))
            elite_patterns = sorted(population, key=lambda p: p.effectiveness, reverse=True)[:elitism_count]
            new_population.extend(elite_patterns)
            
            # Fill the rest of the population with mutations and crossovers
            while len(new_population) < population_size:
                # Randomly choose between mutation and crossover
                if random.random() < 0.7 or len(population) < 2:  # Favor mutation if few patterns
                    # Mutation
                    parent = self._select_pattern(population)
                    child = parent.mutate(
                        mutation_rate=self.learning_parameters["evolution"]["mutation_rate"],
                        mutation_scale=self.learning_parameters["evolution"]["mutation_scale"]
                    )
                    new_population.append(child)
                else:
                    # Crossover
                    parent1 = self._select_pattern(population)
                    parent2 = self._select_pattern(population)
                    child = parent1.crossover(
                        parent2,
                        crossover_rate=self.learning_parameters["evolution"]["crossover_rate"]
                    )
                    new_population.append(child)
            
            # Update population for next generation
            population = new_population
            
            # Add new patterns to the engine
            for pattern in new_population:
                if pattern.pattern_id not in self.patterns:
                    pattern_id = self.add_pattern(pattern)
                    if pattern_id:
                        evolved_pattern_ids.append(pattern_id)
        
        logger.info(f"Evolution complete: {len(evolved_pattern_ids)} new patterns created")
        return evolved_pattern_ids
    
    def _select_patterns(self, count: int) -> List[Pattern5D]:
        """
        Select patterns based on effectiveness.
        
        Args:
            count: Number of patterns to select
            
        Returns:
            List of selected patterns
        """
        # If we have fewer patterns than requested, return all patterns
        if len(self.patterns) <= count:
            return list(self.patterns.values())
        
        # Calculate selection probabilities based on effectiveness
        patterns = list(self.patterns.values())
        
        # Adjust effectiveness values to be positive for selection
        min_effectiveness = min(p.effectiveness for p in patterns)
        adjusted_effectiveness = [p.effectiveness - min_effectiveness + 0.1 for p in patterns]
        
        # Apply selection pressure
        selection_pressure = self.learning_parameters["evolution"]["selection_pressure"]
        selection_weights = [e ** selection_pressure for e in adjusted_effectiveness]
        
        # Normalize weights
        total_weight = sum(selection_weights)
        if total_weight > 0:
            selection_weights = [w / total_weight for w in selection_weights]
        else:
            # If all weights are zero, use uniform selection
            selection_weights = [1.0 / len(patterns) for _ in patterns]
        
        # Select patterns with replacement
        selected_indices = np.random.choice(
            len(patterns),
            size=count,
            p=selection_weights,
            replace=True
        )
        
        return [patterns[i] for i in selected_indices]
    
    def _select_pattern(self, population: List[Pattern5D]) -> Pattern5D:
        """
        Select a single pattern from a population based on effectiveness.
        
        Args:
            population: List of patterns to select from
            
        Returns:
            Selected pattern
        """
        # Adjust effectiveness values to be positive for selection
        min_effectiveness = min(p.effectiveness for p in population)
        adjusted_effectiveness = [p.effectiveness - min_effectiveness + 0.1 for p in population]
        
        # Apply selection pressure
        selection_pressure = self.learning_parameters["evolution"]["selection_pressure"]
        selection_weights = [e ** selection_pressure for e in adjusted_effectiveness]
        
        # Normalize weights
        total_weight = sum(selection_weights)
        if total_weight > 0:
            selection_weights = [w / total_weight for w in selection_weights]
        else:
            # If all weights are zero, use uniform selection
            selection_weights = [1.0 / len(population) for _ in population]
        
        # Select a pattern
        selected_index = np.random.choice(
            len(population),
            p=selection_weights
        )
        
        return population[selected_index]
    
    def _update_meta_learning_parameters(self) -> None:
        """Update meta-learning parameters based on feedback history."""
        # Only update if we have enough feedback
        if len(self.feedback_history) < self.learning_parameters["meta_learning"]["update_frequency"]:
            return
        
        # Get recent feedback
        recent_feedback = self.feedback_history[-self.learning_parameters["meta_learning"]["update_frequency"]:]
        
        # Calculate average feedback value
        avg_feedback = sum(f['feedback_value'] for f in recent_feedback) / len(recent_feedback)
        
        # Record meta-learning event
        meta_event = {
            'timestamp': time.time(),
            'event_type': 'meta_learning_update',
            'avg_feedback': avg_feedback,
            'old_parameters': self.learning_parameters.copy()
        }
        
        # Update parameters based on feedback
        learning_rate = self.learning_parameters["meta_learning"]["learning_rate"]
        exploration_rate = self.learning_parameters["meta_learning"]["exploration_rate"]
        
        # If feedback is positive, reinforce current parameters
        if avg_feedback > 0:
            # Small random adjustments to explore parameter space
            for param_name, bounds in self.learning_parameters["meta_learning"]["parameter_bounds"].items():
                if param_name in self.learning_parameters["evolution"]:
                    current_value = self.learning_parameters["evolution"][param_name]
                    # Small adjustment based on exploration rate
                    adjustment = random.uniform(-exploration_rate, exploration_rate) * current_value
                    new_value = current_value + adjustment
                    # Ensure value stays within bounds
                    new_value = max(bounds[0], min(bounds[1], new_value))
                    self.learning_parameters["evolution"][param_name] = new_value
        
        # If feedback is negative, make larger adjustments
        elif avg_feedback < 0:
            for param_name, bounds in self.learning_parameters["meta_learning"]["parameter_bounds"].items():
                if param_name in self.learning_parameters["evolution"]:
                    current_value = self.learning_parameters["evolution"][param_name]
                    # Larger adjustment based on learning rate
                    adjustment = random.uniform(-learning_rate, learning_rate) * current_value
                    new_value = current_value + adjustment
                    # Ensure value stays within bounds
                    new_value = max(bounds[0], min(bounds[1], new_value))
                    self.learning_parameters["evolution"][param_name] = new_value
        
        # Record updated parameters
        meta_event['new_parameters'] = self.learning_parameters.copy()
        self.meta_learning_history.append(meta_event)
        
        logger.info(f"Meta-learning parameters updated based on feedback (avg: {avg_feedback:.4f})")
    
    def get_feedback_history(self, 
                           pattern_id: str = None, 
                           start_time: float = None, 
                           end_time: float = None) -> List[Dict]:
        """
        Get history of feedback events.
        
        Args:
            pattern_id: Filter by pattern ID
            start_time: Filter by start time (timestamp)
            end_time: Filter by end time (timestamp)
            
        Returns:
            List of feedback events
        """
        filtered_history = self.feedback_history
        
        if pattern_id:
            filtered_history = [f for f in filtered_history if f['pattern_id'] == pattern_id]
        
        if start_time:
            filtered_history = [f for f in filtered_history if f['timestamp'] >= start_time]
        
        if end_time:
            filtered_history = [f for f in filtered_history if f['timestamp'] <= end_time]
        
        return filtered_history
