# TPH_1667 / EEG — MODEL MANIFEST

Every entry below was produced by inspecting the artifact, not by trusting its
filename. Reproduce with `v11play/inspect_eeg_models.py`.

## Selection rule for this folder

**A model's name is not evidence.** Accolades, "winning", "best", and version
numbers are excluded from consideration. A model may enter this register only
with a measured type, input contract, and metric. The previous occupant of this
folder, `competition_winning_ensemble.pkl`, is retained but see its entry.

## Registered models

### 1. `competition_consciousness_weights.pkl` — **PyTorch, 3,439,903 params**
The only true neural network in this folder.

- `model_architecture`: `input_dim=5, hidden_dims=[64,32,16], output_dim=5,
  dropout=0.2, consciousness_fusion=true`
- Topology:
  - `state_encoders.{disease,healing,health}`: `Linear(5 -> 729)` x3
  - `particle_interaction`: `in_proj [2187, 729]`, `out_proj [729, 729]`
    (2187 = 729 x 3, one particle set per state encoder)
  - `kappa_binding`: `2187 -> 512 -> 256`
  - `mlp_branch`: `5 -> 64 -> 32 -> 16`
  - `predictor`: `272 -> 128 -> 64 -> 5`
- `consciousness_binding_constant = -6847.56` (the kappa reported elsewhere as
  -6847.56; same quantity, now with a provenance).
- `n_trainable_parameters == n_parameters` (nothing frozen).
- **Training evidence, stated plainly:** `training_history.losses` has **3
  entries** (0.2045 -> 0.1925 -> 0.1662) and `consciousness_losses` has **3
  entries that increase** (0.00155 -> 0.00320 -> 0.02217). Trained on **CPU**,
  generated 2025-09-11. So: a real, fully-trainable 3.44M-parameter network with
  a matching 5-D input contract, but only **3 recorded epochs** and a
  **diverging auxiliary loss**. It is a candidate, not a validated classifier.
- **Why it matters:** `input_dim=5` matches the router's 5-D I6 feature vector.
  It is therefore NOT type-incorrect for the router, unlike the 129-channel
  models below.

### 2. Psychometric family (scikit-learn, joblib format)
A feature-selection + scaling + forest-regression pipeline over EEG features.

| file | actual type | contract |
|---|---|---|
| `psychometric_models_scaler.pkl` | `StandardScaler` | 10,707 input features |
| `psychometric_models_selector.pkl` | `SelectKBest` | 10,707 -> top-k |
| `psychometric_models_model_p_factor.pkl` | `RandomForestRegressor` | 100 features, 200 trees |
| `psychometric_models_model_attention.pkl` | `RandomForestRegressor` | 100 features, 150 trees |
| `psychometric_models_model_internalizing.pkl` | regressor (custom loss) | — |
| `psychometric_models_model_externalizing.pkl` | regressor | — |
| `psychometric_models_model_thought_disorder.pkl` | regressor | — |

All are **regressors**, not classifiers. Five separate construct models
(p-factor, attention, internalizing, externalizing, thought disorder) rather
than one opaque blob.

### 3. `nrmse_optimized_baseline.pkl`
NRMSE-optimized reconstruction baseline. Same objective as the ensemble below,
less capacity.

### 4. `competition_winning_ensemble.pkl` — RETAINED, NAME NOT EVIDENCE
- 60.8 MiB. Two **regression** ensembles: Challenge 1 predicts CCD response
  time, Challenge 2 predicts P-factor.
- Front end expects a **129-channel** EEG window (129 x T, fs=128).
- The filename asserts a competition win. **No artifact in this workspace
  records such a win**, and the name is not admissible as evidence. Treat as
  "129-channel response-time regressor" until a measured score is produced.
- Kept rather than deleted so the earlier provenance trail stays intact.

## Open item

No entry here carries a **held-out** score yet. The honest current state is a
register of model *types and contracts*, not a ranking. Any claim that one of
these beats another requires the §3 decision rule run against a clean split.
