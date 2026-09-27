(* MVP part 1/3: setup + real ledger loads *)
base = "/home/ai-conceptions/workspace/experiment/recurrent-d3-gatea1";
outDir = FileNameJoin[{base, "mvp_paper_track_20260923"}];
CreateDirectory[outDir];
batch25Path = FileNameJoin[{base, "brain_integration_trials",
  "20260920_233751_batch25", "aggregates.csv"}];
rich4Path = FileNameJoin[{base, "brain_integration_trials",
  "20260921_001659_batch25", "aggregates.csv"}];
raw25 = Drop[Import[batch25Path, "CSV"], 1];
games25  = raw25[[All, 1]];
phase25  = N[ToExpression /@ raw25[[All, 8]]];
escape25 = ToExpression /@ raw25[[All, 9]];
states25 = raw25[[All, 3]];
nOver = Count[states25, "GAME_OVER"];
nNf   = Count[states25, "NOT_FINISHED"];
Print["batch25 rows=" <> ToString[Length[raw25]] <>
  " OVER=" <> ToString[nOver] <> " NF=" <> ToString[nNf] <>
  " levelsSum=" <> ToString[Total[ToExpression /@ raw25[[All, 4]]]] <>
  " errSum=" <> ToString[Total[ToExpression /@ raw25[[All, 10]]]]];
