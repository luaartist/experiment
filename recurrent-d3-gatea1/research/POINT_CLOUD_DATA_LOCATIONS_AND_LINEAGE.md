# Point-Cloud Data, TypeScript Utilities, and Lineage Audit Master Location Registry

**Date**: 2026-11-09  
**Purpose**: Permanent cross-repository index of all raw point-cloud datasets, TypeScript/Python conversion and distance utilities, Wolfram regenerated grids, and Lean 4 formalization scaffolds so that no agent or research session loses track of their locations on disk.

---

## 1. Raw Point-Cloud Dataset & Original Archive (`C:\Users\walla\Downloads\physics\`)

| Artifact | Exact Absolute Path | Size / Scale | Description & Verified Provenance |
|---|---|---|---|
| **Raw Wolfram 3D Point-Cloud Dump (`point3dbox.md`)** | `C:\Users\walla\Downloads\physics\point3dbox.md` | `137,874,739` bytes (`137.9 MB`, `3,314,069` lines) | Single Wolfram `ListPointPlot3D::ldata` cell echo containing `501,431` `{RGBColor[...], Point3DBox[NCache[exact, numeric]]}` records (`51,966` intact 3-vectors; `499,494 / 499,494` numeric fragments match the $501 \times 1001$ spherical grid $P(i,j) = (\sin(i\pi/500)\cos(j\pi/500), \sin(i\pi/500)\sin(j\pi/500), \cos(i\pi/500))$). |
| **Original Point-Cloud ML Zip Archive** | `C:\Users\walla\Downloads\physics\original-point-cloud-ml-20261105T063226Z-1-001.zip` | `82,361,027` bytes (`82.4 MB`) | Complete zip archive of the `original-point-cloud-ml` workspace, including `5d-training-data-full/` (`134` JSON chunk files) and `dyna_dataset/`. |
| **Extracted `original-point-cloud-ml` Workspace** | `C:\Users\walla\Downloads\physics\original-point-cloud-ml-20261105T063226Z-1-001\original-point-cloud-ml\` | Directory (`440+` files) | Contains `PointCloudConverter.ts`, `CloudDistanceCalculator.ts`, `FeatureExtractor.ts`, `normalizer.ts`, `TrainingDataGenerator.ts`, `ai-adaptive-parser.js`, `5d-training-data-full\` (`134` JSON files, `163,196` records), and `dyna_dataset\`. |
| **Physical Reservoir Energy Theory Spec** | `C:\Users\walla\Downloads\physics\PHYSICAL_RESERVOIR_ENERGY_THEORY_AND_FIRST_PRINCIPLES.md` | `10,292` bytes | First-principles Hamiltonian / Velocity-Verlet / Kerr-White-Hole effective potential formulation referencing `c:\Users\walla\source\repos\lake-memory\`. |

---

## 2. In-Repo Mirrored Point-Cloud TypeScript & Python Utilities (`SoftwareSystemModel/Reservoir/point_cloud_ml/`)

To ensure the TypeScript and Python point-cloud utilities are tracked inside the repository workspace and never stranded in `Downloads`, the core source files have been mirrored to:

- **Primary Mirror**: `c:\Users\walla\source\repos\vessel-production\SoftwareSystemModel\SoftwareSystemModel\Reservoir\point_cloud_ml\`
- **Standalone Mirror**: `c:\Users\walla\source\repos\SoftwareSystemModel\SoftwareSystemModel\Reservoir\point_cloud_ml\`

### Mirrored Files & Audit Notes
1. **`PointCloudConverter.ts`** (`11,319` bytes):
   - Parses `.pcd`, `.ply`, `.xyz`, and `.las` point clouds into `Point3D[]`, tensors, or normalized arrays (`normalizeCoordinates`, `voxelDownsample`, `removeStatisticalOutliers`, `estimateNormals`).
   - **Audit Status**: Pure coordinate I/O and preprocessing utility; does not implement a closed-loop reservoir feedback law.
2. **`CloudDistanceCalculator.ts`** (`16,157` bytes):
   - Computes directional and symmetric Chamfer, Hausdorff, mean/RMS closest-point distances, spatial grid indexing, and ICP alignment (`calculateICPAlignment`).
   - **Audit Warnings (Must Fix Before Validation Use)**:
     - `calculateEarthMoverDistance` (`lines 193–209`) sorts points by $x + y + z$ rather than solving optimal transport / Wasserstein distance.
     - `calculateRigidTransform` (`lines 400–416`) returns the hardcoded identity rotation `R = [[1, 0, 0], [0, 1, 0], [0, 0, 1]]` instead of computing the Kabsch / SVD orthogonal Procrustes rotation.
3. **`FeatureExtractor.ts`** (`26,061` bytes), **`normalizer.ts`** (`14,244` bytes), **`TrainingDataGenerator.ts`** (`13,265` bytes), **`batch-processor.ts`** (`16,173` bytes), **`utils.ts`** (`10,963` bytes), **`example-usage.ts`** (`13,362` bytes), **`index.ts`** (`566` bytes).
4. **`ai-adaptive-parser.js`** (`19,430` bytes) & **`mutation-aware-converter.py`** (`12,539` bytes):
   - Note from `point_cloud_lineage_audit/LINEAGE_REPORT.md`: `ai-adaptive-parser.js::expandTo5D` matched `Point3DBox[{x,y,z}]` rather than `Point3DBox[NCache[...]]`, so `5d-training-data-full/` (`163,196` records across `134` JSON files) consists of `162,195` (99.39%) RGB colour features `[r, g, b, (r+g+b)/3, max-min]` and `1,001` pole records `(0, 0, 1, 1, 0)`. Use `point_cloud_lineage_audit` (Section 3 below) for the true 3D geometry.

---

## 3. Streaming Lineage Audit & Regenerated Spherical Grid (`c:\Users\walla\source\repos\point_cloud_lineage_audit\`)

| File | Exact Path | Role |
|---|---|---|
| `LINEAGE_REPORT.md` | `c:\Users\walla\source\repos\point_cloud_lineage_audit\LINEAGE_REPORT.md` | Complete audit of `point3dbox.md` (501,431 records), exact generator $P(i,j)$, $R_z(\pi/500)$ cyclic group $C_{1000}$ rotation law, and 3-class colour lineage (`371,125` base, `18,196` red, `112,110` gradient). |
| `MATH_NOTES_AND_BRIDGES.md` | `c:\Users\walla\source\repos\point_cloud_lineage_audit\MATH_NOTES_AND_BRIDGES.md` | Mathematical content of the point cloud ($C_{1000}$ cyclic action, $D_{2h} \cong \{\pm 1\}^3$ colour symmetry group) and verified bridges to WS5 periodicity calibration. |
| `records.jsonl.gz` | `c:\Users\walla\source\repos\point_cloud_lineage_audit\records.jsonl.gz` | Compressed streaming extraction of all `501,431` records from `point3dbox.md` produced by `stage1_records.py`. |
| `colour_lineage.csv.gz` | `c:\Users\walla\source\repos\point_cloud_lineage_audit\colour_lineage.csv.gz` | Per-record colour classification and mirror-symmetry verification produced by `stage4_validate_colour.py`. |
| `wolfram_grid_inputform.tsv` | `c:\Users\walla\source\repos\point_cloud_lineage_audit\wolfram_grid_inputform.tsv` | Exact Wolfram Engine 14.2 `InputForm` regeneration of the $501 \times 1001$ spherical grid produced by `wolfram_regenerate_grid.wls`. |
| `chunks_5d_classification.json` | `c:\Users\walla\source\repos\point_cloud_lineage_audit\chunks_5d_classification.json` | Output of `classify_5d_chunks.py` classifying all `134` JSON files in `5d-training-data-full/`. |

---

## 4. Lean 4 Formalization & Reservoir Confinement Files

| File | Exact Path | Role |
|---|---|---|
| `T3DriveStateSeparation.lean` | `c:\Users\walla\source\repos\vessel-production\SoftwareSystemModel\SoftwareSystemModel\Reservoir\T3DriveStateSeparation.lean` (mirrored in `c:\Users\walla\source\repos\SoftwareSystemModel\SoftwareSystemModel\Reservoir\T3DriveStateSeparation.lean`) | Machine-checked Lean 4 theorems for reservoir contraction, drive-state separation, geometric forgetting (`fading_memory`), pure-decay lag-1 cosine (`pure_decay_lagCosine_eq_one`), and per-arm separation preservation (`separation_preserved`). |
| `coherent_build_checklist.md` | `c:\Users\walla\source\repos\vessel-production\SoftwareSystemModel\SoftwareSystemModel\Reservoir\coherent_build_checklist.md` | Master build checklist connecting the 729-D reservoir state cloud (Track 1A), external 3-D point cloud controller (Track 1B), idealized/regularized RMS projection, and shape potential $E(P)$. |
| `RESERVOIR_ENERGY_AND_ARM_CHRONOLOGY_20261109.md` | `c:\Users\walla\source\repos\experiment\recurrent-d3-gatea1\research\RESERVOIR_ENERGY_AND_ARM_CHRONOLOGY_20261109.md` | Read-only audit of reservoir energy/blowup, `apply_reservoir_norm` (`target_rms=2.35`), and Sep 18–20 arm chronology. |
| `PointCloudBlowup.lean` | `c:\Users\walla\source\repos\Yang-Mills-Lean-4-Scaffold-Archive\src\YangMills\PointCloudBlowup.lean` | Exploratory Lean 4 scaffold containing `sphericalGridPoint`, `sphericalGridPoint_on_sphere` (proved), `daliWSquare_on_sphere` (proved), `daliVSquare_reduces` (proved), and open `sorry` obligations (`stencilHamiltonian_positive_definite`, `tesseractEmbeddingPreservesSpectrum`). *(Do not import `OrthodoxBlowupFailure.lean` from this directory.)* |
| `lake-memory` Physical Reservoir | `c:\Users\walla\source\repos\lake-memory\experiments\modal_physical_energy_reservoir.py` & `05_wolfram_physical_energy_verifier.wls` | Symplectic Velocity-Verlet 729-mode Hamiltonian reservoir implementation and Wolfram symbolic verifier. |

---

## 5. `TRIBE v2` (`Double Shim v2` + `EEG-to-fMRI Bridge`) & `BineuroClaw Audio JEPA (A-JEPA)` Locations & Checkpoints

All core Python modules, architecture papers, and lineage notes for `TRIBE v2` and `A-JEPA` have been mirrored into:
- **Primary Mirror**: `c:\Users\walla\source\repos\vessel-production\SoftwareSystemModel\SoftwareSystemModel\Reservoir\ajepa_tribev2\`
- **Standalone Mirror**: `c:\Users\walla\source\repos\SoftwareSystemModel\SoftwareSystemModel\Reservoir\ajepa_tribev2\`

| Artifact / Model | Exact Disk Location(s) | Size / SHA-256 | Role & Provenance |
|---|---|---|---|
| **`BineuroClawAudioJEPA` Clean Checkpoint (`checkpoint_clean.pt`)** | `C:\Users\walla\Downloads\survey\audio_jepa_probe\bineuroclaw-audio-jepa-clean\checkpoint_clean.pt` | `30,738,881` bytes (`109` tensors) · `sha256: d979c494c603f05b64ecba516e8852d2bc850154d0fb57ac761f359e1337078a` | Clean inference release of `BineuroClawAudioJEPA` (`MelProjector` + `TPHSpeechStack` layers 3 & 4 + residual `MelDecoder` -> `SpeechT5HifiGan`), exported from `audio_jepa_epoch5.pt` (`sha256: 65913bf2...`). |
| **`BineuroClawAudioJEPA` Source (`model.py`, `inference.py`, `MANIFEST.json`)** | Mirrored in `SoftwareSystemModel/Reservoir/ajepa_tribev2/` (from `C:\Users\walla\Downloads\survey\audio_jepa_probe\bineuroclaw-audio-jepa-clean\`) | `8,758` B / `3,287` B / `1,697` B | Self-contained PyTorch definition and CLI inference runner (`waveform -> 80-mel -> MelProjector -> TPHSpeechStack -> MelDecoder -> SpeechT5HifiGan`). |
| **Long-Audio Probe & TPH Throw Diagnostics (`PROBING.md`, `long_audio_probe.py`, `tph_throws.py`)** | Mirrored in `SoftwareSystemModel/Reservoir/ajepa_tribev2/` (from `C:\Users\walla\Downloads\survey\audio_jepa_probe\`) | `3,770` B / `9,691` B / `10,246` B | Whole-file LibriSpeech `1.088 GB` (`34,000`s) stress probe (`mel_cosine = 0.9410`, `mel_mse = 46.5889`) and per-layer TPH throw diagnostics. |
| **Tri-Model JEPA & 202-Clone Lineage Reports (`training_metric_context.txt`, `tph_202_lineage_summary.txt`, `MSG_002`/`003`/`004`)** | Mirrored in `SoftwareSystemModel/Reservoir/ajepa_tribev2/` (from `C:\Users\walla\Downloads\survey\reports\` & `mailbox_drafts\`) | `317,174` B + reports | Documents `Epoch2(1536) -> proj_in(512) -> FlavorLayer×2(729) -> proj_out(256) -> Split-Brain TPH` (`TPH-1` `42f7914e...`, `TPH0` `7ac77403...`, `TPH+1` `d01fb62b...`) and `Audio/flavor.safetensors` (`28321184...`), plus the 64-view `0.9944` cosine benchmark. |
| **`Double Shim v2` Live Stream (`double_shim_stream.py`)** | Mirrored in `SoftwareSystemModel/Reservoir/ajepa_tribev2/double_shim_stream.py` (from `vessel-production/broker/chapters/13_Quantum_Epoch2_TPH_Weight_Forensics/archive/double_shim_stream.py`) | `22,342` bytes · `sha256: 35d99974...` | Live `TPHPhonemeEngine (256D) -> TWNAFoldSpaceWriter -> ChronologicalSequenceAdapter (256->1152) -> TRIBE v2 Low-Rank Head (1152->2048) -> AdaptiveAvgPool1d(100) ("The Timepiece") -> JIT Actuator DNA (100D)`. Logs `activation_norm = float(np.linalg.norm(t))` (Frobenius $L_2$ norm of `(50, 256)` tensor, which decayed `9.28 -> 2.35`; candidate numerical agreement with `target_rms = 2.35`, distinct from 729-D RMS). |
| **Adversarial Review Verification Suite (`test_adversarial_verification.py` & `adversarial_verification_results.json`)** | `c:\Users\walla\source\repos\vessel-production\SoftwareSystemModel\SoftwareSystemModel\Reservoir\test_adversarial_verification.py` | Runnable Python + JSON report | Verifies: (1) Zero-drive regularized RMS fixed points ($s=0$ unstable, $s_* \approx 2.349999984753$ attracting, $h'(s_*) \approx 7.82\times 10^{-9}$) in Float64 & Float32; (2) Gate A.1 729-way softmax entropy vs. RMS threshold; (3) `BineuroClawAudioJEPA` `TPH Interp` vs `TPH Conv` vs `Zero-TPH` ablation on `checkpoint_clean.pt`. |
| **Mirrored Bundle SHA-256 Manifest (`SHA256_MANIFEST.json`)** | `c:\Users\walla\source\repos\vessel-production\SoftwareSystemModel\SoftwareSystemModel\Reservoir\SHA256_MANIFEST.json` | JSON manifest | Exact byte size and SHA-256 digest of every file in `Reservoir/`, `Reservoir/point_cloud_ml/`, and `Reservoir/ajepa_tribev2/`. |
| **`TRIBE v2` fMRI-to-EEG Modality Bridge (`Chapter 12`)** | Mirrored in `SoftwareSystemModel/Reservoir/ajepa_tribev2/TRIBE2_FMRI_EEG_BRIDGE_CHAPTER12.md` & `TRIBE2_FMRI_EEG_DEEP_RESEARCH.md` (from `vessel-production/broker/chapters/12_Tribe2_fMRI_EEG_Bridge/`) | `9,609` B / `35,474` B | `1 Hz` WebSocket cadence (`eeg_websocket_server.py`), double-gamma HRF convolution (`eeg_to_bold_proxy`), `129`-channel EEG $\leftrightarrow$ `729`-flavor base-9 `eeg_particle_adapter.py`, and `TinyEEGModel` LoRA bridge into frozen `TRIBE v2`. |
| **`TPH` & `Epoch2` Weight Forensics Paper (`Chapter 13`)** | Mirrored in `SoftwareSystemModel/Reservoir/ajepa_tribev2/TPH_Architecture_Reference_Paper.md` & `tph_epoch2_architecture_record.md` | `19,664` B / `2,155` B | Documents the monotonic Gram spectral gap (`0.504 -> 0.944`) across the 5 `TPH` folder layers and the `733M`-parameter `Epoch2` weight structure. |
| **`NeuroGPT + TRIBE v2` Integration Log (`neurogpt_tribe2.md`)** | Mirrored in `SoftwareSystemModel/Reservoir/ajepa_tribev2/neurogpt_tribe2.md` (from `Rule30PrizeKit-private/scratch/artifact_imports/neurogpt_tribe2.md`) | `47,746` bytes | Documents `tribev2_repo` (`FmriEncoder`, `Algonauts2025Bold`, `LLaMA 3.2 3B` + `V-JEPA2` + `Wav2Vec-BERT 2.0`) and `neurogpt_tph_pipeline.pt` (`4,844,595` params, 6 quantum gates `[729, 512]`). |


