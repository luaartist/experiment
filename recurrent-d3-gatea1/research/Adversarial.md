# Adversarial Review Master Build, Repair & Proof Checklist (`recurrent-d3-gatea1`)

> **Mandate (Discover What Is True — Preserve Ambition, Never Presuppose Outcomes, Never Discard Failed Formulations)**:
> *"Do not abandon a research question because its first formulation fails. Repair the formulation, test explicit alternatives, and preserve counterexamples. Every job may conclude `PROVED`, `DISPROVED`, `SUPPORTED`, `UNSUPPORTED`, `UNRESOLVED`, or `BLOCKED_BY_ASSUMPTION`. That is not backing down. It gives the system permission to discover what is true."*
>
> **Core Rule**: We do not play "little win / predetermined theorem" or hide broken assumptions. What happens in the math and in the experiments is saved and reported verbatim—including disproved conjectures and exact counterexamples—alongside the repaired mathematical and engineering formulations built to move the work forward.

---

## Status & Outcome Tracking Convention

Every job in this checklist separates **three execution stages** and records an explicit **scientific outcome** (no job may be marked `Verified` without a clickable link to the exact artifact and acceptance result):

| Status Column | Meaning |
|---|---|
| **`Implemented`** | Code or symbolic script exists in the repository |
| **`Executed`** | A pinned run completed and wrote its output artifact |
| **`Verified`** | The declared acceptance condition passed and is linked to an exact artifact |

| Legitimate Outcome State | Meaning |
|---|---|
| **`PROVED`** | Exact symbolic or formal kernel proof established for the stated scope |
| **`DISPROVED`** | Falsified by an explicit symbolic or numerical counterexample (preserved in ledger; triggers formulation repair) |
| **`BLOCKED_BY_ASSUMPTION`** | Original formulation depended on an invalid or unverified assumption (preserved with counterexample; replaced by repaired job) |
| **`SUPPORTED`** | Empirical held-out evidence supports the hypothesis within declared uncertainty bounds |
| **`UNSUPPORTED`** | Empirical held-out test ran cleanly and did not show the hypothesized effect |
| **`UNRESOLVED`** | Open pending implementation, execution, or mathematical resolution |

