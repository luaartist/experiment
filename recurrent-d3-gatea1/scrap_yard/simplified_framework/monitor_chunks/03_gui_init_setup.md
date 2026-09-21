# Chunk 03: SafetyMonitorGUI Init & Setup (Lines 239-538)

**File**: `simplified_monitor.py`
**Lines**: 239-538

---

## SafetyMonitorGUI Class Start (Lines 239-316)

### __init__ (Lines 240-316)

```python
class SafetyMonitorGUI:
    def __init__(self, root):
        self.root = root

        # Message queues
        self.calc_queue = queue.Queue()
        self.alert_queue = queue.Queue()

        # Safety thresholds
        self.safety_thresholds = {
            "max_calculation_time": 0.1,    # seconds
            "min_calculation_time": 0.001,  # seconds
            "max_iterations_per_second": 1000,
            "dangerous_formula_result": 0.95  # threshold for dangerous results
        }

        # Simulation state
        self.should_run = True
        self.current_iteration = 0
        self.formula_hash = self.generate_hash()  # ← KEY: Hash generation
        self.power_mode = PowerMode.NORMAL
        self.security_status = SecurityStatus.SAFE

        # Storage
        self.iteration_history = []
        self.calculation_results = []
        self.modified_parameters = {
            'iterations': 1000,
            'error_threshold': 0.0000001,
            'entropy_limit': 90
        }

        # Calculation speed (adaptive)
        self.calculation_speed = 0.1
        self.timeout_calculator = DynamicTimeoutCalculator(...)  # ← Integration point

        # CPU monitoring (optional psutil)
        self.cpu_temp = 0
        self.cpu_usage = 0
        self.monitor_cpu = HAS_PSUTIL

        # Task-Aware 5D Router (optional)
        if HAS_TASK_ROUTER:
            self.task_router = TaskAware5DRouter()
            self.composer_5d = Adaptive5DEEGComposer(mode=DimensionMode.COMBINATION)
            self.adaptive_mode_enabled = True
```

**Key Integration Points**:
1. `self.formula_hash` - Generated at startup
2. `self.timeout_calculator` - DynamicTimeoutCalculator instance
3. `self.task_router` - Optional 5D routing

---

## setup_gui_components (Lines 317-538)

### Main Frame Layout (Lines 317-326)

```python
def setup_gui_components(self):
    main_frame = ttk.Frame(self.root, padding="5")
    main_frame.grid(row=0, column=0, sticky="nsew")
    # 2-column layout with weight
```

### Status Indicators (Lines 328-338)

```python
status_frame = ttk.LabelFrame(main_frame, text="System Status")
self.status_labels = {
    "researcher": create_status_indicator(..., "Researcher Status", 0),
    "monitor":    create_status_indicator(..., "Monitor Status", 1),
    "privacy":    create_status_indicator(..., "Privacy Status", 2),
    "f_stop":     create_status_indicator(..., "F-Stop Status", 3)
}
```

**F-Stop Status**: References the camera aperture metaphor for attention control.

### Formula Selection (Lines 340-426)

- **Formula Listbox**: Lists available formulas (`.py` files)
- **Formula Combination Frame**: Alternate/Combine modes
- **Formula Info**: Displays metadata including **Hash** (line 424)

```python
self.formula_info.insert(tk.END, "Hash: " + self.formula_hash + "\n")
self.formula_info.insert(tk.END, "Status: VERIFIED\n")
```

### Execution Controls (Lines 427-533)

| Control | Purpose |
|---------|---------|
| Iterations entry | Number of iterations to run |
| Execute button | `execute_formula()` |
| Continue button | `continue_execution()` |
| Revert to Last | `revert_to_last()` |
| Modify & Continue | `modify_and_continue()` |
| Create from Errors | `create_from_errors()` |
| Speed slider | 0.001s - 0.5s range |
| CPU monitoring | Progress bars for usage/temp |
| Burn-in test | `start_burn_in_test()` |
| Auto-increment | Automation toggle |

### Speed Control (Lines 477-493)

```python
self.speed_var = tk.DoubleVar(value=0.1)
self.speed_slider = ttk.Scale(speed_frame, from_=0.001, to=0.5,
                              variable=self.speed_var, orient=tk.HORIZONTAL,
                              length=200, command=self.update_speed)
```

**Range**: 1ms to 500ms per iteration

---

## VLIW Integration Opportunity

The **DynamicTimeoutCalculator** initialized at line 277 could be shared with VLIW:

```python
# In perf_takehome.py, add:
from simplified_monitor import DynamicTimeoutCalculator

class KernelBuilder:
    def __init__(self, ...):
        self.timeout_calc = DynamicTimeoutCalculator()
        # ...

    def try_strainer_layer(self, layer_idx, bundle):
        timeout = self.timeout_calc.calculate_timeout(
            f'strainer_layer_{layer_idx}',
            complexity_score=len(bundle['ops'])
        )
        # Use timeout for adaptive scheduling
```
