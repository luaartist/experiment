(* ::Package:: *)

(* ============================================================================
   CLOUD_NOTEBOOK_SEED_GEOMETRY.wl — v1
   Geometry & counterexample layer, SINGLE-CHAT-NOTEBOOK protocol:
   compile ALL code cells first (skip chat), then interleave chat blocks (')
   so the assistant reviews the COMPILED notebook in context.

   Research attribution: Wallace Lebrun (luaartist).
   Repo: luaartist/quantum4d-foundations -> wolfram/CLOUD_NOTEBOOK_SEED_GEOMETRY.wl
   Protocol: wolfram/plan/SINGLE_NOTEBOOK_PROTOCOL.md
   Citations: docs/CITATIONS_2026-08-02_GEOMETRY.md

   CONTENT:
     CELL 2  Pinchuk map compiled + Jacobian identity verified (C-32)
     CELL 3  Letter-set battery with honest nulls (C-33, quarantined)
     CELL 4  Torus-vs-sphere point clouds, declared crude proxy (C-34)
     CELL 5  chat prompts (persona-switched; asked AFTER compilation)

   GUARDRAILS: typed structures, not physics; coincidences quarantined with
   nulls; crude proxies declared crude; Keller conjecture never invoked as
   settled; horizon/blow-up language is analogy until typed.
   ============================================================================ *)

(* ---------------------------------------------------------------------------
   CELL 1 — Manifest (canonical hash; kernel version recorded)
   --------------------------------------------------------------------------- *)

manifest = <|
  "run_id"        -> "geometry-seed-0001",
  "schema"        -> "geometry-counterexample-layer/v1",
  "clock_type"    -> "euclidean_tau",
  "rng_seed"      -> 20260802,
  "kernel_version"-> $Version,
  "n_points"      -> 300,
  "eps_graph"     -> 0.8
|>;
manifestHash = Hash[Normal@KeySort@manifest, "SHA256", "HexString"];
Print["canonical manifest sha256: ", manifestHash];
SeedRandom[manifest["rng_seed"]];

(* ---------------------------------------------------------------------------
   CELL 2 — The Pinchuk map, compiled and verified (real Jacobian
             conjecture counterexample; Pinchuk, Math. Z. 217 (1994),
             DOI 10.1007/BF02571929; presentation after L. A. Campbell)
   --------------------------------------------------------------------------- *)

t = x y - 1;
h = t (x t + 1);
f = (x t + 1)^2 (t^2 + y);
u = 170 f h + 91 h^2 + 195 f h^2 + 69 h^3 + 75 f h^3 + (75/4) h^4;
P = f + h;
Q = -t^2 - 6 t h (h + 1) - u;

jac = Det[{{D[P, x], D[P, y]}, {D[Q, x], D[Q, y]}}] // Expand;
claimed = t^2 + (t + f (13 + 15 h))^2 + f^2 // Expand;

Print["total degree P: ",
  Max[Total /@ (Exponent[#, {x, y}] & /@ MonomialList[P])],
  "   total degree Q: ",
  Max[Total /@ (Exponent[#, {x, y}] & /@ MonomialList[Q])]];
Print["jac(P,Q) == t^2 + (t + f(13+15h))^2 + f^2 (exact): ",
  Expand[jac - claimed] === 0];
Print["t = 0 and f = 0 simultaneously possible over R: ",
  Reduce[(x y - 1) == 0 &&
    ((x (x y - 1) + 1)^2 ((x y - 1)^2 + y)) == 0, {x, y}, Reals]];
Print["jac at origin: ", jac /. {x -> 0, y -> 0},
  "   min jac on [-5,5]^2 half-grid: ",
  N[Min[Table[jac /. {x -> xv, y -> yv}, {xv, -5, 5, 1/2}, {yv, -5, 5, 1/2}]]]];
Print["STATUS: everywhere-positive Jacobian VERIFIED symbolically; ",
  "non-injectivity is Pinchuk's theorem (cited), explicit collision pair ",
  "is a chat-notebook task below."];

(* ---------------------------------------------------------------------------
   CELL 3 — Letter-set battery with honest nulls (quarantine table)
   --------------------------------------------------------------------------- *)

nu[s_String] := (ToCharacterCode[ToUpperCase[s]] - 64);
sets = {"ANKAR", "ADSLR", "EGBDF", "AYHVH", "YHVH", "FACE", "ATMR"};
letterTable = <|# -> <|"len" -> StringLength[#], "nu_sum" -> Total[nu[#]],
  "mod7" -> Mod[Total[nu[#]], 7], "mod12" -> Mod[Total[nu[#]], 12],
  "mod26" -> Mod[Total[nu[#]], 26]|> & /@ sets|>;
Print[letterTable];
Print["cardinality matches: {ANKAR,ADSLR,EGBDF,AYHVH} all length 5; ",
  "{YHVH,FACE,ATMR} all length 4"];
Print["AYHVH nu-sum = ", Total[nu["AYHVH"]], " = 2^6: ",
  Total[nu["AYHVH"]] === 64, "   (quarantined curiosity)"];
Print["mod-7 alignment: ANKAR, EGBDF, ATMR all == 3 (mod 7) — table only"];
Print["HONEST NULL: a length match carries ", N[-Log2[1/6], 4],
  " bits IF pre-registered (lengths ~ uniform 3..8); these sets were ",
  "selected BECAUSE they match, so evidential weight = 0 bits. Any future ",
  "claim must pre-register the token family FIRST (C-31 discipline)."];

(* ---------------------------------------------------------------------------
   CELL 4 — Torus vs sphere point clouds: the typed color/geometry test
             (crude proxy now; persistent homology (ripser) queued on RunPod)
   --------------------------------------------------------------------------- *)

nPts = manifest["n_points"];
torus = Table[With[{uu = RandomReal[{0, 2 Pi}], vv = RandomReal[{0, 2 Pi}]},
  {(2 + Cos[vv]) Cos[uu], (2 + Cos[vv]) Sin[uu], Sin[vv]}], {nPts}];
sphere = Table[Normalize[RandomVariate[NormalDistribution[], 3]]*2, {nPts}];

cyclo[pts_, eps_] := Module[{edges, g, v, e, c},
  edges = Select[Subsets[Range[Length[pts]], {2}],
    EuclideanDistance[pts[[#[[1]]]], pts[[#[[2]]]]] < eps &];
  g = Graph[Range[Length[pts]], UndirectedEdge @@@ edges];
  v = VertexCount[g]; e = EdgeCount[g]; c = Length[ConnectedComponents[g]];
  <|"V" -> v, "E" -> e, "C" -> c, "cyclomatic" -> e - v + c|>];

Print["torus  eps-graph:  ", cyclo[torus, manifest["eps_graph"]]];
Print["sphere eps-graph:  ", cyclo[sphere, manifest["eps_graph"]]];
Print["DECLARED CRUDE: cyclomatic number is the rank of the eps-graph cycle ",
  "space — an upper-bound correlate of b1 only after persistence pruning."];
Print["TARGET TEST (typed): true Betti signatures torus (1,2,1) vs sphere ",
  "(1,0,1); a color/RGB channel is EXTRA COORDINATES — apparent topology ",
  "may change between the geometric projection and the full colored space; ",
  "the persistent-homology run (ripser, RunPod) decides, not the eye."];

(* ---------------------------------------------------------------------------
   CELL 5 — Chat prompts (persona-switched adversarial mathematician; ask
             AFTER evaluating cells 1-4 so the assistant reviews compiled
             output; prompts, NOT code):

   G-A. Review the compiled notebook above cell by cell: any error, hidden
        assumption, or overstated print statement? Be hostile.
   G-B. Pinchuk: exhibit or reconstruct an explicit non-injective pair for
        this exact (P,Q) presentation (two distinct real points with equal
        images), or explain the known structure of its fibers and asymptotic
        variety (Campbell). Verify our sum-of-squares Jacobian identity
        independently.
   G-C. Torus vs sphere: formulate the color/point-cloud question properly —
        given a point cloud in R^3 x C (C = color space), under what
        declared metrics do Vietoris-Rips Betti signatures differ between
        the geometric projection and the full colored space? What can WL 14
        do natively, and what needs ripser?
   G-D. (carried) MDL/description-length: Rissanen MDL, Solomonoff,
        Chaitin — correct accounting of rule bits vs decoder bits vs seed
        bits for the 20-bit aperture gate; key citable sources.
   G-E. (carried) Exotic WL methods: Ulam/transfer-operator discretization
        for the pi-grid carrier; p-adic/modular views of mod-26; groupoid
        composition; FindEquationalProof scope — concrete WL 14 entry points.
   G-F. Horizon-without-blowup: in Ricci-flow-with-surgery language
        (Hamilton, Perelman), what is the honest, citable way to type
        "singularity -> horizon shift" for a data manifold (NOT spacetime),
        e.g. metric degeneration and surgery on sublevel sets? What would
        make this a theorem-shaped claim rather than imagery?
   --------------------------------------------------------------------------- *)