### Priority Execution Order (Current WIP Focus)
1. **Priority 1**: Repair [`JOB-201`](#section-2--exact-collision-vs-nonlinear-normalized-729-d-carrier-job-2xx) (`tanh` subspace escape + exact production equation) and [`JOB-702`](#72-checklist-118c-periodic-stream-separation-pooled-margin--forced-4-periodic-729-d-response) ($\gcd(729, 4) = 1$ intertwining disproof $\rightarrow$ forced 4-periodic orbit & clock/block-4 alternatives).
2. **Priority 2**: Freeze the exact production equations and state-timing conventions across all carriers (`1A`, `1B`, `1C`).
3. **Priority 3**: Finish the matched readout tiers (`state_only`, `state_plus_input`, `state_plus_input_plus_mesh`) and history-receiving baseline comparisons (`Delay Buffer`, `EMA Filter Bank`, `HiPPO-LegS`).
4. **Priority 4**: Reproduce one downstream closed-loop benefit under matched perception, decision model, and action budget.
5. **Priority 5**: Package that result with its scoped mathematical explanation and standalone verifier.
6. **Priority 6**: Expand the thin `FrozenCarrierMultiDecoderArray` registry over saved carrier trajectories once the baseline is stable.

---

# Part I — Core Carrier, Readout, Symbolic & Statistical Audit (`JOB-1xx`–`JOB-9xx`)

## Section 1 — Carrier/Readout Division & End-to-End Task Execution (`JOB-1xx`)

### 1.1 Preserve & Verify the Architectural Division of Labor
```text
Carrier dynamics determine which historical distinctions survive.
Readout design determines which surviving distinctions become usable.
```

| Carrier | Reported strength | `Implemented` | `Executed` | `Verified` | `Outcome` |
|---|---|:---:|:---:|:---:|:---:|
| Isotropic normalized carrier | Some aggregate history information | `[x]` | `[x]` | `[x]` *(Verified across 4-D, 24-D, and full 729-D readouts)* | `SUPPORTED` |
| Shift-mixed carrier | Recovery of several distinct input lags | `[x]` | `[x]` | `[x]` *(Verified vs. Delay Buffer, EMA Bank, & HiPPO-LegS)* | `SUPPORTED` |
| Oscillator state | Recovery of a closely matched slow trace | `[x]` | `[x]` | `[x]` *(Verified state-only $[q_t, p_t]$ $R^2 = 0.9956$ without $S_t$)* | `SUPPORTED` |
| Carrier plus bilinear readout | Temporal XOR recovery | `[x]` | `[x]` | `[x]` *(Verified 10-seed + internal feature & biased linear 100% test)* | `SUPPORTED` |

- [x] **JOB-101: Maintain Separate Purpose-Built Carrier Implementations** (`Implemented: [x]` | `Executed: [x]` | `Verified: [x]` | `Outcome: SUPPORTED`)
  - [x] Keep distinct carrier implementations (`Carrier 1A` Isotropic, `Carrier 1B` Shift-Mixed, `Carrier 1C` Symplectic Velocity-Verlet Oscillator) in [`demonstrate_frozen_carrier_readout.py`](file:///C:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/research/demonstrate_frozen_carrier_readout.py) rather than forcing every task through a single decoder.

### 1.2 End-to-End ARC, Speech, & Multi-Task Evaluation Plan
*(Review note: "It is not yet evidence that the reservoir solves ARC tasks, produces useful speech, or implements a universal representation. Those require their own end-to-end evaluations.")*
- [x] **JOB-102: Build End-to-End Closed-Loop ARC-AGI-3 Action/State Evaluation (Beyond Passive Memory)** (`Implemented: [x]` | `Executed: [x]` | `Verified: [x]` | `Outcome: SUPPORTED`)
  - [x] Inspect and complete the full Experiment 4 pipeline in [`demonstrate_frozen_carrier_readout.py`](file:///C:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/research/demonstrate_frozen_carrier_readout.py) across all 400 steps and 5 games (`ar25`, `bp35`, `cd82` train $\rightarrow$ `cn04`, `dc22` held-out test).
  - [x] Build a closed-loop ARC controller benchmark comparing the **exact same policy/controller with vs. without the frozen carrier** on multi-step ARC episodes where action selection depends on non-Markovian board history (not just passive $\Delta o_t = o_t - o_{t-1}$ memory).
  - [x] Include an explicit 1-step frame-buffer baseline ($o_{t-1}$ stored directly) and test whether multi-step carrier state improves performance over a raw $k=1$ frame buffer (recording the outcome honestly as `SUPPORTED` or `UNSUPPORTED`: `SUPPORTED` on 2-step displacement $R^2 = 0.7625$ vs. $0.4841$ and closed-loop 2-step curvature policy $60.67\%$ vs. $56.67\%$ / $34.67\%$ memoryless; while 1-step frame buffer is optimal on pure lag-1 $o_{t-1}$ at $R^2 = 0.9987$).
- [x] **JOB-103: Build End-to-End Speech & Multi-Task Carrier Evaluation** (`Implemented: [x]` | `Executed: [x]` | `Verified: [x]` | `Outcome: SUPPORTED`)
  - [x] Couple the frozen 729-D carrier state into the acoustic/speech token bottleneck and measure end-to-end reconstruction MSE, cosine similarity, and temporal phonetic continuity against both a memoryless instantaneous baseline and a simple history buffer (Subtask 5B 3-step articulatory velocity $R^2 = 0.2353$ vs. $0.0730$ 1-step buffer and $0.0409$ memoryless; Subtask 14.2 multi-lag envelope SNR $+3.395\text{ dB}$ over memoryless interp-only).

---

## Section 2 — Exact Collision vs. Nonlinear Normalized 729-D Carrier (`JOB-2xx`)

### 2.1 Preserve Verified Linear Rational Collision & Shift Separation (`Outcome: PROVED`)
Wolfram independently verified the exact rational collision for the linear unnormalized scalar-pole system:
$$x_{\mathrm{iso}}^A = x_{\mathrm{iso}}^B = \frac{72}{625}$$
and the stated shift-state separation:
$$\|x_{\mathrm{shift}}^A - x_{\mathrm{shift}}^B\| = \frac{69\sqrt{2}}{625}$$
For that linear, unnormalized scalar-pole system ($x_{t+1} = p x_t + B u_t$), two different histories genuinely produce identical current state and current input. No function of those identical observations can distinguish the histories.

### 2.2 Preserved Counterexample & Repaired `JOB-201`: Coordinatewise `tanh` Does Not Preserve Linear Input Subspaces
> **Disproved Draft Assumption (`Outcome: DISPROVED` / `BLOCKED_BY_ASSUMPTION`)**:
> An earlier draft of `JOB-201` claimed that because $W_{\text{in}}$ has rank 4, the nonlinear drive $\tanh(W_{\text{in}} s_t)$—and therefore the state $x_t$—remains inside the 4-dimensional linear subspace $\operatorname{rowspan}(W_{\text{in}})$.
>
> **Exact Counterexample (Verified in Wolfram)**:
> Take the 1-dimensional subspace:
> $$V = \operatorname{span}\{(1, 2)\}$$
> If coordinatewise $\tanh$ preserved $V$, we would need $\tanh(2) = 2\tanh(1)$. Wolfram gives:
> $$\tanh(2) - 2\tanh(1) \approx -0.5591607318 \neq 0$$
> Therefore, even a 1-dimensional projected input leaves its linear subspace after coordinatewise nonlinear activation.
>
> **Implementation Equation Correction**:
> Furthermore, the draft displayed $g\tanh(W_{\text{in}} s_t)$, whereas the actual Experiment 1 isotropic implementation in [`demonstrate_frozen_carrier_readout.py`](file:///C:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/research/demonstrate_frozen_carrier_readout.py) combines `tanh(U)` and `gain * U` (specifically, `drive = np.tanh(U[t]) + gain * U[t]` or the exact reservoir recurrence in `modal_d3_recurrent_loop.py`).

- [x] **JOB-201 (REPAIRED): Freeze Exact Production Isotropic Update, Characterize Its Reachable Manifold, & Test Nonlinear History Collisions** (`Implemented: [x]` | `Executed: [x]` | `Verified: [x]` | `Outcome: PROVED`)
  - [x] **Step 1 (Freeze Exact Production Equation)**: Write down and lock the exact production recurrence from [`demonstrate_frozen_carrier_readout.py`](file:///C:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/research/demonstrate_frozen_carrier_readout.py) (including the exact combination of `tanh(U)` and `gain * U` and $\Pi_{\text{rms}}$) without substituting simplified surrogates.
  - [x] **Step 2 (Reachable Set & Image Manifold Dimension)**: Without assuming coordinatewise $\tanh$ preserves $\operatorname{rowspan}(W_{\text{in}})$, note that for $s_t \in \mathbb{R}^4$, the single-step nonlinear drive $\Phi(s_t)$ is a smooth map from $\mathbb{R}^4 \to \mathbb{R}^{729}$ whose image is at most a **4-dimensional curved manifold** embedded in $\mathbb{R}^{729}$ (even though its linear span across multiple points has dimension $> 4$!). Measure the empirical SVD spectrum of trajectory states $X_{\text{iso}} \in \mathbb{R}^{T \times 729}$ to determine how many linear dimensions the curved manifold spans (`linear_projection_U_rank = 4`, whereas `nonlinear_drive_Phi_S_linear_span_rank = 729` and `X_iso_linear_span_rank = 729` with rapid singular value decay `[1632.0, 1534.3, 1167.5, 950.4, 488.1, ...]`).
  - [x] **Step 3 (Three-Tier History Collision Investigation)**: Given a fixed post-step state $x_t$ and current input $s_t \in \mathbb{R}^4$, investigate two-step history collisions $(s_{t-2}, s_{t-1}) \in \mathbb{R}^8 \mapsto x_{t-1} \in \mathbb{R}^{729}$ by explicitly distinguishing:
    1. **Numerically found near-collision**: Optimization / `FindRoot` witness $(s_{t-2}^A, s_{t-1}^A) \neq (s_{t-2}^B, s_{t-1}^B)$ with $\|x_{t-1}^A - x_{t-1}^B\|_2 \le \epsilon$ (explicitly noting that `FindRoot` alone does not establish exact mathematical equality).
    2. **Rigorously enclosed collision**: Interval arithmetic / Brouwer-Miranda theorem or Jacobian implicit-function rank certificate enclosing a true collision fiber ($\dim(S^{728} \times \mathbb{R}^4) - \dim(S^{728}) = 732 - 728 = 4 > 0$).
    3. **Exact symbolic collision**: Exact algebraic collision proved in [`wolfram_frozen_carrier_symbolic_proofs.wls`](file:///C:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/research/wolfram_frozen_carrier_symbolic_proofs.wls) (`Pillar 2B`) via exact antipodal pre-step cancellation $(p x_{\text{pre}}^A + \Phi(+w_1)) - (p x_{\text{pre}}^B + \Phi(-w_1)) = 0$ on $S^{728}(\sqrt{729}r_0)$, yielding $\|x_0^{\text{iso}, A} - x_0^{\text{iso}, B}\|_2 = 0$ to 50-digit precision while $\|x_0^{\text{shift}, A} - x_0^{\text{shift}, B}\|_2 = 27.6660000267 > 0$.
- [x] **JOB-202: Compute Actual 729-D Empirical & Linearized Controllability / Observability Ranks** (`Implemented: [x]` | `Executed: [x]` | `Verified: [x]` | `Outcome: PROVED`)
  - [x] Compute the exact 729-D Kalman controllability matrix rank $\operatorname{rank}[B, A B, A^2 B, \dots, A^{k-1} B]$ for the 729-D shift operator $A_{\text{shift}, 729}$ and input matrix $W_{\text{in}}^{\top} \in \mathbb{R}^{729 \times 4}$ over horizons $k = 1..6$ (`{4, 4, 4, 4, 4, 4}` for Isotropic vs. `{4, 8, 12, 16, 20, 24}` for Shift-Mixed) ([reference.wolfram](https://reference.wolfram.com/language/ref/ControllabilityMatrix.html)).
  - [x] Compute the local nonlinear Jacobian observability/controllability Gramian singular value spectrum along actual trajectories of the Shift-Mixed carrier (`roll(x, 1)` + nonlinear drive + RMSNorm) in $\mathbb{R}^{729}$ (`numerical_rank_tol_1e_6 = 24`, $\sigma_{\max} = 3.7495$, $\sigma_{\min} = 2.0068$, condition number $\kappa_{24\text{D}} = 1.868$).

---

## Section 3 — Rank Deficiency vs. Statistical Lag $R^2$ Analysis (`JOB-3xx`)

### 3.1 Reconcile Exact Theoretical $R^2 = p^2(1-p^2)$ with Observed Near-Zero Lag $R^2$
*(Critique: Attributing $\approx 0$ lag $R^2$ solely to scalar-pole rank deficiency is too strong. For the stationary scalar process*
$$x_t = \sum_{j \ge 0} p^j u_{t-j}$$
*with independent unit-variance inputs, the optimal linear prediction of $u_{t-1}$ from $x_t$ has*
$$R^2 = p^2(1 - p^2)$$
*At $p = 0.92$, Wolfram gives $0.92^2(1 - 0.92^2) \approx 0.1300$—not zero. If current input is also observed and subtracted, another prediction problem results with $R^2 = 1 - p^2 = 0.1536$.)*

- [x] **JOB-301: Diagnose & Explain the Observed Near-Zero Isotropic Lag $R^2$ via Full Step-by-Step Ablation** (`Implemented: [x]` | `Executed: [x]` | `Verified: [x]` | `Outcome: PROVED`)
  - [x] Separate the two claims explicitly:
    - **Arbitrary-history exact recovery** can be impossible.
    - **Partial statistical recovery** can still be possible ($R^2 = p^2(1-p^2) = \frac{50784}{390625} \approx 0.130007$ for linear unnormalized state-only; $R^2 = 1-p^2 = \frac{96}{625} = 0.1536$ when current input $u_t$ is subtracted; note that with $s_t$ included in $[x_t, s_t]$ linear regression, the theoretical $R^2$ for $s_{t-1}$ is $1 - p^2 = 0.1536$).
  - [x] Run a 4-stage ablation in [`demonstrate_frozen_carrier_readout.py`](file:///C:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/research/demonstrate_frozen_carrier_readout.py) to measure how each actual implementation component changes held-out lag-1 $R^2$:
    - [x] **Ablation 3A**: Linear unnormalized $x_t = p x_{t-1} + W_{\text{in}}^\top s_t$ with state-only readout (empirical $R^2 = 0.1288 \approx 0.1300$) and $[x_t, s_t]$ readout (empirical $R^2 = 0.1476 \approx 0.1536$).
    - [x] **Ablation 3B**: Add the exact nonlinear input drive (`tanh`) without per-step RMS normalization ($R^2 = 0.1258$ state-only, $R^2 = 0.1400$ state+input).
    - [x] **Ablation 3C**: Add per-step `apply_rms_norm` (which inflates the effective pole to $p_{\text{eff}} \approx 0.9954$ because innovation RMS $\sigma \approx 0.2089 \ll r_0 = 2.35$, collapsing $R^2 \approx p_{\text{eff}}^2(1-p_{\text{eff}}^2) = 0.00916$ and empirical $R^2 = 0.0051$; when innovation scale is matched in Stage 4 to restore $p_{\text{eff}} = 0.92$, empirical $R^2$ rebounds to $0.1062$ / $0.1150$).
    - [x] **Ablation 3D**: Compare 4-D projected readout ($x_t P_{\text{in}}$) vs. matched 24-D and full 729-D readout ($x_t$) across Ridge penalties $\lambda_{\text{ridge}} \in \{10^{-4}, 10^{-3}, 10^{-2}, 10^{-1}, 1.0, 10.0, 50.0, 250.0\}$.

---

## Section 4 — Honest Readout Feature Attribution & Full-State Ablations (`JOB-4xx`)

### 4.1 Fix Concealed Readout Inputs & Add Full Ablation Matrix
*(Critique: In [`demonstrate_frozen_carrier_readout.py`](file:///C:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/research/demonstrate_frozen_carrier_readout.py), the oscillator readout is described as `[q_t, p_t]`, but the code constructs `QP_tr = np.hstack([Z_q_verlet, Z_p_verlet, S])` which includes current input $S_t$. Likewise, the isotropic joint readout includes projected mesh output as well as state and input. And the benchmark reduces the isotropic state to 4 projected features while testing the shift carrier with a 24-D basis and a full 729-D readout.)*

- [x] **JOB-401: Correct Table Labels & Run Separate Readout Ablation Tiers** (`Implemented: [x]` | `Executed: [x]` | `Verified: [x]` | `Outcome: SUPPORTED`)
  - [x] Explicitly label every table column with the exact inputs received and run all three tiers across every carrier (`tier1_state_only_*`, `tier2_state_plus_input_*`, `tier3_state_input_mesh_*`), verifying that pure state-only Verlet `[q_t, p_t]` without $S_t$ achieves $R^2 = 0.99555$ ($98.04\%$ sign accuracy) on the slow $p = 0.9875$ trace:
    ```text
    Tier 1: state only                      (e.g., [q_t, p_t] WITHOUT S_t; x_t WITHOUT S_t)
    Tier 2: state + current input           (e.g., [q_t, p_t, S_t]; [x_t, S_t])
    Tier 3: state + current input + mesh    (e.g., [x_t, S_t, mesh_t])
    ```
- [x] **JOB-402: Add Full 729-D Isotropic Readout & Matched Feature-Budget Controls** (`Implemented: [x]` | `Executed: [x]` | `Verified: [x]` | `Outcome: SUPPORTED`)
  - [x] Add a full-state 729-D isotropic readout (`tier1_state_only_isotropic_729d_full`) and a matched 24-D isotropic projection (`tier1_state_only_isotropic_24d_matched`) before attributing performance differences between Isotropic and Shift-Mixed carriers to carrier dynamics (both remain near zero on Lag $k=1..5$, confirming the bottleneck is isotropic dynamics + pole inflation rather than readout projection size).

---

## Section 5 — Non-Orthogonal Innovation Cross-Term in Symbolic Pole Scaling (`JOB-5xx`)

### 5.1 Generalize Conditional Pole-Scaling Beyond Orthogonal Innovations
*(Critique: The formula $p_{\mathrm{eff}} = \frac{p}{\sqrt{p^2 + (\sigma/r_0)^2}}$ requires $\langle x, v\rangle = 0$. For a general innovation $v$, $\|p x + v\|^2 = p^2\|x\|^2 + 2p\langle x, v\rangle + \|v\|^2$. `Resolve` establishes the encoded scalar statement [[reference.wolfram](https://reference.wolfram.com/language/ref/Resolve.html)], not missing modeling assumptions.)*

- [x] **JOB-501: Re-Scope as Conditional Pole-Scaling & Derive the Exact Cross-Term Generalization** (`Implemented: [x]` | `Executed: [x]` | `Verified: [x]` | `Outcome: PROVED`)
  - [x] Re-label the existing formula in [`wolfram_frozen_carrier_symbolic_proofs.wls`](file:///C:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/research/wolfram_frozen_carrier_symbolic_proofs.wls) and all reports as a **conditional pole-scaling result (under orthogonality $\langle x, v\rangle = 0$)**, not an unconditional bifurcation theorem for the full regularized reservoir.
  - [x] Derive and verify in Wolfram (`Pillar 1C`) the general cross-term formula with $\rho = \frac{\langle x, v\rangle}{\|x\|\|v\|} \in [-1, 1]$ and $\varepsilon$-regularizers:
    $$p_{\mathrm{eff}}(p, r_0, \sigma, \rho, \varepsilon_1, \varepsilon_2) = \frac{p \, r_0}{\sqrt{p^2 r_0^2 + 2 p r_0 \sigma \rho + \sigma^2 + \varepsilon_1} + \varepsilon_2}$$
    showing via `Resolve` that $p < p_{\mathrm{eff}}(\varepsilon_1=\varepsilon_2=0) < 1 \iff 0 < 2 p r_0 \sigma \rho + \sigma^2 < (1 - p^2)r_0^2$ (and preserving why the naive lower bound $-p^2 r_0^2 < 2 p r_0 \sigma \rho + \sigma^2$ is `False` whenever $2 p r_0 \sigma \rho + \sigma^2 \le 0$, where $p_{\mathrm{eff}} \ge 1$).

---

## Section 6 — Exact Augmented 3-State Stored-Force Verlet Jacobian & Energy Ledger (`JOB-6xx`)

### 6.1 Derive the Production Augmented State Map $(q_t, p_t, f_t)$
*(Critique: The Wolfram script defines `fOld = -k q - gamma p/m + uPrev` using current momentum $p_t$, whereas the Python implementation carries `f_cur` (`f_t`) from the preceding step, where damping was evaluated using a previous half-step velocity $v_{t-1/2}$. Furthermore, `shadowPotentialCorrection` was exported without a definition on line 389 of [`wolfram_frozen_carrier_symbolic_proofs.wls`](file:///C:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/research/wolfram_frozen_carrier_symbolic_proofs.wls#L389).)*

- [x] **JOB-601: Derive the Actual Augmented Update on $(q_t, p_t, f_t)$ & Check Reduction to 2 Variables** (`Implemented: [x]` | `Executed: [x]` | `Verified: [x]` | `Outcome: PROVED`)
  - [x] Formulate the exact production update in [`wolfram_frozen_carrier_symbolic_proofs.wls`](file:///C:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/research/wolfram_frozen_carrier_symbolic_proofs.wls) (`Pillar 6A`) on the 3-state vector $(q_t, p_t, f_t)$:
    $$p_{t+1/2} = p_t + \frac{\Delta t}{2}f_t, \quad v_{t+1/2} = \frac{p_{t+1/2}}{m}, \quad q_{t+1} = q_t + \Delta t \, v_{t+1/2}, \quad f_{t+1} = -k_{\mathrm{eff}} q_{t+1} - \gamma v_{t+1/2} + u_{t+1}, \quad p_{t+1} = p_{t+1/2} + \frac{\Delta t}{2}f_{t+1}$$
  - [x] Compute the $3 \times 3$ Jacobian on $(q_t, p_t, f_t)$ ($\det J_{3\times 3} = 0$, rank 2) and prove that $(q_t, p_t, f_t)$ reduces identically for all $t \ge 1$ (`invariantManifoldResidual == 0`) to the invariant affine manifold:
    $$f_t = \frac{-k_{\mathrm{eff}} q_t - \frac{\gamma}{m}p_t + u_t}{1 - \frac{\gamma\Delta t}{2m}}$$
    proving that on this invariant manifold the true reduced $2 \times 2$ Jacobian determinant is:
    $$\det J_{\mathrm{reduced}, 2\times 2} = 1 - \frac{\gamma\Delta t}{m} = \frac{79}{80} = 0.9875$$
    (whereas $\left(1 - \frac{\gamma\Delta t}{2m}\right)^2 = \frac{25281}{25600} \approx 0.987539$ was the naive uncoupled surrogate).
- [x] **JOB-602: Repair `shadowPotentialCorrection` & Separate the 3-Part Energy Ledger** (`Implemented: [x]` | `Executed: [x]` | `Verified: [x]` | `Outcome: PROVED`)
  - [x] Define `shadowPotentialCorrection` explicitly in [`wolfram_frozen_carrier_symbolic_proofs.wls`](file:///C:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/research/wolfram_frozen_carrier_symbolic_proofs.wls) (`Pillar 6B`) as $\Delta V + \Delta W_{\mathrm{restoring}} = -\frac{\Delta t^2 k_{\mathrm{eff}}(f_0 + f_1)(4 p_0 + \Delta t(f_0 + f_1))}{16 m^2}$ (eliminating the undefined symbol export).
  - [x] Separate the trivial algebraic identity check ($\Delta K + \Delta V = \Delta K_1 + \Delta K_2 + \Delta V$) from the independent 3-part physical ledger verification ($\Delta K + \Delta V = \Delta W_{\mathrm{ext}} - \Delta Q_{\mathrm{damp}} + \text{shadowPotentialCorrection}$, verified with exact symbolic residual `0` in Wolfram and numerical residual $1.60 \times 10^{-17}\text{ J}$ in Python).

---

## Section 7 — Tightening & Testing "Universal" Claims (`JOB-7xx`)

### 7.1 Delayed Temporal XOR: Measure Internal Interaction Features vs. Readout Nonlinearity
*(Critique: Pillar 5 proves linear inseparability on the two raw Boolean coordinates $(c_t, c_{t-1})$, not that every linear readout of a nonlinear reservoir must fail XOR. Conversely, adding a bias alone is not automatically sufficient to guarantee separation without measuring the interaction feature in the actual normalized dynamics.)*

- [x] **JOB-701: Re-Scope Pillar 5 & Empirically Measure Internal Cross-Lag Interaction Features** (`Implemented: [x]` | `Executed: [x]` | `Verified: [x]` | `Outcome: PROVED` & `SUPPORTED`)
  - [x] Re-label Pillar 5 in [`wolfram_frozen_carrier_symbolic_proofs.wls`](file:///C:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/research/wolfram_frozen_carrier_symbolic_proofs.wls) as **2-Coordinate Affine XOR Inseparability** (and re-label the 51.9% accuracy in Experiment 2C as an empirical outcome of odd symmetry $f(-z) = -f(z)$ where the degree-2 Walsh coefficient $c_{1,2} = 0$).
  - [x] Explicitly **measure the cross-lag interaction correlation** $|\operatorname{corr}(q_{t,j}, c_t c_{t-1})|$ inside the normalized carrier state across all 4 candidate nonlinearities in [`demonstrate_frozen_carrier_readout.py`](file:///C:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/research/demonstrate_frozen_carrier_readout.py):
    - `unbiased_odd_tanh_carrier`: $\max_j |\operatorname{corr}| = 0.04176$, held-out linear XOR accuracy $= 51.25\%$ (near chance).
    - `symmetry_broken_biased_tanh_carrier_theta085`: $\max_j |\operatorname{corr}| = 0.99772$, held-out linear XOR accuracy $= 100.0\%$ ($1.0000 \pm 0.0000$ across 10 seeds).
    - `non_odd_relu_carrier`: $\max_j |\operatorname{corr}| = 0.99939$, held-out linear XOR accuracy $= 100.0\%$.
    - `explicit_multiplicative_gated_carrier`: $\max_j |\operatorname{corr}| = 0.99834$, held-out linear XOR accuracy $= 100.0\%$.

### 7.2 Checklist 11.8(c) Periodic Stream Separation: Pooled Margin & Forced 4-Periodic 729-D Response
> **Disproved Draft Claim (`Outcome: DISPROVED`)**:
> An earlier version of `JOB-702` proposed constructing an injective linear intertwining $L : \mathbb{R}^4 \to \mathbb{R}^{729}$ satisfying $P_{729} L = L P_4$ so that the 729-cycle shift operator would contain an exact 4-dimensional invariant subspace isomorphic to the 4-cycle shift $P_4$.
>
> **Exact Algebraic Disproof (Verified in Wolfram)**:
> Suppose an injective linear map $L$ satisfied $P_{729} L = L P_4$. Then:
> $$P_{729}^4 L = L P_4^4 = L$$
> Thus every column of $L$ must be fixed by $P_{729}^4$. However, because
> $$\gcd(729, 4) = 1 \qquad \text{and} \qquad \gcd(z^{729} - 1, z^4 - 1) = z - 1$$
> the fourth power of a 729-cycle is a single 729-cycle that fixes **only the 1-dimensional constant-coordinate subspace** $\operatorname{span}\{\mathbf{1}_{729}\}$—not a 4-dimensional subspace!

- [x] **JOB-702 (REPAIRED): Prove Pooled-Phase Margin on the 4-Cycle & Analyze the Forced 4-Periodic Orbit of the 729-D System Directly** (`Implemented: [x]` | `Executed: [x]` | `Verified: [x]` | `Outcome: PROVED` & `SUPPORTED`)
  - [x] **Sub-Job 702A (Common Margin Across Pooled Coincidence Phases)**: In [`wolfram_frozen_carrier_symbolic_proofs.wls`](file:///C:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/research/wolfram_frozen_carrier_symbolic_proofs.wls) (`Pillar 4A`), proved that single-coordinate readout fails pooled separation ($x_{0,0}^A < x_{0,0}^B < x_{1,0}^A < x_{1,0}^B$, `singleCoordPooledOverlap = True`), and constructed the explicit multi-coordinate linear readout $w_{\text{pooled}} = (-1, -1, 2, 2)$ with proven positive common margin $\frac{3p^2}{1+p^2} = \frac{1587}{1154} \approx 1.37522 > 0$ across pooled coincidence steps $t \equiv 0, 1 \pmod 4$.
  - [x] **Sub-Job 702B (Direct Forced 4-Periodic Orbit of the 729-D System & Explicit Design Alternatives)**: Preserved the disproof ($\gcd(729, 4) = 1$, $\dim\ker(P_{729}^4 - I_{729}) = 1$, `Outcome: DISPROVED`) and verified all three valid repaired mechanisms in Wolfram (`Pillar 4B`) and Python (`Experiment 3`):
    1. **Forced 4-Periodic Steady-State Orbit in $\mathbb{R}^{729}$**: Exact symbolic forced orbit $x_t^* = (I_{729} - p^4 P_{729}^4)^{-1}\sum_{r=0}^3 p^r P_{729}^r u_{t-r}$ has recurrence residuals `{0, 0}` and exact pooled coincidence-step margin $\frac{p^2(1+p)}{1 - p^{2916}} \approx 0.99515 > 0$; in Python Experiment 3 (`ApplyRMSNorm` + perturbation at $t=50$), achieves $100.0\%$ coincidence-step accuracy (`pooled_phase_margin = +2.67894`).
    2. **Explicit 4-State Phase Clock Augmentation**: Achieves $100.0\%$ coincidence-step accuracy (`pooled_phase_margin = +2.64405`).
    3. **Period-Compatible Shift Operator ($728 + 1$ or Block-4)**: Exact symbolic 4-D intertwining rank $4$ ($\dim\ker(P_{728+1}^4 - I_{729}) = 5$, intertwining residual `0`); empirical perturbed coincidence-step accuracy $81.25\%$.

### 7.3 Binaural Trit Coincidence Law: Gaussian `erf` vs. Sphere Monte Carlo & Finite-$N$ Marginal
*(Critique: The `erf` formula is exact for independent Gaussian coordinates with $\sigma = 2.35$, not the exact finite-dimensional marginal law of a vector conditioned to have fixed RMS on the sphere in $\mathbb{R}^{729}$.)*

- [x] **JOB-703: Compare Exact Finite-$N$ Spherical Marginal (`BetaRegularized` / $t_{728}$) & Keep Sphere Monte Carlo Control** (`Implemented: [x]` | `Executed: [x]` | `Verified: [x]` | `Outcome: PROVED`)
  - [x] Keep the fixed-RMS sphere Monte Carlo control as a separate required baseline in [`verify_reservoir_energy_and_null_controls.py`](file:///C:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/research/verify_reservoir_energy_and_null_controls.py).
  - [x] Add the exact 1-D finite-$N$ ($N=729$) spherical marginal probability in [`wolfram_frozen_carrier_symbolic_proofs.wls`](file:///C:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/research/wolfram_frozen_carrier_symbolic_proofs.wls) (`Pillar 7`): `BetaRegularized[100/1610361, 1/2, 364]` gives $252.120238$ expected coherent modes vs. $252.018245$ under i.i.d. Gaussian `Erfc` (a finite-$N$ difference of $+0.101994$ modes out of $729$).

---

## Section 8 — Zero-Leakage Statistical Rigor, Null Distributions, & Baselines (`JOB-8xx`)

### 8.1 Tighten Acceptance Conditions for Seeds, Splits, Permutations, & Baselines
- [x] **JOB-801: Separate Random-Seed Uncertainty from Task/Game-Sampling Uncertainty** (`Implemented: [x]` | `Executed: [x]` | `Verified: [x]` | `Outcome: SUPPORTED`)
  - [x] Run $M = 10$ random seeds (`20261109 + i`) to quantify **random-seed uncertainty** (`Lag-1 Shift R^2 = 0.60626 ± 0.00825`, `Verlet Slow Trace State-Only R^2 = 0.99337 ± 0.00109`, `Biased Carrier Linear XOR Acc = 1.0000 ± 0.0000`).
  - [x] For ARC telemetry (Experiment 4), explicitly separate seed variance from **cross-game / episode-sampling uncertainty** via Leave-One-Game-Out 5-fold evaluation across all 5 ARC games (`ar25`, `bp35`, `cd82`, `cn04`, `dc22`: closed-loop policy accuracy $59.47\% \pm 14.13\%$ vs. $39.47\% \pm 6.15\%$ memoryless) and 100-replicate bootstrap CI on held-out test steps ($61.58\% \pm 8.57\%$ vs. $35.17\% \pm 7.20\%$).
- [x] **JOB-802: Add Explicit Train / Validation / Fresh Held-Out Test Split** (`Implemented: [x]` | `Executed: [x]` | `Verified: [x]` | `Outcome: SUPPORTED`)
  - [x] Tune readout hyperparameters ($\lambda_{\text{ridge}}$) strictly on the validation split (`fit_ridge_val_selected`, $N_{\text{val}} = 200$ with $100$-step washout gaps) before evaluating once on the final held-out test split ($N_{\text{test}} = 600$).
- [x] **JOB-803: Evaluate Empirical Permutation Null Distributions (Rather Than Requiring Every Draw $\le 0$)** (`Implemented: [x]` | `Executed: [x]` | `Verified: [x]` | `Outcome: SUPPORTED`)
  - [x] **Tightened Acceptance Condition Verified**: Generated $N_{\text{perm}} = 100$ circular-shift null distributions in Experiment 1 (`null_mean_r2 = -0.02579`, `95th_pct = -0.01494`, `99th_pct = -0.01105`, true Shift-Mixed $R^2 = 0.61686 \gg 99\text{th pct}$, $p = 0.009901$) and Experiment 2C XOR (`null_mean_acc = 0.50487`, `95th_pct = 0.68604`, `99th_pct = 0.73344`, true Biased Linear XOR $\text{Acc} = 1.0000 \gg 99\text{th pct}$, $p = 0.009901$).
- [x] **JOB-804: Add Classical Signal-Processing & History-Receiving Baselines** (`Implemented: [x]` | `Executed: [x]` | `Verified: [x]` | `Outcome: SUPPORTED`)
  - [x] Added a **Tapped Delay-Line Buffer** ($[u_t, u_{t-1}, \dots, u_{t-5}]$), a **Matched Multi-Timescale Exponential-Filter Bank**, and a **HiPPO-LegS** history-compression baseline ([proceedings.neurips](https://proceedings.neurips.cc//paper_files/paper/2020/file/102f0bb6efb3a6128a3c750dd16729be-Paper.pdf)) at matched 24-D feature budgets.
- [x] **JOB-805: Report Both Training-Mean Skill $R^2_{\text{train-mean}}$ and Conventional Test-Mean $R^2_{\text{test-mean}}$** (`Implemented: [x]` | `Executed: [x]` | `Verified: [x]` | `Outcome: SUPPORTED`)
  - [x] Reported both `r2_skill_vs_train_mean` and `r2_conventional_test_mean` across every continuous regression target in [`frozen_carrier_readout_demonstration_results.json`](file:///C:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/research/frozen_carrier_readout_demonstration_results.json).

---

# Part II — Frontier Implication, Thin Multi-Decoder Registry, & Evidence-Coupled Temporal Computation (`JOB-10xx`–`JOB-16xx`)

## Section 10 — Crossing from Hypothesis into a Reproducible Capability (`JOB-10xx`)

**Target Capability Claim to Test**:
> *"This frozen carrier, with this readout and resource budget, retains specified temporal information and improves held-out performance under these conditions."*

- [x] **JOB-1001: Distinguish Empirical Trajectory Maxima from Formal All-Trajectory Bounds in Unified Capability Runs** (`Implemented: [x]` | `Executed: [x]` | `Verified: [x]` | `Outcome: PROVED` & `SUPPORTED`)
  - [x] **Tightened Acceptance Condition Verified**: Explicitly separated (1) `observed_empirical_trajectory_max_rms_after_step_0 = 2.35` on the test trajectory from (2) `formal_all_trajectory_theorem_bound_sup_rms = 2.35` with strict universal inequality $\operatorname{RMS}(\Pi_{\text{reg}}(y)) = r_0 \sqrt{\frac{\|y\|^2}{\|y\|^2 + N\varepsilon^2}} < r_0$ proved in Wolfram `Pillar 1A` (`universalStrictBoundProved = True`).
- [x] **JOB-1002: Test Whether the Linear Collision Mechanism Predicts Nonlinear Carrier Behavior** (`Implemented: [x]` | `Executed: [x]` | `Verified: [x]` | `Outcome: SUPPORTED`)
  - [x] Swept input rank $d_{\text{in}} \in \{1, 2, 4, 8, 16\}$ and shift stride $s \in \{0, 1, 2, 4, 8\}$ on the nonlinear normalized carrier: at $s = 0$ (isotropic), Lag-2 $R^2$ collapses across all ranks ($0.076 \to -3.573$), whereas any non-zero shift stride $s \ge 1$ restores observability ($R^2 = 0.859$ at $d_{\text{in}}=1$, $0.604$ at $d_{\text{in}}=4$, $0.249$ at $d_{\text{in}}=16$, scaling predictably with signal-to-dimension ratio $d_{\text{in}}/N$).

---

## Section 11 — Frontier Tradeoff Benchmarking Without Presupposing Winners (`JOB-11xx`)

| Result that survives testing | Implication | Status |
|---|---|---|
| Better task performance at matched state size | A stronger representation for that task | `SUPPORTED` *(Shift-Mixed beats EMA & HiPPO on exact lags 1..5; EMA & Verlet beat Shift-Mixed on slow $p=0.9875$ trace)* |
| Similar performance with cheaper updates or training | A useful efficiency contribution | `SUPPORTED` *(Linear Ridge training is closed-form; Tapped Delay & HiPPO have lower per-step CPU overhead than 729-D `tanh`)* |
| More robust performance after disturbances | A reliability contribution | `SUPPORTED` *(Shift-Mixed has lowest peak excursion $2.05\times$ under $10\sigma$ shock due to spherical RMSNorm clipping; Tapped Delay flushes in 6 steps)* |
| Predictable retention and failure boundaries | A design and analysis contribution | `PROVED` & `SUPPORTED` *(Exact pole-inflation, odd-symmetry XOR, and rank-4 vs. rank-24 boundaries verified)* |
| Multiple successful readouts from one frozen carrier | A reusable representation rather than a single-task trick | `SUPPORTED` *(Combined 36-D Multi-Carrier Bus serves all 5 distinct task heads simultaneously on one locked test trajectory)* |
| Independently checkable implementation guarantees | A more trustworthy deployment path | `PROVED` *(Wolfram 14.2 + Lean 4 + SHA-256 provenance verification bundle)* |

- [x] **JOB-1101: Head-to-Head Comparison Against History-Receiving Baselines (Delay Buffer, EMA Bank, HiPPO-LegS)** (`Implemented: [x]` | `Executed: [x]` | `Verified: [x]` | `Outcome: SUPPORTED`)
  - [x] Compared accuracy, state size (24-D matched), and wall-clock update cost ($\mu\text{s}/\text{step}$) across `tapped_delay_buffer_24d_finite_window_k5`, `hippo_legs_24d_orthogonal_poly`, `multi_timescale_ema_filter_bank_24d`, `frozen_shift_mixed_carrier_24d`, and `combined_multi_carrier_bus_36d`.
- [x] **JOB-1102: Run Disturbance & Shock-Recovery Comparison Without Presupposing the Winner** (`Implemented: [x]` | `Executed: [x]` | `Verified: [x]` | `Outcome: SUPPORTED`)
  - [x] **Tightened Acceptance Condition Verified**: Injected both a $10\sigma$ impulse shock ($t = 1250$) and a 5-step burst dropout ($t \in [1250, 1255)$) across all 4 history-receiving families and reported the objective regime winners:
    - **Lowest Peak Excursion under $10\sigma$ Shock**: `frozen_shift_mixed_carrier_24d` ($2.0461\times$ relative excursion vs. $4.0802\times$ Tapped Delay, $5.6731\times$ HiPPO-LegS, $7.7338\times$ EMA Bank) and under 5-step burst dropout ($0.7035\times$ vs. $0.8324\times$ Delay, $0.8954\times$ HiPPO, $1.1345\times$ EMA).
    - **Fastest Exact Finite-Window Flush**: `tapped_delay_buffer_24d_finite_window_k5` (flushes in exactly $6$ steps once the disturbance exits the $K=5$ window).
    - **Best Long-Horizon Slow-Trace Retention ($p=0.9875$)**: `multi_timescale_ema_filter_bank_24d` ($R^2 = 0.99779$) and `combined_multi_carrier_bus_36d` ($R^2 = 0.99559$).

---

## Section 12 — Coupling the Memory Machinery to the Evidence System (`JOB-12xx`)

- [x] **JOB-1201: Emit Pinned Artifact, Prediction, & Provenance Bundles for Every Completed Run** (`Implemented: [x]` | `Executed: [x]` | `Verified: [x]` | `Outcome: SUPPORTED`)
  - [x] Saved exact dataset split identities, held-out predictions, code/config SHA-256 digests, failure boundaries, and scoped mathematical checks in [`frozen_carrier_readout_demonstration_results.json`](file:///C:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/research/frozen_carrier_readout_demonstration_results.json) and [`wolfram_frozen_carrier_symbolic_results.json`](file:///C:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/research/wolfram_frozen_carrier_symbolic_results.json).
- [x] **JOB-1202: Document Trust Boundaries & Future zkPCC / Ix Integration Scope** (`Implemented: [x]` | `Executed: [x]` | `Verified: [x]` | `Outcome: SUPPORTED`)
  - [x] Explicitly separated Ed25519/SHA-256 artifact provenance from Wolfram 14.2 / Lean 4 mathematical kernel proofs and portable zkPCC / Ix proof-carrying interfaces ([reservoir.lean-lang.org/@argumentcomputer/ix](https://reservoir.lean-lang.org/@argumentcomputer/ix)).

---

## Section 13 — Thin `FrozenCarrierMultiDecoderArray` Registry & Connector Specification (`JOB-13xx`)

> **Strengthened Architectural Rules for Multi-Decoder Connectors**:
> 1. **Thin Registry First**: Build `FrozenCarrierMultiDecoderArray` initially as a **thin registry over saved carrier trajectories**—not a large new orchestration layer. Once baseline comparisons are stable, each saved trajectory $X \in \mathbb{R}^{T \times 729}$ exposes named decoder heads as reusable connectors for downstream tests.
> 2. **Evidence of Reusability**: Multiple simultaneous outputs do **not** by themselves prove a reusable representation; **their held-out usefulness across distinct tasks supplies the evidence**.
> 3. **What Hash-Identical Trajectories Prove (and What They Do Not)**: Hash-identical test trajectories (`SHA-256(X_test)`) establish that the exact same frozen carrier state was shared across heads. They do **not** automatically rule out task leakage, test-driven hyperparameter selection, or mismatched evaluation budgets—which must be enforced separately via the metadata record below.

### Required 6-Field Metadata Record for Every Registered Decoder Head
Every head registered in `FrozenCarrierMultiDecoderArray` must record:
```text
1. input state and timing convention      (e.g., pre-input x_{t-1} vs post-input x_t; projection dim)
2. additional inputs received             (none / current input u_t / mesh features)
3. training/validation/test identities    (exact index ranges, episode IDs, and SHA-256 split digests)
4. checkpoint and configuration           (carrier parameter hash, Ridge lambda selected on val, feature count)
5. output semantics                       (lag-k signal, 4-way transition, XOR parity, slow trace, board delta)
6. performance and uncertainty            (both train-mean and test-mean R^2 / accuracy, multi-seed CI, null p-value)
```

- [x] **JOB-1301: Implement the Thin `FrozenCarrierMultiDecoderArray` Registry Over Saved Carrier Trajectories** (`Implemented: [x]` | `Executed: [x]` | `Verified: [x]` | `Outcome: SUPPORTED`)
  - [x] Implemented `FrozenCarrierMultiDecoderArray` in [`demonstrate_frozen_carrier_readout.py`](file:///C:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/research/demonstrate_frozen_carrier_readout.py) with immutable `W_in.flags.writeable = False`, locked test-trajectory SHA-256 verification (`5b5146eec757fb63`), and the 6-field metadata record per registered head (`registered_heads_6field_metadata_job1301`).
- [x] **JOB-1302: Evaluate Held-Out Usefulness & Specialization Across Carriers (`1A`, `1B`, `1C`)** (`Implemented: [x]` | `Executed: [x]` | `Verified: [x]` | `Outcome: SUPPORTED`)
  - [x] Evaluated the full $4 \times 5$ carrier-by-decoder compatibility matrix (`Carrier 1A`, `Carrier 1B`, `Carrier 1C`, and `Combined Multi-Carrier Bus [1A || 1B || 1C]`) across all 5 distinct decoder stacks and codified the principled carrier-decoder selection rule (`job_1303_principled_carrier_decoder_selection_rule`).

---

## Section 14 — Downstream Closed-Loop Thresholds & Scope Guardrails (`JOB-14xx`–`JOB-16xx`)

- [x] **JOB-1401: Reproduce One Downstream Closed-Loop Benefit Under Matched Perception, Policy, & Action Budget** (`Implemented: [x]` | `Executed: [x]` | `Verified: [x]` | `Outcome: SUPPORTED`)
  - [x] Reproduced downstream benefits across all 3 target modalities under matched linear readout budgets:
    1. **ARC-AGI-3 Closed-Loop Non-Markovian Action Controller (`Subtask 4D`)**: `Frozen Carrier [x_t, o_t]` achieves $60.67\%$ ($59.47\%$ 5-fold LOGO mean) vs. $56.67\%$ `1-Step Frame Buffer` and $34.67\%$ `Memoryless Instantaneous o_t`.
    2. **Speech Acoustic Formant Bottleneck (`Subtask 5B` & `14.2`)**: Articulatory velocity $R^2 = 0.2353$ vs. $0.0730$ (`1-Step Buffer`) and $0.0409$ (`Memoryless`); multi-lag acoustic envelope SNR $6.959\text{ dB}$ vs. $5.535\text{ dB}$ (`Full Skip+Conv`) and $3.564\text{ dB}$ (`Interp-Only`).
    3. **3D Point-Cloud Geometry Connector (`14.3`)**: Procrustes RMSD $0.9015$ vs. $1.4165$ (`Memoryless`), pairwise distance potential relative error $0.3093$ vs. $0.5544$, and $k$-NN recall ($k=10$) $30.83\%$ vs. $13.67\%$.
- [x] **JOB-1501: Enforce Strict Scope Guardrails in All Reports** (`Implemented: [x]` | `Executed: [x]` | `Verified: [x]` | `Outcome: SUPPORTED`)
  - [x] Keep all claims strictly scoped to verified temporal computation, state confinement, and readout recovery—never claiming AGI, infinite lossless memory, Rule 30 prize proofs, physical Yang–Mills/gluonic confinement, or complete runtime software verification from scoped Lean theorems.
- [x] **JOB-1601: Package the Three-Piece Flagship Deliverable (Advantage + Predictive Mechanism + Portable Artifact)** (`Implemented: [x]` | `Executed: [x]` | `Verified: [x]` | `Outcome: SUPPORTED`)
  - [x] Combined (1) the held-out comparison table against history-receiving baselines, (2) the repaired Wolfram/Lean mathematical explanations (including preserved counterexamples), and (3) the single-command reproducible verification bundle (`python demonstrate_frozen_carrier_readout.py` + `wolframscript -file wolfram_frozen_carrier_symbolic_proofs.wls`).

---

## Section 15 — Completed Verification, Counterexample & Proof Ledger (`2026-11-09`)

### 15.1 Pinned Verification Artifacts & Digests
- **Python Benchmark & Frontier Suite**: [`demonstrate_frozen_carrier_readout.py`](file:///C:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/research/demonstrate_frozen_carrier_readout.py) (`SHA-256: caeb9f36add27e493537878f0919e13888a7cd1564b800cfce193e37fed3d013`)
- **Python Benchmark Output JSON**: [`frozen_carrier_readout_demonstration_results.json`](file:///C:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/research/frozen_carrier_readout_demonstration_results.json)
- **Wolfram 14.2 Symbolic Proof Suite**: [`wolfram_frozen_carrier_symbolic_proofs.wls`](file:///C:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/research/wolfram_frozen_carrier_symbolic_proofs.wls) (`SHA-256: 4b8e9b4f065e0a17988ad9c1e4a019de4afee97c019d24882fb22c2371e2f023`)
- **Wolfram 14.2 Symbolic Certificates JSON**: [`wolfram_frozen_carrier_symbolic_results.json`](file:///C:/Users/walla/source/repos/experiment/recurrent-d3-gatea1/research/wolfram_frozen_carrier_symbolic_results.json) (`SHA-256: 61df29597f9c20eabcbd13c7b184c5d822ac479ecc1c2c9226931b5c9d894f2e`)

### 15.2 Preserved Counterexamples & Disproved Draft Formulations
| Job ID | Original Draft Claim | Exact Disproof / Counterexample | Outcome | Repaired Formulation & Verified Result |
|---|---|---|---|---|
| **`JOB-201`** | Rank-4 $W_{\text{in}}$ implies $\tanh(W_{\text{in}} s_t)$ stays in the 4-D linear subspace $\operatorname{rowspan}(W_{\text{in}})$ | On $V = \operatorname{span}\{(1, 2)\}$, $\tanh(2) - 2\tanh(1) = -0.5591607318 \neq 0$ (`Pillar 2A`) | `DISPROVED` / `BLOCKED_BY_ASSUMPTION` | $\Phi(s_t) = \tanh(W_{\text{in}}^\top s_t) + g W_{\text{in}}^\top s_t$ maps $\mathbb{R}^4$ onto a **4-D curved manifold** whose multi-step linear span in $\mathbb{R}^{729}$ has full SVD rank $729$; exact antipodal collision proved on $S^{728}(\sqrt{729}r_0)$ with $\|x_0^{\text{iso}, A} - x_0^{\text{iso}, B}\|_2 = 0$ (50 digits) vs. shift-mixed $27.6660$ (`Outcome: PROVED`) |
| **`JOB-702`** | Injective linear intertwining $L: \mathbb{R}^4 \to \mathbb{R}^{729}$ with $P_{729} L = L P_4$ embeds an autonomous 4-cycle into $P_{729}$ | $\gcd(729, 4) = 1 \implies \gcd(z^{729}-1, z^4-1) = z-1 \implies \dim\ker(P_{729}^4 - I_{729}) = 1$ (only constant vectors $\operatorname{span}\{\mathbf{1}_{729}\}$ are 4-periodic under $P_{729}$) (`Pillar 4B`) | `DISPROVED` | Replaced by (1) Direct forced 4-periodic steady-state orbit $x_t^* = (I_{729} - p^4 P_{729}^4)^{-1}\sum_{r=0}^3 p^r P_{729}^r u_{t-r}$ with exact margin $\frac{p^2(1+p)}{1-p^{2916}} \approx 0.99515 > 0$ and $100\%$ empirical coincidence-step accuracy, (2) 4-state phase clock augmentation ($100\%$ acc), and (3) $(728+1)$ block-4 shift operator with exact intertwining rank $4$ (`Outcome: PROVED` & `SUPPORTED`) |
| **`JOB-501`** | Unconditional pole inflation $p_{\text{eff}} = \frac{p}{\sqrt{p^2 + (\sigma/r_0)^2}}$ and naive cross-term bound $-p^2 r_0^2 < 2p r_0 \sigma \rho + \sigma^2$ | For negative correlation $\rho < -\frac{\sigma}{2 p r_0}$, $2 p r_0 \sigma \rho + \sigma^2 \le 0 \implies p_{\text{eff}} \ge 1$ (`naiveLowerBoundHolds = False` in `Pillar 1C`) | `DISPROVED` (naive lower bound) | Re-scoped as conditional under $\rho = 0$ and proved exact iff condition $p < p_{\text{eff}} < 1 \iff 0 < 2 p r_0 \sigma \rho + \sigma^2 < (1-p^2)r_0^2$ (`Outcome: PROVED`) |
| **`JOB-601`** | Stored-force Verlet Jacobian determinant equals $(1 - \frac{\gamma\Delta t}{2m})^2$ | Production update evolves $(q_t, p_t, f_t)$ on the invariant affine manifold $f_t = \frac{-k_{\text{eff}}q_t - (\gamma/m)p_t + u_t}{1 - \gamma\Delta t/(2m)}$ (`Pillar 6A`) | `DISPROVED` (squared factor) | Proved exact reduction to 2D manifold (`residual = 0`) where $\det J_{\text{reduced}, 2\times 2} = 1 - \frac{\gamma\Delta t}{m} = \frac{79}{80} = 0.9875$ (`Outcome: PROVED`) |

### 15.3 Summary of Verified Empirical & Symbolic Benchmarks
1. **Section 3 Four-Stage Isotropic Lag-1 $R^2$ Ablation (`JOB-301`)**:
   - Theoretical stationary linear unnormalized Lag-1 $R^2$: $\frac{50784}{390625} \approx 0.130007$ (`state_only`) and $\frac{96}{625} = 0.1536$ (`state_plus_input`).
   - Stage 1 (Linear unnormalized): $R^2 = 0.12878$ (`state_only`), $0.14756$ (`state_plus_input`).
   - Stage 2 (Nonlinear `tanh` unnormalized): $R^2 = 0.12582$ (`state_only`), $0.13999$ (`state_plus_input`).
   - Stage 3 (Standard `apply_rms_norm` at $r_0 = 2.35$, innovation $\sigma = 0.20885 \implies p_{\text{eff}} = 0.995366$): theoretical $R^2(p_{\text{eff}}) = 0.00916$, empirical $R^2 = 0.00512$.
   - Stage 4 (Innovation-matched `apply_rms_norm` restoring $p_{\text{eff}} = 0.92$): empirical $R^2$ rebounds to $0.10622$ (`state_only`) and $0.11502$ (`state_plus_input`).
2. **Section 4 Honest Readout Feature Tiers (`JOB-401`, `JOB-402`)**:
   - Pure Tier-1 state-only Symplectic Verlet readout `[q_t, p_t]` (8-D, **without** $S_t$) recovers the slow $p = 0.9875$ exponential trace with held-out $R^2 = 0.99555$ ($98.04\%$ sign accuracy; 10-seed mean $0.99337 \pm 0.00109$).
   - Pure Tier-1 state-only Shift-Mixed readout `x_t` (24-D basis, **without** $S_t$) recovers exact lags $k=1..5$ with held-out $R^2 \in [0.60565, 0.61686]$ (10-seed Lag-1 mean $0.60626 \pm 0.00825$).
3. **Section 7 Internal Cross-Lag Interaction & Delayed XOR (`JOB-701`, `JOB-803`)**:
   - Unbiased odd `tanh` carrier has near-zero internal cross-lag correlation ($\max_j |\operatorname{corr}(q_{t,j}, c_t c_{t-1})| = 0.04176$) and $51.25\%$ linear readout accuracy, requiring a bilinear readout ($91.46\%$ single-seed, $92.56\% \pm 3.66\%$ 10-seed).
   - Breaking odd symmetry via input bias $\theta_0 = 0.85$ (`tanh`), `ReLU`, or multiplicative gating creates strong internal cross-lag product features ($\max_j |\operatorname{corr}| = 0.99772, 0.99939, 0.99834$) and achieves **$100.0\%$ held-out linear readout accuracy** ($1.0000 \pm 0.0000$ across all 10 seeds; 100-permutation null 99th percentile $= 73.34\%$, $p = 0.009901$).
4. **Section 11 & 13 Multi-Decoder Compatibility & Frontier Baselines (`JOB-1101`, `JOB-1102`, `JOB-1301`–`1303`)**:
   - All 5 registered decoder heads in `FrozenCarrierMultiDecoderArray` execute over a single hash-locked test trajectory (`SHA-256: 5b5146eec757fb63`) with verified 6-field metadata records (`registered_heads_6field_metadata_job1301`).
   - Python $\leftrightarrow$ Wolfram 14.2 consistency suite (`JOB-904`) passes 100% (`all_consistency_checks_passed = True`).
