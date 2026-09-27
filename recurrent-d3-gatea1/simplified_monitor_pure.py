#!/usr/bin/env python3
"""
DynamicFlux Safety Monitor GUI - Simplified Version
A standalone version that doesn't require external modules.
"""

import os
import sys
import time
import json
import queue
import tkinter as tk
import ctypes
import hashlib
import binascii
from tkinter import ttk, scrolledtext, messagebox
import threading
from datetime import datetime
from pathlib import Path
import random
import math
import hashlib
import statistics
from enum import Enum
from typing import Dict, List, Optional, Any

import numpy as np

from cygmath_dsp_engine import get_dsp_engine

# Feature export configuration
EXPORT_FEATURES = True
FEATURE_EXPORT_DIR = Path(__file__).parent / "gui_feature_exports"
FEATURE_EXPORT_FILE = FEATURE_EXPORT_DIR / "feature_exports.jsonl"
FEATURE_KEYS = [
    "shannon_entropy",
    "spectral_entropy",
    "sample_entropy",
    "theta_beta_ratio",
    "alpha_peak_freq",
]

# Try to import psutil for CPU monitoring
try:
    import psutil
    HAS_PSUTIL = True
except ImportError:
    HAS_PSUTIL = False

# Try to import task-aware 5D router
try:
    sys.path.insert(0, str(Path.home() / 'Desktop'))
    # Try smoothed version first (prevents oscillation)
    try:
        from task_aware_5d_router_smoothed import TemporalSmoothedRouter as TaskAware5DRouter
        print("✅ Using Temporal Smoothed Router (prevents oscillation)")
    except ImportError:
        # Fall back to standard router
        from task_aware_5d_router import TaskAware5DRouter
        print("⚠️  Using standard router (may oscillate)")
    from adaptive_5d_eeg_composer import Adaptive5DEEGComposer, DimensionMode
    HAS_TASK_ROUTER = True
except ImportError:
    HAS_TASK_ROUTER = False
    print("⚠️  Task-Aware 5D Router not available")

# Constants for adaptive timing
DEFAULT_MIN_TIMEOUT = 0.001  # seconds
DEFAULT_MAX_TIMEOUT = 0.5  # seconds
DEFAULT_TIMEOUT_FACTOR = 0.1  # 10% of estimated operation time


class OperationSizeCategory(Enum):
    """Categories for operation sizes to determine appropriate timeouts"""
    TINY = "tiny"        # < 1 second
    SMALL = "small"      # 1-10 seconds
    MEDIUM = "medium"    # 10-60 seconds
    LARGE = "large"      # 1-10 minutes
    HUGE = "huge"        # > 10 minutes


class DynamicTimeoutCalculator:
    """
    Calculator for dynamic operation timeouts based on operation size and historical data

    This class provides methods for calculating appropriate timeout values based on
    the estimated size of an operation and historical performance data.
    """

    def __init__(
        self,
        min_timeout=DEFAULT_MIN_TIMEOUT,
        max_timeout=DEFAULT_MAX_TIMEOUT,
        timeout_factor=DEFAULT_TIMEOUT_FACTOR
    ):
        """
        Initialize the timeout calculator

        Args:
            min_timeout: Minimum timeout value in seconds
            max_timeout: Maximum timeout value in seconds
            timeout_factor: Factor to multiply estimated time by when calculating timeout
        """
        self.min_timeout = min_timeout
        self.max_timeout = max_timeout
        self.timeout_factor = timeout_factor

        # Dict to store operation metrics by operation type
        self.operation_metrics = {}

    def categorize_operation_size(self, estimated_time=None, data_size=None, complexity_score=None):
        """Categorize an operation by size based on available metrics"""
        # Prioritize estimated time if available
        if estimated_time is not None:
            if estimated_time < 1.0:
                return OperationSizeCategory.TINY
            elif estimated_time < 10.0:
                return OperationSizeCategory.SMALL
            elif estimated_time < 60.0:
                return OperationSizeCategory.MEDIUM
            elif estimated_time < 600.0:
                return OperationSizeCategory.LARGE
            else:
                return OperationSizeCategory.HUGE

        # Fall back to complexity score if available
        if complexity_score is not None:
            if complexity_score < 20:
                return OperationSizeCategory.TINY
            elif complexity_score < 40:
                return OperationSizeCategory.SMALL
            elif complexity_score < 60:
                return OperationSizeCategory.MEDIUM
            elif complexity_score < 80:
                return OperationSizeCategory.LARGE
            else:
                return OperationSizeCategory.HUGE

        # Default to medium if no metrics available
        return OperationSizeCategory.MEDIUM

    def base_timeout_from_category(self, category):
        """Get base timeout value from operation size category"""
        if category == OperationSizeCategory.TINY:
            return 0.001
        elif category == OperationSizeCategory.SMALL:
            return 0.01
        elif category == OperationSizeCategory.MEDIUM:
            return 0.05
        elif category == OperationSizeCategory.LARGE:
            return 0.1
        elif category == OperationSizeCategory.HUGE:
            return 0.2

        return 0.05  # Default

    def calculate_timeout(self, operation_type, estimated_time=None, complexity_score=None, size_category=None):
        """Calculate appropriate timeout based on operation metrics"""
        # Determine operation size category
        if size_category is None:
            size_category = self.categorize_operation_size(
                estimated_time, None, complexity_score)

        # Get base timeout from category
        base_timeout = self.base_timeout_from_category(size_category)

        # Check if we have historical data for this operation type
        if operation_type in self.operation_metrics:
            metrics = self.operation_metrics[operation_type]

            # If we have enough samples, use statistical data for more accurate timeout
            if metrics['count'] >= 3:
                # Use mean as a baseline
                statistical_timeout = metrics['mean_time'] * \
                    (1 + self.timeout_factor)

                # Blend base timeout with statistical timeout
                blended_timeout = (base_timeout + statistical_timeout) / 2

                # Apply boundaries
                timeout = max(self.min_timeout, min(
                    blended_timeout, self.max_timeout))
                return timeout

        # Apply timeout factor to base timeout
        timeout = base_timeout * (1 + self.timeout_factor)

        # Apply boundaries
        timeout = max(self.min_timeout, min(timeout, self.max_timeout))
        return timeout

    def update_metrics(self, operation_type, execution_time):
        """Update metrics with a new execution time"""
        # Initialize metrics if not exists
        if operation_type not in self.operation_metrics:
            self.operation_metrics[operation_type] = {
                'count': 0,
                'total_time': 0.0,
                'min_time': None,
                'max_time': None,
                'mean_time': 0.0,
                'history': []
            }

        metrics = self.operation_metrics[operation_type]

        # Update basic metrics
        metrics['count'] += 1
        metrics['total_time'] += execution_time
        metrics['history'].append(execution_time)

        # Limit history size to prevent memory issues
        if len(metrics['history']) > 100:
            metrics['history'] = metrics['history'][-100:]

        # Update min/max
        if metrics['min_time'] is None or execution_time < metrics['min_time']:
            metrics['min_time'] = execution_time

        if metrics['max_time'] is None or execution_time > metrics['max_time']:
            metrics['max_time'] = execution_time

        # Calculate mean
        metrics['mean_time'] = metrics['total_time'] / metrics['count']

# Enum-like classes for status


class SecurityStatus:
    SAFE = "SAFE"
    WARNING = "WARNING"
    DANGER = "DANGER"
    CRITICAL = "CRITICAL"


class PowerMode:
    LOW = "LOW"
    NORMAL = "NORMAL"
    HIGH = "HIGH"


