# Chunk 02: DynamicTimeoutCalculator & Status Enums (Lines 79-237)

**File**: `simplified_monitor.py`
**Lines**: 79-237

---

## DynamicTimeoutCalculator Class (Lines 79-222)

**Purpose**: Calculates adaptive timeouts based on operation history and complexity.

### __init__ (Lines 87-106)

```python
def __init__(
    self,
    min_timeout=DEFAULT_MIN_TIMEOUT,
    max_timeout=DEFAULT_MAX_TIMEOUT,
    timeout_factor=DEFAULT_TIMEOUT_FACTOR
):
    self.min_timeout = min_timeout      # 0.001s default
    self.max_timeout = max_timeout      # 0.5s default
    self.timeout_factor = timeout_factor # 0.1 default
    self.operation_metrics = {}          # Historical data by operation type
```

### categorize_operation_size (Lines 108-137)

```python
def categorize_operation_size(self, estimated_time=None, data_size=None, complexity_score=None):
    """Categorize an operation by size based on available metrics"""
    # Priority: estimated_time > complexity_score > default MEDIUM

    # Time-based categorization:
    # < 1s → TINY
    # 1-10s → SMALL
    # 10-60s → MEDIUM
    # 60-600s → LARGE
    # > 600s → HUGE

    # Complexity-based fallback:
    # < 20 → TINY
    # 20-40 → SMALL
    # 40-60 → MEDIUM
    # 60-80 → LARGE
    # > 80 → HUGE
```

### base_timeout_from_category (Lines 139-152)

```python
def base_timeout_from_category(self, category):
    """Get base timeout value from operation size category"""
    # TINY   → 0.001s (1ms)
    # SMALL  → 0.01s  (10ms)
    # MEDIUM → 0.05s  (50ms)
    # LARGE  → 0.1s   (100ms)
    # HUGE   → 0.2s   (200ms)
```

### calculate_timeout (Lines 154-187)

```python
def calculate_timeout(self, operation_type, estimated_time=None, complexity_score=None, size_category=None):
    """Calculate appropriate timeout based on operation metrics"""

    # 1. Determine category (if not provided)
    # 2. Get base timeout from category
    # 3. If historical data exists (≥3 samples):
    #    - Use mean_time * (1 + timeout_factor)
    #    - Blend with base timeout: (base + statistical) / 2
    # 4. Apply min/max boundaries
```

**Key insight**: Uses statistical blending after 3+ samples for accuracy.

### update_metrics (Lines 189-221)

```python
def update_metrics(self, operation_type, execution_time):
    """Update metrics with a new execution time"""

    # Tracks per operation_type:
    # - count: Number of executions
    # - total_time: Sum of all execution times
    # - min_time, max_time: Bounds
    # - mean_time: Running average
    # - history: Last 100 execution times (capped for memory)
```

---

## Status Enums (Lines 226-236)

### SecurityStatus (Lines 226-230)

```python
class SecurityStatus:
    SAFE = "SAFE"
    WARNING = "WARNING"
    DANGER = "DANGER"
    CRITICAL = "CRITICAL"
```

### PowerMode (Lines 233-236)

```python
class PowerMode:
    LOW = "LOW"
    NORMAL = "NORMAL"
    HIGH = "HIGH"
```

---

## Integration Point for VLIW

The `DynamicTimeoutCalculator` could be used in `perf_takehome.py` for:

1. **Adaptive bundle timing**: Calculate timeouts for strainer layer attempts
2. **Performance tracking**: Update metrics after each bundle pack operation
3. **Complexity-based scheduling**: Use complexity_score for operation categorization

**Example integration**:
```python
# In KernelBuilder:
self.timeout_calc = DynamicTimeoutCalculator()

# In pack_bundle():
timeout = self.timeout_calc.calculate_timeout(
    'strainer_layer_0',
    complexity_score=bundle_complexity
)
```
