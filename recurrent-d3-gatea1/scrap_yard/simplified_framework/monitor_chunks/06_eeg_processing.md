# Chunk 06: EEG Processing & Feature Extraction (Lines 2850-3010)

**File**: `simplified_monitor.py`
**Lines**: 2850-3010

---

## EEG Data Hash (Lines 2862-2872)

```python
# Calculate data hash for verification
data_hash = hashlib.sha256(eeg_data.tobytes()).hexdigest()[:16]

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
```

**Note**: Uses first 16 chars of SHA256 for display (truncated for UI).

---

## Windowed EEG Processing (Lines 2884-2972)

```python
# Process in chunks with progress updates
window_size = 4.0  # seconds (Wolfram recommendation)
step_size = 2.0    # seconds (50% overlap)
current_time = 0.0
window_summaries: List[Dict[str, Any]] = []

while current_time + window_size <= duration:
    # Extract window
    start_sample = int(current_time * sampling_rate)
    end_sample = int((current_time + window_size) * sampling_rate)

    # Get window data (average across channels)
    window_data = eeg_data[:, start_sample:end_sample]
    eeg_flat = window_data.mean(axis=0)

    # Calculate 5D metrics using DSP
    features_result = self._calculate_eeg_features(eeg_flat, sampling_rate)

    eeg_features = {
        'shannon_entropy': features_result['shannon_entropy'],
        'spectral_entropy': features_result['spectral_entropy'],
        'sample_entropy': features_result['sample_entropy'],
        'theta_beta_ratio': features_result['theta_beta_ratio'],
        'alpha_peak_freq': features_result['alpha_peak_freq']
    }
```

**5D Feature Space**:
| Dimension | Feature | Purpose |
|-----------|---------|---------|
| X | Shannon Entropy | Information content |
| Y | Spectral Entropy | Frequency distribution |
| Z | Sample Entropy | Signal complexity |
| W | Theta/Beta Ratio | Attention indicator |
| V | Alpha Peak Freq | Relaxation frequency |

---

## Task-Aware 5D Routing (Lines 2931-2956)

```python
if HAS_TASK_ROUTER and self.task_router:
    # Detect task type (smoothed if available)
    if hasattr(self.task_router, 'detect_task_type_smoothed'):
        task_type, confidence = self.task_router.detect_task_type_smoothed(eeg_features)
    else:
        task_type, confidence = self.task_router.detect_task_type(eeg_features)

    # Get optimal weights for detected task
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
```

**Key**: `forward_combination()` uses the 5D feature space for prediction.

---

## Feature Export for ML Training (Line 2999)

```python
# Export feature summaries for downstream training
self._export_feature_summary(file_path, sampling_rate, duration, window_summaries)
```

This connects to the JSONL export configured at the top:
```python
FEATURE_EXPORT_FILE = FEATURE_EXPORT_DIR / "feature_exports.jsonl"
```

---

## Main Entry Point (Lines 3012-3026)

```python
def main():
    root = tk.Tk()

    # Create styles for progress bar colors
    style = ttk.Style()
    style.configure("green.Horizontal.TProgressbar", background='green')
    style.configure("yellow.Horizontal.TProgressbar", background='yellow')
    style.configure("red.Horizontal.TProgressbar", background='red')

    app = SafetyMonitorGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
```

---

## VLIW 5D Mapping Potential

The 5D EEG features map directly to VLIW bundle characteristics:

| EEG Feature | VLIW Analog |
|-------------|-------------|
| Shannon Entropy | Instruction diversity |
| Spectral Entropy | Operation type distribution |
| Sample Entropy | Bundle complexity |
| Theta/Beta Ratio | Memory/Compute balance |
| Alpha Peak Freq | Instruction frequency |

See: `docs/5D_EEG_TO_VLIW_MAPPING.md` for full mapping
