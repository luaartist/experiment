(* ::Package:: *)

(* ============================================================================
   CLOUD_NOTEBOOK_SEED_MNEMONIC.wl — v1
   Mnemonic-formula layer: EGBDF/FACE/ATMR/ADSLR as typed operators,
   f-stop aperture = MDL bit budget, carrier/decoder invertibility split
   (Jacobian-window analogy), coincidence ledger with null models, and a
   Yang-Mills "lipsync" battery typed as CORRESPONDENCE ONLY.

   Research attribution: Wallace Lebrun (luaartist).
   Repo: luaartist/quantum4d-foundations -> wolfram/CLOUD_NOTEBOOK_SEED_MNEMONIC.wl
   Companion doc: docs/hypotheses/MNEMONIC_FORMULA_LAYER.md

   GUARDRAILS (quantum-mesh-4d-lattice + atmr framework):
     - Decoders come last: FACE/EGBDF labels appear ONLY in decoder tests,
       never in carrier state or transformation definitions.
     - Bare constants (26 via YHVH, 365, pi-grid) stay in the coincidence
       ledger with pre-registered null models. Track, never build on.
     - Yang-Mills cell is a typed correspondence stub. It makes NO claim about
       mass, gluons, or physics. "Lipsync" = statistical correspondence between
       a declared spectral decoder output and Helixon-gated pitch series.
     - C-26 fix applied: canonical manifest hash + $Version provenance.
   ============================================================================ *)

(* ---------------------------------------------------------------------------
   CELL 1 — Manifest (canonical hash per C-26; kernel version recorded)
   --------------------------------------------------------------------------- *)

manifest = <|
  "run_id"        -> "mnemonic-seed-0001",
  "schema"        -> "mnemonic-formula-layer/v1",
  "clock_type"    -> "euclidean_tau",
  "grid_size"     -> 365,
  "letter_modulus"-> 26,
  "staff_modulus" -> 7,
  "pitch_modulus" -> 12,
  "mdl_budget_bits" -> 20,
  "rng_seed"      -> 20260802,
  "kernel_version"-> $Version,
  "precision"     -> 120
|>;
manifestHash = Hash[Normal@KeySort@manifest, "SHA256", "HexString"];
Print["canonical manifest sha256: ", manifestHash];
SeedRandom[manifest["rng_seed"]];

(* ---------------------------------------------------------------------------
   CELL 2 — Mnemonic operator algebra: mnemonics are ORBITS, not verbiage
   --------------------------------------------------------------------------- *)

(* Staff letters A..G as Z7; the diatonic-third step operator *)
staffLetters = Characters["ABCDEFG"];
toZ7[c_String]  := First@First@Position[staffLetters, c] - 1;
fromZ7[n_Integer] := staffLetters[[Mod[n, 7] + 1]];
T3[x_Integer] := Mod[x + 2, 7];   (* one diatonic third *)

orbit[seed_String, steps_Integer] :=
  fromZ7 /@ NestList[T3, toZ7[seed], steps - 1];

linesEGBDF = orbit["E", 5];
spacesFACE = orbit["F", 4];
cycleOfThirds = orbit["F", 8];

Print["orbit(E,5)  = ", StringJoin[linesEGBDF],  "  == EGBDF: ",
  StringJoin[linesEGBDF] === "EGBDF"];
Print["orbit(F,4)  = ", StringJoin[spacesFACE],  "  == FACE:  ",
  StringJoin[spacesFACE] === "FACE"];
Print["orbit(F,8)  = ", StringJoin[cycleOfThirds],
  "  (full cycle of thirds, F returns: ",
  First[cycleOfThirds] === Last[cycleOfThirds], ")"];

(* THEOREM CHECK: T3 generates Z7 (gcd(2,7)=1), so EVERY seed's orbit covers
   the staff; lines and spaces are the SAME operator with different seeds,
   and they interleave to the full staff. *)
Print["T3 generates Z7: ", Length[Union[NestList[T3, 0, 6]]] === 7];
Print["lines \[Union] spaces covers staff: ",
  Sort[Union[linesEGBDF, spacesFACE]] === Sort[staffLetters]];

(* Full-alphabet numeric map nu: A=1..Z=26 (pure numericals, no meaning) *)
nu[s_String] := (ToCharacterCode[ToUpperCase[s]] - 64);
Print["nu[ATMR]  = ", nu["ATMR"]];
Print["nu[ADSLR] = ", nu["ADSLR"]];
Print["nu[ANKARYODHAYVAWHAY] = ", nu["ANKARYODHAYVAWHAY"]];

(* Legacy circularity reproduced as arithmetic (AGENT011 finding): the
   'extraction fractions' are letter/365 rounded to 3 decimals, so
   int(365*f) approximately recovers the letter numbers — i.e., the target
   was baked into the positions. Computed, not asserted: *)
