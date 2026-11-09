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
