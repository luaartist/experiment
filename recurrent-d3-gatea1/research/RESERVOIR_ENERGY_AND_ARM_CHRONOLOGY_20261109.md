# Reservoir energy / blowup audit + arm chronology (2026-11-09)

Read-only audit. Nothing in this repo was edited, pushed or run to produce these findings (this note is the only addition).

## Part 1: Reservoir energy and blowup

The reservoir has no "energy" in it, so it can't blow up as it stands. The closest thing is the state's RMS, and the code resets that to exactly 2.35 after every step.

### What the reservoir actually does
- **No energy term:** The word "energy" doesn't appear anywhere in `experiment`. What gets logged is entropy, lag-1 cosine, a "memory capacity" score and a perturbation-separation check (`stats`, `compute_fading_memory_diagnostics`). Those are diagnostics on the run, not physical energy.
- **Update rule** (`modal_d3_recurrent_loop.py`, `reservoir_update`): x_next = (1−λ)x + λ(mesh_out + βx + g·u). Live params (`active_reservoir_params.json`): β 0.50, g 0.60, λ 0.35, `NORM_MODE` "rms_only". Per `RESERVOIR_SYMBOLIC.wl` (R.3b), mesh_out = 2·tanh(mesh_in·Wᵀ) with no x term, so the state enters only linearly through the pole p = (1−λ) + λβ (0.825 at live settings).
- **It can't blow up:** The RMS guard (`apply_reservoir_norm`) holds the state's size fixed every step (RMS 2.35, i.e. 729-dim Euclidean norm 63.45). Even with the guard off, it's a step-by-step map in a fixed number of dimensions, so it can't hit a finite-time singularity. The worst case is float overflow.
- **The only collapse on record goes the other way:** separation drops to about 1e-5 on the d3 arm (‖W‖_op = 1.3625), because the input drowns out the carried state.
- **No real blowup recorded:** `sweep_deadzone.py` predicts float32 overflow under `--norm unnormalized`, but no result files from that sweep are in the repo. `run.log` is a shape-mismatch crash (4×1536 vs 50000×1536), not a blowup.
- **No RAGI runs:** None found. The closest named runs are the Gate A.1 runs in `recurrent-d3-gatea1`.

### Where the blowup material lives (other repos)
- **`Yang-Mills-Lean-4-Scaffold-Archive/src/YangMills/OrthodoxBlowupFailure.lean`** has `axiom path_integral_measure_blowup : False`. Any file that imports it can prove anything, so keep it out of any bridge.
- **`PointCloudBlowup.lean`:** `blowupSequence` hands back its input unchanged (marked TODO). The "5D" tesseract fold actually works in 3D (positions are ℝ×ℝ×ℝ). The two key theorems (`stencilHamiltonian_positive_definite`, `tesseractEmbeddingPreservesSpectrum`) are left unproved (`sorry`).
- **The viscosity reports contradict each other** (`quantum4d-foundations/docs`). `NEAR_BLOWUP_TENSOR_RESIDUAL_REPORT.md` reports near-blowup (and its "enstrophy" is actually pointwise |curl v|). A later one, `NAVIER_STOKES_ENERGY_REGULARITY_REPORT.md`, finds the solution smooth everywhere and calls the near-blowup reading "decisively falsified".

### What a real bridge would need
- **A state-on-state nonlinearity:** Navier–Stokes blowup comes from the (u·∇)u term pushing energy to smaller scales. In the reservoir the state never goes through the tanh, so it has nothing like that yet.
- **A limit theorem:** a family of reservoirs that converges to the Navier–Stokes operator as resolution grows (divergence-free projection, ν-Laplacian, advection).
- **Two fixes to the existing math:**
  - The "exact Jacobian" in the T3 draft (`research/LEAN4_THEOREM_STATEMENTS_DRAFT.md`, R.3b) leaves out the RMS step. With rms_only the map isn't affine; its Jacobian is p·(2.35/rms(y))·(I − ŷŷᵀ), which can push the true gain above 1.
  - The "nonlinear memory" finding (checklist 11.8(a)) compares results to a white-noise p² ceiling, but the inputs come from text, so they aren't white noise.

**Provable today:** the reservoir stays bounded. With |p| < 1 and the guard off, ‖x_t‖∞ ≤ |p|^t‖x₀‖∞ + λ(2 + g·sup‖u‖∞)/(1−|p|). Worth stating in Lean. It shows there's no blowup; it doesn't model one.

## Part 2: When the arms were introduced

The arms came about two hours after the reservoir and corridor work, early on September 20. All times Eastern (EDT).

### Timeline
- **Sep 18, 7:53 PM** (cc17edb): "Initial commit through Cline Kanban" brought in about 1.2 million lines at once, mostly the 400-tree module. It also brought in the D3 loop and the stitched head. No arms, no POC files.
- **Sep 19:** No commits. The Wolfram log says `RESERVOIR_SYMBOLIC.wl` was run that day, so it existed locally before git recorded it.
- **Sep 20, 2:54 AM** (bd9ba52): corridor sweep added, a 19-point |p| grid for D3 only.
- **3:10 AM** (4ef3178): `RESERVOIR_SYMBOLIC.wl` first committed at 54 lines: the pole, H(z) and the 0.75–0.92 corridor, with no arms. Its docs credit the algebra, the bifurcation table, the grid and the run protocol to the user ("user synthesis", "user-provided analysis", "from user").
- **5:15 AM** (2c0437b), arms appear: epoch2_brain, tph and qstep added as POC-1, 2 and 3, with "Epoch 2 as the Wide Arm" and a "future 400-tree arm". First appearance of the arm wording.
- **5:35–5:53 AM:** five fix commits made the three new arms run.
- **6:19 AM** (1256365): fixed seeds; D3 measured ‖W‖_op = 1.3625.
- **6:29 AM** (f680fd9): per-arm R.3 block added, including "verdicts must match the is_contractive field".
- **6:33 AM** (f1883cb): R.3b concluded the mesh is "drive-driven in all four arms".

