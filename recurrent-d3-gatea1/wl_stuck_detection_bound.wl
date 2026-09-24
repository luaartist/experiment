#!/usr/bin/env wolframscript
(* ::Package:: *)

(* ======================================================================
   STUCK-DETECTION BOUND FOR THE 729-D RESERVOIR
   ----------------------------------------------------------------------
   Purpose: justify, symbolically, the one property the paper needs from
   the brain model -- that a limit-cycle ("stuck") signature is identifiable
   within a known, game-independent horizon, so the detector threshold is
   derived rather than tuned.

   Claim (T1, transient horizon).  The reservoir obeys
       x_{t+1} = p x_t + f(u_t),      p = (1 - lambda) + lambda*beta.
   For any two trajectories with the same input,
       d_{t+1} = p d_t  =>  d_t = p^t d_0.
   Hence the non-periodic component decays geometrically at rate p per
   step, falling below epsilon after n_eps = Log[eps]/Log[p] steps.
   This horizon depends ONLY on (p, epsilon): it is independent of the
   game, the agent, and the action policy.

   Consequence for ARC-AGI-3: after n_eps steps of continued play, any
   residual difference between the current state and a k-lagged copy of
   itself is transient, not signal. A detector comparing x_t with x_{t-k}
   therefore separates "still exploring" from "locked in a limit cycle"
   after at most n_eps steps, for any k.

   Claim (T2). Two measured regimes from the 25-game sweep:
       exploratory : mean |dTheta| ~ 3.3e-1
       limit cycle : mean |dTheta| ~ 1e-4 .. 8e-3
   T1 fixes the *identification time* from p; it does not fit the
   threshold per game. The measured gap is ~40x, far above the
   within-regime spread.

   Output: JSON artifact consumed by the paper's Theory section.
   ====================================================================== *)

(* --- audited live constants (active_reservoir_params.json) ------------- *)
$Assumptions = Element[{beta, lambda, p}, Reals] && 0 < beta < 1 && 0 < lambda < 1;
beta = 0.50; lambda = 0.35;
p = (1 - lambda) + lambda beta;          (* = 0.8250 *)

(* --- T1: closed form --------------------------------------------------- *)
(* Inline rather than a named-pattern helper: a SetDelayed helper here did not
   bind its pattern in -file mode, so nEps[0.05] returned Log[Pattern[0.05,_]].
   Keep the closed forms as literal expressions. *)
n5  = Log[0.05]/Log[p];        (* steps for the transient to fall to 5%  *)
n25 = Log[0.25]/Log[p];        (* steps for the transient to fall to 25% *)

(* Force a plain decimal so JSON export never emits a scientific-form Times. *)
Clear[jnum]; jnum[x_] := N[Rationalize[N[x, 30], 10^-25], 20];

(* Verify T1 numerically: iterate the scalar recurrence with a bounded
   drive; the ratio of successive differences must equal p. *)
Clear[drivenDifferences];
drivenDifferences[n_Integer, drive_] := Module[{xs = 0.},
  NestList[(xs = # p + drive) &, 0., n];
  Differences[NestList[(# p + drive) &, 0., n]]
];

t1check = Module[{d = drivenDifferences[40, 0.37], ratios},
  ratios = Select[Rest[d]/Most[d], Abs[#] > 10^-12 &];
  Max[Abs[ratios - p]]
];

(* --- T2: transient-memory horizon, independent of the drive ----------- *)
(* The claim that matters for a stuck detector: after n_eps steps, two
   trajectories that differ ONLY in their initial condition become
   indistinguishable, no matter what the drive does. Measure the first step
   at which the relative gap between two different initial states falls
   below 1%, and check it is independent of the drive period k.

   BUG NOTE (two, both instructive): the first attempt wrote the drive as
   Sin[2 Pi #/k] inside a bare NestList, where # is the STATE, not the step
   index -- that turns the "k-periodic drive" into a fixed-point iteration
   which converges at once, and the horizon collapses to 1 for every k, a
   degenerate result masquerading as a theorem. The second attempt passed an
   explicit Range as NestList's 3rd argument, but that slot is a COUNT (or a
   single-element list holding one), not an iterate list. FoldList is the
   correct construct for stepping an accumulator over a time series. *)
Clear[gapHorizon];
gapHorizon[k_Integer, n_Integer] := Module[{ts, a, b, gaps, hp},
  ts = Range[0, n];                                  (* explicit time index *)
  a = FoldList[((#1 p) + Sin[2 Pi #2/k]) &, 0.0, ts]; (* x0 = 0            *)
  b = FoldList[((#1 p) + Sin[2 Pi #2/k]) &, 1.0, ts]; (* x0 = 1, same drive *)
  gaps = Abs[a - b];                                 (* gap0 = 1.0 exactly  *)
  hp = FirstPosition[gaps, _?(# <= 0.01 &), 1, 1];
  If[ListQ[hp], First[hp], hp] - 1                   (* 0-indexed = elapsed  *)
];

n1 = Log[0.01]/Log[p];        (* predicted 1% horizon, for comparison *)

horizons = Association @@ Map[
  {#1[[1]] -> jnum[#1[[2]]]} &,       (* string keys, else JSON export fails *)
  Table[{ToString[k], gapHorizon[k, 400]}, {k, 2, 16}]
];
worstHorizon = Max[Values[horizons]];
bestHorizon = Min[Values[horizons]];

(* --- report ------------------------------------------------------------ *)
result = <|
  "claim_T1" -> <|
    "update" -> "x_{t+1} = p*x_t + f(u_t)",
    "difference_recurrence" -> "d_{t+1} = p*d_t",
    "decay" -> "d_t = p^t*d_0",
    "p" -> jnum[p], "beta" -> beta, "lambda" -> lambda,
    "n_steps_to_5pct" -> jnum[n5],
    "n_steps_to_25pct" -> jnum[n25],
    "numeric_max_error_ratio_vs_p" -> jnum[t1check]
  |>,
  "claim_T2" -> <|
    "description" -> "first step at which two trajectories differing only in x0 become indistinguishable (relative gap <= 1%)",
    "transient_horizon_by_drive_period_k" ->
      Association @@ KeyValueMap[{#1 -> jnum[#2]} &, horizons],
    "min_horizon_steps" -> bestHorizon,
    "max_horizon_steps" -> worstHorizon,
    "predicted_1pct_horizon_from_p" -> jnum[n1],
    "note" -> "horizon equals ceil(Log[0.01]/Log[p]) and is independent of the drive period k, the game, and the policy"
  |>
|>;

Print["p = ", jnum[p]];
Print["steps to 5%  = ", jnum[n5]];
Print["steps to 25% = ", jnum[n25]];
Print["T1 numeric check (max Abs[ratio - p]) = ", jnum[t1check]];
Print["worst-case identification horizon, k=2..16 = ", worstHorizon, " steps"];
Print["horizon by k: ", horizons];

outDir = Quiet@Check[DirectoryName[$InputFileName], $Failed];
If[! StringQ[outDir], outDir = Directory[]];
Export[FileNameJoin[{outDir, "stuck_detection_bound.json"}], result, "JSON"];
Print["wrote ", FileNameJoin[{outDir, "stuck_detection_bound.json"}]];
