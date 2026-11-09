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

(* ═══════════════════════════════════════════════════════════════════════════ *)
(* R.3: Formal contraction/stability record — reservoir model line 2026-09-20 *)
(* ═══════════════════════════════════════════════════════════════════════════ *)
(* Python measured ||W||_op per arm (mesh_w_op_norm on every corridor row);    *)
(* Wolfram owns the bound and the boundary. All runs seeded (bridges seed 42, *)
(* component-load seed 42) — values are bit-identical on re-run.              *)
(*                                                                             *)
(*   Bound:       rho <= beta (1 - lambda) + (1 - beta) g ||W||_op            *)
(*   Boundary:    lambda_b = 1 - (1 - beta) g ||W||_op / beta   (beta > 0)     *)
(*   Contractive: lambda > lambda_b                                            *)
(*                                                                             *)
(* NOTE: an earlier draft proposed lambda_b = beta + lambda - 1 ("carry+leak   *)
(* < 1"). That is NOT equivalent — it drops the (1-lambda) carry damping and   *)
(* the input gain g, and misclassifies (0.55, 0.20, g=0.6, ||W||=1) as        *)
(* contractive when the measured record has boundary 0.509 (non-contractive).  *)
(* The formula below is the one the corridor data was classified with.         *)

r3g = 0.60;  (* corridor INPUT_GAIN on every point *)

r3RhoBound[beta_, lambda_, wop_, g_] := beta (1 - lambda) + (1 - beta) g wop;
r3LambdaBoundary[beta_, lambda_, wop_, g_] := 1 - (1 - beta) g wop/beta;

(* Per-arm measured ||W||_op as PARAMETERS (structural lesson from the d3
   discovery: the norm is per-arm, never a shared constant). Seeded runs,
   model_line_summary.json 2026-09-20. *)
r3armWop = <|"d3" -> 1.3625, "epoch2_brain" -> 1.0, "tph" -> 1.0, "qstep" -> 1.0|>;

(* Cells carry (arm, beta, lambda, note); ||W||_op is looked up per arm. *)
r3armCells = {
   {"d3",           0.75, 0.65, "best-by-separation cell"},
   {"d3",           0.50, 0.35, "smoke verification point"},
   {"d3",           0.35, 0.35, "baseline"},
   {"qstep",        0.55, 0.20, "best-by-mc_lag1"},
   {"qstep",        0.25, 0.20, "best contractive"},
   {"epoch2_brain", 0.20, 0.10, "best + contractive"},
   {"tph",          0.20, 0.10, "best + contractive"}
};

r3rows = {#[[1]], #[[2]], #[[3]], r3armWop[#[[1]]],
          N[r3RhoBound[#[[2]], #[[3]], r3armWop[#[[1]]], r3g]],
          N[r3LambdaBoundary[#[[2]], #[[3]], r3armWop[#[[1]]], r3g]],
          #[[3]] > r3LambdaBoundary[#[[2]], #[[3]], r3armWop[#[[1]]], r3g],
          #[[4]]} & /@ r3armCells;

Print[""];
Print["=== R.3 formal record: per-arm contraction verdicts (g = ", r3g, ") ==="];
Print["arm | beta | lambda | w_op | rho<=bound | lambda_boundary | contractive? | note"];
Scan[
  Print[StringJoin[Riffle[Map[ToString, #], "  |  "]]] &,
  r3rows];

(* The verdicts above must match the is_contractive field recorded in
   model_line_summary.json; the corridor classification used exactly the
   boundary formula defined here, so agreement is structural. *)
Print["R.3 done. Verdicts above are the durable mathematical confirmation."];
Print["=== End R.3 ==="];

(* ═══════════════════════════════════════════════════════════════════════════ *)
(* R.3b: EXACT state-map Jacobian derivation (2026-09-20)                      *)
(* ═══════════════════════════════════════════════════════════════════════════ *)
(* Code-verified exact per-step equations (ALL FOUR ARMS — modal_d3_recurrent_loop
   _run_one_step lines 578-609 and the three POC run_stream loops):

     mesh_in  = norm(coord(epoch2(trees(u_t)))) + g*u_t     (* drive only: NO x *)
     mesh_out = 2 * tanh(mesh_in . W^T)                     (* drive only: NO x *)
     x_next   = (1 - lambda) x + lambda (mesh_out + beta x + g u_t)

   THE MESH IS DRIVE-DRIVEN EVERYWHERE. The reservoir state x enters only
   through the carry term, so the state Jacobian is

     J = d x_next / d x = ((1 - lambda) + lambda beta) I

   and the EXACT spectral radius of the state map is the carry-only pole

     rho(J) = |p|,   p = (1 - lambda) + lambda beta           — INDEPENDENT of ||W||_op.

   EXACT contraction:  |p| < 1  <=>  lambda (1 - beta) > 0  — satisfied by EVERY
   corridor cell (beta < 1, lambda > 0) in every arm.

   What ||W||_op actually controls: the DRIVE amplitude (mesh_out scales with
   ||W||_op), hence RMS/entropy levels (Gate A.1 band) and the carried-state
   fraction of x_next — NOT the state-map contraction. This explains the d3
   observation: ||W||_op = 1.3625 amplifies the drive so strongly that the
   carry term is comparatively negligible and separation collapses (~1e-5).

   Consequences for the three candidate "boundary" formulas: ALL of them
     (A) lambda_b = 1 - (1-beta) g w / beta   (corridor record; conservative)
     (B) lambda_b = beta + lambda - 1        (draft 1)
     (C) lambda_b = beta w + lambda - 1       (draft 2)
   treat the DRIVE amplification as if it were part of the state map. They are
   sufficient conditions for a STRONGER property (boundedness of the drive-
   inclusive one-step operator), not the contraction status of the actual
   state recursion. Draft (C) additionally contradicts the measured record:
   it classifies qstep (0.55, 0.20) as contractive where the recorded boundary
   is 0.509. The table below prints all four side by side. *)

r3bP[beta_, lambda_] := (1 - lambda) + lambda beta;

r3brows = {#[[1]], #[[2]], #[[3]], r3armWop[#[[1]]],
   N[Abs[r3bP[#[[2]], #[[3]]]]],
   TrueQ[Abs[r3bP[#[[2]], #[[3]]]] < 1],
   N[r3LambdaBoundary[#[[2]], #[[3]], r3armWop[#[[1]]], r3g]],
   N[#[[2]] + #[[3]] - 1],
   N[#[[2]] r3armWop[#[[1]]] + #[[3]] - 1],
   #[[4]]} & /@ r3armCells;

Print[""];
Print["=== R.3b EXACT state-map contraction vs conservative/draft boundaries ==="];
Print["arm | beta | lambda | w_op | |p|=rho(J) exact | exact-contractive? | boundA lb | draftB lb | draftC lb | note"];
Scan[
  Print[StringJoin[Riffle[Map[ToString, #], "  |  "]]] &,
  r3brows];
Print[""];
Print["EXACT verdict: every recorded cell is state-map contractive (|p| < 1) in"];
Print["every arm. The conservative/draft boundaries measure a stronger,"];
Print["drive-inclusive property — useful as Gate-A.1-adjacent safety margins,"];
Print["but they are not the contraction status of the reservoir recursion."];
Print["=== End R.3b ==="];


(* ═══════════════════════════════════════════════════════════════════════════ *)
(* R.4: Ideal & Regularized RMS Normalization Jacobians (2026-11-09)           *)
(* ═══════════════════════════════════════════════════════════════════════════ *)
Print[""];
Print["=== R.4 Ideal & Regularized RMS Normalization Jacobians ==="];
r4a = 235/100;
r4N = 729;
r4R = r4a * Sqrt[r4N];
r4eps1 = 10^(-8);
r4eps2 = 10^(-8);

Clear[s, pSym, aSym, e1Sym, e2Sym];
hScalar[s_, pSym_, aSym_, e1Sym_, e2Sym_] :=
  (aSym * pSym * s) / (Sqrt[pSym^2 * s^2 + e1Sym] + e2Sym);
hPrimeScalar[sVal_, pSym_, aSym_, e1Sym_, e2Sym_] :=
  (aSym * pSym * (e1Sym + e2Sym * Sqrt[e1Sym + pSym^2 * sVal^2])) /
  (Sqrt[e1Sym + pSym^2 * sVal^2] * (e2Sym + Sqrt[e1Sym + pSym^2 * sVal^2])^2);
gammaPerpReg[s_, pSym_, aSym_, e1Sym_, e2Sym_] :=
  (aSym * pSym) / (Sqrt[pSym^2 * s^2 + e1Sym] + e2Sym);

Print["Symbolic radial derivative h'(s) = ", hPrimeScalar[s, pSym, aSym, e1Sym, e2Sym]];
Print["Symbolic tangent multiplier gamma_perp_reg(s) = ", gammaPerpReg[s, pSym, aSym, e1Sym, e2Sym]];

r4Poles = {
  {"active_baseline", 0.7725},
  {"live_corridor",   0.8250},
  {"corridor_edge",   0.9200}
};
Print["pole_label | |p| | tangent_contraction_threshold rms(y) > 2.35*|p|"];
Scan[
  Print[#[[1]], "  |  ", #[[2]], "  |  ", N[r4a * #[[2]], 6]] &,
  r4Poles
];
Print["=== End R.4 ==="];

(* ═══════════════════════════════════════════════════════════════════════════ *)
(* R.5: Zero-Total-Drive Regularized Scalar RMS Recurrence Fixed Points        *)
(* ═══════════════════════════════════════════════════════════════════════════ *)
Print[""];
Print["=== R.5 Zero-Drive Regularized Scalar RMS Fixed-Point Analysis ==="];
r5p = 825/1000;
sStarExact = Simplify[Sqrt[(r4a * r5p - r4eps2)^2 - r4eps1] / r5p];
RStarExact = Sqrt[r4N] * sStarExact;
hPrime0Exact = hPrimeScalar[0, r5p, r4a, r4eps1, r4eps2];
hPrimeStarExact = hPrimeScalar[sStarExact, r5p, r4a, r4eps1, r4eps2];
gammaPerpStarExact = gammaPerpReg[sStarExact, r5p, r4a, r4eps1, r4eps2];

Print["Positive equilibrium RMS s_*      = ", N[sStarExact, 16]];
Print["Equilibrium 729-D radius R_*      = ", N[RStarExact, 16]];
Print["Radial deficit (2.35 - s_*)       = ", N[r4a - sStarExact, 10]];
Print["Near-zero gain h'(0)              = ", N[hPrime0Exact, 10]];
Print["Radial multiplier at s_*: h'(s_*) = ", N[hPrimeStarExact, 10]];
Print["Tangent multiplier at s_*:        = ", N[gammaPerpStarExact, 16]];
Print["=== End R.5 ==="];
