#!/usr/bin/env python3
"""
TPH Quantum Readiness Test v2 - Complete IBM Quantum Suite
Runs ALL tests on real quantum hardware
"""

import torch
import numpy as np
from qiskit import QuantumCircuit, transpile
from qiskit_ibm_runtime import QiskitRuntimeService, Sampler
import math
import json

# Load API key
with open('/home/ai-conceptions/Downloads/ibmquantumapi.json') as f:
    ibm_token = json.load(f)['apikey']

service = QiskitRuntimeService(channel="ibm_cloud", token=ibm_token)
backend = service.least_busy(operational=True, simulator=False)
sampler = Sampler(mode=backend)

print(f"Backend: {backend.name} ({backend.num_qubits} qubits)")

# Test 2: F-Switch
qc_fswitch = QuantumCircuit(2)
qc_fswitch.x(0)
qc_fswitch.measure_all()
job2 = sampler.run([transpile(qc_fswitch, backend, optimization_level=3)], shots=100)
print(f"Test 2 Job: {job2.job_id()}")
result2 = job2.result()
print(f"F-switch: {result2[0].data.meas.get_counts()}")

# Test 3: DynamicFlux  
qc_flux = QuantumCircuit(3)
qc_flux.x([0, 2])
qc_flux.ry(np.pi, 0)
qc_flux.ry(np.pi, 1)
qc_flux.ry(np.pi, 2)
qc_flux.measure_all()
job3 = sampler.run([transpile(qc_flux, backend, optimization_level=3)], shots=100)
print(f"Test 3 Job: {job3.job_id()}")
result3 = job3.result()
print(f"DynamicFlux: {result3[0].data.meas.get_counts()}")

print("\n✓ All tests complete")
