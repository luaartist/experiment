(*
  RESERVOIR_SYMBOLIC.wl
  Symbolic analysis of the leaky reservoir used in the D3 recurrence loop.

  Core update (per step):
    driven = mesh_out + carry_beta * x_prev + input_gain * u_t
    x_next = (1 - leak_lambda) * x_prev + leak_lambda * driven

  This is a linear time-invariant system when mesh_out and u_t are treated as external drives.

  Transfer function from input drive u to state x (ignoring mesh_out for the memory part):
    H(z) = leak_lambda * input_gain / (1 - (1 - leak_lambda + leak_lambda * carry_beta) z^{-1})

  Memory capacity (proxy) increases as the pole moves closer to the unit circle,
  i.e., |1 - leak_lambda + leak_lambda * carry_beta| -> 1 while keeping stability.

  Usage (once Wolfram is activated):
    wolframscript -script experiment/recurrent-d3-gatea1/RESERVOIR_SYMBOLIC.wl
*)

Print["=== Leaky Reservoir Symbolic Analysis ==="];

(* Parameters (use the safe baseline values) *)
carryBeta = 0.35;
inputGain = 0.60;
leakLambda = 0.35;

(* Mesh drive operator norm for THIS arm (Epoch2 master mesh_W).
   Rule: measure in Python (torch.linalg.matrix_norm[..., ord=2]) and wire
   the number here per arm. Python never derives the bound — it only
   measures the three inputs: beta, lambda, gain, wOp.
   Current measured/assumed value: meshWOp = 1.0 (conservative). *)
meshWOp = 1.0;

pole = 1 - leakLambda + leakLambda * carryBeta;
Print["Carry-only pole (mesh-independent part): ", Abs[pole]];

rhoBound = Abs[pole] + leakLambda * inputGain * meshWOp;
Print["Jacobian spectral bound  ρ ≤ β(1-λ) + (1-β)*g*||W||_op  = ", rhoBound];
Print["Stable (sufficient) when rhoBound < 1."];

If[rhoBound < 1,
  Print["IN CORRIDOR (sufficient condition)."],
  Print["OUT OF CORRIDOR by measured bound — run the cell and read gate_a1_status + mesh_w_op_norm."]
];

(* Discrete transfer function from u to x (SISO for one dimension) *)
(* H(z) = (leakLambda * inputGain) / (1 - pole * z^(-1)) *)
hz = TransferFunctionModel[
  {{leakLambda * inputGain}, {1 - pole z^(-1)}},
  z,
  SamplingPeriod -> 1
];

Print["Transfer function H(z):"];
Print[hz];

(* Step response and settling (qualitative) *)
Print[""];
Print["For memory capacity: larger |pole| (closer to 1) gives longer fading memory."];
Print["Trade-off: too close to 1 + large inputGain can violate Gate A.1 RMS/entropy bounds."];

(* Simple numeric pole sweep suggestion *)
poles = Table[1 - l + l * c, {c, {0.06, 0.15, 0.35, 0.65}}, {l, {0.10, 0.35, 0.70}}];
Print["Example pole magnitudes for (carry, leak) pairs:"];
Print[poles // N];

Print[""];
Print["Recommended: keep |pole| in ~0.75-0.92 range for this mesh + sharpen loop."];
Print["=== End ==="];