### Who
- **Git author:** every commit is under the user's login. That only shows who committed, not who came up with each idea.
- **Cline:** named only on the first commit.
- **The "proposer":** R.3 and R.3b mention a "proposer" whose boundary drafts were wrong (one fails for qstep at 0.55, 0.20). The repo never says who that was. It may have been another AI session, but nothing confirms it.

### Limits
- Commit times come from the clock of whatever machine made the commit; GitHub doesn't check them.
- The two biggest D3 changes were not read line by line.

## Open question
Why the RMS guard resets to 2.35 every step. The Wolfram contractive check doesn't account for it yet.

---

## Part 3: Forensic Amendment & Complete Modal Run Ledger (2026-11-09)

> [!IMPORTANT]
> **Archival Preservation Notice**: Lines 1–56 above are preserved verbatim from the original audit. An untouched standalone copy is archived at [`RESERVOIR_ENERGY_AND_ARM_CHRONOLOGY_20261109.ORIGINAL_PRE_AMENDMENT.md`](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/research/RESERVOIR_ENERGY_AND_ARM_CHRONOLOGY_20261109.ORIGINAL_PRE_AMENDMENT.md) (`SHA-256: a25916299fa3637b2b6c89c7c33d3128100addd376744b78e3eab5696c507e60`). All quantitative checks, energy-balance closures, and null-model controls in this amendment are produced by [`verify_reservoir_energy_and_null_controls.py`](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/research/verify_reservoir_energy_and_null_controls.py) and logged in [`reservoir_energy_and_null_controls_results.json`](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/research/reservoir_energy_and_null_controls_results.json).

### 3.1 Why Part 1 Claimed "No Energy Term" and "No RAGI Runs" — Distinguishing the Two Families of Experiments

Part 1's statement (*"The word 'energy' doesn't appear anywhere in `experiment` ... No RAGI runs: None found"*) resulted from inspecting only [`modal_d3_recurrent_loop.py`](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/modal_d3_recurrent_loop.py) (`SHA-256: 68a242f7e172dc908b3167f4d4c2c8e2929435d9a8e04928c0bc0996c421a247`) and searching for the literal substring `"RAGI"` instead of `"ARC-AGI"` / `"arc_epoch2"` / `"arc3"`. Across the workspace and the live Modal volume `Quantum_PT`, there are **two distinct mathematical families** of reservoir experiments and **120+ persisted Modal run reports**:

