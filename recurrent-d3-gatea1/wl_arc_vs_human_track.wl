#!/usr/bin/env wolframscript
(* ::Package:: *)

(* ======================================================================
   ARC-AGI-3 : OUR LATENT TRACK vs THE HUMAN TRACK
   ----------------------------------------------------------------------
   The only thing that can stand behind a "consciousness" claim is the score
   on the ARC-AGI-vs-human test. This worksheet plots that test directly,
   using ONLY measured values from the canonical Modal sweep
   (v11play/modal_v11_sweep/modal_sweep.json, 25 games, 0 errors).

   The scoring law is not a choice:
       level_score = min( (human_baseline / our_actions)^2 * 100 , 115 )
   so the x-axis is r = our_actions / human_baseline and the score is a fixed
   function of r. r = 1 is human parity, r < 1 beats human. Because the
   exponent is 2 the score collapses off a cliff as r grows -- that collapse
   is the geometry of the whole problem.

   Nothing here is simulated. Every dot is a measured level.
   ====================================================================== *)

(* measured: {game, ourActions, humanBaseline} per completed level *)
measured = {
  {"sp80", 33, 39}, {"lp85", 10, 17}, {"m0r0", 33, 30},
  {"ar25", 534, 32}, {"ar25", 72, 50}, {"tu93", 30, 19},
  {"vc33", 19, 7}, {"vc33", 35, 18}, {"vc33", 58, 44},
  {"g50t", 236, 78}, {"ft09", 244, 43}, {"s5i5", 93, 20},
  {"cd82", 352, 55}, {"r11l", 241, 22}, {"tn36", 416, 32},
  {"lf52", 403, 32}, {"sb26", 311, 18}, {"su15", 1352, 22},
  {"ls20", 2163, 22}
};

(* NOTE: named-pattern helpers (ratio[m_] := ...) do not bind reliably in
   wolframscript -file mode here -- they evaluate unevaluated and silently
   poison every downstream statistic. Use pure Function instead. The same
   failure previously hit nEps[eps_] and produced a plausible-looking but
   entirely unevaluated "result". *)
actRatio   = Function[m, m[[2]]/m[[3]]];
levelScore = Function[r, Min[(1/r)^2*100.0, 115.0]];

rs = actRatio /@ measured;
ss = levelScore /@ rs;

Print["=== MEASURED (", Length[measured], " completed levels) ==="];
Do[Print["  ", measured[[i, 1]], ": ours=", measured[[i, 2]],
     " human=", measured[[i, 3]], "  r=", N[rs[[i]], 4],
     "  score=", N[ss[[i]], 3]], {i, Min[Length[measured], 8]}];
Print["  r range: ", N[Min[rs], 3], " .. ", N[Max[rs], 2]];
Print["  median r = ", N[Median[rs], 4], "   median score = ", N[Median[ss], 3]];
Print["  levels at/above human parity (r<=1): ",
      Length[Select[rs, # <= 1.0 &]], " of ", Length[rs]];

tot = Total[ss];
nearHuman = Total[Select[ss, # >= 10.0 &]];
Print["  total score = ", N[tot, 3]];
Print["  share of total from levels scoring >=10: ", N[100 nearHuman/tot, 2], "%"];

(* --- chart ------------------------------------------------------------ *)
rTheory = Log[Subdivide[Log[0.5], Log[120.0], 400]];
sTheory = levelScore /@ Exp[rTheory];

Export["arc_vs_human_score.pdf",
  ListPlot[
    {
      ListLine[Transpose[{rTheory, sTheory}],
        PlotStyle -> Directive[Thick, Red], PlotLegends -> {"scoring law"}],
      ListPointPlot[Transpose[{Log[rs], ss}],
        PlotStyle -> Directive[PointSize[0.018], RGBColor[0, 0, 1]],
        PlotLegends -> {"measured levels"}]
    },
    AxesLabel -> {"ln(our actions / human baseline)  --  r=1 is human parity",
                  "level score = ((1/r)^2) x 100, capped at 115"},
    PlotLabel -> "ARC-AGI-3: measured level score vs the human track",
    PlotRange -> {{Log[0.5], Log[120.0]}, {0, 120}},
    Frame -> True, GridLines -> {None, {10, 50, 100}},
    ImageSize -> 900, AspectRatio -> 4/3, PlotRangePadding -> Scaled[0.02]
  ]];

Print["wrote arc_vs_human_score.pdf"];
