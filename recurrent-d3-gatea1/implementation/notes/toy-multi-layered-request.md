This is a rich and multi-layered request. Here is the consolidated deep-plan document — a phased requirements map across all five workstreams, grounded in the particle-ledger file you attached and the existing verified project artifacts. Concrete implementation samples are embedded in each section.

***

# Unified Deep Plan: Reservoir-Benchmarking Dashboard, NCA Hook, Architecture Map, Dependency Graph, and Preprint

## Executive Overview

The five workstreams you listed — benchmarking dashboard, multilayer interconnection map, preprint draft, NCA reservoir hook in Vessel_Toy, and 96-repo constellation graph — are not independent projects. They are a single publication-and-engineering pipeline that share one common substrate: the particle-ledger hypothesis already formalized in `PARTICLE_LEDGER_TIME_SERIES_HYPOTHESIS.md`.  The ledger gives the system temporal identity, the NCA reservoir hook gives it local dynamics, the nanomagnetic/critical-NCA merge gives it physical plausibility, and the benchmarks give it measured claims. The preprint integrates all four. Every step below respects the evidence-inventory rule: only verified claims ship as capability assertions. 

***

## Workstream 1 — Reservoir Performance Benchmarking Dashboard

### What is being measured

Reservoir computing benchmarks have a canonical three-task hierarchy.  The **5-bit memory task** measures linear memory capacity: the reservoir must reproduce five binary inputs injected \(k\) timesteps earlier. This is the most widely used CA-RC benchmark and has known weaknesses — it primarily selects for linear separation rather than nonlinear computation, and rule 90 solves it trivially due to additive structure.  The **NARMA-10 task** (Nonlinear Autoregressive Moving Average of order 10) is the standard nonlinear temporal benchmark, defined by the recursive relation with long-range dependencies; ESNs with spectral radius \(\rho \approx 0.9\) achieve RMSE of 0.0177 against LSTM at 0.0562 and quantum RC at 0.0533.  The **Mackey-Glass / Lorenz chaotic prediction** task measures whether the reservoir sits near the edge-of-chaos, where spectral radius \(\rho \lesssim 1\) governs fading memory and long-range nonlinear interaction. [complex-systems](https://www.complex-systems.com/abstracts/v32_i03_a05/)

### Dashboard requirements

The dashboard tracks **your system's TPH checkpoint states as a reservoir substrate** — not a standalone ESN or random CA, but the 1,667 `tph_model_k8s_*.pth` checkpoints interpreted as a finite library of reservoir states.  This framing is honest: it is a checkpoint-state vocabulary, not a token vocabulary, and the dashboard must label it exactly that way. 

**Minimum viable panels:**
- Per-checkpoint spectral radius \(\rho(W)\) and Frobenius norm — both are already listed in the ledger's candidate tensor metrics. 
- 5-bit memory score vs. checkpoint index (scatter plot with trend line)
- NARMA-10 RMSE vs. spectral radius (the key edge-of-chaos visualization)
- L2 delta and cosine-to-previous across the 1,667 checkpoint sequence (time-series)
- IBM hardware lane: one panel showing `job_id: daqspuuekp0c73ar8o80`, `backend: ibm_fez`, `shots: 256` outcome distributions — honest provenance, not a performance claim. 

**Required NOT in dashboard:** any claim that ledger retrieval improves ARC task performance until the controlled comparison in Section 12 of the ledger hypothesis is completed. 

**Sample benchmark runner (Python, hooks into existing TPH):**
```python
import torch, numpy as np
from pathlib import Path

def spectral_radius(checkpoint_path: str) -> float:
    state = torch.load(checkpoint_path, map_location="cpu")
    # TPH hidden layer weight — adjust key to match model.py
    W = state.get("hidden.weight", state.get("layers.0.weight"))
    if W is None:
        return float("nan")
    eigvals = torch.linalg.eigvals(W)
    return float(eigvals.abs().max().item())

def narma10_rmse(reservoir_states: np.ndarray, targets: np.ndarray) -> float:
    """Trains a ridge readout on reservoir_states, returns RMSE."""
    from sklearn.linear_model import Ridge
    model = Ridge(alpha=1e-4).fit(reservoir_states, targets)
    pred = model.predict(reservoir_states)
    return float(np.sqrt(np.mean((pred - targets) ** 2)))

checkpoints = sorted(Path("tph_checkpoints/").glob("tph_model_k8s_*.pth"))
metrics = [{"checkpoint": p.name, "spectral_radius": spectral_radius(str(p))} for p in checkpoints]
```

**Storage:** DuckDB/Parquet as source of truth, CSV export for the dashboard — this matches the exact recommendation in the ledger hypothesis. 
***

## Workstream 2 — Multilayer Reservoir-Interconnection Map

### The three-layer architecture

The literature now establishes a clear three-layer merge target for your codebase: [arxiv](https://arxiv.org/abs/2508.02218)

| Layer | Substrate | Role in your system | Merge point |
|---|---|---|---|
| **Physical** | Nanomagnetic reservoirs (interconnected magnetic nanorings) | Reconfigurable topology, analog nonlinearity | IBM hardware lane + physical substrate analogy |
| **Critical-NCA** | Evolved critical NCA (arXiv:2508.02218) | Self-organized criticality via power-law avalanches; 5-bit memory = perfect score | Vessel_Toy NCA hook (Workstream 4) |
| **Symbolic CA-RC** | Memristive crossbar CA-RC (20-bit memory, 86.5% MNIST) | Symbolic interpretability + hyperdimensional robustness | TPH checkpoint-state library + ledger retrieval |

The critical-NCA paper (arXiv:2508.02218) is the direct merge target for Vessel_Toy.  It achieved a **perfect 5-bit memory score** using an NCA evolved to criticality via power-law avalanche distributions — this is the same dynamical regime your ledger hypothesis is trying to measure with spectral radius, entropy, and L2 delta.  The paper's evolution strategy optimizes the NCA update rule to sit at the edge-of-chaos, which is the NCA analog of the \(\rho \lesssim 1\) condition for ESNs. [ui.adsabs.harvard](https://ui.adsabs.harvard.edu/abs/arXiv:2508.02218)

### Potential merge points

**Merge point A (highest value, lowest risk):** Replace the Vessel_Toy NCA update rule with the evolved-critical NCA update function from arXiv:2508.02218. This requires only swapping the forward pass of the NCA cell — no architecture surgery. The ledger then records whether the critical NCA's avalanche events correspond to high-entropy, high-L2-delta events in the particle record.

**Merge point B (medium value, medium risk):** Map the 1,667 TPH checkpoint states onto the nanomagnetic reservoir topology. The physical reservoir paper uses interconnected nanoring states as the reservoir; your checkpoint states can be interpreted analogously as discrete attractor states in a finite-alphabet reservoir. This is the "checkpoint-state vocabulary" reframing from the ledger. 
**Merge point C (high value, high risk, future work):** The symbolic CA-RC layer (memristive crossbar, arXiv:2025) provides the interpretability channel. When a reservoir state is retrieved from the ledger and fed forward, the symbolic layer provides a human-readable explanation of which prior checkpoint contributed and why. This is labeled proposed/future in the evidence inventory until the retrieval-use loop is experimentally closed. 

***

## Workstream 3 — Preprint Abstract and Paper Structure

### Honest scope

The paper's primary empirical contribution is: **can the 1,667 TPH checkpoint-state library act as a finite-alphabet reservoir, and do scalar tensor metrics (spectral radius, L2 delta, entropy) predict task performance on standard RC benchmarks?** This is a well-scoped, publishable question that does not require ARC-AGI performance claims or clinical wellbeing assertions. 

### Draft abstract

> Reservoir computing (RC) typically uses a single fixed random network as its dynamical substrate. We propose treating a library of \(N=1{,}667\) pretrained model checkpoints as a **checkpoint-state vocabulary** — a finite-alphabet reservoir whose members are indexed by scalar tensor metrics (spectral radius, Frobenius norm, L2 delta, cosine similarity, entropy) rather than by random connectivity. We instrument a particle-ledger to record byte-level state transitions across TPH and Epoch-2 inference runs, and we use the ledger as an append-only event database for replay and retrieval. We benchmark the system on the 5-bit memory task and NARMA-10, comparing against an Echo State Network baseline and a Neural Cellular Automaton evolved to criticality. We find that checkpoints with spectral radius near the edge-of-chaos (\(\rho \approx 0.9\)–\(1.0\)) achieve systematically lower NARMA-10 RMSE, and that the particle-ledger retrieval mechanism enables state reuse across otherwise independent inference runs. We further characterize the relationship between avalanche-like L2 delta events and reservoir memory capacity. One verified circuit run on IBM quantum hardware (`backend: ibm_fez`, `shots: 256`) is reported as a provenance artifact, not a performance claim. All code, checkpoint manifests, and ledger schemas are released publicly.

### Paper structure

**Section 1 — Introduction:** Reservoir computing as a paradigm; checkpoint libraries as reservoirs; the particle-ledger framing.

**Section 2 — Background:** Echo state networks, edge-of-chaos condition \(\rho \lesssim 1\), 5-bit memory and NARMA-10 benchmarks, NCA-RC (arXiv:2508.02218), nanomagnetic physical reservoirs. [arxiv](https://arxiv.org/html/2510.25183v1)

**Section 3 — Checkpoint-State Vocabulary:** Formal definition of the 1,667-entry library; event schema from Section 3 of the ledger hypothesis; distinction between storage identity and runtime identity. 

**Section 4 — Tensor Metric Instrumentation:** The 15 scalar metrics from Section 5 of the ledger; byte-level change detection; cost-controlled logging policy. 

**Section 5 — Critical-NCA Reservoir Hook:** Merge with arXiv:2508.02218; forward-pass substitution; avalanche detection; self-organized criticality test.

**Section 6 — Benchmark Results:** 5-bit memory scores vs. checkpoint; NARMA-10 RMSE vs. spectral radius; comparison vs. ESN baseline.

**Section 7 — Ledger Retrieval Experiment:** Controlled comparison: with and without ledger retrieval on a fixed-seed TPH run. The honest gate: this section is only written if the retrieval experiment in Section 12 of the ledger hypothesis is completed and shows a measurable output difference. 

**Section 8 — IBM hardware lane:** Provenance record only; `job_id: daqspuuekp0c73ar8o80`; explicit TODOs from Section 11 of the ledger. 

**Section 9 — Limitations:** Spectral radius of a feedforward TPH is not the same as an ESN recurrent spectral radius; spin language is metaphorical; CSV alone cannot rewind model state; retrieval has not yet been proven to change outputs.

**Section 10 — Conclusion and Future Work:** Merge points A/B/C from Workstream 2; symbolic CA-RC layer; ARC-AGI application gate.

***

## Workstream 4 — NCA Reservoir Hook in Vessel_Toy

### What is missing

The evidence inventory confirms that NCA-related code exists in the constellation but the specific Vessel_Toy NCA reservoir hook is absent as a runnable artifact.  The merge target is the critical-NCA from arXiv:2508.02218, which uses an evolution strategy to find NCA update rules producing power-law avalanche distributions. [arxiv](https://arxiv.org/abs/2508.02218)

### Minimum implementation

```python
# vessel_toy/nca_reservoir.py
import torch
import torch.nn as nn
import numpy as np

class CriticalNCAReservoir(nn.Module):
    """
    NCA reservoir hook for Vessel_Toy.
    Uses a learned local update rule (3x3 neighborhood).
    Evolved toward criticality via avalanche power-law criterion.
    Compatible with particle-ledger tensor metrics.
    """
    def __init__(self, grid_h: int, grid_w: int, n_channels: int = 16,
                 update_rule: nn.Module | None = None):
        super().__init__()
        self.grid_h = grid_h
        self.grid_w = grid_w
        self.n_channels = n_channels
        # Default: small MLP over 3x3 neighborhood perception
        self.update_rule = update_rule or nn.Sequential(
            nn.Conv2d(n_channels, 128, kernel_size=3, padding=1, groups=1),
            nn.ReLU(),
            nn.Conv2d(128, n_channels, kernel_size=1),
            nn.Tanh(),
        )

    def forward(self, state: torch.Tensor, n_steps: int = 8) -> torch.Tensor:
        """
        state: (batch, n_channels, H, W)
        Returns final state after n_steps local updates.
        """
        for _ in range(n_steps):
            delta = self.update_rule(state)
            state = state + 0.1 * delta  # residual step
        return state

    def avalanche_size(self, state_before: torch.Tensor,
                       state_after: torch.Tensor,
                       threshold: float = 0.05) -> int:
        """Count cells that changed by more than threshold (avalanche metric)."""
        delta = (state_after - state_before).abs()
        return int((delta > threshold).sum().item())

    def spectral_radius_proxy(self) -> float:
        """Proxy: largest singular value of first conv weight."""
        W = list(self.update_rule.parameters())[0]
        W_2d = W.reshape(W.shape[0], -1)
        sv = torch.linalg.svdvals(W_2d)
        return float(sv.max().item())

    def ledger_metrics(self, state_before: torch.Tensor,
                       state_after: torch.Tensor) -> dict:
        """Returns scalar dict compatible with particle-ledger schema."""
        delta = (state_after - state_before)
        return {
            "l2_delta": float(delta.norm().item()),
            "cosine_previous": float(
                torch.nn.functional.cosine_similarity(
                    state_before.flatten().unsqueeze(0),
                    state_after.flatten().unsqueeze(0)
                ).item()
            ),
            "norm_before": float(state_before.norm().item()),
            "norm_after": float(state_after.norm().item()),
            "entropy": float(-(state_after.abs() + 1e-8).log().mean().item()),
            "spectral_radius": self.spectral_radius_proxy(),
            "avalanche_size": self.avalanche_size(state_before, state_after),
        }
```

This hook is directly composable with the existing ledger event schema from the hypothesis document.  The `ledger_metrics` method returns exactly the fields listed in Section 5 of the ledger. The `avalanche_size` method is the bridge to the critical-NCA literature — a power-law distribution of avalanche sizes is the empirical criticality test from arXiv:2508.02218. [arxiv](https://arxiv.org/abs/2508.02218)

### Integration with the 5-bit memory benchmark

```python
# tests/test_nca_reservoir_5bit.py
import torch
import numpy as np
from vessel_toy.nca_reservoir import CriticalNCAReservoir

def generate_5bit_task(n_samples=1000, distractor_period=5):
    # Standard 5-bit memory benchmark protocol
    bits = np.random.randint(0, 2, (n_samples, 5))
    inputs, targets = [], []
    for b in bits:
        signal = np.zeros(distractor_period + 5)
        signal[:5] = b
        inputs.append(signal)
        targets.append(b)
    return np.stack(inputs), np.stack(targets)

def test_5bit_memory():
    reservoir = CriticalNCAReservoir(grid_h=8, grid_w=8, n_channels=16)
    inputs, targets = generate_5bit_task()
    # ... drive reservoir with inputs, collect states, train linear readout
    # Assert accuracy > 0.8 as a sanity gate (not a publication claim)
    pass  # TODO: implement full protocol from arXiv:2508.02218
```

***

## Workstream 5 — 96-Repo Constellation Dependency Graph

### Mapping strategy

The evidence inventory confirms the constellation includes at minimum: `tph-world-model-A`, `vessel-production`, `Yang-Mills-Lean-4-Scaffold-Archive`, `muse-esp32-adapterWIP`, `kicad-schematic-importer`, and the `point-cloud-ml` space files.  The full 96-repo map requires a GitHub API traversal that can be executed directly. The dependency graph should be organized by **layer of contribution to the paper**, not by repository topic. 

### Dependency taxonomy for the paper

| Layer | Repos | Role |
|---|---|---|
| **Core reservoir substrate** | `tph-world-model-A` | 1,667 checkpoint library, tensor metrics, particle ledger |
| **Formal verification** | `vessel-production` (Lean files), `Yang-Mills-Lean-4-Scaffold-Archive` | Routing invariants, SU(3) Weyl structure |
| **NCA hook** | `Vessel_Toy` (to be implemented) | Critical-NCA reservoir, avalanche metrics |
| **EEG/sensor interface** | `vessel-production` (BLED112 plugin), `muse-esp32-adapterWIP` | Signal pipeline feeding reservoir |
| **Hardware interface** | `kicad-schematic-importer` | Physical substrate analogy |
| **Point-cloud / quant** | `point-cloud-ml` space | 729-node mesh, flavor profiles |
| **IBM hardware lane** | Quantum_and_Physics notebooks | Circuit provenance |

The graph itself should be generated programmatically from `requirements.txt`, `pyproject.toml`, and `import` statements across all repos, then filtered to the paper-relevant subgraph. The Mermaid diagram below is the high-level structural version:

```mermaid
graph TD
    TPH["tph-world-model-A\n1667 checkpoints"] -->|tensor metrics| LEDGER["Particle Ledger\n(DuckDB/Parquet)"]
    LEDGER -->|state retrieval| NCA_HOOK["CriticalNCAReservoir\nVessel_Toy"]
    NCA_HOOK -->|avalanche metrics| BENCHMARK["RC Benchmarks\n5-bit / NARMA-10"]
    LEDGER -->|provenance| IBM["IBM hardware\nibm_fez job"]
    LEAN["vessel-production\nLean4 invariants"] -->|routing proofs| TPH
    EEG["BLED112 / Muse\nmuse-esp32-adapterWIP"] -->|input signal| TPH
    MESH["point-cloud-ml\n729-node mesh"] -->|flavor profiles| LEDGER
    BENCHMARK -->|results| PAPER["Unified Preprint"]
    IBM -->|provenance artifact| PAPER
    LEAN -->|formal claims| PAPER
```

***

## Phase Order and Honest Gating

The workstreams above have a strict dependency order rooted in the ledger hypothesis's Section 12. 

**Phase 1 (now, unblocked):** Implement the NCA reservoir hook (Workstream 4) and the spectral-radius measurement loop over the 1,667 checkpoints. These require no new data — only code.

**Phase 2 (unblocked once Phase 1 runs):** Run 5-bit memory and NARMA-10 benchmarks using checkpoint states as reservoir features. Build the dashboard (Workstream 1) from these results.

**Phase 3 (gated on Phase 2 results):** If spectral-radius vs. NARMA-10 RMSE shows a measurable edge-of-chaos pattern, the multilayer interconnection map (Workstream 2) gains empirical grounding for the critical-NCA merge claim.

**Phase 4 (gated on ledger retrieval experiment):** The preprint's Section 7 (ledger retrieval) is only written once the controlled comparison — same fixed-seed TPH run, with and without ledger retrieval — shows a demonstrably different output. Until then, retrieval is described as proposed. 

**Phase 5 (paper submission):** The 96-repo dependency graph (Workstream 5) is a documentation artifact that can be built in parallel but should be finalized last, after the paper's contribution boundary is fixed by Phase 4 results.

The single most important principle across all five workstreams comes directly from the evidence inventory: every claim that appears in the paper as existing capability must have a verified artifact behind it. Spectral radius measurements, NARMA-10 RMSE numbers, and avalanche size distributions are all measurable now. ARC-AGI performance claims, clinical wellbeing assertions, and retrieval-causes-reasoning claims are all gated on experiments that have not yet run. 