raw4 = Drop[Import[rich4Path, "CSV"], 1];
games4  = raw4[[All, 1]];
phase4  = N[ToExpression /@ raw4[[All, 8]]];
escape4 = ToExpression /@ raw4[[All, 9]];
orphan4 = ToExpression /@ raw4[[All, 10]];
Print["rich4 " <> StringRiffle[games4, ","]];
beta = 0.50; gain = 0.60; lam = 0.35;
p = (1 - lam) + lam*beta;
recov[pp_] := Log[0.25]/Log[pp];
Print["frozen p=" <> ToString[N[p]] <> " recov=" <> ToString[N[recov[p]]]];
style = {FontFamily -> "Sans", FontSize -> 13};
ord = Ordering[phase25, All, Greater];
(* MVP part 2/3: data charts fig1-fig4, fig8 *)
fig1 = BarChart[Log10[phase25[[ord]] + 1.*^-6],
  ChartLabels -> Placed[games25[[ord]], Below, Rotate[#, Pi/2] &],
  PlotLabel -> "Fig1 PROP-01 phase velocity per game (log10, batch25 n=25)",
  Frame -> True, FrameLabel -> {"game", "log10(mean dTheta+1e-6)"},
  ImageSize -> 1100, BaseStyle -> style,
  Epilog -> {Red, Dashed, Line[{{0, Log10[0.005]}, {26, Log10[0.005]}}]}];
Export[FileNameJoin[{outDir, "fig1_phase_velocity_log.png"}], fig1, "PNG"];
Print["wrote fig1"];
fig2 = BarChart[escape25[[ord]],
  ChartLabels -> Placed[games25[[ord]], Below, Rotate[#, Pi/2] &],
  PlotLabel -> "Fig2 ESC-01 escape activations per game (0..49)",
  Frame -> True, FrameLabel -> {"game", "escape_count"},
  ImageSize -> 1100, BaseStyle -> style];
Export[FileNameJoin[{outDir, "fig2_escape_counts.png"}], fig2, "PNG"];
Print["wrote fig2"];
fig3 = PieChart[{nNf, nOver},
  ChartLabels -> {"NOT_FINISHED " <> ToString[nNf],
    "GAME_OVER " <> ToString[nOver]},
  PlotLabel -> "Fig3 OUT-01 outcomes: 0/25 Level-1 solves, 0 errors",
  ImageSize -> 700, BaseStyle -> style];
Export[FileNameJoin[{outDir, "fig3_outcomes.png"}], fig3, "PNG"];
Print["wrote fig3"];
poles = Range[0.5, 0.97, 0.01];
recovs = recov /@ poles;
fig4 = ListLinePlot[Transpose[{poles, recovs}],
  PlotLabel -> "Fig4 TH-01 recovery ln(.25)/ln(p): frozen .825->7.2, edge .92->16.6, tph .9554->30",
  Frame -> True, FrameLabel -> {"pole |p|", "recovery steps"},
  ImageSize -> 900, BaseStyle -> style, PlotRange -> {{0.5, 0.97}, {0, 70}},
  Epilog -> {Red, PointSize[0.02], Point[{N[p], N[recov[p]]}],
    Blue, Point[{0.92, 16.6}], Darker[Green], Point[{0.9554, 30.}]}];
Export[FileNameJoin[{outDir, "fig4_recovery_theory.png"}], fig4, "PNG"];
Print["wrote fig4"];
fig8 = BarChart[phase4, ChartLabels -> Placed[games4, Below],
  PlotLabel -> "Fig8 PROP-02 richer 4-game phase split (orphan counts labeled)",
  Frame -> True, FrameLabel -> {"game", "mean_phase_velocity"},
  ImageSize -> 800, BaseStyle -> style,
  Epilog -> MapThread[Text[Style["o=" <> ToString[#1], 11], {#2, #3 + 0.012}] &,
    {orphan4, Range[Length[games4]], phase4}]];
Export[FileNameJoin[{outDir, "fig8_rich4_phase_orphan.png"}], fig8, "PNG"];
Print["wrote fig8"];
(* MVP part 3/3: system figures + manifest *)
betas = Range[0.05, 0.95, 0.05]; lams = Range[0.05, 0.95, 0.05];
pgrid = Outer[(1 - #2) + #2*#1 &, betas, lams];
fig5 = MatrixPlot[Reverse[Transpose[pgrid]],
  PlotLabel -> "Fig5 TH-02 carry-leak corridor pole |p| (bright=long memory)",
  ImageSize -> 700, BaseStyle -> style];
Export[FileNameJoin[{outDir, "fig5_pole_corridor.png"}], fig5, "PNG"];
Print["wrote fig5"];
fig6 = Graphics[{LightBlue, Rectangle[{0, 2.6}, {17, 3.4}],
   LightOrange, Rectangle[{0, 1.6}, {31, 2.4}],
   LightRed, Rectangle[{17, 1.6}, {31, 2.4}], Black,
   Text[Style["epoch2 edge: recovered by k+17", 12], {8.5, 3.0}],
   Text[Style["tph edge: recovers k+31 (critical path)", 12], {15.5, 2.0}],
   Text[Style["HAZARD k+17..k+31: HOLD=26 or document tolerance", 12, Bold], {15.5, 1.0}],
   Text[Style["STAGGER_WINDOW=31 HOLD=26 floor 0.158", 12], {15.5, 0.4}]},
  PlotLabel -> "Fig6 SYS-01 stagger contract",
  Frame -> True, PlotRange -> {{0, 32}, {0, 3.8}}, ImageSize -> 1100,
  BaseStyle -> style];
Export[FileNameJoin[{outDir, "fig6_stagger_contract.png"}], fig6, "PNG"];
Print["wrote fig6"];
verts = {"frames 64x64", "drive 729-d", "reservoir p=0.825",
  "phaseVel dTheta", "escape reflex", "orphans spatial",
  "ACTION6 (x,y)", "spectral scanner", "bridge hold",
  "beliefs ledger", "batch25 harness", "RHAE score"};
edges = {1 -> 2, 2 -> 3, 3 -> 4, 4 -> 5, 5 -> 6, 6 -> 7,
  3 -> 8, 4 -> 9, 9 -> 7, 7 -> 10, 10 -> 11, 11 -> 12, 8 -> 10, 2 -> 6};
fig7 = GraphPlot[edges, VertexLabeling -> True,
  VertexRenderingFunction -> ({LightYellow, Disk[#, 0.09], Black,
     Text[Style[verts[[#2]], 9], #1]} &),
  PlotLabel -> "Fig7 SYS-02 software system graph",
  ImageSize -> 1100, BaseStyle -> style];
Export[FileNameJoin[{outDir, "fig7_system_graph.png"}], fig7, "PNG"];
Print["wrote fig7"];
manifest = <|"generated_utc" -> "2026-09-23", "wolfram" -> "15.0.0",
  "batch25_rows" -> Length[raw25],
  "batch25_game_over" -> nOver, "batch25_not_finished" -> nNf,
  "levels_completed_total" -> Total[ToExpression /@ raw25[[All, 4]]],
  "frozen_pole" -> N[p], "frozen_recovery" -> N[recov[p]]|>;
Export[FileNameJoin[{outDir, "fig_manifest.json"}], manifest, "JSON"];
Print["wrote manifest DONE"];
