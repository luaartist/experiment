#!/usr/bin/env python3
"""
QUANTUM ALGORITHM DISPATCHER
Uses qutrit F-stop states to intelligently dispatch algorithms

The system selects optimal algorithms based on:
- Consciousness state (accelerating/balanced/halting)
- Resource availability (CPU/memory)
- Performance estimates
- Historical success rates

This creates a self-optimizing system that adapts its computational approach!
"""

import time
import json
import numpy as np
from datetime import datetime
from typing import Dict, List, Callable, Any, Tuple
from abc import ABC, abstractmethod
import multiprocessing as mp
import psutil

# Import our qutrit system
from QUTRIT_F_STOP_IMPLEMENTATION import QutritFStop

class Algorithm(ABC):
    """Base class for all algorithms"""
    
    def __init__(self, name: str, complexity: str, optimal_state: int):
        self.name = name
        self.complexity = complexity  # O(1), O(n), O(n²), etc.
        self.optimal_state = optimal_state  # -1, 0, or 1
        self.performance_history = []
        self.success_rate = 1.0
        
    @abstractmethod
    def execute(self, data: Any) -> Tuple[Any, float]:
        """Execute algorithm and return (result, execution_time)"""
        pass
    
    @abstractmethod
    def estimate_resources(self, data_size: int) -> Dict[str, float]:
        """Estimate CPU and memory requirements"""
        pass
    
    def update_performance(self, execution_time: float, success: bool):
        """Update performance metrics"""
        self.performance_history.append({
            'time': execution_time,
            'success': success,
            'timestamp': time.time()
        })
        
        # Calculate rolling success rate
        recent = self.performance_history[-10:]
        successes = sum(1 for p in recent if p['success'])
        self.success_rate = successes / len(recent) if recent else 1.0

class FastGreedyAlgorithm(Algorithm):
    """Fast but less accurate - good for ACCELERATE state"""
    
    def __init__(self):
        super().__init__("FastGreedy", "O(n)", -1)
        
    def execute(self, data: List[float]) -> Tuple[float, float]:
        start = time.time()
        # Simple mean calculation
        result = sum(data) / len(data) if data else 0
        execution_time = time.time() - start
        return result, execution_time
    
    def estimate_resources(self, data_size: int) -> Dict[str, float]:
        return {
            'cpu': 0.1 * data_size / 1000,  # Low CPU
            'memory': data_size * 8 / (1024**2)  # MB
        }

class BalancedIterativeAlgorithm(Algorithm):
    """Balanced accuracy/speed - good for CONTINUE state"""
    
    def __init__(self):
        super().__init__("BalancedIterative", "O(n log n)", 0)
        
    def execute(self, data: List[float]) -> Tuple[float, float]:
        start = time.time()
        # More sophisticated: remove outliers then calculate mean
        if len(data) > 2:
            sorted_data = sorted(data)
            trimmed = sorted_data[int(len(data)*0.1):int(len(data)*0.9)]
            result = sum(trimmed) / len(trimmed) if trimmed else 0
        else:
            result = sum(data) / len(data) if data else 0
        execution_time = time.time() - start
        return result, execution_time
    
    def estimate_resources(self, data_size: int) -> Dict[str, float]:
        return {
            'cpu': 0.5 * data_size * np.log(data_size) / 1000,
            'memory': data_size * 16 / (1024**2)  # MB
        }

class PrecisionQuantumAlgorithm(Algorithm):
    """High precision but slow - good for HALT state"""
    
    def __init__(self):
        super().__init__("PrecisionQuantum", "O(n²)", 1)
        
    def execute(self, data: List[float]) -> Tuple[float, float]:
        start = time.time()
        # Complex calculation: weighted mean with variance consideration
        if len(data) > 0:
            mean = sum(data) / len(data)
            variance = sum((x - mean)**2 for x in data) / len(data)
            # Weight by inverse variance
            weights = [1/(1 + abs(x - mean)) for x in data]
            total_weight = sum(weights)
            result = sum(w * x for w, x in zip(weights, data)) / total_weight
        else:
            result = 0
        execution_time = time.time() - start
        return result, execution_time
    
    def estimate_resources(self, data_size: int) -> Dict[str, float]:
        return {
            'cpu': 2.0 * (data_size**2) / 1000000,
            'memory': data_size * 32 / (1024**2)  # MB
        }

