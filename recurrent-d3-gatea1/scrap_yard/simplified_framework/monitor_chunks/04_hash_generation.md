# Chunk 04: Hash Generation & Formula Execution (Lines 700-900)

**File**: `simplified_monitor.py`
**Lines**: 700-900

---

## ⚠️ CRITICAL: Two Different Hash Systems

This file has **TWO** different hashing mechanisms that serve different purposes:

### 1. Demo Hash - generate_hash() (Lines 711-713)

```python
def generate_hash(self):
    """Generate a random hash for demonstration."""
    return ''.join(random.choice('0123456789abcdef') for _ in range(64))
```

**⚠️ WARNING**: This is NOT a real hash! It's just random hex for display purposes.

**Usage**:
- Line 260: `self.formula_hash = self.generate_hash()`
- Line 424: Displayed in formula info panel
- Line 1312: Used in "Digital Signature" (fake)
- Line 1384: Used in formula signature (fake)

### 2. Real Verification Hash - SHA256 (Lines 1948-1965)

```python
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
```

**✅ This is a REAL SHA256 hash of the manifest file.**

---

## execute_formula() (Lines 715-761)

```python
def execute_formula(self):
    """Handle execute button click."""
    iterations = int(self.iterations_entry.get())

    # Reset simulation
    self.current_iteration = 0
    self.should_run = True

    # Log execution start
    self.log_text.insert(tk.END, f"Starting execution with {iterations} iterations\n")

    # Update all status indicators to green
    for component in ["monitor", "researcher", "privacy", "f_stop"]:
        self.update_status(component, "green")

    # Save iteration history
    current_state = {
        'iterations': iterations,
        'timestamp': datetime.now().isoformat(),
        'formula_name': self.formula_listbox.get(...),
        'selected_formulas': list(self.selected_formulas_listbox.get(0, tk.END)),
        'combination_mode': self.combo_mode.get()
    }
    self.iteration_history.append(current_state)
```

---

## update_speed() with Adaptive Timeout (Lines 763-790)

```python
def update_speed(self, value=None):
    """Update calculation speed based on slider value."""
    base_speed = self.speed_var.get()

    if self.current_iteration > 0:
        # Use iteration count as complexity indicator
        complexity = min(100, self.current_iteration / 100)

        # Calculate adaptive speed using DynamicTimeoutCalculator
        adaptive_speed = self.timeout_calculator.calculate_timeout(
            "pi_calculation",
            estimated_time=base_speed,
            complexity_score=complexity
        )

        self.calculation_speed = adaptive_speed
        self.speed_label.config(text=f"{base_speed:.3f}s → {adaptive_speed:.3f}s")
```

**Key Insight**: This shows the `DynamicTimeoutCalculator` in action - adjusting speed based on complexity.

---

## run_simulation() with Formula Loading (Lines 861-899)

```python
def run_simulation(self):
    """Run a simulation of formula execution."""
    while True:
        if self.should_run and self.current_iteration < self.max_iterations:
            time.sleep(self.calculation_speed)  # Adaptive speed

            # Get selected formulas
            selected_formulas = list(self.selected_formulas_listbox.get(0, tk.END))

            if selected_formulas:
                # Execute rhythm formulas (not just Pi!)
                formula_name = selected_formulas[0]
                formula_path = Path("DynamicFluxSystem/data/formulas") / formula_name

                # Dynamic import
                spec = importlib.util.spec_from_file_location("formula", formula_path)
                formula_module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(formula_module)

                # Execute formula
                result = formula_module.calculate(iterations=...)
```

**Dynamic formula loading** - loads `.py` files from `DynamicFluxSystem/data/formulas/` at runtime.

---

## VLIW Integration Gap

The **adaptive timeout mechanism** (lines 763-790) is exactly what's missing from `perf_takehome.py`'s strainer system:

```python
# What simplified_monitor.py does:
adaptive_speed = self.timeout_calculator.calculate_timeout(
    "pi_calculation",
    estimated_time=base_speed,
    complexity_score=complexity
)

# What perf_takehome.py SHOULD do for strainer layers:
adaptive_timeout = self.timeout_calculator.calculate_timeout(
    f"strainer_layer_{layer_idx}",
    estimated_time=0.01,
    complexity_score=len(bundle_ops)
)
```
