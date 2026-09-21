(* ::Package:: *)

(* CLOUD_NOTEBOOK_SEED.wl — paste into a Wolfram Cloud notebook (wolframcloud.com).
   Purpose: let the Wolfram Notebook Assistant AI do computational diligence on the
   ATMR/quantum4d claims, working cases as COURSEWORK — leaving comments and leads
   for Wallace Lebrun to tie together, per 4D_Repetitive_Notes.md §5-6.
   Council 2026-08-01 (Fable §4.2 T01/T04 / Sol §Q4.5 adversary protocol).

   HOW TO USE: paste each section into its own cell. After running Sections 1-4,
   open Notebook Assistant and ask it the questions in Section 5, one at a time.
   Ask it to insert its findings as text cells BETWEEN the code cells. *)

(* ============ SECTION 1 — the pi-grid, SpecID v1 ============ *)
letters = ToCharacterCode[ToUpperCase[StringDelete["ANKAR YOD HAY VAW HAY", " "]]] - 64;
buildGrid[ls_List, p_Integer] := Module[{vals = {}, cur, iters, piP = N[Pi, p], n = Length[ls]},
  Do[cur = N[ls[[i]], p];
     iters = Quotient[365, n] + If[i - 1 < Mod[365, n], 1, 0];
     Do[cur = cur*piP; AppendTo[vals, cur];
        If[cur > 10^6, cur = Mod[cur, 1000]], {iters}], {i, n}];
  Take[vals, 365]];
residues[p_] := IntegerPart[Mod[Abs[#], 26]] + 1 & /@ buildGrid[letters, p];
r120 = residues[120];

(* ============ SECTION 2 — the two verdicts ============ *)
spell[idx0_List] := StringJoin[FromCharacterCode[64 + #] & /@ r120[[idx0 + 1]]];
witnessResult = spell[{110, 3, 17, 15, 110, 0, 24, 25, 15}]   (* expect ATMRADSLR *)
legacyResult  = spell[{1, 20, 13, 17, 1, 4, 12, 18, 17}]      (* expect JEVMJUXCM — AGENT011 refuted *)
stability     = residues[30] === r120                           (* expect True *)
coverage      = Length[Union[r120]]                             (* expect 26 *)

(* ============ SECTION 3 — constants provenance (the 26.8 ppm lesson) ============ *)
tauPDG = 2.1969811*^-6;                       (* PDG 2024 / MuLan *)
tauWolfram = QuantityMagnitude[UnitConvert[ParticleData["Muon", "Lifetime"], "Seconds"]];
fPDG = 26/tauPDG; fWolf = 26/tauWolfram;
{fPDG, fWolf, fPDG - fWolf, (fPDG - fWolf)/fPDG*10^6 (* ppm *)}

(* ============ SECTION 4 — the tau-series gate (Bernstein/PSD) on a toy case ============ *)
corrCM = Table[2.0 Exp[-0.3 t] + 0.5 Exp[-1.1 t], {t, 0, 20}];       (* completely monotone *)
corrBad = Table[Exp[-0.3 t] Cos[2 t], {t, 0, 20}];                    (* oscillatory: must be REFUSED *)
cmTest[c_List, kmax_: 4] := AllTrue[Range[0, kmax],
   Function[k, AllTrue[(-1)^k Differences[c, k], # >= -10^-12 &]]];
psdTest[c_List] := Module[{m = Floor[Length[c]/2], h},
   h = HankelMatrix[c[[;; m]], c[[m ;; 2 m - 1]]];
   AllTrue[Eigenvalues[(h + Transpose[h])/2], # >= -10^-10 &]];
{cmTest[corrCM], psdTest[corrCM], cmTest[corrBad], psdTest[corrBad]}  (* expect True,True,False,_ *)

(* ============ SECTION 5 — QUESTIONS FOR NOTEBOOK ASSISTANT (paste one at a time) ============ *)
(* Q-A. "Acting as a hostile reproducibility reviewer: re-derive Sections 1-2 independently.
        Is any step ambiguous enough that a different reading changes the residues?
        Leave your findings as a text cell." *)
(* Q-B. "Propose THREE target-independent extraction rules over a 365-cell grid, each
        describable in under ~20 bits (e.g. arithmetic progressions, digit-of-pi indexed,
        calendar 360/365 offsets). Compute what each yields on the residues in this
        notebook. Do NOT tune toward any target string. Leave results as coursework
        comments for me to evaluate against the pre-commitment protocol." *)
(* Q-C. "Given the 26.8 ppm two-source muon-lifetime gap in Section 3: which other
        curated constants in ParticleData relevant to a 4D lattice program (W/Z widths,
        pion masses, hyperfine 1420.405751768 MHz) have known curation lags vs PDG?
        Tabulate with sources." *)
(* Q-D. "The 4D program (4D_Repetitive_Notes.md): music as the Euclidean-tau carrier.
        Take Section 4's gates as given. Sketch, as coursework with comments (not full
        implementation), a NEW calculation method: a transfer operator T on a discrete
        event-lattice (onset, duration, pitch) whose spectrum yields a gap — i.e. a
        candidate 'new method of calculation on the spaces' that actually compiles in WL.
        Mark every step PROVEN / COMPUTABLE / SPECULATIVE." *)
(* Q-E. "Search your knowledge for prior art connecting symbolic-music lattices to
        transfer-matrix spectra or Koopman operators; list leads with citations for me
        to follow." *)