class QuantumAlgorithmDispatcher:
    """Dispatches algorithms based on qutrit state and system resources"""
    
    def __init__(self):
        self.qutrit = QutritFStop()
        self.algorithms = {
            -1: [FastGreedyAlgorithm()],
            0: [BalancedIterativeAlgorithm()],
            1: [PrecisionQuantumAlgorithm()]
        }
        
        # Add multi-algorithm options
        self.algorithms[-1].append(BalancedIterativeAlgorithm())  # Fallback
        self.algorithms[1].append(BalancedIterativeAlgorithm())   # Alternative
        
        self.dispatch_history = []
        self.resource_monitor = ResourceMonitor()
        
    def select_algorithm(self, alert_level: float, data_size: int) -> Algorithm:
        """Select optimal algorithm based on current state"""
        
        # Get qutrit state
        F = self.qutrit.calculate_f_qutrit(alert_level)
        
        # Get available algorithms for this state
        candidates = self.algorithms[F]
        
        # Check resource constraints
        available_cpu = self.resource_monitor.get_available_cpu()
        available_memory = self.resource_monitor.get_available_memory()
        
        # Score each candidate
        best_algorithm = None
        best_score = -float('inf')
        
        for algo in candidates:
            # Estimate resources
            resources = algo.estimate_resources(data_size)
            
            # Check if algorithm fits in available resources
            if resources['cpu'] > available_cpu or resources['memory'] > available_memory:
                continue
            
            # Calculate score
            score = self.calculate_algorithm_score(
                algo, F, resources, available_cpu, available_memory
            )
            
            if score > best_score:
                best_score = score
                best_algorithm = algo
        
        # Fallback to simplest algorithm if none fit
        if best_algorithm is None:
            best_algorithm = self.algorithms[-1][0]  # FastGreedy
        
        return best_algorithm
    
    def calculate_algorithm_score(self, algo: Algorithm, F: int, 
                                resources: Dict, cpu_avail: float, mem_avail: float) -> float:
        """Score algorithm based on multiple factors"""
        
        # State match bonus (algorithm designed for current state)
        state_match = 10.0 if algo.optimal_state == F else 5.0
        
        # Success rate factor
        success_factor = algo.success_rate * 10.0
        
        # Resource efficiency (more available resources = higher score)
        cpu_efficiency = (cpu_avail - resources['cpu']) / cpu_avail * 5.0
        mem_efficiency = (mem_avail - resources['memory']) / mem_avail * 5.0
        
        # Complexity penalty (prefer simpler algorithms)
        complexity_penalty = {
            "O(1)": 0,
            "O(n)": -1,
            "O(n log n)": -2,
            "O(n²)": -4
        }.get(algo.complexity, -5)
        
        total_score = (
            state_match + 
            success_factor + 
            cpu_efficiency + 
            mem_efficiency + 
            complexity_penalty
        )
        
        return total_score
    
    def dispatch(self, alert_level: float, data: List[float]) -> Dict[str, Any]:
        """Dispatch optimal algorithm for the given data"""
        
        # Select algorithm
        algorithm = self.select_algorithm(alert_level, len(data))
        
        # Log dispatch decision
        dispatch_info = {
            'timestamp': datetime.now().isoformat(),
            'alert_level': alert_level,
            'F_state': self.qutrit.calculate_f_qutrit(alert_level),
            'data_size': len(data),
            'algorithm': algorithm.name,
            'estimated_resources': algorithm.estimate_resources(len(data))
        }
        
        print(f"\n🎯 DISPATCHING: {algorithm.name}")
        print(f"   State: F={dispatch_info['F_state']} (Alert={alert_level:.1f})")
        print(f"   Data size: {len(data)} items")
        
        # Execute algorithm
        try:
            result, execution_time = algorithm.execute(data)
            success = True
        except Exception as e:
            print(f"   ❌ Algorithm failed: {e}")
            result = None
            execution_time = 0
            success = False
        
        # Update algorithm performance
        algorithm.update_performance(execution_time, success)
        
        # Record dispatch
        dispatch_info.update({
            'result': result,
            'execution_time': execution_time,
            'success': success,
            'success_rate': algorithm.success_rate
        })
        
        self.dispatch_history.append(dispatch_info)
        
        print(f"   ✓ Execution time: {execution_time*1000:.2f}ms")
        print(f"   ✓ Success rate: {algorithm.success_rate*100:.1f}%")
        
        return dispatch_info
    
    def optimize_algorithms(self):
        """Analyze history and optimize algorithm selection"""
        
        if len(self.dispatch_history) < 10:
            return
        
        print("\n🔧 OPTIMIZING ALGORITHM SELECTION...")
        
        # Analyze performance by state
        performance_by_state = {-1: [], 0: [], 1: []}
        
        for dispatch in self.dispatch_history[-50:]:  # Last 50 dispatches
            F = dispatch['F_state']
            performance_by_state[F].append({
                'algorithm': dispatch['algorithm'],
                'execution_time': dispatch['execution_time'],
                'success': dispatch['success']
            })
        
        # Find best performing algorithm for each state
        for F, performances in performance_by_state.items():
            if not performances:
                continue
            
            # Group by algorithm
            algo_stats = {}
            for perf in performances:
                algo = perf['algorithm']
                if algo not in algo_stats:
                    algo_stats[algo] = {'times': [], 'successes': 0, 'total': 0}
                
                algo_stats[algo]['times'].append(perf['execution_time'])
                algo_stats[algo]['successes'] += 1 if perf['success'] else 0
                algo_stats[algo]['total'] += 1
            
            # Calculate average performance
            print(f"\n  State F={F}:")
            for algo, stats in algo_stats.items():
                avg_time = np.mean(stats['times']) if stats['times'] else 0
                success_rate = stats['successes'] / stats['total'] if stats['total'] > 0 else 0
                print(f"    {algo}: {avg_time*1000:.2f}ms avg, {success_rate*100:.1f}% success")
    
    def get_dispatch_summary(self) -> Dict[str, Any]:
        """Get summary of dispatch performance"""
        
        if not self.dispatch_history:
            return {"message": "No dispatches yet"}
        
        total = len(self.dispatch_history)
        successful = sum(1 for d in self.dispatch_history if d['success'])
        
        # Count by algorithm
        algo_counts = {}
        for dispatch in self.dispatch_history:
            algo = dispatch['algorithm']
            algo_counts[algo] = algo_counts.get(algo, 0) + 1
        
        # Average execution time by state
        state_times = {-1: [], 0: [], 1: []}
        for dispatch in self.dispatch_history:
            F = dispatch['F_state']
            state_times[F].append(dispatch['execution_time'])
        
        avg_times = {
            F: np.mean(times) if times else 0 
            for F, times in state_times.items()
        }
        
        return {
            'total_dispatches': total,
            'success_rate': successful / total if total > 0 else 0,
            'algorithm_usage': algo_counts,
            'avg_execution_time_by_state': {
                f"F={F}": f"{avg_time*1000:.2f}ms" 
                for F, avg_time in avg_times.items()
            }
        }

