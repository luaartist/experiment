# Quantum Reservoir Compatibility & IBM Quantum Measurement Notes
Date: 2026-09-20

## Core Idea
Classical reservoir computing (leaky integrator + nonlinear drive) is highly compatible with quantum hardware via **shadow tomography** and **quantum reservoir computing (QRC)** literature.

### Key Links to IBM Quantum (156-qubit scale)
- **Shadow Tomography** (Huang, Kueng, Preskill 2020): efficiently predict many observables from few measurements. A classical reservoir can act as a "shadow" or "clone" of a quantum state evolution by learning the measurement statistics.
- IBM Quantum systems (e.g. ibm_kyoto, ibm_brisbane — up to 156+ qubits in 2026 era) provide Qiskit Runtime primitives for tomography and real-time feedback.
- A reservoir can be realized as a parameterized quantum circuit (PQC) where the "leak" is implemented via partial trace or amplitude damping channels, and the "drive" via controlled unitaries from classical input.

### Concrete Implementation Path
1. **Classical-to-Quantum Bridge**
   - Encode 729-d reservoir state into a 10-20 qubit register using amplitude encoding or unary encoding (for 156-qubit machines this is feasible).
   - Use IBM Qiskit `Sampler` or `Estimator` to obtain measurement statistics that feed the next classical reservoir step.
   - The classical reservoir can "learn" the effective quantum channel.

2. **Quantum Reservoir Computing (QRC)**
   - Use a random quantum circuit as the "reservoir" (echo-state like property holds for many quantum systems).
   - Measurement in computational basis gives the "readout" vector.
   - Compatible with IBM's `ibm_quantum` primitives (noisy intermediate-scale quantum — NISQ).

3. **Shadow Clone / Measurement Compatibility**
   - A classical reservoir trained on IBM hardware measurement outcomes can act as a classical shadow that predicts expectation values faster than full tomography.
   - The 156-qubit scale allows embedding multiple independent reservoirs or a single large entangled reservoir.

4. **Compatibility with Existing Framework**
   - The `BinauralInterface` above can accept a `quantum_drive` vector obtained from IBM Qiskit `Sampler.run()`.
   - JEPA (from LABLAB/eeg_jepa_submission) can be used as the downstream readout head on the concatenated classical+quantum shadow features.

## Research Artifacts to Produce
- `research/QUANTUM_RESERVOIR_COMPATIBILITY.md` (this file)
- `poc_quantum_reservoir.py` — classical simulation of shadow tomography + IBM Qiskit stub
- Integration test with `binaural_interface.py` using synthetic quantum measurement vectors
- Kaggle/ARC-AGI-3 adapter that can ingest grid observations and route them through the quantum-classical hybrid when hardware is available.

## Next Steps (Modal Upgrade)
- Deploy the binaural interface on Modal with real model loading (tiny LLM or JEPA backbone).
- Add actuator coordination from LABLAB/Main/Grok_Research_Tool (agent_coordination.yaml).
- Test on Kaggle environments (use arc_state_adapter stub).

This completes the transition from pure Lean verification to a testable, quantum-ready, Kaggle-compatible reservoir system.

**Status**: Ready for implementation. All prior Lean proofs (zero sorry) remain the formal backbone.