1. **Family A — Original RMS-Normalized First-Order Recurrence (Sep 18–20, 2026)**:
   - **Producing Code**: [`modal_d3_recurrent_loop.py`](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/modal_d3_recurrent_loop.py#L469-L502) (`apply_reservoir_norm`, `reservoir_update`), plus the 4-arm corridor scripts (`modal_poc_epoch2_brain_corridor.py`, `modal_poc_tph_corridor.py`, `modal_poc_qstep_corridor.py`).
   - **Dynamical Law**: First-order leaky linear state carry with a drive-only mesh nonlinearity followed by hard radial projection onto the sphere $S^{728}(\sqrt{729}\cdot 2.35)$:
     $$y_{t+1} = p\,x_t + \lambda\,\text{mesh\_out}(u_t) + \lambda g\,u_t, \qquad x_{t+1} = \frac{2.35}{\sqrt{\frac{1}{729}\|y_{t+1}\|_2^2 + 10^{-8}} + 10^{-8}}\,y_{t+1}, \qquad p = (1-\lambda) + \lambda\beta = 0.825.$$
   - **Energy Status**: Part 1's characterization **is accurate for Family A**: there is no Hamiltonian $(q, p)$ phase space, no symplectic integrator, and the Euclidean norm is clamped to $\|x_t\|_2 \approx 63.45$ ($\text{RMS} = 2.35$) at every step.

2. **Family B — Later Hamiltonian, Kuramoto-Lyapunov, Porter–Thomas, and ARC-AGI Probe Experiments (Aug–Nov 2026)**:
   - **B.1 Symplectic Damped-Driven Harmonic Oscillator in $\mathbb{R}^{729} \times \mathbb{R}^{729}$**:
     - **Producing Code**: [`lake-memory/experiments/modal_physical_energy_reservoir.py`](file:///c:/Users/walla/source/repos/lake-memory/experiments/modal_physical_energy_reservoir.py#L60-L190) (`PhysicalReservoirGPU`, `SHA-256: 261524ce2955df772888ad4d81feff8db49c2ed9515fb161b499abe22f96ab57`).
     - **Dynamical Law**: Uncoupled 729-mode linear harmonic oscillator $m\ddot{q} + \gamma\dot{q} + k_{\text{eff}} q = F_{\text{aperture}}(t)$ with $m=1.0$, $\gamma=0.25$, $k_{\text{eff}}=0.00158915$, $\Delta t=0.05$, integrated by Velocity Verlet without RMS normalization.
   - **B.2 H100 Binaural VLIW Stagger, Porter–Thomas Spectral Ratios, and Kuramoto-Lyapunov Gate Swarms**:
     - **Producing Code**:
       - [`modal_arc_epoch2_tph1667_binary_probe.py`](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/modal_arc_epoch2_tph1667_binary_probe.py) (`SHA-256: 76f9581e08ea65f028ced9b2cbf20c0ff308d531594f942f3dad44c3b239a1e6`)
       - [`modal_tph1667_dense_cluster_and_dialogue.py`](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/modal_tph1667_dense_cluster_and_dialogue.py) (`SHA-256: 8f75791cb85e5f6bc77e5ad3e426151e257be778e9bec0d8b804c66a00a334c6`)
       - [`modal_baiopenclaw_vliw_gate_swarm.py`](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/modal_baiopenclaw_vliw_gate_swarm.py) (`SHA-256: dce387b0d2724051df0f0c09f02c3b3db94545ad83f111c0a67acb8980417180`)
     - **Dynamical Law**: Combines pretrained `Stitched 729` (`Epoch2_Brain` $1536\text{-D}$) and `TPH_1667` ($256\text{-D}$) checkpoints with SVD/Gram eigenmode projections (`pt_outlier_energy_ratio`), a 3-oscillator Kuramoto phase potential (`lyapunov_energy`), and a 2-arm RMS-normalized `Quantum Mesh 729` recurrence (`surviving_coherent_modes_out_of_729`).

---

### 3.2 Complete Inventory of the 120+ Recovered Modal Reports & ARC-AGI Recordings

All reports from the live Modal volume `Quantum_PT` have been downloaded and archived in [`experiment/recurrent-d3-gatea1/modal_volume_reports/`](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/modal_volume_reports) alongside the local [`experiment/recurrent-d3-gatea1/runs/`](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/runs) and [`ARC-AGI-3-Agents/recordings/`](file:///c:/Users/walla/source/repos/ARC-AGI-3-Agents/recordings):

| Category / Location | Count | Producing Code / App | Key Logged Metrics & Purpose |
| :--- | :---: | :--- | :--- |
| **Local H100 Probe & Swarm Runs**<br>[`runs/arc_epoch2_tph1667_binary_probe/20261025T234020Z_e1247446/report.json`](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/runs/arc_epoch2_tph1667_binary_probe/20261025T234020Z_e1247446/report.json)<br>[`runs/tph1667_dense_dialogue/20261026T001947Z_2977cf75/report.json`](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/runs/tph1667_dense_dialogue/20261026T001947Z_2977cf75/report.json)<br>[`runs/baiopenclaw_vliw_gate_swarm/20261026T004051Z_84075257/report.json`](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/runs/baiopenclaw_vliw_gate_swarm/20261026T004051Z_84075257/report.json) | **3** | [`modal_arc_epoch2_tph1667_binary_probe.py`](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/modal_arc_epoch2_tph1667_binary_probe.py)<br>[`modal_tph1667_dense_cluster_and_dialogue.py`](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/modal_tph1667_dense_cluster_and_dialogue.py)<br>[`modal_baiopenclaw_vliw_gate_swarm.py`](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/modal_baiopenclaw_vliw_gate_swarm.py) | Executed on `NVIDIA H100 80GB HBM3`. Logs `pt_outlier_energy_ratio`, `surviving_coherent_modes_out_of_729`, `overlap_collapsed_modes_out_of_729`, `lyapunov_energy`, 99-checkpoint `TPH_1667` scan, and 12-turn `Brain A <-> Brain B` dialogues. |
| **Local D3 Gate A.1 & Corridor Runs**<br>[`runs/d3_20260919T010327Z_ca318456/`](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/runs/d3_20260919T010327Z_ca318456/report.json) .. [`runs/d3_20260920T102328Z_9ebdc6e2/`](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/runs/d3_20260920T102328Z_9ebdc6e2/report.json) | **11** | [`modal_d3_recurrent_loop.py`](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/modal_d3_recurrent_loop.py) | Family A RMS-normalized ($\text{RMS}=2.35$) 19-point $\|p\|$ corridor sweeps on the D3 arm (`entropy_ratio`, `lag1_cosine`, `mc_total_r2`, `perturbation_separation_l2`). |
| **Modal Volume `Quantum_PT` Root Reports**<br>[`arc3_trainer_report.json`](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/modal_volume_reports/arc3_trainer_report.json), [`tph_probe_report.json`](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/modal_volume_reports/tph_probe_report.json), [`epoch2_porter_thomas_report.json`](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/modal_volume_reports/epoch2_porter_thomas_report.json), [`quantum_pt_forensics_20260823_110800.json`](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/modal_volume_reports/quantum_pt_forensics_20260823_110800.json), [`byte_monitor_report.json`](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/modal_volume_reports/byte_monitor_report.json), [`fade_report.json`](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/modal_volume_reports/fade_report.json), [`join_report.json`](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/modal_volume_reports/join_report.json), [`plumbing_report.json`](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/modal_volume_reports/plumbing_report.json), [`d3_20260920T102328Z_report.json`](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/modal_volume_reports/d3_20260920T102328Z_report.json) | **9** | Modal volume `/out/*` and `/reports/*` | ARC-3 22-EEG-tree trainer audit (`arc3_trainer_report.json`), ARC-3 5-game VLIW lane probe (`tph_probe_report.json`), Porter–Thomas spectral forensics (`epoch2_porter_thomas_report.json`). |
| **Modal Volume 3-Arm Corridor Sweeps**<br>[`modal_volume_reports/runs/runs/epoch2_brain/`](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/modal_volume_reports/runs/runs/epoch2_brain) (59 runs)<br>[`modal_volume_reports/runs/runs/poc_tph/`](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/modal_volume_reports/runs/runs/poc_tph) (27 runs)<br>[`modal_volume_reports/runs/runs/poc_qstep/`](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/modal_volume_reports/runs/runs/poc_qstep) (19 runs) | **105** | [`modal_poc_epoch2_brain_corridor.py`](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/modal_poc_epoch2_brain_corridor.py)<br>[`modal_poc_tph_corridor.py`](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/modal_poc_tph_corridor.py)<br>[`modal_poc_qstep_corridor.py`](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/modal_poc_qstep_corridor.py) | 105 historical Modal GPU runs sweeping $(\beta, \lambda, g)$ across `Epoch2_Brain`, `TPH`, and `QStep` arms (`summary.json` + `corridor_sweep.json`). |
| **Physical Hamiltonian Reservoir Benchmark**<br>[`lake-memory/experiments/modal_physical_energy_reservoir.py`](file:///c:/Users/walla/source/repos/lake-memory/experiments/modal_physical_energy_reservoir.py) | **2** (CPU + Live Modal T4) | `modal_run_physical_reservoir_benchmark` (`lake-memory-physical-reservoir`) | Executed both locally (`CPU`, 32-ch cosine drive) and on live `Modal Tesla T4` GPU (`ap-effccW6sF35q0cG72ffGcd`, 64-ch sine drive). |
| **ARC-AGI-3 Agent Game Recordings**<br>[`ARC-AGI-3-Agents/recordings/`](file:///c:/Users/walla/source/repos/ARC-AGI-3-Agents/recordings) | **5** | `ARC-AGI-3-Agents` | JSONL trajectory recordings (`ar25`, `bp35`, `cd82`, `cn04`, `dc22`, `ls20`, `ft09`, `vc33`) consumed by `tph_probe` and `arc3_trainer`. |

---

### 3.3 Priority 1 & Priority 2 — Pinning `modal_physical_energy_reservoir.py` and Closing Its First-Law Energy Balance

#### 1. Pinned Source & Executed Outputs
- **Source File**: [`lake-memory/experiments/modal_physical_energy_reservoir.py`](file:///c:/Users/walla/source/repos/lake-memory/experiments/modal_physical_energy_reservoir.py) (`SHA-256: 261524ce2955df772888ad4d81feff8db49c2ed9515fb161b499abe22f96ab57`)
- **Fixed Parameters** ([lines 66–90](file:///c:/Users/walla/source/repos/lake-memory/experiments/modal_physical_energy_reservoir.py#L66-L90)): $N = 729$, `fstop_period = 33` (`22` active modes at indices $32, 65, 98, \dots, 725$ where `mask[i] = 1.0`; `707` stillness modes where `mask[i] = 0.0`), $m = 1.0$, $\gamma = 0.25$, $\Delta t = 0.05$, $k_{\text{eff}} = 0.00158915$, $\omega_0 = \sqrt{k_{\text{eff}}/m} = 0.0398641443$.
- **Raw Script Outputs ($N_{\text{steps}} = 100$)**:
  - **Local CPU** ([`run_local_benchmark`](file:///c:/Users/walla/source/repos/lake-memory/experiments/modal_physical_energy_reservoir.py#L269-L306), `drive = [cos(2.1*t + 0.2*i)*1.5 for i in range(32)]`):
    - `kinetic_energy_T = 0.055876 J`, `potential_energy_V = 0.000697 J`, `total_energy_E = 0.056572 J`
    - `cumulative_work_in = +1.952353 J`, `cumulative_dissipated = +0.139922 J`, `PLV = 1.0000`
    - **Apparent First-Law Discrepancy**: $W_{\text{in}}^{\text{naive}} - Q_{\text{diss}}^{\text{naive}} = 1.952353 - 0.139922 = \mathbf{1.812431\text{ J}} \neq E_{\text{tot}} = \mathbf{0.056572\text{ J}}$ (an unclosed gap of $+1.755859\text{ J}$, or $32\times$ the state energy).
  - **Live Modal Tesla T4 GPU** ([`modal_run_physical_reservoir_benchmark`](file:///c:/Users/walla/source/repos/lake-memory/experiments/modal_physical_energy_reservoir.py#L240-L263), `drive = [sin(1.5*t + 0.1*i)*2.0 for i in range(64)]`):
    - `kinetic_energy_T = 0.24070269 J`, `potential_energy_V = 0.00920179 J`, `total_energy_E = 0.24990448 J`
    - `cumulative_work_in = +12.84499690 J`, `cumulative_dissipated = +2.59118612 J`, `phase_locking_value_PLV = 0.90911353`
    - **Apparent First-Law Discrepancy**: $W_{\text{in}}^{\text{naive}} - Q_{\text{diss}}^{\text{naive}} = 12.844997 - 2.591186 = \mathbf{10.253811\text{ J}} \neq E_{\text{tot}} = \mathbf{0.249904\text{ J}}$ (an unclosed gap of $+10.003906\text{ J}$, or $41\times$ the state energy).

#### 2. Root-Cause Identification & Exact Mathematical Closure
Auditing [`compute_force`](file:///c:/Users/walla/source/repos/lake-memory/experiments/modal_physical_energy_reservoir.py#L110-L121) and [`step_symplectic_verlet`](file:///c:/Users/walla/source/repos/lake-memory/experiments/modal_physical_energy_reservoir.py#L132-L173) reveals two compounding accounting bugs in how `p_in` and `p_diss` are logged:

1. **Bug A — Unmasked External Drive in `p_in` ($10\times$ Overcount on Stillness Modes)**:
   - In [`compute_force` (line 120)](file:///c:/Users/walla/source/repos/lake-memory/experiments/modal_physical_energy_reservoir.py#L120), the actual driving force applied to the oscillator is attenuated by the F-stop aperture mask $\alpha_i = 0.1 + 0.9\,\text{mask}_i$:
     $$F_{\text{drive}, i}(t) = \alpha_i u_i(t), \qquad \alpha_i = \begin{cases} 1.0, & i \in \{32, 65, 98, \dots, 725\}, \\ 0.1, & \text{otherwise.} \end{cases}$$
   - However, [`step_symplectic_verlet` (line 168)](file:///c:/Users/walla/source/repos/lake-memory/experiments/modal_physical_energy_reservoir.py#L168) computes input power using the **unmasked** `drive_t`:
     ```python
     p_in = torch.sum(drive_t * v).item()  # BUG: omits (0.1 + 0.9 * self.mask)
     ```
   - In the local CPU benchmark, `drive` has length `32` (indices `0..31`). Because the first active mode is at index `32` (`33*1 - 1`), **all 32 driven channels are stillness modes ($\alpha_i = 0.1$)**! Consequently, line 168 overcounts injected work by **exactly $10.000000\times$** (`1.952353 J` vs. the actual masked endpoint work `0.195235 J`).Also, because zero active modes (`32, 65, ...`) receive any drive in the 32-channel CPU test, $q_{\text{active}} = p_{\text{active}} = 0$, so `atan2(0, 1e-12) = 0` for all 22 modes, making `PLV = 1.0000` a trivial $0/0$ artifact on CPU.
   - In the Modal T4 GPU benchmark, `drive` has length `64` (indices `0..63`), which spans **63 stillness modes ($\alpha_i = 0.1$) and 1 active mode (`i = 32`, $\alpha_{32} = 1.0$)**, causing line 168 to overcount injected work by **$4.506192\times$** (`12.844997 J` vs. `2.850521 J`).
   - Simply replacing `drive_t` with `f_aperture_drive` in `p_in` reduces the energy-balance residual from $+1.755859\text{ J}$ to **$-0.001259\text{ J}$ ($2.23\%$)** on CPU, and from $+10.003906\text{ J}$ to **$+0.009431\text{ J}$ ($3.77\%$)** on Modal T4.

2. **Bug B — Right-Endpoint Velocity $v_{n+1}$ & Half-Step Force Lag vs. Exact Symplectic Verlet Quadrature**:
   - The remaining $2\text{--}3.8\%$ residual comes from evaluating power at the end-of-step velocity $v_{n+1}$ (`p_in = sum(f_ap * v_{n+1})`), whereas [`step_symplectic_verlet` (lines 150–159)](file:///c:/Users/walla/source/repos/lake-memory/experiments/modal_physical_energy_reservoir.py#L150-L159) advances momentum via:
     $$p_{n+1/2} = p_n + \frac{\Delta t}{2} F_{n-1}, \qquad q_{n+1} = q_n + \frac{p_{n+1/2}}{m}\Delta t, \qquad p_{n+1} = p_{n+1/2} + \frac{\Delta t}{2} F_n.$$
   - Therefore, the exact discrete kinetic energy change across step $n$ is:
     $$\Delta T_n = \frac{\|p_{n+1}\|_2^2 - \|p_n\|_2^2}{2m} = \left\langle \bar{v}_n, \, \bar{F}_n \right\rangle \Delta t, \qquad \bar{v}_n = \frac{p_n + p_{n+1}}{2m}, \qquad \bar{F}_n = \frac{F_{n-1} + F_n}{2},$$
     and the exact discrete potential energy change is $\Delta V_n = \frac{k_{\text{eff}}}{2}(\|q_{n+1}\|_2^2 - \|q_n\|_2^2) = -\langle \bar{F}_{\text{rest}, n}, v_{n+1/2}\rangle \Delta t$.
   - Summing $\Delta E_n = \Delta T_n + \Delta V_n$ from $n=0$ to $N-1$ gives the exact discrete First Law for this integrator:
     $$E_N - E_0 = \underbrace{\sum_{n=0}^{N-1} \langle \bar{v}_n, \bar{F}_{\text{drive}, n}\rangle \Delta t}_{W_{\text{in}}^{\text{exact}}} - \underbrace{\sum_{n=0}^{N-1} \langle \bar{v}_n, -\bar{F}_{\text{diss}, n}\rangle \Delta t}_{Q_{\text{diss}}^{\text{exact}}} + \underbrace{\sum_{n=0}^{N-1} \langle \bar{v}_n - v_{n+1/2}, \bar{F}_{\text{rest}, n}\rangle \Delta t}_{\Delta E_{\text{symp}}}.$$

| Benchmark Regime ($N_{\text{steps}} = 100$) | Naive Unmasked $W_{\text{in}}^{\text{naive}}$ (J) | Masked Endpoint $W_{\text{in}}^{\text{masked}}$ (J) | Exact Verlet $W_{\text{in}}^{\text{exact}}$ (J) | Exact Verlet $Q_{\text{diss}}^{\text{exact}}$ (J) | Symplectic Shadow $\Delta E_{\text{symp}}$ (J) | True Final Energy $E_{\text{tot}}$ (J) | Exact First-Law Closure Residual $|E_{\text{tot}} - \hat{E}_{\text{tot}}|$ (J) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Local CPU (`32`-ch $\cos$ drive)** | `1.952353` ($10.00\times$) | `0.195235` | `0.19517386` | `0.13860207` | `+5.99e-7` | `0.05657239` | **`4.86e-17 J`** |
| **Modal Tesla T4 (`64`-ch $\sin$ drive)** | `12.844997` ($4.51\times$) | `2.850521` | `2.83420832` | `2.58429692` | `-6.93e-6` | `0.24990447` | **`2.80e-15 J`** |

---

### 3.4 Priority 3 — Code-Level Audit & Null-Model Controls for "Coherent Modes (`240`)", "Outliers (`1228` / `204`)", and `lyapunov_energy`

#### 1. What `surviving_coherent_modes_out_of_729 = 240` Actually Counts
- **Producing Code**: [`modal_arc_epoch2_tph1667_binary_probe.py` (lines 764–775)](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/modal_arc_epoch2_tph1667_binary_probe.py#L764-L775):
  ```python
  x_left = x_left * (TARGET_RMS / (x_left.pow(2).mean().sqrt() + 1e-8))
  ...
  x_right = x_right * (TARGET_RMS / (x_right.pow(2).mean().sqrt() + 1e-8))
  cos_lr = float(F.cosine_similarity(x_left, x_right, dim=-1).item())
  trit_l = x_left[0].round().clamp(-1, 1)
  trit_r = x_right[0].round().clamp(-1, 1)
  overlap_cancel_729 = int(((trit_l + trit_r) == 0).sum().item())
  surviving_coherent_729 = int(((trit_l == trit_r) & (trit_l != 0)).sum().item())
  ```
- **Metric Definition**: Both `x_left` and `x_right` are normalized to `TARGET_RMS = 2.35` in $\mathbb{R}^{729}$ at every step $\tau$. Calling `.round().clamp(-1, 1)` maps each coordinate $x_i$ to a ternary value in $\{-1, 0, +1\}$ using the $\pm 0.5$ rounding boundary:
  $$\text{trit}(x_i) = \begin{cases} -1, & x_i < -0.5, \\ 0, & |x_i| \le 0.5, \\ +1, & x_i > +0.5. \end{cases}$$
  `surviving_coherent_729` counts coordinates where both arms have the same non-zero sign ($\text{trit}_L = \text{trit}_R \in \{-1, +1\}$), while `overlap_cancel_729` counts coordinates where $\text{trit}_L + \text{trit}_R = 0$ (either both $0$, or $+1$ and $-1$).
- **Null-Model Control (Two Independent Isotropic Vectors at $\text{RMS} = 2.35$ in $\mathbb{R}^{729}$)**:
  - In Stage 5 of [`runs/arc_epoch2_tph1667_binary_probe/20261025T234020Z_e1247446/report.json`](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/runs/arc_epoch2_tph1667_binary_probe/20261025T234020Z_e1247446/report.json), `left_right_cosine` across all 11 sampled steps $\tau \in \{0, 5, 10, 16, 17, 18, 25, 30, 31, 32, 34\}$ is near zero (`-0.06238` to `+0.00312`), meaning `x_left` and `x_right` are nearly orthogonal/uncorrelated.
  - Under the analytical Gaussian null model $X_L, X_R \stackrel{\text{i.i.d.}}{\sim} \mathcal{N}(0, 2.35^2)$ in $\mathbb{R}^{729}$ (verified by a 10,000-trial Monte Carlo simulation on the exact sphere $S^{728}(\sqrt{729}\cdot 2.35)$ in [`verify_reservoir_energy_and_null_controls.py`](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/research/verify_reservoir_energy_and_null_controls.py)):
    - $p_0 = \mathbb{P}(|X| \le 0.5) = 0.16849$, $p_+ = p_- = \mathbb{P}(X > 0.5) = 0.41575$.
    - $\mathbb{P}(\text{surviving coherent}) = p_+^2 + p_-^2 = 0.34570 \implies \mathbb{E}[\text{surviving\_coherent\_729}] = \mathbf{252.02 \pm 12.84}$ (Monte Carlo 5th–95th percentile: **`[231, 273]`**).
    - $\mathbb{P}(\text{overlap cancel}) = p_0^2 + 2p_+ p_- = 0.37409 \implies \mathbb{E}[\text{overlap\_cancel\_729}] = \mathbf{272.71 \pm 13.06}$.
  - In the H100 report, `surviving_coherent_modes_out_of_729` ranges from `238` to `248` (mean **`241.82`**, hitting `240` at $\tau=0$ and $\tau=16$, which has a null $z$-score of **$z = -0.94$**), and `overlap_collapsed_modes_out_of_729` ranges from `266` to `296` (mean **`278.09`**, null $z$-score **$z = +0.41$**).
  - **Audit Conclusion**: The `~240` surviving coherent mode count is completely explained ($|z| < 1$) by thresholding two uncorrelated $\text{RMS}=2.35$ vectors in $\mathbb{R}^{729}$ at $\pm 0.5$. It is a statistical consequence of `TARGET_RMS = 2.35` and `.round().clamp(-1, 1)`, not an intrinsic $E_8$ ($240$ roots) or 4D tesseract ($4^4 - 2^4 = 240$ surface cells) invariant.

#### 2. What `cutoff_idx = 1228` and `204` (`pt_outlier_energy_ratio`) Actually Count
- **Producing Code**: [`modal_arc_epoch2_tph1667_binary_probe.py` (lines 360–369)](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/modal_arc_epoch2_tph1667_binary_probe.py#L360-L369) and [`modal_tph1667_dense_cluster_and_dialogue.py` (lines 370–379)](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/modal_tph1667_dense_cluster_and_dialogue.py#L370-L379):
  ```python
  cutoff_pt = int(N * 0.8)
  outlier_e = float(proj_energy[:, cutoff_pt:].sum().item())
  total_e = float(proj_energy.sum().item()) + 1e-12
  ```
- **Metric Definition & Null Control**: `cutoff_pt = int(N * 0.8)` is a hardcoded 80%/20% index split on the sorted eigenvectors of $W^T W$:
  - For `Stitched 729` ($N = 1536$): `cutoff_idx = int(1536 * 0.8) = 1228`, leaving $1536 - 1228 = 308$ top eigenvectors. An isotropic random vector has expected energy fraction $308 / 1536 = \mathbf{0.20052}$. The measured H100 values are **`0.1859` to `0.2352`**.
  - For `TPH_1667` ($N = 256$): `cutoff_idx = int(256 * 0.8) = 204`, leaving $256 - 204 = 52$ top eigenvectors. An isotropic random vector has expected energy fraction $52 / 256 = \mathbf{0.203125}$. The measured H100 values across all 99 checkpoints are **`0.1869` to `0.1890`** — slightly *below* the isotropic baseline.

#### 3. What `lyapunov_energy` and `dominant_key729 = 378 / 364` Actually Compute
- **Producing Code**: [`modal_baiopenclaw_vliw_gate_swarm.py` (lines 72, 103–109, 559–570)](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/modal_baiopenclaw_vliw_gate_swarm.py#L103-L109):
  - `lyapunov_energy` is a 3-oscillator Kuramoto cosine potential evaluated on the first 3 coordinates of `chair_7` (`consciousness_dims`) at token 0:
    $$H_{\text{Lyap}}(p_1, p_2, p_3) = 6 - 2\cos(p_1 - p_2) - 2\cos(p_1 - p_3) - 2\cos(p_2 - p_3), \qquad (p_1, p_2, p_3) = \text{chair\_7}[0, :3].$$
  - In `rule30_single_seed_horizon_gate`, Turn 1's `dominant_key729 = 378` is explicitly assigned by a hardcoded override at [line 562–563](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/modal_baiopenclaw_vliw_gate_swarm.py#L562-L563) (`if turn == 1 and command_name == "rule30_single_seed_horizon_gate": dom_729 = gt["right_6trit"][17] # 378`), while Turn 4's unlock (`dominant_key729 = 364`, `lyapunov_energy = 0.1042`) occurs when `trits_a[:12]` mode-collapses onto `364` (`[364, 364, 312, 364, ...]`), which is in the hardcoded set `CERTIFIED_729_KEYS = {364, 378, 405, 406, 416, 504, 567, 648}` ([line 72](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/modal_baiopenclaw_vliw_gate_swarm.py#L72)).

---

### 3.5 Priority 4 — Forensic Documentation of Decoder & Readout Collapse

Across the recovered H100 and Modal volume reports, the upstream reservoirs and feature extractors produce non-trivial continuous trajectories, but **every downstream discrete readout / decoder exhibits severe mode collapse or static-prior domination**:

1. **`SwarmBridgedModel` Unmuted Autoregressive Generation — Constant Token `2` Collapse**:
   - **Evidence**: [`runs/arc_epoch2_tph1667_binary_probe/20261025T234020Z_e1247446/report.json`](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/runs/arc_epoch2_tph1667_binary_probe/20261025T234020Z_e1247446/report.json) (`stages.stage3_unmuted_bridge_and_speech_dialogues`), produced by [`modal_arc_epoch2_tph1667_binary_probe.py` (lines 528–568)](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/modal_arc_epoch2_tph1667_binary_probe.py#L528-L568).
   - **Failure Mode**: Across all 4 distinct input streams (`arc_fracture_64x64`, `rule30_single_seed`, `binary_alt_0101_chair`, `gateway_496_handshake`), greedy 16-step generation emits the **exact same token ID `2` sixteen times in a row**:
     - `emitted_token_ids_16 = [2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2]` (`unique_tokens_emitted = 1`)
     - `emitted_lsd_string = "[2][2][2][2][2][2][2][2][2][2][2][2][2][2][2][2]"`
     - `emitted_binary_parity = "0000000000000000"`

2. **`TPH_1667` Checkpoints — Near-Uniform Softmax Entropy (`0.999`) Paired with 2-Token Argmax Collapse**:
   - **Evidence**: [`runs/arc_epoch2_tph1667_binary_probe/20261025T234020Z_e1247446/report.json`](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/runs/arc_epoch2_tph1667_binary_probe/20261025T234020Z_e1247446/report.json) (`stage4_tph_1667_brain_lineup`) and [`runs/tph1667_dense_dialogue/20261026T001947Z_2977cf75/report.json`](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/runs/tph1667_dense_dialogue/20261026T001947Z_2977cf75/report.json) (`stage4_closed_loop_12turn_dialogues`).
   - **Failure Mode**:
     - Every sampled `TPH_1667` checkpoint fails Gate A.1 (`entropy_ratio < 0.90`), logging `entropy_ratio_1000_arc = 0.99851..0.99926` and `entropy_ratio_729_r30 = 0.99649..0.99660` (nearly flat logits).
     - Because small static biases dominate nearly flat logits under `argmax`, `TPH_1667` (`tph_model_k8s_20250804_231651.pth`) emits the **exact same 12-token header `[539, 539, 900, 539, 539, 900, 900, 900, 539, 539, 900, 539]` on all 12 turns** of both closed-loop dialogues (`unique_brain_b_head12_sequences_across_12_turns = 1`), completely insensitive to `Brain A`'s changing input!
     - Checkpoint `tph_model_k8s_20250805_012827.pth` collapses its 35-step binary parity string to all ones (`"11111111111111111111111111111111111"`).
     - Notice also why `brain_b_aab_grammar_ratio` is high (`0.5238`): a sequence repeating `539, 539, 900` is a static `A, A, B` loop (`539 == 539 != 900`), so the `aab_grammar_ratio` metric rewards 2-token oscillation rather than linguistic structure.

3. **`Stitched 729` (`Brain A`) Closed-Loop Feedback Collapse**:
   - **Evidence**: [`runs/tph1667_dense_dialogue/20261026T001947Z_2977cf75/report.json`](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/runs/tph1667_dense_dialogue/20261026T001947Z_2977cf75/report.json) (`stage4_closed_loop_12turn_dialogues`).
   - **Failure Mode**: On Turn 1, `Brain A` emits 7–8 distinct 729-keys in its first 12 positions (`[640, 648, 595, 364, 648, 0, ...]`), but under closed-loop XOR feedback with `Brain B`'s static `[539, 539, 900, ...]` output, `Brain A` collapses by Turn 12 onto just 2 unique keys in its 12-token header (`[416, 416, 0, 416, 416, 0, ...]` on Rule 30; `[364, 364, 312, 364, 364, 312, ...]` on ARC fracture) and its 35-bit parity string collapses to `34` zeros and `1` one (`"00000000000000000000000000100000000"`).

4. **`tph_probe_report.json` — Static `"store"` Lane Winner (`80/80` on 4 of 5 Games)**:
   - **Evidence**: [`modal_volume_reports/tph_probe_report.json`](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/modal_volume_reports/tph_probe_report.json#L12-L118).
   - **Failure Mode**: The checkpoint's static baseline lane distribution (`checkpoint_lanes`) already peaks on `"store"` (`0.209305`), and board-to-checkpoint cosine similarity stays between `0.9074` and `0.9996`. Consequently, `"store"` wins `80/80` steps (`100%`) on `ar25`, `cd82`, `cn04`, and `dc22`, and `46/80` (`57.5%`) on `bp35`.

5. **`arc3_trainer_report.json` — `16/22` Inert EEG Trees & Zero Positive Labels**:
   - **Evidence**: [`modal_volume_reports/arc3_trainer_report.json`](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/modal_volume_reports/arc3_trainer_report.json#L2-L206).
   - **Failure Mode**: Out of the 22 evolved EEG trees evaluated on ARC-3 game states, **16 trees are completely inert** (`distinct_outputs = 1`, `max == min`), and the training/validation dataset has `positive_labels = 0` (`train_positive = 0/30`, `val_positive = 0/10`), resulting in `train_score = 0.0`, `val_score = 0.0`. As the report's own `interpretation` field notes: *"The 22 trees were fitted to EEG amplitudes. Sharing an index space with game boards makes them computable here, not correct here."*

---

### 3.6 Priority 5 — Status of Geometric Correspondences ($256 \leftrightarrow 6 \leftrightarrow 729 \leftrightarrow 240$, $E_8$, 22-Channel) and the Yang–Mills Mass Gap

#### 1. Geometric Correspondences Must Be Treated as Hypotheses Pending Explicit Mappings and Controls
Across the project, several numerical coincidences appear between architectural dimensions and combinatorial/geometric objects:
- **$256 = 4^4$**: Hidden dimension of `TPH_1667` (`h_dim = 256`) vs. the $4^4 = 256$ cubies of a 4D Tesseract Rubik's cube.
- **$6 = \binom{4}{2}$ and $729 = 3^6$**: The 6 rotation planes of a 4D tesseract (`XY, XZ, XW, YZ, YW, ZW`) or 6 trits in $\{-1, 0, +1\}^6$ vs. the 729-dimensional `Quantum Mesh` / `Stitched 729` head.
- **$240 = 4^4 - 2^4 = |R(E_8)|$**: The 240 surface cubies of a $4^4$ tesseract and the 240 roots of the $E_8$ lattice vs. `surviving_coherent_modes_out_of_729 = 240` in Stage 5 of the binaural probe.
- **$22 = \lfloor 729 / 33 \rfloor$**: The 22 active Period-33 F-stop modes in `PhysicalReservoirGPU` vs. the 22 EEG trees in `arc3_trainer`.

**Scientific Status**:
- Sharing an integer dimension ($256$, $729$, $240$, $22$) does **not** establish a mathematical isomorphism or equivariant representation.
- Specifically:
  1. In [`modal_arc_epoch2_tph1667_binary_probe.py` (line 600)](file:///c:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/modal_arc_epoch2_tph1667_binary_probe.py#L600), the map from `TPH_1667` ($256\text{-D}$) to the $729\text{-D}$ reservoir is a random Gaussian matrix `nn.Linear(256, 729, bias=False)` initialized with `torch.manual_seed(42)` and $\mathcal{N}(0, 0.02^2)$—not a hyperoctahedral ($B_4$) or $E_8$ lattice embedding.
  2. As shown in Section 3.4(1), the number `240` in `surviving_coherent_modes_out_of_729` arises from rounding two uncorrelated $\text{RMS}=2.35$ vectors in $\mathbb{R}^{729}$ at $\pm 0.5$ (null expectation $252.02 \pm 12.84$, $z = -0.94$).
  3. Therefore, the $256 \leftrightarrow 6 \leftrightarrow 729 \leftrightarrow 240$ tesseract/$E_8$/22-channel correspondences must be treated strictly as **design hypotheses** until an explicit group-equivariant homomorphism is constructed and shown to outperform random-projection and null-threshold controls on held-out tasks.

#### 2. Why a Positive Oscillator Floor $\omega_0 = \sqrt{k_{\text{eff}}/m} > 0$ Is Not a Yang–Mills Mass-Gap Result
In [`lake-memory/experiments/modal_physical_energy_reservoir.py` (lines 88–90)](file:///c:/Users/walla/source/repos/lake-memory/experiments/modal_physical_energy_reservoir.py#L88-L90), the code sets:
```python
self.k_eff = 0.00158915
self.omega_0 = math.sqrt(self.k_eff / self.mass)
self.mass_gap_floor = self.omega_0  # hbar = 1 -> 0.0398641443
```
- **What $\omega_0 = 0.0398641443 > 0$ actually is**: It is the natural angular frequency of 729 uncoupled classical 1D linear harmonic oscillators $m\ddot{q}_i + \gamma\dot{q}_i + k_{\text{eff}} q_i = F_i(t)$ whose spring constant $k_{\text{eff}} = 0.00158915 > 0$ was hardcoded as a positive float. Any classical harmonic oscillator with $k > 0$ and $m > 0$ trivially has $\omega_0 = \sqrt{k/m} > 0$.
- **Why this does not address the Clay Yang–Mills Existence and Mass Gap problem**:
  1. **Classical Finite-Dimensional ODE vs. 4D Quantum Field Theory**: `PhysicalReservoirGPU` integrates a classical, finite-dimensional ($N=729$), uncoupled linear ODE in $\mathbb{R}^{729}$. The Clay Yang–Mills problem requires constructing a non-trivial relativistic **quantum field theory** in 4-dimensional spacetime satisfying the Wightman or Osterwalder–Schrader axioms for a compact non-Abelian gauge group $G$ (such as $SU(3)$).
  2. **Hardcoded Quadratic Curvature vs. Non-Perturbative Quantum Spectral Gap**: In classical Yang–Mills theory, tree-level gluons are **massless** ($k_{\text{tree}} = 0$). The quantum mass gap $\Delta > 0$ must emerge non-perturbatively in the continuum limit ($a \to 0$) as the spectral gap of the quantum Hamiltonian $\hat{H}$ above the vacuum state $|\Omega\rangle$ ($\text{Spec}(\hat{H}) \subset \{0\} \cup [\Delta, \infty)$), overcoming ultraviolet renormalization without inserting an explicit quadratic mass term $\frac{1}{2}k_{\text{eff}} q^2$ by hand.
  3. **Requirement for Formal Bridge**: Unless a rigorous continuum-limit reconstruction theorem and spectral-transfer proof connect a lattice gauge transfer matrix to the operator spectrum of $\hat{H}$, a positive frequency parameter $\omega_0 = \sqrt{k_{\text{eff}}/m}$ in a finite oscillator benchmark remains a useful engineering stability floor for the reservoir—not a proof of the Yang–Mills mass gap.