targetNums = nu["ATMRADSLR"];
legacyFracs = Round[N[#/365], 0.001] & /@ targetNums;
legacyPos = Floor[365 #] & /@ legacyFracs;
Print["target letter numbers: ", targetNums];
Print["legacy positions:      ", legacyPos, "  (matches: ",
  Count[MapThread[Equal, {legacyPos, targetNums}], True], "/9 — circular by",
  " construction either way; rounding costs a few exact hits)"];

(* ---------------------------------------------------------------------------
   CELL 3 — Aperture formalism: the f-stop ladder is EXACTLY 1 bit per stop
   --------------------------------------------------------------------------- *)

(* f-numbers N_k = sqrt(2)^k; admitted light ~ 1/N^2; per stop factor 1/2. *)
fNumbers = N[Sqrt[2]^Range[0, 9], 4];
bitsPerStop = FullSimplify[Log2[(Sqrt[2]^(k + 1))^2/(Sqrt[2]^k)^2]];
Print["f-number ladder: ", fNumbers];
Print["bits per stop (symbolic): ", bitsPerStop, "  == 1: ", bitsPerStop === 1];

(* MDL gate as aperture arithmetic (all exact, then numeric) *)
indexBits  = 9 Log2[365];   (* index tuple space *)
targetBits = 9 Log2[26];    (* target string content *)
Print["index space bits:  ", N[indexBits, 6]];
Print["target bits:       ", N[targetBits, 6]];
Print["collision stops (index -> target): ", N[indexBits - targetBits, 6]];
Print["rule aperture budget: ", manifest["mdl_budget_bits"],
  " bits = ", manifest["mdl_budget_bits"], " stops; budget < target content: ",
  manifest["mdl_budget_bits"] < N[targetBits]];

(* ---------------------------------------------------------------------------
   CELL 4 — pi-grid: carrier invertibility vs decoder collapse
                    (the typed 'Jacobian window')
   --------------------------------------------------------------------------- *)

(* Grid rule (framework, verified 2026-08-01): value *= pi; if > 10^6 then
   mod 1000; letter index = Floor[Abs[x]] mod 26. 120-digit precision. *)
piGrid[x0_, n_Integer, prec_Integer] := Module[{x = N[x0, prec], out = {}},
  Do[
    x = x Pi;
    If[x > 10^6, x = Mod[x, 1000]];
    AppendTo[out, x],
    {n}];
  out];

seedValue = Total[nu["ANKARYODHAYVAWHAY"]];  (* declared, target-independent *)
Print["seed value (sum nu of source phrase): ", seedValue];
carrier = piGrid[seedValue, manifest["grid_size"], manifest["precision"]];
letters = Mod[Floor[Abs[#]], 26] & /@ carrier;

(* CARRIER: locally distinguishable everywhere? (all pre-decoder values
   distinct => the carrier map step is invertible on its trajectory) *)
carrierInjective = (Length[Union[carrier]] === Length[carrier]);
Print["carrier values all distinct (locally invertible trajectory): ",
  carrierInjective];

(* DECODER: mod-26 collapse census *)
residueCounts = KeySort@Counts[letters];
Print["mod-26 residues hit: ", Length[residueCounts], "/26"];
Print["preimage sizes (min/mean/max): ",
  {Min[Values[residueCounts]], N[Mean[Values[residueCounts]], 4],
   Max[Values[residueCounts]]}];

(* The typed 'Jacobian window' statement (analogy, NOT a theorem about
   polynomial maps): the composite map is everywhere locally invertible at
   the carrier layer yet globally non-injective after the decoder — ALL
   information loss is in the declared decoder, none in the carrier. This is
   the structural echo of Pinchuk's real-Jacobian counterexample shape
   (local invertibility without global injectivity); the complex Keller
   conjecture remains open and is NOT invoked. *)
jacobianWindow = carrierInjective && Max[Values[residueCounts]] > 1;
Print["Jacobian-window split holds (invertible carrier + collapsing decoder): ",
  jacobianWindow];

(* ---------------------------------------------------------------------------
   CELL 5 — Coincidence ledger with pre-registered null models
   --------------------------------------------------------------------------- *)

(* (a) YHVH gematria: yod=10 he=5 vav=6 he=5 -> 26 = letter modulus. *)
yhvh = {10, 5, 6, 5};
Print["YHVH gematria total: ", Total[yhvh], " == letter modulus: ",
  Total[yhvh] === manifest["letter_modulus"]];

(* Null model: over ALL 22^4 standard-gematria 4-grams, what fraction sums
   to 26? (Exact enumeration; standard values of the 22 Hebrew letters.) *)
gematriaValues = {1,2,3,4,5,6,7,8,9,10,20,30,40,50,60,70,80,90,100,200,300,400};
tuples4 = Tuples[gematriaValues, 4];
pSum26 = N[Count[Total /@ tuples4, 26]/Length[tuples4], 6];
Print["P[random 4-gram sums to 26] = ", pSum26,
  "  (coincidence strength = ", N[-Log2[pSum26], 4], " bits)"];

(* (b) 365 vs pi: is 365 unusually well-approximated by k*pi? Continued-
   fraction check; record honestly. *)
best = MinimalBy[Table[{k, Abs[365 - k Pi] // N}, {k, 100, 130}], Last, 3];
Print["closest k*Pi to 365: ", best,
  "  (116 Pi = ", N[116 Pi, 8], "; residual ", N[Abs[365 - 116 Pi], 4],
  " — unremarkable; ledger only)"];

(* ---------------------------------------------------------------------------
   CELL 6 — 'Lipsync' battery: typed spectral->pitch correspondence (STUB)
   --------------------------------------------------------------------------- *)

(* Toy spectrum: Laplacian of the Z/9 cycle graph (exact eigenvalues
   2 - 2 Cos[2 Pi k/9]) — a stand-in; the real 729-sector spectrum import is
   queued (P2 of the Yang-Mills gap list). NO physics claim. *)
spectrum = Sort@Table[N[2 - 2 Cos[2 Pi k/9], 30], {k, 0, 8}];
gaps = Differences[spectrum];

(* Declared target-blind sonification decoder sigma: gap -> pitch class *)
sigma[g_List] := Mod[Floor[12 g/Max[g]], 12];
pitchSeries = sigma[gaps];
Print["spectrum (Z/9 Laplacian): ", spectrum];
Print["sigma(gaps) pitch classes: ", pitchSeries];

(* Controls: shuffled gaps; GOE-like random matrix gaps *)
shuffledPitch = sigma[RandomSample[gaps]];
goeMat = With[{a = RandomVariate[NormalDistribution[], {9, 9}]}, (a + Transpose[a])/2];
goeGaps = Differences[Sort[Eigenvalues[goeMat]]];
goePitch = sigma[goeGaps];

(* Correspondence statistic: interval multiset distance real-vs-controls *)
intervalDist[p_List] := Sort[Mod[Differences[p], 12]];
Print["interval profile real:      ", intervalDist[pitchSeries]];
Print["interval profile shuffled:  ", intervalDist[shuffledPitch]];
Print["interval profile GOE:       ", intervalDist[goePitch]];

(* Helixon gate demo on the correlator k(tau) = Sum exp(-lambda tau):
   Bernstein complete-monotonicity spot check (alternating derivative signs
   on a grid) + Gram PSD. Positive spectrum => must PASS by construction;
   this validates the gate wiring, not any mesh claim. *)
kTau[t_?NumericQ] := Total[Exp[-# t] & /@ spectrum];
taus = Range[1/10, 3, 1/10];
d1 = Differences[kTau /@ taus];
d2 = Differences[d1];
Print["Bernstein spot check (k decreasing, convex): ",
  AllTrue[d1, # < 0 &] && AllTrue[d2, # > 0 &]];
gram = Table[kTau[(taus[[i]] + taus[[j]])/2], {i, 8}, {j, 8}];
Print["Gram PSD (min eigenvalue >= -1*^-12): ",
  Min[Eigenvalues[N[gram]]] > -1*^-12];

Print["VERDICT: correspondence harness only; toy spectrum; no separation ",
  "claim, no physics claim. Real 729-sector spectrum import is queued."];

(* ---------------------------------------------------------------------------
   CELL 7 — Chat-notebook questions (persona-switched assistant; prompts, NOT
             code). Persona: adversarial research mathematician, symbolic-
             computation specialist, rejects numerology without null models.

   Q-A. Orbit-mnemonic theorem: state and prove the general form — for which
        (n, k, seed) does the orbit of x -> x + k mod n enumerate a mnemonic
        family, and what classifies the interleaving of two orbits (lines vs
        spaces) — via group actions in WL (FiniteGroupData, GroupOrbits)?
   Q-B. Jacobian window: exact current status of the real (Pinchuk) vs
        complex (Keller) Jacobian conjectures; is the invertible-carrier /
        collapsing-decoder split a legitimate formal analogy or misleading?
        What WL tools certify local invertibility of an interpolated carrier?
   Q-C. Lipsync made precise: is there a canonical construction mapping
        spectral measures / gap point-processes to pitch-class sequences such
        that correspondence becomes a well-posed statistical test (beyond the
        sigma decoder above)? Spectral rigidity vs musical meter?
   Q-D. Aperture = MDL: literature connecting 1-bit-per-stop ladders to
        preregistered description-length budgets (MDL, Solomonoff, Chaitin) —
        and the correct way to charge decoder bits vs rule bits.
   Q-E. Exotic symbolic methods: which WL foundations apply —
        FindEquationalProof for the orbit theorem, transfer-operator spectra
        (Ulam discretization) for the pi-grid carrier, p-adic or modular
        forms viewpoints on mod-26 collapse, groupoid composition for staff
        operators?
   Q-F. Falsifiers: what single computation, if it failed, would kill the
        mnemonic-formula layer entirely? Rank the three weakest joints.
   --------------------------------------------------------------------------- *)
