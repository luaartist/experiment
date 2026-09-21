# Chunk 05: Verification Hash & Export (Lines 1940-2010)

**File**: `simplified_monitor.py`
**Lines**: 1940-2010

---

## ✅ Real SHA256 Verification (Lines 1948-1970)

This is the **REAL** hashing system (unlike `generate_hash()` which is random):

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
    f.write(f"Export Timestamp: {timestamp}\n")
    f.write(f"Export Path: {export_dir.absolute()}\n")

# Store for later use
self.verification_hash = manifest_hash
self.export_dir = export_dir

self.alert_queue.put(f"Verification Hash: {manifest_hash[:10]}...")
```

**Key Points**:
1. Uses SHA256 (cryptographically secure)
2. Hashes the entire manifest.json file
3. Stores both path AND hash for verification
4. 4096-byte block reading for efficiency

---

## export_verification_data() (Lines 1975-2010)

```python
def export_verification_data(self):
    """Export the verification data to a file."""
    if not hasattr(self, 'verification_hash'):
        self.alert_queue.put("No verification data available...")
        return

    # Ask for save location (GUI file dialog)
    file_path = filedialog.asksaveasfilename(
        title="Save Verification Data",
        defaultextension=".txt",
        initialfile=f"verification_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
    )

    # Write verification information to file
    with open(file_path, 'w') as f:
        f.write(f"Verification Hash: {self.verification_hash}\n")
        f.write(f"Export Timestamp: {datetime.now().isoformat()}\n")
        f.write(f"Export Directory: {self.export_dir.absolute()}\n")
        f.write("\n--- DynamicFlux Safety System ---\n")
```

---

## Verification Flow Diagram

```
User clicks "Prepare for Storage"
    │
    ▼
export_for_vault() [lines ~1900-1970]
    ├── Creates export_dir with timestamp
    ├── Copies formulas, state
    ├── Creates manifest.json
    ├── SHA256 hashes manifest.json → self.verification_hash
    └── Saves verification_hash.txt

User clicks "Export Verification"
    │
    ▼
export_verification_data() [lines 1975-2010]
    └── Writes .txt file with hash + timestamp + path
```

---

## VLIW Integration Potential

This verification pattern could be used in VLIW for:

1. **Bundle State Hashing**: Hash the bundle configuration before/after optimization
2. **Regression Detection**: Compare hashes between runs to detect unexpected changes
3. **Audit Trail**: Record which strainer layer produced which bundle

```python
# Example for VLIW:
import hashlib

def hash_bundle_state(bundle_config):
    """Create verification hash of bundle configuration."""
    config_bytes = json.dumps(bundle_config, sort_keys=True).encode()
    return hashlib.sha256(config_bytes).hexdigest()

# In KernelBuilder:
initial_hash = hash_bundle_state(bundles)
optimized_bundles = self.optimize(bundles)
final_hash = hash_bundle_state(optimized_bundles)

if initial_hash == final_hash:
    print("WARNING: No optimization occurred!")
```