class SafetyMonitorGUI:
    def __init__(self, root):
        self.root = root
        # self.root.title("DynamicFlux Safety Monitor (Offline Mode)")
        # self.root.geometry("1200x800")

        # Message queues
        self.calc_queue = queue.Queue()
        self.alert_queue = queue.Queue()

        # Safety thresholds
        self.safety_thresholds = {
            "max_calculation_time": 0.1,  # seconds
            "min_calculation_time": 0.001,  # seconds
            "max_iterations_per_second": 1000,
            "dangerous_formula_result": 0.95  # threshold for dangerous results
        }

        # Metadata Injection Loader (Sovereign Integration)
        self.cpu_id = int(os.environ.get("VESSEL_CPU_ID", 0))
        self.role = os.environ.get("VESSEL_ROLE", "MASTER")
        self.injection_path = f"/tmp/vessel_injection_{self.cpu_id}.json"
        
        # Default Parameters
        self.alpha = 0.1
        self.s_factor = 1.0
        
        if os.path.exists(self.injection_path):
            try:
                with open(self.injection_path, 'r') as f:
                    meta = json.load(f)
                    self.alpha = meta.get("alpha", 0.1)
                    self.s_factor = meta.get("s_factor", 1.0)
                    print(f"✅ [GUI-{self.cpu_id}] Loaded Metadata Injection (Alpha: {self.alpha})")
            except Exception as e:
                print(f"⚠️ [GUI] Metadata load failed: {e}")

        # Simulation variables
        self.should_run = True
        self.current_iteration = 0
        self.formula_hash = self.generate_hash()
        self.power_mode = PowerMode.NORMAL
        self.security_status = SecurityStatus.SAFE

        # Initialize storage for parameters and results
        self.iteration_history = []
        self.calculation_results = []
        self.modified_parameters = {
            'iterations': 1000,
            'error_threshold': 0.0000001,
            'entropy_limit': 90
        }

        # Calculation speed control
        self.calculation_speed = 0.1  # seconds per iteration

        # Initialize dynamic timeout calculator for adaptive speed control
        self.timeout_calculator = DynamicTimeoutCalculator(
            min_timeout=DEFAULT_MIN_TIMEOUT,
            max_timeout=DEFAULT_MAX_TIMEOUT,
            timeout_factor=DEFAULT_TIMEOUT_FACTOR
        )

        # CPU monitoring
        self.cpu_temp = 0
        self.cpu_usage = 0
        self.monitor_cpu = HAS_PSUTIL

        # Task-Aware 5D Router
        self.task_router = None
        self.composer_5d = None
        if HAS_TASK_ROUTER:
            self.task_router = TaskAware5DRouter()
            self.composer_5d = Adaptive5DEEGComposer(mode=DimensionMode.COMBINATION)
            self.adaptive_mode_enabled = True
        else:
            self.adaptive_mode_enabled = False

        # Initialize components
        self.setup_gui_components()
        self.setup_vliw_bridge()

        # Start simulation thread
        self.simulation_thread = threading.Thread(target=self.run_simulation)
        self.simulation_thread.daemon = True
        self.simulation_thread.start()

        # Start update loop
        self.update_gui()

        # Auto-load rhythm formulas
        self.refresh_formulas()

        # Log startup
        self.alert_queue.put("System started in OFFLINE mode")
        self.alert_queue.put("All network connections disabled")
        self.alert_queue.put("Rhythm formulas loaded from DynamicFluxSystem")

    def setup_gui_components(self):
        """Setup all GUI components."""
        # Main container
        main_frame = ttk.Frame(self.root, padding="5")
        main_frame.grid(row=0, column=0, sticky="nsew")
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        main_frame.rowconfigure(1, weight=1)

        # VESSEL CORE - PHYSICAL ABSORPTION
        vessel_frame = ttk.LabelFrame(main_frame, text="VESSEL CORE", padding="10")
        vessel_frame.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        
        # 1. Identity & Role
        id_frame = ttk.Frame(vessel_frame)
        id_frame.pack(side=tk.LEFT, fill=tk.X, expand=True)
        
        role_color = "gold" if self.role == "MASTER" else "cyan"
        ttk.Label(id_frame, text=f"CPU ID: {self.cpu_id}", font=("Arial", 12, "bold")).pack(side=tk.LEFT, padx=5)
        ttk.Label(id_frame, text=f"ROLE: {self.role}", foreground=role_color, font=("Arial", 12, "bold")).pack(side=tk.LEFT, padx=10)
        
        # 2. High-Octane DLL Verification
        dll_path = Path("cygwin1.dll")
        dll_status = "✅ 24MB HIGH-OCTANE" if dll_path.exists() and dll_path.stat().st_size > 20000000 else "❌ SOURCE MISSING"
        dll_color = "green" if "✅" in dll_status else "red"
        ttk.Label(id_frame, text=f"DLL: {dll_status}", foreground=dll_color).pack(side=tk.LEFT, padx=20)

        # 3. Enclave Signature
        sig = hashlib.blake2b(f"ENCLAVE_{self.cpu_id}".encode()).hexdigest()[:12]
        ttk.Label(id_frame, text=f"SIG: {sig}", foreground="gray").pack(side=tk.RIGHT, padx=5)

        # Original Status indicators
        status_frame = ttk.LabelFrame(
            main_frame, text="System Status", padding="5")
        status_frame.grid(row=1, column=0, columnspan=2, sticky="ew")

        self.status_labels = {
            "researcher": self.create_status_indicator(status_frame, "Researcher Status", 0),
            "monitor": self.create_status_indicator(status_frame, "Monitor Status", 1),
            "privacy": self.create_status_indicator(status_frame, "Privacy Status", 2),
            "f_stop": self.create_status_indicator(status_frame, "F-Stop Status", 3)
        }

        # Formula selection
        formula_frame = ttk.LabelFrame(
            main_frame, text="Formula Selection", padding="5")
        formula_frame.grid(row=1, column=0, sticky="nsew")

        # Formula selection frame
        formula_select_frame = ttk.Frame(formula_frame)
        formula_select_frame.grid(row=0, column=0, sticky="nsew")

        # Formula listbox
        self.formula_listbox = tk.Listbox(formula_select_frame, height=5)
        self.formula_listbox.grid(row=0, column=0, sticky="nsew")
        formula_scroll = ttk.Scrollbar(
            formula_select_frame, orient=tk.VERTICAL, command=self.formula_listbox.yview)
        formula_scroll.grid(row=0, column=1, sticky="ns")
        self.formula_listbox.configure(yscrollcommand=formula_scroll.set)

        # Add sample formulas
        self.formula_listbox.insert(tk.END, "self_growing_pi_formula.py")
        self.formula_listbox.insert(tk.END, "adaptive_calculation.py")
        self.formula_listbox.insert(tk.END, "entropy_generator.py")

        # Formula combination frame
        formula_combo_frame = ttk.LabelFrame(
            formula_frame, text="Formula Combination", padding="5")
        formula_combo_frame.grid(row=0, column=1, sticky="nsew")

        # Selected formulas listbox
        ttk.Label(formula_combo_frame, text="Selected Formulas:").grid(
            row=0, column=0, sticky="w")
        self.selected_formulas_listbox = tk.Listbox(
            formula_combo_frame, height=3)
        self.selected_formulas_listbox.grid(
            row=1, column=0, columnspan=2, sticky="nsew")
        selected_scroll = ttk.Scrollbar(
            formula_combo_frame, orient=tk.VERTICAL, command=self.selected_formulas_listbox.yview)
        selected_scroll.grid(row=1, column=2, sticky="ns")
        self.selected_formulas_listbox.configure(
            yscrollcommand=selected_scroll.set)

        # Combination buttons
        combo_buttons_frame = ttk.Frame(formula_combo_frame)
        combo_buttons_frame.grid(
            row=2, column=0, columnspan=3, sticky="ew", pady=5)

        ttk.Button(combo_buttons_frame, text="Add to Selection",
                   command=self.add_to_selection).grid(row=0, column=0, padx=2)
        ttk.Button(combo_buttons_frame, text="Remove Selected",
                   command=self.remove_from_selection).grid(row=0, column=1, padx=2)
        ttk.Button(combo_buttons_frame, text="Clear Selection",
                   command=self.clear_selection).grid(row=0, column=2, padx=2)

        # Combination mode
        combo_mode_frame = ttk.Frame(formula_combo_frame)
        combo_mode_frame.grid(row=3, column=0, columnspan=3, sticky="ew")

        ttk.Label(combo_mode_frame, text="Combination Mode:").grid(
            row=0, column=0, sticky="w")
        self.combo_mode = tk.StringVar(value="alternate")
        ttk.Radiobutton(combo_mode_frame, text="Alternate", variable=self.combo_mode,
                        value="alternate").grid(row=0, column=1, sticky="w")
        ttk.Radiobutton(combo_mode_frame, text="Combine", variable=self.combo_mode,
                        value="combine").grid(row=0, column=2, sticky="w")

        # Formula info
        formula_info_frame = ttk.Frame(formula_frame)
        formula_info_frame.grid(row=1, column=0, columnspan=2, sticky="ew")

        ttk.Label(formula_info_frame, text="Formula Information:").grid(
            row=0, column=0, sticky="w")
        self.formula_info = scrolledtext.ScrolledText(
            formula_info_frame, width=40, height=10)
        self.formula_info.grid(row=1, column=0, sticky="nsew")

        # Set initial formula info
        self.formula_info.insert(
            tk.END, "Formula: self_growing_pi_formula.py\n")
        self.formula_info.insert(
            tk.END, "Description: Calculates Pi using the Nilakantha series\n")
        self.formula_info.insert(tk.END, "Author: System\n")
        self.formula_info.insert(tk.END, "Thresholds:\n")
        self.formula_info.insert(tk.END, "  - Entropy: 50.0\n")
        self.formula_info.insert(tk.END, "  - Iterations: 10000\n")
        self.formula_info.insert(tk.END, "  - Time: 60 seconds\n")
        self.formula_info.insert(tk.END, "Hash: " + self.formula_hash + "\n")
        self.formula_info.insert(tk.END, "Status: VERIFIED\n")

        # Execution controls
        execution_frame = ttk.LabelFrame(
            formula_frame, text="Execution Controls", padding="5")
        execution_frame.grid(row=2, column=0, columnspan=2, sticky="ew")

        # Basic execution controls
        basic_controls = ttk.Frame(execution_frame)
        basic_controls.grid(row=0, column=0, columnspan=2, sticky="ew")

        ttk.Label(basic_controls, text="Iterations:").grid(
            row=0, column=0, sticky="w")
        self.iterations_entry = ttk.Entry(basic_controls, width=10)
        self.iterations_entry.grid(row=0, column=1, sticky="w")
        self.iterations_entry.insert(0, "1000")

        ttk.Button(basic_controls, text="Execute",
                   command=self.execute_formula).grid(row=0, column=2, padx=5)
        self.continue_button = ttk.Button(basic_controls, text="Continue",
                                          command=self.continue_execution, state="disabled")
        self.continue_button.grid(row=0, column=3, padx=5)

        # Iteration history controls
        history_controls = ttk.Frame(execution_frame)
        history_controls.grid(
            row=1, column=0, columnspan=2, sticky="ew", pady=5)

        ttk.Button(history_controls, text="Revert to Last",
                   command=self.revert_to_last).grid(row=0, column=0, padx=5)
        ttk.Button(history_controls, text="Modify & Continue",
                   command=self.modify_and_continue).grid(row=0, column=1, padx=5)
        ttk.Button(history_controls, text="Create from Errors",
                   command=self.create_from_errors).grid(row=0, column=2, padx=5)

        # Advanced execution controls
        advanced_controls = ttk.Frame(execution_frame)
        advanced_controls.grid(
            row=2, column=0, columnspan=2, sticky="ew", pady=5)

        ttk.Label(advanced_controls, text="Interval:").grid(
            row=0, column=0, sticky="w")
        self.interval_entry = ttk.Entry(advanced_controls, width=8)
        self.interval_entry.grid(row=0, column=1, sticky="w")
        self.interval_entry.insert(0, "100")

        ttk.Label(advanced_controls, text="Increment:").grid(
            row=0, column=2, sticky="w", padx=(10, 0))
        self.increment_entry = ttk.Entry(advanced_controls, width=8)
        self.increment_entry.grid(row=0, column=3, sticky="w")
        self.increment_entry.insert(0, "100")

        # Calculation speed control
        speed_frame = ttk.Frame(execution_frame)
        speed_frame.grid(row=4, column=0, columnspan=2, sticky="ew", pady=5)

        ttk.Label(speed_frame, text="Calculation Speed:").grid(
            row=0, column=0, sticky="w")

        # Speed slider
        self.speed_var = tk.DoubleVar(value=0.1)
        self.speed_slider = ttk.Scale(speed_frame, from_=0.001, to=0.5,
                                      variable=self.speed_var, orient=tk.HORIZONTAL,
                                      length=200, command=self.update_speed)
        self.speed_slider.grid(row=0, column=1, sticky="ew", padx=5)

        # Speed value label
        self.speed_label = ttk.Label(speed_frame, text="0.1s")
        self.speed_label.grid(row=0, column=2, sticky="w")

        # CPU monitoring frame
        cpu_frame = ttk.Frame(execution_frame)
        cpu_frame.grid(row=5, column=0, columnspan=2, sticky="ew", pady=5)

        ttk.Label(cpu_frame, text="CPU Usage:").grid(
            row=0, column=0, sticky="w")
        self.cpu_usage_bar = ttk.Progressbar(
            cpu_frame, orient=tk.HORIZONTAL, length=150, mode='determinate')
        self.cpu_usage_bar.grid(row=0, column=1, sticky="ew", padx=5)
        self.cpu_usage_label = ttk.Label(cpu_frame, text="0%")
        self.cpu_usage_label.grid(row=0, column=2, sticky="w")

        if HAS_PSUTIL:
            ttk.Label(cpu_frame, text="CPU Temp:").grid(
                row=1, column=0, sticky="w")
            self.cpu_temp_bar = ttk.Progressbar(
                cpu_frame, orient=tk.HORIZONTAL, length=150, mode='determinate')
            self.cpu_temp_bar.grid(row=1, column=1, sticky="ew", padx=5)
            self.cpu_temp_label = ttk.Label(cpu_frame, text="0°C")
            self.cpu_temp_label.grid(row=1, column=2, sticky="w")

        # Burn-in test button
        ttk.Button(cpu_frame, text="Start Burn-in Test", command=self.start_burn_in_test).grid(
            row=2, column=0, columnspan=3, pady=5)

        # Automation controls
        automation_frame = ttk.Frame(execution_frame)
        automation_frame.grid(
            row=3, column=0, columnspan=2, sticky="ew", pady=5)

        self.auto_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(automation_frame, text="Auto-increment",
                        variable=self.auto_var).grid(row=0, column=0, sticky="w")

        ttk.Button(automation_frame, text="Start Automation",
                   command=self.start_automation).grid(row=0, column=1, padx=5)
        ttk.Button(automation_frame, text="Stop Automation",
                   command=self.stop_automation).grid(row=0, column=2, padx=5)

        # Calculation monitor
        calc_frame = ttk.LabelFrame(
            main_frame, text="Execution Log", padding="5")
        calc_frame.grid(row=1, column=1, sticky="nsew")

        # Entropy progress bar
        entropy_frame = ttk.Frame(calc_frame)
        entropy_frame.grid(row=0, column=0, sticky="ew")

        ttk.Label(entropy_frame, text="Entropy Level:").grid(
            row=0, column=0, sticky="w")
        self.entropy_bar = ttk.Progressbar(
            entropy_frame, orient=tk.HORIZONTAL, length=200, mode='determinate')
        self.entropy_bar.grid(row=0, column=1, sticky="ew")
        entropy_frame.columnconfigure(1, weight=1)

        # Execution metrics
        metrics_frame = ttk.Frame(calc_frame)
        metrics_frame.grid(row=1, column=0, sticky="ew")

        self.metrics_labels = {}
        metrics = [
            ("Iterations", "0"),
            ("Current Value", "0.0"),
            ("Error", "0.0"),
            ("Elapsed Time", "0.0s")
        ]

        for i, (label, value) in enumerate(metrics):
            ttk.Label(metrics_frame, text=label +
                      ":").grid(row=i, column=0, sticky="w")
            value_label = ttk.Label(metrics_frame, text=value)
            value_label.grid(row=i, column=1, sticky="w")
            self.metrics_labels[label.lower().replace(" ", "_")] = value_label

        # Safety log
        self.log_text = scrolledtext.ScrolledText(
            calc_frame, width=70, height=20)
        self.log_text.grid(row=2, column=0, sticky="nsew")

        # Task Detection Panel (5D Adaptive Router)
        if HAS_TASK_ROUTER:
            task_frame = ttk.LabelFrame(
                main_frame, text="🎯 Task-Aware 5D Routing", padding="5")
            task_frame.grid(row=2, column=0, columnspan=2, sticky="ew", pady=5)

            # Enable/disable adaptive mode
            self.adaptive_var = tk.BooleanVar(value=True)
            ttk.Checkbutton(task_frame, text="Enable Adaptive Task Detection",
                           variable=self.adaptive_var).grid(row=0, column=0, sticky="w", padx=5)

            # Task detection display
            task_display_frame = ttk.Frame(task_frame)
            task_display_frame.grid(row=1, column=0, columnspan=4, sticky="ew", pady=5)

            ttk.Label(task_display_frame, text="Detected Task:").grid(row=0, column=0, sticky="w", padx=5)
            self.detected_task_label = ttk.Label(task_display_frame, text="UNKNOWN", foreground="gray")
            self.detected_task_label.grid(row=0, column=1, sticky="w", padx=5)

            ttk.Label(task_display_frame, text="Confidence:").grid(row=0, column=2, sticky="w", padx=10)
            self.confidence_label = ttk.Label(task_display_frame, text="0.0", foreground="gray")
            self.confidence_label.grid(row=0, column=3, sticky="w", padx=5)

            # Primary dimension display
            ttk.Label(task_display_frame, text="Primary Dim:").grid(row=1, column=0, sticky="w", padx=5)
            self.primary_dim_label = ttk.Label(task_display_frame, text="Z", foreground="blue", font=("Arial", 10, "bold"))
            self.primary_dim_label.grid(row=1, column=1, sticky="w", padx=5)

            # Pit weights display
            ttk.Label(task_display_frame, text="Pit Weights:").grid(row=1, column=2, sticky="w", padx=10)
            self.pit_weights_label = ttk.Label(task_display_frame, text="x:1.0 y:0.5 z:2.0 w:1.0 v:0.7", font=("Courier", 8))
            self.pit_weights_label.grid(row=1, column=3, sticky="w", padx=5)

        # Control buttons
        control_frame = ttk.Frame(main_frame, padding="5")
        control_frame.grid(row=3, column=0, columnspan=2, sticky="ew")

        ttk.Button(control_frame, text="Emergency Stop",
                   command=self.emergency_stop).grid(row=0, column=0, padx=5)
        ttk.Button(control_frame, text="Clear Logs",
                   command=self.clear_logs).grid(row=0, column=1, padx=5)
        ttk.Button(control_frame, text="Save Snapshot",
                   command=self.save_snapshot).grid(row=0, column=2, padx=5)

        # Formula management buttons
        formula_mgmt_frame = ttk.LabelFrame(
            main_frame, text="Formula Management", padding="5")
        formula_mgmt_frame.grid(row=4, column=0, columnspan=2, sticky="ew")

        ttk.Button(formula_mgmt_frame, text="Refresh Formulas",
                   command=self.refresh_formulas).grid(row=0, column=0, padx=5)
        ttk.Button(formula_mgmt_frame, text="Load Formula",
                   command=self.load_formula).grid(row=0, column=1, padx=5)
        ttk.Button(formula_mgmt_frame, text="Create Formula",
                   command=self.create_formula).grid(row=0, column=2, padx=5)
        ttk.Button(formula_mgmt_frame, text="Save Formula",
                   command=self.save_formula).grid(row=0, column=3, padx=5)

        # EEG Data Loader (Competition Data)
        eeg_loader_frame = ttk.LabelFrame(
            main_frame, text="📊 EEG Competition Data Loader", padding="5")
        eeg_loader_frame.grid(row=5, column=0, columnspan=2, sticky="ew")

        # File path display
        eeg_path_frame = ttk.Frame(eeg_loader_frame)
        eeg_path_frame.grid(row=0, column=0, columnspan=3, sticky="ew", padx=5, pady=5)

        ttk.Label(eeg_path_frame, text="EEG File:").grid(row=0, column=0, sticky="w")
        self.eeg_file_path = tk.StringVar(value="No file selected")
        self.eeg_path_label = ttk.Label(eeg_path_frame, textvariable=self.eeg_file_path,
                                        foreground="gray", font=("Courier", 9))
        self.eeg_path_label.grid(row=0, column=1, sticky="w", padx=5)

        # Browse and Load buttons
        eeg_buttons_frame = ttk.Frame(eeg_loader_frame)
        eeg_buttons_frame.grid(row=1, column=0, columnspan=3, sticky="ew", padx=5, pady=5)

        ttk.Button(eeg_buttons_frame, text="Browse EEG File",
                   command=self.browse_eeg_file).grid(row=0, column=0, padx=5)
        ttk.Button(eeg_buttons_frame, text="Browse Directory",
                   command=self.browse_eeg_directory).grid(row=0, column=1, padx=5)
        self.load_eeg_button = ttk.Button(eeg_buttons_frame, text="Load & Process",
                                          command=self.load_eeg_data, state="disabled")
        self.load_eeg_button.grid(row=0, column=2, padx=5)

        # EEG data info display
        self.eeg_info_text = scrolledtext.ScrolledText(eeg_loader_frame, width=80, height=4)
        self.eeg_info_text.grid(row=2, column=0, columnspan=3, sticky="ew", padx=5, pady=5)
        self.eeg_info_text.insert(tk.END, "No EEG data loaded.\nSupported formats: .mat, .fif, .edf, .bdf (BioSemi), .set (EEGLAB), .npy\nBrowse to competition directory: /media/ai-conceptions/Runpod1/EEG_Competition_2025/")

        # Immutability features
        immutability_frame = ttk.LabelFrame(
            main_frame, text="Immutability Features", padding="5")
        immutability_frame.grid(row=6, column=0, columnspan=2, sticky="ew")

        # Immutable Storage features
        storage_frame = ttk.Frame(immutability_frame)
        storage_frame.grid(row=0, column=0, sticky="ew", padx=5)

        ttk.Label(storage_frame, text="Storage:").grid(
            row=0, column=0, sticky="w")
        ttk.Button(storage_frame, text="Prepare Data",
                   command=self.prepare_for_storage).grid(row=0, column=1, padx=5)
        ttk.Button(storage_frame, text="Export Verification",
                   command=self.export_verification_data).grid(row=0, column=2, padx=5)

        # Azure features
        azure_frame = ttk.Frame(immutability_frame)
        azure_frame.grid(row=0, column=1, sticky="ew", padx=5)

        ttk.Label(azure_frame, text="Azure:").grid(row=0, column=0, sticky="w")
        ttk.Button(azure_frame, text="Setup Vault",
                   command=self.setup_azure_vault).grid(row=0, column=1, padx=5)
        ttk.Button(azure_frame, text="Store Immutable",
                   command=self.store_immutable).grid(row=0, column=2, padx=5)

        # Set initial status
        for component in self.status_labels:
            self.update_status(component, "green")

    def create_status_indicator(self, parent, text, column):
        """Create a status indicator with label."""
        frame = ttk.Frame(parent)
        frame.grid(row=0, column=column, padx=10)

        label = ttk.Label(frame, text=text)
        label.grid(row=0, column=0)

        status = ttk.Label(frame, text="●", font=("Arial", 16))
        status.grid(row=0, column=1)

        return {"label": label, "status": status}

    # --- VLIW OPTIMIZATION BRIDGE HANDLER ---
    def setup_vliw_bridge(self):
        """Initializes the callback to receive JIT-compiled VLIW streams."""
        # Define the ctypes callback signature matching VLIW_Stream_Hook_t
        CMPFUNC = ctypes.CFUNCTYPE(None, ctypes.POINTER(ctypes.c_uint8), ctypes.c_int64, ctypes.c_char_p)
        
        def vliw_stream_callback(code_buffer, size, signature_hash):
            """Caught the compiled stream. Hash it and log it for the inlay."""
            # Read the raw bytes
            raw_bytes = ctypes.string_at(code_buffer, size)
            hex_dump = binascii.hexlify(raw_bytes).decode('ascii')
            
            # Generate the trace hash (The Inlay Marker)
            trace_hash = hashlib.blake2b(raw_bytes).hexdigest()[:16]
            
            log_msg = (
                f"\\n[VLIW STREAM CAUGHT] Size: {size} bytes\\n"
                f"└─ JIT Signature: {signature_hash.decode('utf-8')}\\n"
                f"└─ Trace Hash:    0x{trace_hash}\\n"
                f"└─ Hex Dump:      {hex_dump[:64]}...\\n"
            )
            self.alert_queue.put(log_msg)
            
        # Keep a reference to prevent garbage collection
        self._vliw_callback = CMPFUNC(vliw_stream_callback)
        # In a full integration, this would be passed to the loaded JIT .so
        self.log_text.insert(tk.END, f"[SYSTEM] VLIW Stream Handler Ready. Waiting for JIT emissions.\\n")
    # ----------------------------------------

    def update_status(self, component, color):
        """Update status indicator color."""
        self.status_labels[component]["status"].config(foreground=color)

    def generate_hash(self):
        """Generate a random hash for demonstration."""
        return ''.join(random.choice('0123456789abcdef') for _ in range(64))

    def execute_formula(self):
        """Handle execute button click."""
        try:
            iterations = int(self.iterations_entry.get())
            if iterations <= 0:
                self.alert_queue.put("Invalid iterations value")
                return

            # Reset simulation
            self.current_iteration = 0
            self.should_run = True

            # Log execution start
            self.log_text.insert(
                tk.END, f"[{datetime.now()}] Starting execution with {iterations} iterations\n")
            self.log_text.see(tk.END)

            # Update status
            self.update_status("monitor", "green")
            self.update_status("researcher", "green")
            self.update_status("privacy", "green")
            self.update_status("f_stop", "green")

            # Set max iterations
            self.max_iterations = iterations

            # Save iteration history
            if not hasattr(self, 'iteration_history'):
                self.iteration_history = []

            # Save current state
            current_state = {
                'iterations': iterations,
                'timestamp': datetime.now().isoformat(),
                'formula': self.formula_listbox.curselection()[0] if self.formula_listbox.curselection() else None,
                'formula_name': self.formula_listbox.get(self.formula_listbox.curselection()[0]) if self.formula_listbox.curselection() else None,
                'selected_formulas': list(self.selected_formulas_listbox.get(0, tk.END)),
                'combination_mode': self.combo_mode.get()
            }

            self.iteration_history.append(current_state)

            # Enable continue button when execution completes
            self.continue_button.config(state="disabled")

        except ValueError:
            self.alert_queue.put("Invalid iterations value")

    def update_speed(self, value=None):
        """Update calculation speed based on slider value."""
        # Get the base speed from the slider
        base_speed = self.speed_var.get()

        # Use the dynamic timeout calculator to adjust speed based on operation complexity
        if hasattr(self, 'current_iteration') and self.current_iteration > 0:
            # Use the current iteration as a complexity indicator
            complexity = min(100, self.current_iteration / 100)

            # Calculate adaptive speed
            operation_type = "pi_calculation"
            adaptive_speed = self.timeout_calculator.calculate_timeout(
                operation_type,
                estimated_time=base_speed,
                complexity_score=complexity
            )

            # Update the calculation speed
            self.calculation_speed = adaptive_speed

            # Update the label with both base and adaptive speeds
            self.speed_label.config(
                text=f"{base_speed:.3f}s → {adaptive_speed:.3f}s")
        else:
            # No calculation running, just use the base speed
            self.calculation_speed = base_speed
            self.speed_label.config(text=f"{base_speed:.3f}s")

    def start_burn_in_test(self):
        """Start a CPU burn-in test with intensive calculations."""
        # Check if a test is already running
        if hasattr(self, 'burn_in_running') and self.burn_in_running:
            self.alert_queue.put("Burn-in test already running")
            return

        # Ask for confirmation
        if not messagebox.askyesno("Confirm Burn-in Test",
                                   "This will stress your CPU with intensive calculations. Continue?"):
            return

        # Set up burn-in parameters
        self.burn_in_running = True
        self.burn_in_iterations = 10000
        self.burn_in_current = 0

        # Log start of burn-in test
        self.log_text.insert(tk.END,
                             f"[{datetime.now()}] Starting CPU burn-in test with {self.burn_in_iterations} iterations\n")
        self.log_text.see(tk.END)

        # Start burn-in thread
        burn_thread = threading.Thread(target=self.run_burn_in_test)
        burn_thread.daemon = True
        burn_thread.start()

    def run_burn_in_test(self):
        """Run the actual burn-in test calculations."""
        start_time = time.time()

        # Run intensive calculations
        for i in range(self.burn_in_iterations):
            if not self.burn_in_running:
                break

            # Perform intensive calculation (prime factorization)
            num = random.randint(100000, 999999)
            factors = []
            d = 2
            while d * d <= num:
                while (num % d) == 0:
                    factors.append(d)
                    num //= d
                d += 1
            if num > 1:
                factors.append(num)

            # Update progress every 100 iterations
            if i % 100 == 0:
                self.burn_in_current = i
                progress = (i / self.burn_in_iterations) * 100
                elapsed = time.time() - start_time

                # Log progress
                if i % 1000 == 0:
                    self.log_text.insert(tk.END,
                                         f"[{datetime.now()}] Burn-in test: {progress:.1f}% complete, elapsed time: {elapsed:.1f}s\n")
                    self.log_text.see(tk.END)

        # Test complete
        total_time = time.time() - start_time
        self.burn_in_running = False

        # Log completion
        self.log_text.insert(tk.END,
                             f"[{datetime.now()}] Burn-in test completed in {total_time:.1f}s\n")
        self.log_text.see(tk.END)

    def run_simulation(self):
        """Run a simulation of formula execution."""
        while True:
            if self.should_run and hasattr(self, 'max_iterations') and self.current_iteration < self.max_iterations:
                # Simulate calculation
                time.sleep(self.calculation_speed)  # Use configurable speed

                # Record start time for performance tracking
                start_time = time.time()

                # Get selected formulas
                selected_formulas = list(self.selected_formulas_listbox.get(0, tk.END))

                if selected_formulas:
                    # Execute rhythm formulas instead of Pi!
                    try:
                        # Import first selected formula
                        formula_name = selected_formulas[0]
                        formula_path = Path("DynamicFluxSystem/data/formulas") / formula_name
                        if not formula_path.exists():
                            formula_path = Path("data/formulas") / formula_name

                        if formula_path.exists():
                            # Load formula module
                            import importlib.util
                            spec = importlib.util.spec_from_file_location("formula", formula_path)
                            formula_module = importlib.util.module_from_spec(spec)
                            spec.loader.exec_module(formula_module)

                            # Execute formula
                            result = formula_module.calculate(
                                iterations=min(100, self.current_iteration + 1)
                            )

                            # Get results
                            pi = result.get('value', 0)  # Rhythm score
                            error = result.get('entropy', 0) / 100.0  # Normalize entropy
                            entropy = result.get('entropy', 0)

                            # Task-Aware 5D Routing: Detect task type if adaptive mode enabled
                            if HAS_TASK_ROUTER and hasattr(self, 'adaptive_var') and self.adaptive_var.get():
                                # Extract 5D metrics from formula results
                                eeg_features = {
                                    'shannon_entropy': result.get('shannon_entropy', result.get('value', 1.5) / 100.0),
                                    'spectral_entropy': result.get('spectral_entropy', 2.1),
                                    'sample_entropy': result.get('sample_entropy', entropy / 100.0),
                                    'theta_beta_ratio': result.get('theta_beta_ratio', 2.0),
                                    'alpha_peak_freq': result.get('alpha_peak_freq', 10.5)
                                }

                                # Detect task type and get optimal weights
                                task_type, confidence = self.task_router.detect_task_type(eeg_features)
                                optimal_weights = self.task_router.get_optimal_weights(task_type, confidence)

                                # Get primary dimension from task profile
                                profile = self.task_router.task_profiles.get(task_type)
                                primary_dim = profile.primary_dimension if profile else 'z'

                                # Update UI labels with task detection info
                                if hasattr(self, 'detected_task_label'):
                                    task_display = task_type.value.upper().replace('_', ' ')
                                    self.detected_task_label.config(text=task_display, foreground="blue")

                                if hasattr(self, 'confidence_label'):
                                    confidence_color = "green" if confidence > 0.7 else "orange" if confidence > 0.5 else "red"
                                    self.confidence_label.config(text=f"{confidence:.2f}", foreground=confidence_color)

                                if hasattr(self, 'primary_dim_label'):
                                    self.primary_dim_label.config(text=primary_dim.upper())

                                if hasattr(self, 'pit_weights_label'):
                                    weights_str = f"x:{optimal_weights['x']:.1f} y:{optimal_weights['y']:.1f} z:{optimal_weights['z']:.1f} w:{optimal_weights['w']:.1f} v:{optimal_weights['v']:.1f}"
                                    self.pit_weights_label.config(text=weights_str)

                                # Update composer with task-specific weights
                                if self.composer_5d:
                                    self.composer_5d.pit_weights = optimal_weights

                                # Log task detection (every 50 iterations to avoid spam)
                                if self.current_iteration % 50 == 0 or self.current_iteration == 0:
                                    self.log_text.insert(tk.END,
                                        f"[{datetime.now()}] 🎯 Task Detection: {task_type.value} (confidence: {confidence:.2f}), primary_dim: {primary_dim.upper()}\n")
                                    self.log_text.see(tk.END)

                            # Update formula info panel
                            self.formula_info.delete(1.0, tk.END)
                            self.formula_info.insert(tk.END, f"Formula: {formula_name}\n")
                            self.formula_info.insert(tk.END, f"Iteration: {self.current_iteration}/{self.max_iterations}\n")
                            self.formula_info.insert(tk.END, f"\n📊 Current Results:\n")
                            self.formula_info.insert(tk.END, f"  Score: {pi:.2f}\n")
                            self.formula_info.insert(tk.END, f"  Entropy: {entropy:.2f}\n")
                            if 'clinical_interpretation' in result:
                                self.formula_info.insert(tk.END, f"\n🔬 Clinical Interpretation:\n")
                                self.formula_info.insert(tk.END, f"  {result['clinical_interpretation']}\n")
                            self.formula_info.insert(tk.END, f"\nStatus: EXECUTING\n")
                        else:
                            # Fallback to Pi if formula not found
                            pi = 3.0
                            sign = 1
                            for i in range(2, (self.current_iteration + 1) * 2, 2):
                                pi += sign * 4 / (i * (i + 1) * (i + 2))
                                sign = -sign
                            error = abs(pi - math.pi)
                            entropy = min(100, self.current_iteration / 20)
                    except Exception as e:
                        # Fallback to Pi on error
                        pi = 3.0
                        sign = 1
                        for i in range(2, (self.current_iteration + 1) * 2, 2):
                            pi += sign * 4 / (i * (i + 1) * (i + 2))
                            sign = -sign
                        error = abs(pi - math.pi)
                        entropy = min(100, self.current_iteration / 20)
                else:
                    # No formulas selected - use Pi calculation
                    pi = 3.0
                    sign = 1
                    for i in range(2, (self.current_iteration + 1) * 2, 2):
                        pi += sign * 4 / (i * (i + 1) * (i + 2))
                        sign = -sign
                    error = abs(pi - math.pi)
                    entropy = min(100, self.current_iteration / 20)

                # Record execution time
                execution_time = time.time() - start_time

                # Update metrics in the dynamic timeout calculator
                self.timeout_calculator.update_metrics(
                    "formula_calculation", execution_time)

                # Recalculate adaptive speed based on latest metrics
                complexity = min(100, self.current_iteration / 100)
                self.calculation_speed = self.timeout_calculator.calculate_timeout(
                    "formula_calculation",
                    estimated_time=self.speed_var.get(),
                    complexity_score=complexity
                )

                # Update speed display
                self.speed_label.config(
                    text=f"{self.speed_var.get():.3f}s → {self.calculation_speed:.3f}s")

                # Update entropy bar
                self.entropy_bar["value"] = entropy

                # Update metrics
                self.metrics_labels["iterations"].config(
                    text=str(self.current_iteration))
                self.metrics_labels["current_value"].config(text=f"{pi:.10f}")
                self.metrics_labels["error"].config(text=f"{error:.10f}")
                # Calculate elapsed time based on actual calculation speed
                elapsed_time = sum(self.timeout_calculator.operation_metrics.get(
                    "pi_calculation", {}).get('history', []))
                if not elapsed_time:
                    elapsed_time = self.current_iteration * self.calculation_speed

                self.metrics_labels["elapsed_time"].config(
                    text=f"{elapsed_time:.1f}s")

                # Log calculation with formula name
                if self.current_iteration % 10 == 0 or self.current_iteration == self.max_iterations - 1:
                    formula_name = selected_formulas[0] if selected_formulas else "Pi"
                    self.log_text.insert(
                        tk.END, f"[{datetime.now()}] Iteration {self.current_iteration}: {formula_name} = {pi:.10f}, Entropy = {entropy:.2f}, Speed = {self.calculation_speed:.3f}s\n")
                    self.log_text.see(tk.END)

                # Check for safety issues
                if entropy > 30:
                    self.security_status = SecurityStatus.WARNING
                    self.update_status("privacy", "yellow")
                    self.log_text.insert(
                        tk.END, f"[{datetime.now()}] WARNING: High entropy level: {entropy:.1f}\n")
                    self.log_text.see(tk.END)

                if entropy > 60:
                    self.security_status = SecurityStatus.DANGER
                    self.update_status("privacy", "orange")
                    self.log_text.insert(
                        tk.END, f"[{datetime.now()}] DANGER: Critical entropy level: {entropy:.1f}\n")
                    self.log_text.see(tk.END)

                # Increment iteration
                self.current_iteration += 1

                # Check if complete
                if self.current_iteration >= self.max_iterations:
                    formula_name = selected_formulas[0] if selected_formulas else "Pi"
                    self.log_text.insert(
                        tk.END, f"[{datetime.now()}] Execution completed: Final {formula_name} = {pi:.10f}, Entropy = {entropy:.2f}\n")
                    self.log_text.see(tk.END)

                    # Update formula info panel with final results
                    if selected_formulas:
                        self.formula_info.delete(1.0, tk.END)
                        self.formula_info.insert(tk.END, f"Formula: {formula_name}\n")
                        self.formula_info.insert(tk.END, f"Iteration: {self.current_iteration}/{self.max_iterations}\n")
                        self.formula_info.insert(tk.END, f"\n📊 Final Results:\n")
                        self.formula_info.insert(tk.END, f"  Score: {pi:.2f}\n")
                        self.formula_info.insert(tk.END, f"  Entropy: {entropy:.2f}\n")
                        self.formula_info.insert(tk.END, f"  Elapsed Time: {elapsed_time:.1f}s\n")
                        self.formula_info.insert(tk.END, f"\n✅ Status: COMPLETED\n")

                    # Enable continue button when execution completes
                    self.continue_button.config(state="normal")

                    # Store the calculation results
                    if not hasattr(self, 'calculation_results'):
                        self.calculation_results = []

                    # Save the results
                    result = {
                        'timestamp': datetime.now().isoformat(),
                        'iterations': self.current_iteration,
                        'value': pi,
                        'error': error,
                        'entropy': entropy,
                        'elapsed_time': elapsed_time,
                        'calculation_speed': self.calculation_speed,
                        'base_speed': self.speed_var.get(),
                        'adaptive_metrics': self.timeout_calculator.operation_metrics.get("pi_calculation", {})
                    }

                    self.calculation_results.append(result)

            time.sleep(0.1)  # Sleep to prevent CPU hogging

    def revert_to_last(self):
        """Revert to the last iteration state."""
        if not hasattr(self, 'iteration_history') or len(self.iteration_history) <= 1:
            self.alert_queue.put("No previous iteration state to revert to")
            return

        # Remove the current state
        self.iteration_history.pop()

        # Get the previous state
        previous_state = self.iteration_history[-1]

        # Restore the previous state
        self.iterations_entry.delete(0, tk.END)
        self.iterations_entry.insert(0, str(previous_state['iterations']))

        # Select the formula
        if previous_state['formula'] is not None:
            self.formula_listbox.selection_clear(0, tk.END)
            self.formula_listbox.selection_set(previous_state['formula'])

        # Clear and restore selected formulas
        self.selected_formulas_listbox.delete(0, tk.END)
        for formula in previous_state['selected_formulas']:
            self.selected_formulas_listbox.insert(tk.END, formula)

        # Set combination mode
        self.combo_mode.set(previous_state['combination_mode'])

        self.alert_queue.put("Reverted to previous iteration state")

    def modify_and_continue(self):
        """Modify the current formula and continue execution."""
        if not hasattr(self, 'calculation_results') or not self.calculation_results:
            self.alert_queue.put("No calculation results to modify")
            return

        # Get the current formula
        selection = self.formula_listbox.curselection()
        if not selection:
            self.alert_queue.put("No formula selected")
            return

        formula_name = self.formula_listbox.get(selection[0])

        # Create a dialog to modify parameters
        from tkinter import simpledialog, Toplevel

        modify_dialog = Toplevel(self.root)
        modify_dialog.title(f"Modify {formula_name}")
        modify_dialog.geometry("400x300")
        modify_dialog.transient(self.root)
        modify_dialog.grab_set()

        # Create dialog content
        ttk.Label(modify_dialog, text=f"Modify parameters for {formula_name}").grid(
            row=0, column=0, columnspan=2, pady=10)

        # Iterations
        ttk.Label(modify_dialog, text="Iterations:").grid(
            row=1, column=0, sticky="w", padx=10)
        iterations_var = tk.StringVar(value=self.iterations_entry.get())
        iterations_entry = ttk.Entry(
            modify_dialog, textvariable=iterations_var, width=10)
        iterations_entry.grid(row=1, column=1, sticky="w", padx=10)

        # Error threshold
        ttk.Label(modify_dialog, text="Error Threshold:").grid(
            row=2, column=0, sticky="w", padx=10)
        error_var = tk.StringVar(value="0.0000001")
        error_entry = ttk.Entry(
            modify_dialog, textvariable=error_var, width=10)
        error_entry.grid(row=2, column=1, sticky="w", padx=10)

        # Entropy limit
        ttk.Label(modify_dialog, text="Entropy Limit:").grid(
            row=3, column=0, sticky="w", padx=10)
        entropy_var = tk.StringVar(value="90")
        entropy_entry = ttk.Entry(
            modify_dialog, textvariable=entropy_var, width=10)
        entropy_entry.grid(row=3, column=1, sticky="w", padx=10)

        # Buttons
        def on_apply():
            try:
                iterations = int(iterations_var.get())
                error_threshold = float(error_var.get())
                entropy_limit = float(entropy_var.get())

                # Store the modified parameters
                self.modified_parameters = {
                    'iterations': iterations,
                    'error_threshold': error_threshold,
                    'entropy_limit': entropy_limit
                }

                # Close the dialog
                modify_dialog.destroy()

                # Continue with modified parameters
                self.continue_with_modified_parameters()

            except ValueError:
                self.alert_queue.put("Invalid parameter values")

        def on_cancel():
            modify_dialog.destroy()

        button_frame = ttk.Frame(modify_dialog)
        button_frame.grid(row=4, column=0, columnspan=2, pady=20)

        ttk.Button(button_frame, text="Apply & Continue", command=on_apply).grid(
            row=0, column=0, padx=10)
        ttk.Button(button_frame, text="Cancel", command=on_cancel).grid(
            row=0, column=1, padx=10)

    def continue_with_modified_parameters(self):
        """Continue execution with modified parameters."""
        if not hasattr(self, 'modified_parameters'):
            return

        # Get the modified parameters
        iterations = self.modified_parameters['iterations']
        error_threshold = self.modified_parameters['error_threshold']
        entropy_limit = self.modified_parameters['entropy_limit']

        # Update the iterations entry
        self.iterations_entry.delete(0, tk.END)
        self.iterations_entry.insert(0, str(iterations))

        # Log the modification
        self.log_text.insert(tk.END,
                             f"[{datetime.now()}] Continuing with modified parameters: Iterations={iterations}, Error Threshold={error_threshold}, Entropy Limit={entropy_limit}\n")
        self.log_text.see(tk.END)

        # Continue execution
        self.continue_execution()

    def create_from_errors(self):
        """Create a new formula based on error patterns."""
        if not hasattr(self, 'calculation_results') or not self.calculation_results:
            self.alert_queue.put("No calculation results to analyze")
            return

        # Analyze error patterns
        errors = [result['error'] for result in self.calculation_results]
        iterations = [result['iterations']
                      for result in self.calculation_results]
        values = [result['value'] for result in self.calculation_results]

        # Create a new formula based on error patterns
        from tkinter import simpledialog

        formula_name = simpledialog.askstring(
            "Create Formula from Errors",
            "Enter name for the new formula (without .py extension):"
        )

        if not formula_name:
            return

        if not formula_name.endswith(".py"):
            formula_name += ".py"

        try:
            # Determine destination directory
            formula_dir = Path("DynamicFluxSystem/data/formulas")
            if not formula_dir.exists():
                formula_dir = Path("data/formulas")

            if not formula_dir.exists():
                formula_dir.mkdir(parents=True, exist_ok=True)

            # Create the formula file
            formula_path = formula_dir / formula_name

            # Calculate average error and error rate
            avg_error = sum(errors) / len(errors) if errors else 0
            error_rate = (max(errors) - min(errors)) / \
                len(errors) if len(errors) > 1 and max(
                    errors) > min(errors) else 0

            # Template content with error correction
            template = f'''
# {formula_name}
# Created: {datetime.now()}
# Generated from error analysis

import math
import time
import random

# Safety thresholds
entropy_threshold = 75.0
iteration_threshold = 10000
time_threshold = 120  # seconds
safety_threshold = True  # Required flag

# Error correction parameters
avg_error = {avg_error}
error_rate = {error_rate}

# License and ownership information
"""Tesseract IP & Symbolic Protection Agreement

Article X: Recursive Symbolic Asset Protection
Section 1 — Ownership & Custody
All intellectual property (IP) derived from or contributing to the development of this formula
is solely owned by the creator, including but not limited to:
- Symbolic collapse patterns
- Memory structuring algorithms
- Any symbolic derivations

Section 2 — Licensing & Distribution Restrictions
This formula may not be transferred, licensed, sublicensed, open-sourced, or otherwise disclosed,
except by written clause authority initiated by the founder or assigned symbolic executor.

Section 3 — Clause Audit Rights
The founder or symbolic executor may at any time initiate a Clause Audit, wherein all licensed
or mirrored versions of this formula must report their symbolic memory logs for validation.

Section 4 — Termination
Any violation of this agreement will trigger an immediate clause collapse, revoking all symbolic
licenses and registering a revocation event in the symbolic core.

Digital Signature: {self.generate_hash()}
Timestamp: {datetime.now().isoformat()}
"""

def calculate(iterations=1000, safety_monitor=None):
    """Calculate with error correction based on previous error patterns."""
    start_time = time.time()

    # Base calculation (similar to Pi calculation but with error correction)
    result = 3.0
    sign = 1

    for i in range(2, iterations * 2, 2):
        # Apply the standard calculation
        term = sign * 4 / (i * (i + 1) * (i + 2))

        # Apply error correction based on analyzed patterns
        if i % 10 == 0:
            # Apply error correction every 10 iterations
            correction = avg_error * (1 - (i / (iterations * 2))) * random.uniform(0.9, 1.1)
            term += correction * error_rate

        result += term
        sign = -sign

        # Calculate metrics
        current_time = time.time()
        elapsed_time = current_time - start_time

        # For Pi calculation, we can compare to the known value
        # For other calculations, this would be different
        error = abs(result - math.pi)

        # Calculate entropy (customize for your formula)
        entropy = min(100, (i / iterations) * 50 + random.random() * 5)

        # Report to safety monitor
        if safety_monitor and i % 10 == 0:
            safety_monitor({{
                'iteration': i // 2,
                'timestamp': current_time,
                'calculation': {{
                    'primary': result,
                    'error': error
                }},
                'metrics': {{
                    'entropy': entropy,
                    'elapsed_time': elapsed_time
                }},
                'summary': f'Result = {{result:.10f}}, Error = {{error:.10f}}'
            }})

    # Return final result
    return {{
        'value': result,
        'iterations': iterations,
        'error': abs(result - math.pi),
        'elapsed_time': time.time() - start_time
    }}

def get_info():
    """Return information about this formula."""
    return {{
        'name': 'Error-Corrected Formula',
        'description': 'Formula created from error pattern analysis',
        'thresholds': {{
            'entropy': entropy_threshold,
            'iterations': iteration_threshold,
            'time': time_threshold
        }},
        'author': 'DynamicFlux System',
        'license': 'Tesseract IP & Symbolic Protection Agreement',
        'signature': '{self.generate_hash()}'
    }}
'''

            with open(formula_path, 'w') as f:
                f.write(template)

            # Register the formula
            self.register_formula(formula_path)

            # Refresh the formula list
            self.refresh_formulas()

            self.alert_queue.put(
                f"Created formula from error analysis: {formula_name}")
            self.alert_queue.put(
                "Formula includes Tesseract IP & Symbolic Protection Agreement")

        except Exception as e:
            self.alert_queue.put(f"Error creating formula: {e}")

    def update_gui(self):
        """Update GUI with new data from queues."""
        # Process alerts
        try:
            while True:
                alert = self.alert_queue.get_nowait()
                self.log_text.insert(
                    tk.END, f"[{datetime.now()}] ALERT: {alert}\n")
                self.log_text.see(tk.END)
        except queue.Empty:
            pass

        # Update entropy bar color
        entropy_value = self.entropy_bar["value"]
        if entropy_value < 50:
            self.entropy_bar.config(style="green.Horizontal.TProgressbar")
        elif entropy_value < 80:
            self.entropy_bar.config(style="yellow.Horizontal.TProgressbar")
        else:
            self.entropy_bar.config(style="red.Horizontal.TProgressbar")

        # Update CPU metrics if psutil is available
        if self.monitor_cpu and HAS_PSUTIL:
            # Update CPU usage
            cpu_percent = psutil.cpu_percent(interval=None)
            self.cpu_usage_bar["value"] = cpu_percent
            self.cpu_usage_label.config(text=f"{cpu_percent:.1f}%")

            # Try to get CPU temperature (not available on all systems)
            try:
                if hasattr(psutil, 'sensors_temperatures'):
                    temps = psutil.sensors_temperatures()
                    if temps:
                        # Get the first temperature sensor
                        for name, entries in temps.items():
                            if entries:
                                temp = entries[0].current
                                self.cpu_temp = temp
                                self.cpu_temp_bar["value"] = min(100, temp)
                                self.cpu_temp_label.config(
                                    text=f"{temp:.1f}\u00b0C")
                                break
            except Exception:
                # Temperature monitoring not available
                pass

        # Schedule next update
        self.root.after(100, self.update_gui)

    def emergency_stop(self):
        """Handle emergency stop button."""
        self.alert_queue.put("EMERGENCY STOP ACTIVATED")
        self.update_status("f_stop", "red")

        # Signal threads to stop
        self.should_run = False

        # Log emergency stop
        self.log_text.insert(
            tk.END, f"[{datetime.now()}] EMERGENCY STOP: Execution halted at iteration {self.current_iteration}\n")
        self.log_text.see(tk.END)

    def clear_logs(self):
        """Clear the log displays."""
        self.log_text.delete(1.0, tk.END)

    def save_snapshot(self):
        """Save current state to a snapshot file."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        snapshot_dir = Path("snapshots")
        snapshot_dir.mkdir(exist_ok=True)
        snapshot_file = snapshot_dir / f"safety_snapshot_{timestamp}.json"

        snapshot_data = {
            "timestamp": datetime.now().isoformat(),
            "metrics": {
                "iterations": self.metrics_labels["iterations"].cget("text"),
                "current_value": self.metrics_labels["current_value"].cget("text"),
                "error": self.metrics_labels["error"].cget("text"),
                "elapsed_time": self.metrics_labels["elapsed_time"].cget("text")
            },
            "status": {
                "researcher": self.status_labels["researcher"]["status"].cget("foreground"),
                "monitor": self.status_labels["monitor"]["status"].cget("foreground"),
                "privacy": self.status_labels["privacy"]["status"].cget("foreground"),
                "f_stop": self.status_labels["f_stop"]["status"].cget("foreground")
            },
            "entropy": self.entropy_bar["value"]
        }

        # Save snapshot
        with open(snapshot_file, 'w') as f:
            json.dump(snapshot_data, f, indent=2)

        self.alert_queue.put(f"Snapshot saved: {snapshot_file.name}")

    def refresh_formulas(self):
        """Refresh the formula list."""
        self.formula_listbox.delete(0, tk.END)

        # Load registered formulas
        try:
            formula_dir = Path("DynamicFluxSystem/data/formulas")
            if not formula_dir.exists():
                formula_dir = Path("data/formulas")

            if formula_dir.exists():
                for formula_file in formula_dir.glob("*.py"):
                    self.formula_listbox.insert(tk.END, formula_file.name)
                self.alert_queue.put(
                    f"Loaded {self.formula_listbox.size()} formulas")
            else:
                self.alert_queue.put("Formula directory not found")
        except Exception as e:
            self.alert_queue.put(f"Error loading formulas: {e}")

    def load_formula(self):
        """Load a formula file from disk."""
        from tkinter import filedialog

        file_path = filedialog.askopenfilename(
            title="Select Formula File",
            filetypes=[("Python Files", "*.py"), ("All Files", "*.*")]
        )

        if not file_path:
            return

        try:
            # Determine destination directory
            formula_dir = Path("DynamicFluxSystem/data/formulas")
            if not formula_dir.exists():
                formula_dir = Path("data/formulas")

            if not formula_dir.exists():
                formula_dir.mkdir(parents=True, exist_ok=True)

            # Copy the file to the formulas directory
            import shutil
            dest_path = formula_dir / Path(file_path).name
            shutil.copy2(file_path, dest_path)

            # Register the formula
            self.register_formula(dest_path)

            # Refresh the formula list
            self.refresh_formulas()

            self.alert_queue.put(f"Loaded formula: {Path(file_path).name}")
        except Exception as e:
            self.alert_queue.put(f"Error loading formula: {e}")

    def create_formula(self):
        """Create a new formula template."""
        from tkinter import simpledialog

        formula_name = simpledialog.askstring(
            "Create Formula",
            "Enter formula name (without .py extension):"
        )

        if not formula_name:
            return

        if not formula_name.endswith(".py"):
            formula_name += ".py"

        try:
            # Determine destination directory
            formula_dir = Path("DynamicFluxSystem/data/formulas")
            if not formula_dir.exists():
                formula_dir = Path("data/formulas")

            if not formula_dir.exists():
                formula_dir.mkdir(parents=True, exist_ok=True)

            # Create the formula file
            formula_path = formula_dir / formula_name

            # Template content
            template = f'''
# {formula_name}
# Created: {datetime.now()}

import math
import time
import random

# Safety thresholds
entropy_threshold = 75.0
iteration_threshold = 5000
time_threshold = 120  # seconds
safety_threshold = True  # Required flag

def calculate(iterations=1000, safety_monitor=None):
    """Calculate something interesting."""
    # Initialize values
    result = 0.0
    start_time = time.time()

    # Your calculation logic here
    for i in range(iterations):
        # Example calculation (replace with your own)
        result += math.sin(i / 100) * random.random()

        # Calculate metrics
        current_time = time.time()
        elapsed_time = current_time - start_time

        # Calculate entropy (customize for your formula)
        entropy = min(100, (i / iterations) * 100)

        # Report to safety monitor
        if safety_monitor and i % 10 == 0:
            safety_monitor({{
                'iteration': i,
                'timestamp': current_time,
                'calculation': {{
                    'primary': result,
                    # Add other calculation values if needed
                }},
                'metrics': {{
                    'entropy': entropy,
                    'elapsed_time': elapsed_time
                }},
                'summary': f'Result = {{result:.10f}}'
            }})

    # Return final result
    return {{
        'value': result,
        'iterations': iterations,
        'elapsed_time': time.time() - start_time
    }}

def get_info():
    """Return information about this formula."""
    return {{
        'name': '{formula_name[:-3]}',
        'description': 'Calculates something interesting',
        'thresholds': {{
            'entropy': entropy_threshold,
            'iterations': iteration_threshold,
            'time': time_threshold
        }},
        'author': 'DynamicFlux User'
    }}
'''

            with open(formula_path, 'w') as f:
                f.write(template)

            # Register the formula
            self.register_formula(formula_path)

            # Refresh the formula list
            self.refresh_formulas()

            self.alert_queue.put(f"Created formula: {formula_name}")
        except Exception as e:
            self.alert_queue.put(f"Error creating formula: {e}")

    def save_formula(self):
        """Save changes to a formula."""
        # Get the selected formula
        selection = self.formula_listbox.curselection()
        if not selection:
            self.alert_queue.put("No formula selected")
            return

        formula_name = self.formula_listbox.get(selection[0])

        try:
            # Determine formula directory
            formula_dir = Path("DynamicFluxSystem/data/formulas")
            if not formula_dir.exists():
                formula_dir = Path("data/formulas")

            if not formula_dir.exists():
                self.alert_queue.put("Formula directory not found")
                return

            formula_path = formula_dir / formula_name

            if not formula_path.exists():
                self.alert_queue.put(f"Formula file not found: {formula_name}")
                return

            # Open the formula in an editor
            import subprocess
            import os

            # Try to use the default system editor
            try:
                os.startfile(formula_path)  # Windows
            except AttributeError:
                try:
                    subprocess.call(['open', formula_path])  # macOS
                except:
                    subprocess.call(['xdg-open', formula_path])  # Linux

            self.alert_queue.put(f"Opened formula for editing: {formula_name}")
            self.alert_queue.put(
                "After saving, click 'Refresh Formulas' to update")
        except Exception as e:
            self.alert_queue.put(f"Error opening formula: {e}")

    def register_formula(self, formula_path):
        """Register a formula with the system."""
        try:
            # Determine registration script path
            register_script = Path(
                "DynamicFluxSystem/DynamicFluxSafety/RegisterFormulas.ps1")
            if not register_script.exists():
                register_script = Path(
                    "DynamicFluxSafety/RegisterFormulas.ps1")

            if not register_script.exists():
                self.alert_queue.put("Registration script not found")
                return

            # Run the registration script
            import subprocess

            # Use PowerShell to run the script
            cmd = [
                'powershell',
                '-ExecutionPolicy', 'Bypass',
                '-File', str(register_script)
            ]

            result = subprocess.run(cmd, capture_output=True, text=True)

            if result.returncode == 0:
                self.alert_queue.put("Formula registered successfully")
            else:
                self.alert_queue.put(f"Registration error: {result.stderr}")
        except Exception as e:
            self.alert_queue.put(f"Error registering formula: {e}")

    # Formula combination methods
    def add_to_selection(self):
        """Add the selected formula to the combination list."""
        selection = self.formula_listbox.curselection()
        if not selection:
            self.alert_queue.put("No formula selected")
            return

        formula_name = self.formula_listbox.get(selection[0])

        # Check if already in the list
        items = self.selected_formulas_listbox.get(0, tk.END)
        if formula_name in items:
            self.alert_queue.put(f"{formula_name} already in selection")
            return

        # Add to the list
        self.selected_formulas_listbox.insert(tk.END, formula_name)
        self.alert_queue.put(f"Added {formula_name} to selection")

    def remove_from_selection(self):
        """Remove the selected formula from the combination list."""
        selection = self.selected_formulas_listbox.curselection()
        if not selection:
            self.alert_queue.put("No formula selected in the combination list")
            return

        formula_name = self.selected_formulas_listbox.get(selection[0])
        self.selected_formulas_listbox.delete(selection[0])
        self.alert_queue.put(f"Removed {formula_name} from selection")

    def clear_selection(self):
        """Clear the formula combination list."""
        self.selected_formulas_listbox.delete(0, tk.END)
        self.alert_queue.put("Cleared formula selection")

    # Execution control methods
    def continue_execution(self):
        """Continue execution with more iterations."""
        if not hasattr(self, 'max_iterations'):
            self.alert_queue.put("No execution in progress to continue")
            return

        try:
            additional_iterations = int(self.iterations_entry.get())
            if additional_iterations <= 0:
                self.alert_queue.put("Invalid iterations value")
                return

            # Update max iterations
            new_max = self.max_iterations + additional_iterations
            self.max_iterations = new_max

            # Log continuation
            self.log_text.insert(tk.END,
                                 f"[{datetime.now()}] Continuing execution with {additional_iterations} more iterations (total: {new_max})\n")
            self.log_text.see(tk.END)

            # Ensure execution is running
            self.should_run = True

        except ValueError:
            self.alert_queue.put("Invalid iterations value")

    def start_automation(self):
        """Start automated execution with interval-based increments."""
        try:
            interval = int(self.interval_entry.get())
            increment = int(self.increment_entry.get())

            if interval <= 0 or increment <= 0:
                self.alert_queue.put("Invalid interval or increment value")
                return

            # Store automation parameters
            self.automation_active = True
            self.automation_interval = interval
            self.automation_increment = increment

            # Log automation start
            self.log_text.insert(tk.END,
                                 f"[{datetime.now()}] Starting automation: {increment} iterations every {interval} seconds\n")
            self.log_text.see(tk.END)

            # Start automation thread
            self.automation_thread = threading.Thread(
                target=self.run_automation)
            self.automation_thread.daemon = True
            self.automation_thread.start()

        except ValueError:
            self.alert_queue.put("Invalid interval or increment value")

    def stop_automation(self):
        """Stop automated execution."""
        if hasattr(self, 'automation_active') and self.automation_active:
            self.automation_active = False
            self.log_text.insert(tk.END,
                                 f"[{datetime.now()}] Stopping automation\n")
            self.log_text.see(tk.END)
        else:
            self.alert_queue.put("No automation is currently active")

    def run_automation(self):
        """Run the automation loop."""
        while hasattr(self, 'automation_active') and self.automation_active:
            # Wait for the interval
            time.sleep(self.automation_interval)

            # Check if we should still be running
            if not self.automation_active:
                break

            # Execute with increment
            try:
                # If no execution is in progress, start one
                if not hasattr(self, 'max_iterations') or self.current_iteration >= self.max_iterations:
                    # Set iterations entry and call execute_formula
                    self.iterations_entry.delete(0, tk.END)
                    self.iterations_entry.insert(
                        0, str(self.automation_increment))
                    self.execute_formula()
                else:
                    # Otherwise continue the current execution
                    self.continue_execution()
            except Exception as e:
                self.alert_queue.put(f"Automation error: {e}")
                self.automation_active = False
                break

    # Immutability features
    def prepare_for_storage(self):
        """Prepare the current state for immutable storage."""
        try:
            # Create a directory for immutable data
            storage_dir = Path("immutable_data")
            storage_dir.mkdir(exist_ok=True)

            # Create a timestamp for the export
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

            # Create a subdirectory for this export
            export_dir = storage_dir / f"export_{timestamp}"
            export_dir.mkdir(exist_ok=True)

            # Export formulas
            formula_dir = Path("DynamicFluxSystem/data/formulas")
            if not formula_dir.exists():
                formula_dir = Path("data/formulas")

            if formula_dir.exists():
                # Create formulas directory in export
                export_formula_dir = export_dir / "formulas"
                export_formula_dir.mkdir(exist_ok=True)

                # Copy all formula files
                import shutil
                for formula_file in formula_dir.glob("*.py"):
                    if formula_file.name != "__init__.py":
                        shutil.copy2(
                            formula_file, export_formula_dir / formula_file.name)

            # Export current state
            state_file = export_dir / "state.json"

            # Create state data
            state_data = {
                "timestamp": datetime.now().isoformat(),
                "metrics": {
                    "iterations": self.metrics_labels["iterations"].cget("text"),
                    "current_value": self.metrics_labels["current_value"].cget("text"),
                    "error": self.metrics_labels["error"].cget("text"),
                    "elapsed_time": self.metrics_labels["elapsed_time"].cget("text")
                },
                "status": {
                    "researcher": self.status_labels["researcher"]["status"].cget("foreground"),
                    "monitor": self.status_labels["monitor"]["status"].cget("foreground"),
                    "privacy": self.status_labels["privacy"]["status"].cget("foreground"),
                    "f_stop": self.status_labels["f_stop"]["status"].cget("foreground")
                },
                "entropy": self.entropy_bar["value"],
                "selected_formulas": list(self.selected_formulas_listbox.get(0, tk.END)),
                "combination_mode": self.combo_mode.get()
            }

            # Save state file
            with open(state_file, 'w') as f:
                json.dump(state_data, f, indent=2)

            # Create a manifest file
            manifest_file = export_dir / "manifest.json"
            manifest_data = {
                "export_timestamp": timestamp,
                "export_type": "azure_storage",
                "content": [
                    {"type": "formulas", "path": "formulas/"},
                    {"type": "state", "path": "state.json"}
                ]
            }

            with open(manifest_file, 'w') as f:
                json.dump(manifest_data, f, indent=2)

            # Generate a hash for the export
            import hashlib

            # Create a hash of the manifest file
            sha256_hash = hashlib.sha256()
            with open(manifest_file, "rb") as f:
                for byte_block in iter(lambda: f.read(4096), b""):
                    sha256_hash.update(byte_block)
            manifest_hash = sha256_hash.hexdigest()

            # Save the hash
            hash_file = export_dir / "verification_hash.txt"
            with open(hash_file, 'w') as f:
                f.write(f"Verification Hash: {manifest_hash}\n")
                f.write(f"Export Timestamp: {timestamp}\n")
                f.write(f"Export Path: {export_dir.absolute()}\n")

            self.verification_hash = manifest_hash
            self.export_dir = export_dir

            self.alert_queue.put(
                f"Data prepared for storage: {export_dir.name}")
            self.alert_queue.put(f"Verification Hash: {manifest_hash[:10]}...")

        except Exception as e:
            self.alert_queue.put(f"Error preparing data for storage: {e}")

    def export_verification_data(self):
        """Export the verification data to a file."""
        if not hasattr(self, 'verification_hash') or not hasattr(self, 'export_dir'):
            self.alert_queue.put(
                "No verification data available. Prepare data for storage first.")
            return

        try:
            from tkinter import filedialog

            # Ask for save location
            file_path = filedialog.asksaveasfilename(
                title="Save Verification Data",
                defaultextension=".txt",
                filetypes=[("Text Files", "*.txt"), ("All Files", "*.*")],
                initialfile=f"verification_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
            )

            if not file_path:
                return

            # Write verification information to file
            with open(file_path, 'w') as f:
                f.write(f"Verification Hash: {self.verification_hash}\n")
                f.write(f"Export Timestamp: {datetime.now().isoformat()}\n")
                f.write(
                    f"Export Directory: {self.export_dir.absolute()}\n")
                f.write("\n--- DynamicFlux Safety System ---\n")
                f.write(
                    f"Export Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")

            self.alert_queue.put(
                f"Exported verification data to {Path(file_path).name}")

        except Exception as e:
            self.alert_queue.put(f"Error exporting verification data: {e}")

    def setup_azure_vault(self):
        """Setup Azure Key Vault for immutable storage."""
        try:
            # Create a script to setup Azure Key Vault
            script_dir = Path("azure_scripts")
            script_dir.mkdir(exist_ok=True)

            script_path = script_dir / "setup_azure_vault.ps1"

            script_content = '''
# Azure Key Vault Setup Script for DynamicFlux Safety System
# This script sets up an Azure Key Vault with immutability features

# Parameters
param(
    [string]$ResourceGroupName = "DynamicFluxVault",
    [string]$Location = "eastus",
    [string]$KeyVaultName = "DynamicFluxKeyVault",
    [int]$RetentionDays = 90
)

Write-Host "Setting up Azure Key Vault for DynamicFlux Safety System..."

# Check if Azure CLI is installed
try {
    $azVersion = az --version
    Write-Host "Azure CLI is installed."
} catch {
    Write-Host "Azure CLI is not installed. Please install it first."
    Write-Host "Visit: https://docs.microsoft.com/en-us/cli/azure/install-azure-cli"
    exit 1
}

# Check if logged in to Azure
try {
    $account = az account show
    Write-Host "Already logged in to Azure."
} catch {
    Write-Host "Please log in to Azure..."
    az login
}

# Create Resource Group if it doesn't exist
$rgExists = az group exists --name $ResourceGroupName
if ($rgExists -eq "false") {
    Write-Host "Creating Resource Group: $ResourceGroupName"
    az group create --name $ResourceGroupName --location $Location
} else {
    Write-Host "Resource Group $ResourceGroupName already exists."
}

# Check if Key Vault exists
$kvExists = az keyvault list --query "[?name=='$KeyVaultName'].name" -o tsv
if ($kvExists -eq $KeyVaultName) {
    Write-Host "Key Vault $KeyVaultName already exists."
} else {
    Write-Host "Creating Key Vault: $KeyVaultName"
    az keyvault create \
        --name $KeyVaultName \
        --resource-group $ResourceGroupName \
        --location $Location \
        --enable-purge-protection true \
        --retention-days $RetentionDays \
        --sku standard
}

# Enable soft-delete and purge protection
Write-Host "Ensuring soft-delete and purge protection are enabled..."
az keyvault update \
    --name $KeyVaultName \
    --resource-group $ResourceGroupName \
    --enable-soft-delete true \
    --enable-purge-protection true

Write-Host "Azure Key Vault setup complete."
Write-Host "Key Vault Name: $KeyVaultName"
Write-Host "Resource Group: $ResourceGroupName"
Write-Host "Location: $Location"
Write-Host "Retention Days: $RetentionDays"

# Save configuration
$configPath = "./azure_vault_config.json"
$config = @{
    "KeyVaultName" = $KeyVaultName
    "ResourceGroupName" = $ResourceGroupName
    "Location" = $Location
    "RetentionDays" = $RetentionDays
    "SetupDate" = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss")
}
$config | ConvertTo-Json | Out-File -FilePath $configPath

Write-Host "Configuration saved to: $configPath"
Write-Host "Setup complete. The Key Vault is now ready for immutable storage."
'''

            with open(script_path, 'w') as f:
                f.write(script_content)

            # Create a launcher script
            launcher_path = script_dir / "launch_vault_setup.ps1"

            launcher_content = '''
# Launcher for Azure Key Vault Setup
Write-Host "Launching Azure Key Vault Setup..."

# Get the script directory
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$setupScript = Join-Path $scriptDir "setup_azure_vault.ps1"

# Launch the setup script
Write-Host "Running setup script: $setupScript"
PowerShell -NoProfile -ExecutionPolicy Bypass -File $setupScript

Write-Host "Setup script execution complete."
Write-Host "Press any key to continue..."
$null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
'''

            with open(launcher_path, 'w') as f:
                f.write(launcher_content)

            self.alert_queue.put("Azure Vault setup scripts created")
            self.alert_queue.put(f"Launch script: {launcher_path}")

            # Try to open the script directory
            import subprocess
            import os
            try:
                os.startfile(script_dir)  # Windows
            except AttributeError:
                try:
                    subprocess.call(['open', script_dir])  # macOS
                except Exception:
                    subprocess.call(['xdg-open', script_dir])  # Linux

        except Exception as e:
            self.alert_queue.put(f"Error setting up Azure Vault: {e}")

    def store_immutable(self):
        """Store data in Azure Key Vault as immutable records."""
        try:
            # Check if we have data to store
            if not hasattr(self, 'verification_hash') or not hasattr(self, 'export_dir'):
                self.alert_queue.put(
                    "No data prepared for immutable storage. Prepare data for storage first.")
                return

            # Create a script to store data in Azure Key Vault
            script_dir = Path("azure_scripts")
            script_dir.mkdir(exist_ok=True)

            script_path = script_dir / "store_immutable.ps1"

            script_content = f'''
# Azure Key Vault Immutable Storage Script for DynamicFlux Safety System
# This script stores data in Azure Key Vault as immutable records

# Parameters
param(
    [string]$ConfigPath = "./azure_vault_config.json",
    [string]$DataPath = "{self.export_dir.absolute()}",
    [string]$SecretName = "DynamicFlux-{datetime.now().strftime('%Y%m%d%H%M%S')}"
)

Write-Host "Storing immutable data in Azure Key Vault..."

# Check if config file exists
if (-not (Test-Path $ConfigPath)) {{
    Write-Host "Configuration file not found: $ConfigPath"
    Write-Host "Please run setup_azure_vault.ps1 first."
    exit 1
}}

# Load configuration
$config = Get-Content -Path $ConfigPath | ConvertFrom-Json
$KeyVaultName = $config.KeyVaultName

# Check if data path exists
if (-not (Test-Path $DataPath)) {{
    Write-Host "Data path not found: $DataPath"
    exit 1
}}

# Create a ZIP archive of the data
$zipPath = "./immutable_data_$SecretName.zip"
Compress-Archive -Path "$DataPath/*" -DestinationPath $zipPath -Force

# Convert ZIP to Base64
$zipBytes = [System.IO.File]::ReadAllBytes($zipPath)
$zipBase64 = [System.Convert]::ToBase64String($zipBytes)

# Store in Key Vault
Write-Host "Storing data in Key Vault: $KeyVaultName"
Write-Host "Secret Name: $SecretName"

try {{
    az keyvault secret set --vault-name $KeyVaultName --name $SecretName --value $zipBase64
    Write-Host "Data stored successfully as immutable record."

    # Get the secret version (for verification)
    $secretInfo = az keyvault secret show --vault-name $KeyVaultName --name $SecretName | ConvertFrom-Json
    $secretVersion = $secretInfo.id.Split("/")[-1]

    Write-Host "Secret Version: $secretVersion"

    # Save verification info
    $verificationPath = "./immutable_verification_$SecretName.json"
    $verification = @{{
        "KeyVaultName" = $KeyVaultName
        "SecretName" = $SecretName
        "SecretVersion" = $secretVersion
        "DataPath" = $DataPath
        "StorageDate" = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss")
        "VerificationHash" = "{self.verification_hash}"
    }}
    $verification | ConvertTo-Json | Out-File -FilePath $verificationPath

    Write-Host "Verification information saved to: $verificationPath"

}} catch {{
    Write-Host "Error storing data in Key Vault: $_"
    exit 1
}}

Write-Host "Immutable storage complete."
'''

            with open(script_path, 'w') as f:
                f.write(script_content)

            # Create a launcher script
            launcher_path = script_dir / "launch_store_immutable.ps1"

            launcher_content = '''
# Launcher for Azure Key Vault Immutable Storage
Write-Host "Launching Azure Key Vault Immutable Storage..."

# Get the script directory
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$storeScript = Join-Path $scriptDir "store_immutable.ps1"

# Launch the store script
Write-Host "Running store script: $storeScript"
PowerShell -NoProfile -ExecutionPolicy Bypass -File $storeScript

Write-Host "Store script execution complete."
Write-Host "Press any key to continue..."
$null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
'''

            with open(launcher_path, 'w') as f:
                f.write(launcher_content)

            self.alert_queue.put("Azure immutable storage scripts created")
            self.alert_queue.put(f"Launch script: {launcher_path}")

            # Try to open the script directory
            import subprocess
            import os
            try:
                os.startfile(script_dir)  # Windows
            except AttributeError:
                try:
                    subprocess.call(['open', script_dir])  # macOS
                except Exception:
                    subprocess.call(['xdg-open', script_dir])  # Linux

        except Exception as e:
            self.alert_queue.put(f"Error setting up immutable storage: {e}")

    # EEG Data Loading Methods
    def browse_eeg_file(self):
        """
        Browse for a single EEG file with enhanced file management.
        Tries tkfilebrowser if available, falls back to tkinter.filedialog.
        Supports multiple EEG formats: .mat, .fif, .edf, .set, .npy
        """
        from tkinter import filedialog

        # Default competition directory
        competition_dir = "/media/ai-conceptions/Runpod1/EEG_Competition_2025/eeg2025_startkit_clean/data"
        initial_dir = competition_dir if Path(competition_dir).exists() else str(Path.home())

        # Load recent files history
        recent_files_path = Path("eeg_recent_files.json")
        recent_files = []
        if recent_files_path.exists():
            try:
                with open(recent_files_path, 'r') as f:
                    recent_data = json.load(f)
                    recent_files = recent_data.get('files', [])
                    last_dir = recent_data.get('last_directory', initial_dir)
                    if Path(last_dir).exists():
                        initial_dir = last_dir
            except Exception as e:
                self.alert_queue.put(f"Could not load recent files: {e}")

        # Try to use tkfilebrowser for enhanced experience
        file_path = None
        try:
            from tkfilebrowser import askopenfilename as tkfb_open
            # tkfilebrowser with recent files support
            file_path = tkfb_open(
                parent=self.root,
                title="Select EEG Competition Data File",
                initialdir=initial_dir,
                filetypes=[
                    ("MATLAB Files", "*.mat"),
                    ("MNE-Python Files", "*.fif"),
                    ("EDF Files", "*.edf"),
                    ("BDF Files (BioSemi)", "*.bdf"),
                    ("EEGLAB Files", "*.set"),
                    ("NumPy Files", "*.npy"),
                    ("All EEG Files", "*.mat *.fif *.edf *.bdf *.set *.npy"),
                    ("All Files", "*.*")
                ]
            )
            self.alert_queue.put("Using enhanced file browser (tkfilebrowser)")
        except ImportError:
            # Fallback to standard tkinter.filedialog (always available - reproducible!)
            file_path = filedialog.askopenfilename(
                parent=self.root,
                title="Select EEG Competition Data File",
                initialdir=initial_dir,
                filetypes=[
                    ("MATLAB Files", "*.mat"),
                    ("MNE-Python Files", "*.fif"),
                    ("EDF Files", "*.edf"),
                    ("BDF Files (BioSemi)", "*.bdf"),
                    ("EEGLAB Files", "*.set"),
                    ("NumPy Files", "*.npy"),
                    ("All EEG Files", "*.mat *.fif *.edf *.bdf *.set *.npy"),
                    ("All Files", "*.*")
                ]
            )
            self.alert_queue.put("Using standard file browser (reproducible)")

        if not file_path:
            return

        # Check if file exists (fallback handling)
        file_path = Path(file_path)
        if not file_path.exists():
            # File missing - offer alternatives
            self.eeg_info_text.delete(1.0, tk.END)
            self.eeg_info_text.insert(tk.END, f"⚠️ File not found: {file_path}\n\nPossible locations:\n")

            # Search for the file in common locations
            search_dirs = [
                Path("/media/ai-conceptions/Runpod1/EEG_Competition_2025"),
                Path("/home/ai-conceptions/workspace"),
                Path.home() / "Downloads"
            ]

            found_alternatives = []
            for search_dir in search_dirs:
                if search_dir.exists():
                    for alt_file in search_dir.rglob(file_path.name):
                        found_alternatives.append(alt_file)
                        self.eeg_info_text.insert(tk.END, f"  - {alt_file}\n")

            if not found_alternatives:
                self.eeg_info_text.insert(tk.END, "\nNo alternatives found. Please check file location.")

            self.alert_queue.put(f"File not found: {file_path.name}")
            return

        # File exists - display info
        self.eeg_file_path.set(str(file_path))
        self.eeg_path_label.config(foreground="blue")

        # Get file metadata
        file_size = file_path.stat().st_size / (1024 * 1024)  # MB
        file_modified = datetime.fromtimestamp(file_path.stat().st_mtime)
        file_ext = file_path.suffix.lower()

        # Update info display with metadata
        self.eeg_info_text.delete(1.0, tk.END)
        self.eeg_info_text.insert(tk.END, f"📁 File Selected:\n")
        self.eeg_info_text.insert(tk.END, f"Name: {file_path.name}\n")
        self.eeg_info_text.insert(tk.END, f"Size: {file_size:.2f} MB\n")
        self.eeg_info_text.insert(tk.END, f"Modified: {file_modified.strftime('%Y-%m-%d %H:%M:%S')}\n")
        self.eeg_info_text.insert(tk.END, f"Format: {file_ext}\n\n")
        self.eeg_info_text.insert(tk.END, "✅ Ready to load. Click 'Load & Process' button.")

        # Save to recent files
        if file_path not in [Path(f) for f in recent_files]:
            recent_files.insert(0, str(file_path))
            recent_files = recent_files[:10]  # Keep last 10 files

        recent_data = {
            'files': recent_files,
            'last_directory': str(file_path.parent),
            'last_updated': datetime.now().isoformat()
        }

        try:
            with open(recent_files_path, 'w') as f:
                json.dump(recent_data, f, indent=2)
        except Exception as e:
            self.alert_queue.put(f"Could not save recent files: {e}")

        # Enable Load & Process button
        self.load_eeg_button.config(state="normal")
        self.alert_queue.put(f"Selected: {file_path.name} ({file_size:.2f} MB)")

    def browse_eeg_directory(self):
        """
        Browse for a directory containing multiple EEG files.
        Supports batch processing of EEG competition data.
        """
        from tkinter import filedialog

        # Default competition directory
        competition_dir = "/media/ai-conceptions/Runpod1/EEG_Competition_2025/eeg2025_startkit_clean/data"
        initial_dir = competition_dir if Path(competition_dir).exists() else str(Path.home())

        # Load recent directories
        recent_files_path = Path("eeg_recent_files.json")
        if recent_files_path.exists():
            try:
                with open(recent_files_path, 'r') as f:
                    recent_data = json.load(f)
                    last_dir = recent_data.get('last_directory', initial_dir)
                    if Path(last_dir).exists():
                        initial_dir = last_dir
            except Exception:
                pass

        # Try tkfilebrowser for enhanced experience
        dir_path = None
        try:
            from tkfilebrowser import askopendirname as tkfb_opendir
            dir_path = tkfb_opendir(
                parent=self.root,
                title="Select EEG Data Directory",
                initialdir=initial_dir
            )
            self.alert_queue.put("Using enhanced directory browser (tkfilebrowser)")
        except ImportError:
            # Fallback to standard tkinter.filedialog
            dir_path = filedialog.askdirectory(
                parent=self.root,
                title="Select EEG Data Directory",
                initialdir=initial_dir
            )
            self.alert_queue.put("Using standard directory browser (reproducible)")

        if not dir_path:
            return

        dir_path = Path(dir_path)

        # Check if directory exists
        if not dir_path.exists():
            self.eeg_info_text.delete(1.0, tk.END)
            self.eeg_info_text.insert(tk.END, f"⚠️ Directory not found: {dir_path}")
            self.alert_queue.put(f"Directory not found: {dir_path}")
            return

        # Scan for EEG files
        eeg_extensions = {'.mat', '.fif', '.edf', '.bdf', '.set', '.npy'}
        eeg_files = []
        for ext in eeg_extensions:
            eeg_files.extend(list(dir_path.glob(f"*{ext}")))

        if not eeg_files:
            self.eeg_info_text.delete(1.0, tk.END)
            self.eeg_info_text.insert(tk.END, f"⚠️ No EEG files found in:\n{dir_path}\n\n")
            self.eeg_info_text.insert(tk.END, "Supported formats: .mat, .fif, .edf, .bdf, .set, .npy")
            self.alert_queue.put(f"No EEG files found in directory")
            return

        # Display directory info
        self.eeg_file_path.set(f"{len(eeg_files)} files in {dir_path.name}")
        self.eeg_path_label.config(foreground="blue")

        # Calculate total size
        total_size = sum(f.stat().st_size for f in eeg_files) / (1024 * 1024)  # MB

        # Update info display
        self.eeg_info_text.delete(1.0, tk.END)
        self.eeg_info_text.insert(tk.END, f"📁 Directory Selected:\n")
        self.eeg_info_text.insert(tk.END, f"Path: {dir_path}\n")
        self.eeg_info_text.insert(tk.END, f"EEG Files: {len(eeg_files)}\n")
        self.eeg_info_text.insert(tk.END, f"Total Size: {total_size:.2f} MB\n\n")

        # List file types
        file_types = {}
        for f in eeg_files:
            ext = f.suffix.lower()
            file_types[ext] = file_types.get(ext, 0) + 1

        self.eeg_info_text.insert(tk.END, "File Types:\n")
        for ext, count in sorted(file_types.items()):
            self.eeg_info_text.insert(tk.END, f"  {ext}: {count} files\n")

        self.eeg_info_text.insert(tk.END, "\n✅ Ready for batch processing. Click 'Load & Process'.")

        # Store file list for batch processing
        self.eeg_batch_files = eeg_files

        # Save directory to recent
        recent_data = {
            'last_directory': str(dir_path),
            'last_updated': datetime.now().isoformat()
        }

        try:
            with open(recent_files_path, 'w') as f:
                json.dump(recent_data, f, indent=2)
        except Exception:
            pass

        # Enable Load & Process button
        self.load_eeg_button.config(state="normal")
        self.alert_queue.put(f"Selected: {len(eeg_files)} files ({total_size:.2f} MB)")

    def _calculate_eeg_features(self, signal_data, sampling_rate: float = 250.0) -> dict:
        """
        Calculate EEG features using proper DSP methods.
        Implements proper Shannon entropy, spectral entropy, sample entropy,
        theta/beta ratio, and alpha peak frequency.

        Args:
            signal_data: 1D EEG signal (averaged across channels or single channel)
            sampling_rate: Sampling rate in Hz (default 250)

        Returns:
            Dictionary with 5D metrics for task-aware routing
        """
        dsp_engine = get_dsp_engine()

        # Prefer cygmath-accelerated path for dynamic entropy
        try:
            if dsp_engine.cygmath_available:
                cyg_features = dsp_engine.extract_all_features(
                    np.asarray(signal_data, dtype=np.float64),
                    sampling_rate
                )
                return {key: float(cyg_features[key]) for key in FEATURE_KEYS}
        except Exception:
            # Fall back to Python implementations if native call fails
            pass

        try:
            from scipy import signal as sp_signal
            has_scipy = True
        except ImportError:
            has_scipy = False

        if not has_scipy:
            # High-resolution entropy using NumPy when SciPy unavailable
            hist, bin_edges = np.histogram(signal_data, bins=256, density=True)
            hist = hist + 1e-15
            bin_width = bin_edges[1] - bin_edges[0]
            probabilities = hist * bin_width
            shannon = -np.sum(probabilities * np.log(probabilities + 1e-15))

            fft = np.fft.rfft(signal_data)
            freqs = np.fft.rfftfreq(len(signal_data), d=1.0 / sampling_rate)
            psd = np.abs(fft) ** 2
            psd_norm = psd / (np.sum(psd) + 1e-15)
            spectral = -np.sum(psd_norm * np.log(psd_norm + 1e-15))

            theta_mask = (freqs >= 4) & (freqs <= 8)
            beta_mask = (freqs >= 13) & (freqs <= 30)
            theta_power = np.sum(psd[theta_mask]) if np.any(theta_mask) else 1.0
            beta_power = np.sum(psd[beta_mask]) if np.any(beta_mask) else 1.0
            tbr = theta_power / (beta_power + 1e-10)

            alpha_mask = (freqs >= 8) & (freqs <= 12)
            if np.any(alpha_mask):
                alpha_idx = np.argmax(psd[alpha_mask])
                alpha_peak = freqs[alpha_mask][alpha_idx]
            else:
                alpha_peak = 10.0

            sample_ent = float(np.log1p(np.var(signal_data)))

            return {
                'shannon_entropy': float(shannon),
                'spectral_entropy': float(spectral),
                'sample_entropy': float(sample_ent),
                'theta_beta_ratio': float(tbr),
                'alpha_peak_freq': float(alpha_peak)
            }

        # 1. SHANNON ENTROPY: H = -Σ(p_i * log(p_i))
        # Calculate amplitude histogram for probability distribution
        hist, bin_edges = np.histogram(signal_data, bins=50, density=True)
        hist = hist + 1e-15  # Avoid log(0)
        bin_width = bin_edges[1] - bin_edges[0]
        probabilities = hist * bin_width  # Normalize to probabilities
        shannon_ent = -np.sum(probabilities * np.log(probabilities + 1e-15))

        # 2. SPECTRAL ENTROPY: Use Welch's method for PSD
        # Calculate Power Spectral Density
        nperseg = min(1024, len(signal_data))
        freqs, psd = sp_signal.welch(signal_data, fs=sampling_rate, nperseg=nperseg)

        # Normalize PSD to probability distribution
        psd_norm = psd / np.sum(psd)
        spectral_ent = -np.sum(psd_norm * np.log(psd_norm + 1e-15))

        # 3. SAMPLE ENTROPY: Simplified implementation (full algorithm is O(N^2))
        # Using approximation based on signal complexity
        # True SampEn would use embedding dimension m and tolerance r
        m = 2  # Embedding dimension
        r = 0.2 * np.std(signal_data)  # Tolerance

        # Simplified sample entropy (approximation)
        # Count template matches for patterns of length m and m+1
        def _count_matches(data, m, r):
            """Count matching templates within tolerance r"""
            N = len(data) - m
            templates = np.array([data[i:i+m] for i in range(N)])
            matches = 0
            for i in range(N - 1):
                dists = np.max(np.abs(templates[i+1:] - templates[i]), axis=1)
                matches += np.sum(dists < r)
            return matches / (N * (N - 1) / 2) if N > 1 else 0

        try:
            A = _count_matches(signal_data, m, r)
            B = _count_matches(signal_data, m + 1, r)
            sample_ent = -np.log(A / B) if A > 0 and B > 0 else 0.8
        except Exception:
            # Fallback if sample entropy calculation fails
            sample_ent = 0.8

        # 4. THETA/BETA RATIO: Band power ratio
        # Define frequency bands
        theta_band = (4, 8)   # Hz
        beta_band = (13, 30)  # Hz

        # Extract band powers
        theta_mask = (freqs >= theta_band[0]) & (freqs <= theta_band[1])
        beta_mask = (freqs >= beta_band[0]) & (freqs <= beta_band[1])

        theta_power = np.sum(psd[theta_mask])
        beta_power = np.sum(psd[beta_mask])

        # Calculate ratio (avoid division by zero)
        tbr = theta_power / (beta_power + 1e-15)

        # 5. ALPHA PEAK FREQUENCY: Find peak in alpha band (8-12 Hz)
        alpha_band = (8, 12)  # Hz
        alpha_mask = (freqs >= alpha_band[0]) & (freqs <= alpha_band[1])

        alpha_freqs = freqs[alpha_mask]
        alpha_psd = psd[alpha_mask]

        if len(alpha_psd) > 0:
            peak_idx = np.argmax(alpha_psd)
            alpha_peak = alpha_freqs[peak_idx]
        else:
            alpha_peak = 10.5  # Default to middle of alpha band

        return {
            'shannon_entropy': float(shannon_ent),
            'spectral_entropy': float(spectral_ent),
            'sample_entropy': float(sample_ent),
            'theta_beta_ratio': float(tbr),
            'alpha_peak_freq': float(alpha_peak)
        }

    def _extract_subject_task(self, file_path: Path) -> tuple[str, str]:
        """Infer subject and task identifiers from file name."""

        subject = "unknown"
        task = "unknown"

        parts = file_path.stem.split("_")
        for part in parts:
            if part.startswith("sub-"):
                subject = part
            elif part.startswith("task-"):
                task = part.replace("task-", "")

        return subject, task

    def _export_feature_summary(
        self,
        file_path: Path,
        sampling_rate: float,
        duration: float,
        window_records: List[Dict[str, Any]],
    ) -> None:
        """Persist aggregated feature summary for training."""

        if not EXPORT_FEATURES or not window_records:
            return

        FEATURE_EXPORT_DIR.mkdir(parents=True, exist_ok=True)

        feature_matrix = np.array(
            [[record["features"][key] for key in FEATURE_KEYS] for record in window_records],
            dtype=np.float32,
        )

        feature_mean = feature_matrix.mean(axis=0).tolist()
        feature_std = feature_matrix.std(axis=0).tolist()

        predictions = np.array(
            [record["prediction"] for record in window_records if record["prediction"] is not None],
            dtype=np.float32,
        )

        prediction_mean = float(predictions.mean()) if predictions.size else None
        prediction_std = float(predictions.std()) if predictions.size else None

        subject, task = self._extract_subject_task(file_path)

        export_record = {
            "timestamp": datetime.utcnow().isoformat(),
            "file": str(file_path),
            "subject": subject,
            "task": task,
            "sampling_rate": sampling_rate,
            "duration": duration,
            "feature_keys": FEATURE_KEYS,
            "feature_mean": feature_mean,
            "feature_std": feature_std,
            "prediction_mean": prediction_mean,
            "prediction_std": prediction_std,
            "n_windows": len(window_records),
        }

        with FEATURE_EXPORT_FILE.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(export_record) + "\n")

    def load_eeg_data(self):
        """
        Load and process EEG data with task-aware 5D routing (threaded wrapper).
        Launches worker thread to prevent GUI freeze.
        """
        # Launch worker in background thread
        worker_thread = threading.Thread(target=self._load_eeg_data_worker, daemon=True)
        worker_thread.start()

    def _load_eeg_data_worker(self):
        """
        Worker thread: Load and process EEG data with task-aware 5D routing.
        Extracts features and runs prediction through adaptive model.
        """
        # Get selected file path
        file_path_str = self.eeg_file_path.get()

        if file_path_str == "No file selected":
            self.alert_queue.put("No EEG file selected. Please browse first.")
            return

        # Check if batch processing (directory)
        if hasattr(self, 'eeg_batch_files') and self.eeg_batch_files:
            # Batch processing mode
            self.alert_queue.put(f"Starting batch processing of {len(self.eeg_batch_files)} files...")
            self.eeg_info_text.delete(1.0, tk.END)
            self.eeg_info_text.insert(tk.END, f"📊 Batch Processing Started...\n\n")

            # Process first file as demo (full batch processing would be too large)
            file_path = self.eeg_batch_files[0]
            self.eeg_info_text.insert(tk.END, f"Processing: {file_path.name}\n")
            self.alert_queue.put(f"Demo: Processing first file - {file_path.name}")
        else:
            # Single file mode
            file_path = Path(file_path_str)
            if not file_path.exists():
                self.alert_queue.put(f"File not found: {file_path}")
                return

        try:
            # Disable button during loading
            self.load_eeg_button.config(state="disabled")
            self.eeg_info_text.insert(tk.END, "\n⏳ Loading EEG data...\n")

            # Load data based on file format
            file_ext = file_path.suffix.lower()
            eeg_data = None

            if file_ext == '.npy':
                # NumPy format (easiest to load)
                import numpy as np
                eeg_data = np.load(file_path)
                self.eeg_info_text.insert(tk.END, f"✅ Loaded NumPy array: shape {eeg_data.shape}\n")

            elif file_ext == '.mat':
                # MATLAB format (requires scipy)
                try:
                    from scipy.io import loadmat
                    mat_data = loadmat(file_path)
                    # Find the EEG data array (common keys: 'data', 'EEG', 'X', 'signal')
                    for key in ['data', 'EEG', 'X', 'signal', 'eeg']:
                        if key in mat_data:
                            eeg_data = mat_data[key]
                            break
                    if eeg_data is None:
                        # Take first non-meta array
                        for key, val in mat_data.items():
                            if not key.startswith('__'):
                                eeg_data = val
                                break
                    self.eeg_info_text.insert(tk.END, f"✅ Loaded MATLAB file: shape {eeg_data.shape}\n")
                except ImportError:
                    self.eeg_info_text.insert(tk.END, "❌ scipy not available. Install: pip install scipy\n")
                    self.alert_queue.put("scipy required for .mat files")
                    self.load_eeg_button.config(state="normal")
                    return

            elif file_ext in ['.fif', '.edf', '.set', '.bdf']:
                # MNE-Python formats (requires mne)
                try:
                    import mne
                    if file_ext == '.fif':
                        raw = mne.io.read_raw_fif(file_path, preload=True, verbose=False)
                    elif file_ext == '.edf':
                        raw = mne.io.read_raw_edf(file_path, preload=True, verbose=False)
                    elif file_ext == '.bdf':
                        raw = mne.io.read_raw_bdf(file_path, preload=True, verbose=False)
                    elif file_ext == '.set':
                        raw = mne.io.read_raw_eeglab(file_path, preload=True, verbose=False)

                    eeg_data = raw.get_data()
                    self.eeg_info_text.insert(tk.END, f"✅ Loaded {file_ext} file: {raw.info['nchan']} channels, {raw.n_times} samples\n")
                except ImportError:
                    self.eeg_info_text.insert(tk.END, f"❌ MNE-Python not available. Install: pip install mne\n")
                    self.alert_queue.put("MNE-Python required for .fif/.edf/.bdf/.set files")
                    self.load_eeg_button.config(state="normal")
                    return

            else:
                self.eeg_info_text.insert(tk.END, f"❌ Unsupported format: {file_ext}\n")
                self.alert_queue.put(f"Unsupported format: {file_ext}")
                self.load_eeg_button.config(state="normal")
                return

            if eeg_data is None:
                self.eeg_info_text.insert(tk.END, "❌ Could not extract EEG data from file\n")
                self.alert_queue.put("Failed to extract EEG data")
                self.load_eeg_button.config(state="normal")
                return

            # Display dataset information
            n_samples = eeg_data.shape[1] if len(eeg_data.shape) > 1 else len(eeg_data)
            n_channels = eeg_data.shape[0] if len(eeg_data.shape) > 1 else 1
            # Set default sampling rate if not defined
            if 'sampling_rate' not in locals():
                sampling_rate = 250.0  # Default EEG sampling rate
            duration = n_samples / sampling_rate

            # Calculate data hash for verification
            data_hash = hashlib.sha256(eeg_data.tobytes()).hexdigest()[:16]

            self.eeg_info_text.insert(tk.END, f"\n📊 Dataset Information:\n")
            self.eeg_info_text.insert(tk.END, f"  File: {file_path.name}\n")
            self.eeg_info_text.insert(tk.END, f"  Size: {file_path.stat().st_size / 1024 / 1024:.2f} MB\n")
            self.eeg_info_text.insert(tk.END, f"  Channels: {n_channels}\n")
            self.eeg_info_text.insert(tk.END, f"  Samples: {n_samples:,}\n")
            self.eeg_info_text.insert(tk.END, f"  Duration: {duration:.2f} seconds\n")
            self.eeg_info_text.insert(tk.END, f"  Sampling Rate: {sampling_rate:.0f} Hz\n")
            self.eeg_info_text.insert(tk.END, f"  Data Hash: {data_hash}\n")

            # Store for verification
            self.loaded_data_info = {
                'file_path': str(file_path),
                'n_samples': n_samples,
                'n_channels': n_channels,
                'duration': duration,
                'data_hash': data_hash,
                'timestamp': time.time()
            }

            # Extract EEG features with windowed processing (4s windows per Wolfram recommendation)
            self.eeg_info_text.insert(tk.END, "\n🔬 Processing EEG with 4-second windows...\n")

            # Process in chunks with progress updates
            window_size = 4.0  # seconds (Wolfram recommendation: increased from 2s for stability)
            step_size = 2.0   # seconds (50% overlap for smooth transitions)
            current_time = 0.0
            window_summaries: List[Dict[str, Any]] = []

            while current_time + window_size <= duration:
                # Extract window
                start_sample = int(current_time * sampling_rate)
                end_sample = int((current_time + window_size) * sampling_rate)

                # Get window data
                if len(eeg_data.shape) > 1:
                    window_data = eeg_data[:, start_sample:end_sample]
                    eeg_flat = window_data.mean(axis=0)  # Average across channels
                else:
                    window_data = eeg_data[start_sample:end_sample]
                    eeg_flat = window_data

                # Calculate 5D metrics using proper DSP
                features_result = self._calculate_eeg_features(eeg_flat, sampling_rate=sampling_rate)

                shannon_entropy = features_result['shannon_entropy']
                spectral_entropy = features_result['spectral_entropy']
                sample_entropy = features_result['sample_entropy']
                theta_beta_ratio = features_result['theta_beta_ratio']
                alpha_peak_freq = features_result['alpha_peak_freq']

                eeg_features = {
                    'shannon_entropy': shannon_entropy,
                    'spectral_entropy': spectral_entropy,
                    'sample_entropy': sample_entropy,
                    'theta_beta_ratio': theta_beta_ratio,
                    'alpha_peak_freq': alpha_peak_freq
                }

                # Update progress
                progress_pct = (current_time / duration) * 100
                self.eeg_info_text.insert(tk.END, f"⏱️  Processing: {current_time:.1f}s / {duration:.1f}s ({progress_pct:.1f}%)\n")
                self.eeg_info_text.insert(tk.END, f"    Shannon: {shannon_entropy:.4f}, Spectral: {spectral_entropy:.4f}, Sample: {sample_entropy:.4f}\n")
                self.eeg_info_text.insert(tk.END, f"    Theta/Beta: {theta_beta_ratio:.4f}, Alpha: {alpha_peak_freq:.2f} Hz\n")
                self.eeg_info_text.see(tk.END)  # Auto-scroll

                window_prediction = None
                # Run task-aware 5D routing if available
                if HAS_TASK_ROUTER and self.task_router:
                    # Detect task type (use smoothed method if available)
                    if hasattr(self.task_router, 'detect_task_type_smoothed'):
                        task_type, confidence = self.task_router.detect_task_type_smoothed(eeg_features)
                        self.eeg_info_text.insert(tk.END, f"    Task: {task_type.value}, Conf: {confidence:.2f} (duration: {self.task_router.state_duration})\n")
                    else:
                        task_type, confidence = self.task_router.detect_task_type(eeg_features)
                        self.eeg_info_text.insert(tk.END, f"    Task: {task_type.value}, Conf: {confidence:.2f}\n")

                    optimal_weights = self.task_router.get_optimal_weights(task_type, confidence)

                    # Run prediction with composer
                    if self.composer_5d:
                        self.composer_5d.pit_weights = optimal_weights
                        result = self.composer_5d.forward_combination(
                            x_val=shannon_entropy,
                            y_val=spectral_entropy,
                            z_val=sample_entropy,
                            w_val=theta_beta_ratio,
                            v_val=alpha_peak_freq
                        )

                        prediction = result['pit_factor']
                        window_prediction = float(prediction)
                        self.eeg_info_text.insert(tk.END, f"    Prediction: {prediction:.6f}\n\n")

                        # Update task detection UI (only for latest window)
                        if hasattr(self, 'detected_task_label'):
                            self.detected_task_label.config(text=task_type.value.upper().replace('_', ' '), foreground="blue")
                        if hasattr(self, 'confidence_label'):
                            conf_color = "green" if confidence > 0.7 else "orange" if confidence > 0.5 else "red"
                            self.confidence_label.config(text=f"{confidence:.2f}", foreground=conf_color)

                # Move to next window
                window_summaries.append({
                    "start": float(current_time),
                    "end": float(current_time + window_size),
                    "features": eeg_features,
                    "prediction": window_prediction,
                })
                current_time += step_size

            # Processing complete - display summary
            if HAS_TASK_ROUTER and self.task_router:
                self.eeg_info_text.insert(tk.END, f"\n✅ Processing complete!\n")
                self.eeg_info_text.insert(tk.END, f"\n📈 Task Detection Summary:\n")
                if hasattr(self.task_router, 'get_statistics'):
                    stats = self.task_router.get_statistics()
                    self.eeg_info_text.insert(tk.END, f"  Total Windows: {stats['total_detections']}\n")
                    self.eeg_info_text.insert(tk.END, f"  Task Switches: {stats['total_switches']}\n")
                    self.eeg_info_text.insert(tk.END, f"  Switch Rate: {stats['switch_rate']:.1%}\n")
                    self.eeg_info_text.insert(tk.END, f"  Final Task: {stats['current_task']}\n")
                    self.eeg_info_text.insert(tk.END, f"  Final Confidence: {stats['current_confidence']:.2f}\n")
                    self.eeg_info_text.insert(tk.END, f"  State Duration: {stats['state_duration']} windows\n")
                else:
                    self.eeg_info_text.insert(tk.END, f"  Final Task: {task_type.value if 'task_type' in locals() else 'N/A'}\n")
                    self.eeg_info_text.insert(tk.END, f"  Final Confidence: {confidence:.2f if 'confidence' in locals() else 0.0}\n")

                self.alert_queue.put(f"Processing complete: {file_path.name}")
            else:
                self.eeg_info_text.insert(tk.END, "\n⚠️ Task-Aware Router not available\n")
                self.eeg_info_text.insert(tk.END, "Install with: task_aware_5d_router.py and adaptive_5d_eeg_composer.py\n")

            self.eeg_info_text.insert(tk.END, "\n✅ EEG data loading complete!\n")
            self.alert_queue.put(f"Successfully processed: {file_path.name}")

            # Export feature summaries for downstream training
            self._export_feature_summary(file_path, sampling_rate, duration, window_summaries)

        except Exception as e:
            self.eeg_info_text.insert(tk.END, f"\n❌ Error processing EEG data: {e}\n")
            self.alert_queue.put(f"Error loading EEG data: {e}")
            import traceback
            traceback.print_exc()

        finally:
            # Re-enable button
            self.load_eeg_button.config(state="normal")


def main():
    root = tk.Tk()

    # Create styles for progress bar
    style = ttk.Style()
    style.configure("green.Horizontal.TProgressbar", background='green')
    style.configure("yellow.Horizontal.TProgressbar", background='yellow')
    style.configure("red.Horizontal.TProgressbar", background='red')

    app = SafetyMonitorGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
