# Chunk 01: Imports & Constants (Lines 1-78)

**File**: `simplified_monitor.py`
**Lines**: 1-78

---

## Module Docstring

```python
#!/usr/bin/env python3
"""
DynamicFlux Safety Monitor GUI - Simplified Version
A standalone version that doesn't require external modules.
"""
```

---

## Standard Library Imports (Lines 7-22)

```python
import os
import sys
import time
import json
import queue
import tkinter as tk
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
```

---

## External Dependencies (Lines 24-26)

```python
import numpy as np

from cygmath_dsp_engine import get_dsp_engine  # ⚠️ MISSING - causes ImportError
```

**CRITICAL**: `cygmath_dsp_engine` doesn't exist in the project. This will cause an ImportError when trying to use the monitor.

---

## Feature Export Configuration (Lines 28-38)

```python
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
```

**Purpose**: Exports EEG clinical features to JSONL for ML training.

---

## Optional Dependencies (Lines 40-62)

### psutil (CPU monitoring)

```python
try:
    import psutil
    HAS_PSUTIL = True
except ImportError:
    HAS_PSUTIL = False
```

### 5D Router (Task-aware routing)

```python
try:
    sys.path.insert(0, str(Path.home() / 'Desktop'))
    # Try smoothed version first (prevents oscillation)
    try:
        from task_aware_5d_router_smoothed import TemporalSmoothedRouter as TaskAware5DRouter
        print("✅ Using Temporal Smoothed Router (prevents oscillation)")
    except ImportError:
        from task_aware_5d_router import TaskAware5DRouter
        print("⚠️  Using standard router (may oscillate)")
    from adaptive_5d_eeg_composer import Adaptive5DEEGComposer, DimensionMode
    HAS_TASK_ROUTER = True
except ImportError:
    HAS_TASK_ROUTER = False
    print("⚠️  Task-Aware 5D Router not available")
```

**Note**: Looks for routers in `~/Desktop/` - unusual location.

---

## Timeout Constants (Lines 64-67)

```python
DEFAULT_MIN_TIMEOUT = 0.001  # 1ms minimum
DEFAULT_MAX_TIMEOUT = 0.5    # 500ms maximum
DEFAULT_TIMEOUT_FACTOR = 0.1 # 10% of estimated operation time
```

---

## OperationSizeCategory Enum (Lines 70-77)

```python
class OperationSizeCategory(Enum):
    """Categories for operation sizes to determine appropriate timeouts"""
    TINY = "tiny"        # < 1 second
    SMALL = "small"      # 1-10 seconds
    MEDIUM = "medium"    # 10-60 seconds
    LARGE = "large"      # 1-10 minutes
    HUGE = "huge"        # > 10 minutes
```

**Usage**: DynamicTimeoutCalculator uses this to bucket operations for adaptive timing.