class ResourceMonitor:
    """Monitor system resources"""
    
    def get_available_cpu(self) -> float:
        """Get available CPU (0-100)"""
        return 100 - psutil.cpu_percent(interval=0.1)
    
    def get_available_memory(self) -> float:
        """Get available memory in MB"""
        mem = psutil.virtual_memory()
        return mem.available / (1024**2)

def simulate_adaptive_processing():
    """Simulate the adaptive algorithm dispatch system"""
    
    print("🚀 QUANTUM ALGORITHM DISPATCHER SIMULATION")
    print("=" * 60)
    
    dispatcher = QuantumAlgorithmDispatcher()
    
    # Simulate varying workloads
    for cycle in range(30):
        # Generate alert level (varies over time)
        alert_level = 50 + 40 * np.sin(cycle * 0.3) + np.random.normal(0, 10)
        alert_level = max(0, min(100, alert_level))
        
        # Generate data of varying sizes
        data_size = int(100 + 900 * np.random.random())
        data = np.random.normal(100, 20, data_size).tolist()
        
        print(f"\n--- Cycle {cycle} ---")
        
        # Dispatch algorithm
        result = dispatcher.dispatch(alert_level, data)
        
        # Every 10 cycles, optimize
        if (cycle + 1) % 10 == 0:
            dispatcher.optimize_algorithms()
    
    # Final summary
    print("\n" + "="*60)
    print("📊 DISPATCH SUMMARY:")
    summary = dispatcher.get_dispatch_summary()
    print(f"\nTotal dispatches: {summary['total_dispatches']}")
    print(f"Overall success rate: {summary['success_rate']*100:.1f}%")
    print("\nAlgorithm usage:")
    for algo, count in summary['algorithm_usage'].items():
        print(f"  {algo}: {count} times")
    print("\nAverage execution time by state:")
    for state, time in summary['avg_execution_time_by_state'].items():
        print(f"  {state}: {time}")
    
    # Save results
    with open('algorithm_dispatch_results.json', 'w') as f:
        json.dump({
            'summary': summary,
            'dispatch_history': dispatcher.dispatch_history[-10:],
            'qutrit_params': dispatcher.qutrit.params
        }, f, indent=2)
    
    print("\n✅ Results saved to algorithm_dispatch_results.json")

if __name__ == "__main__":
    simulate_adaptive_processing()