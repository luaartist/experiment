(* ::Package:: *)

(* ============================================================================
   CLOUD_NOTEBOOK_SEED_MESH.wl  —  v2 (hardened production seed)
   Quantum Mesh 4D Lattice: plaquette-closure falsifier battery.

   Research attribution: Wallace Lebrun (luaartist).
   Repo: luaartist/quantum4d-foundations  ->  wolfram/CLOUD_NOTEBOOK_SEED_MESH.wl

   v2 changes (from Wolfram Notebook Assistant review, 2026-08-02, recorded in
   wolfram/plan/CHAT_FEEDBACK_2026-08-02.md):
     1. Manifest is a symbolic Association FIRST, JSON second (export via
        ExportString[..., "JSON"]; re-import only via "RawJSON"). Never paste a
        raw JSON string into a code cell.
     2. Edge-message schema validation (validateEdgeMessages) runs BEFORE any
        residual computation; returns Failure instead of half-running.
     3. Missing-edge existence checks for the rectangular lattice.
     4. AbsoluteTiming + MemoryInUse snapshots around page processing.
     5. Resume support: pages whose JSON + .sha256 already exist are skipped.
     6. Failure ledger: failures exported as newline-delimited JSON; a bad page
        never poisons the full run.
     7. Per-page outputs individually hashed (SHA-256) for the run manifest.

   GUARDRAILS (quantum-mesh-4d-lattice skill):
     - Typed structures, not physics: this is a "spacetime-like scaffold under
       test", never spacetime. Non-commutativity is a finding, not a failure.
     - BitNet b1.58 edge alphabet is TERNARY {-1,0,+1}. Any binary readout is a
       declared projection with stated information loss.
     - The synthetic loader below is a STUB. A 4D-coherence claim requires real
       exported mesh-slice messages AND separation from all three controls.
   ============================================================================ *)

(* ---------------------------------------------------------------------------
   CELL 1 — Run manifest (Association first; JSON is a derived artifact)
   --------------------------------------------------------------------------- *)

manifest = <|
  "run_id"          -> "mesh-seed-0002",
  "schema"          -> "quantum-mesh-4d-lattice/v1",
  "clock_type"      -> "euclidean_tau",          (* non-nullable *)
  "theta_dial"      -> 0.25,                     (* dial: DOF parameter, from safetensors header in real runs *)
  "lattice"         -> <|"nx" -> 5, "ny" -> 5|>,
  "edge_alphabet"   -> "ternary",                (* {-1,0,+1}; b1.58 native *)
  "projection"      -> "none",                   (* none | sign | nonzero_mask *)
  "generator_basis" -> "su3_gell_mann",
  "message_length"  -> 8,
  "rng_seed"        -> 20260802,
  "slice"           -> <|"x" -> {0, 4}, "y" -> {0, 4}|>,
  "pages"           -> Range[0, 3],              (* mesh page indices for this run *)
  "output_dir"      -> "mesh_run_out",
  "source"          -> "synthetic-placeholder (swap loadEdgeMessagesFromSlice for exported BitNet head outputs)"
|>;

requiredKeys = {"run_id", "clock_type", "theta_dial", "edge_alphabet",
  "projection", "message_length", "rng_seed", "lattice", "pages", "output_dir"};

checkManifest[m_Association] := Module[{missing},
  missing = Select[requiredKeys, ! KeyExistsQ[m, #] || m[#] === Null &];
  If[missing =!= {},
    Failure["InvalidManifest",
      <|"MessageTemplate" -> "Manifest is missing non-nullable fields.",
        "Missing" -> missing|>],
    m]
];

manifest = checkManifest[manifest];
If[FailureQ[manifest], Print[manifest]; Abort[]];

(* JSON is derived from the association, never the other way around. *)
manifestJSON = ExportString[manifest, "JSON", "Compact" -> False];
manifestHash = Hash[manifestJSON, "SHA256", "HexString"];
Print["manifest sha256: ", manifestHash];

{nx, ny}  = Lookup[manifest["lattice"], {"nx", "ny"}];
thetaDial = manifest["theta_dial"];
msgLen    = manifest["message_length"];
SeedRandom[manifest["rng_seed"]];

(* ---------------------------------------------------------------------------
   CELL 2 — Edge-message schema validation (v2 hardening #2, #3)
   --------------------------------------------------------------------------- *)

validateEdgeMessages[msgs_Association, nxv_Integer, nyv_Integer, len_Integer] :=
 Module[{badKeys, badVals, expected, missing},
  badKeys = Select[Keys[msgs], ! MatchQ[#, {_Integer, _Integer, "x" | "y"}] &];
  If[badKeys =!= {},
    Return@Failure["InvalidEdgeKeys",
      <|"MessageTemplate" -> "Edge message keys have invalid form.",
        "BadKeys" -> badKeys|>]];
  badVals = Select[Values[msgs],
    ! (VectorQ[#, IntegerQ] && Length[#] == len &&
       SubsetQ[{-1, 0, 1}, Union[#]]) &];
  If[badVals =!= {},
    Return@Failure["InvalidEdgeValues",
      <|"MessageTemplate" -> "Edge message values are not ternary vectors of declared length.",
        "BadCount" -> Length[badVals]|>]];
  (* missing-edge check for the rectangular lattice *)
  expected = Join[
    Flatten[Table[{i, j, "x"}, {i, 0, nxv - 2}, {j, 0, nyv - 1}], 1],
    Flatten[Table[{i, j, "y"}, {i, 0, nxv - 1}, {j, 0, nyv - 2}], 1]];
  missing = Complement[expected, Keys[msgs]];
  If[missing =!= {},
    Return@Failure["MissingEdges",
      <|"MessageTemplate" -> "Required lattice edges are absent.",
        "MissingCount" -> Length[missing], "Sample" -> Take[missing, UpTo[5]]|>]];
  msgs
 ];

(* ---------------------------------------------------------------------------
   CELL 3 — Lattice, edge maps, plaquette residuals
   --------------------------------------------------------------------------- *)

(* Gell-Mann basis: ternary message m ∈ {-1,0,+1}^8 -> L = MatrixExp[I θ Σ m_k λ_k] *)
gellMann = {
  {{0, 1, 0}, {1, 0, 0}, {0, 0, 0}},
  {{0, -I, 0}, {I, 0, 0}, {0, 0, 0}},
  {{1, 0, 0}, {0, -1, 0}, {0, 0, 0}},
  {{0, 0, 1}, {0, 0, 0}, {1, 0, 0}},
  {{0, 0, -I}, {0, 0, 0}, {I, 0, 0}},
  {{0, 0, 0}, {0, 0, 1}, {0, 1, 0}},
  {{0, 0, 0}, {0, 0, -I}, {0, I, 0}},
  {{1, 0, 0}, {0, 1, 0}, {0, 0, -2}}/Sqrt[3]
};

edgeMap[msg_List, theta_?NumericQ] :=
  MatrixExp[I theta N[Total[MapThread[#1 #2 &, {msg, gellMann}]]]];

(* STUB (clearly marked): replace with a streamed loader over exported
   safetensors mesh-slice pages producing real BitNet head outputs. *)
loadEdgeMessagesFromSlice[nxv_Integer, nyv_Integer, len_Integer] := Association@Join[
  Flatten[Table[{i, j, "x"} -> RandomInteger[{-1, 1}, len],
    {i, 0, nxv - 2}, {j, 0, nyv - 1}], 1],
  Flatten[Table[{i, j, "y"} -> RandomInteger[{-1, 1}, len],
    {i, 0, nxv - 1}, {j, 0, nyv - 2}], 1]
];

plaquetteResiduals[msgs_Association, theta_?NumericQ, nxv_Integer, nyv_Integer] :=
 Module[{lx, ly, lx2, ly2, p},
  Flatten@Table[
    lx  = edgeMap[msgs[{i, j, "x"}], theta];
    ly  = edgeMap[msgs[{i + 1, j, "y"}], theta];
    lx2 = edgeMap[msgs[{i, j + 1, "x"}], theta];
    ly2 = edgeMap[msgs[{i, j, "y"}], theta];
    p = lx . ly . Inverse[lx2] . Inverse[ly2];
    Norm[p - IdentityMatrix[3], "Frobenius"],
    {i, 0, nxv - 2}, {j, 0, nyv - 2}]
 ];

(* ---------------------------------------------------------------------------
   CELL 4 — Per-page processing: timing, resume, failure ledger, hashing
             (v2 hardening #4, #5, #6, #7)
   --------------------------------------------------------------------------- *)

outputPageDir = FileNameJoin[{$HomeDirectory, manifest["output_dir"]}];
If[! DirectoryQ[outputPageDir], CreateDirectory[outputPageDir]];
failureLedgerFile = FileNameJoin[{outputPageDir, "failures.ndjson"}];

logFailure[rec_Association] := Module[{s},
  s = ExportString[rec, "JSON", "Compact" -> True];
  If[FileExistsQ[failureLedgerFile],
    WriteString[failureLedgerFile, s <> "\n"],
    Export[failureLedgerFile, s <> "\n", "Text"]]
];

processPage[pageIndex_Integer] := Module[
  {pageFile, hashFile, msgs, val, res, timing, mem0, mem1, rec, json},
  pageFile = FileNameJoin[{outputPageDir,
    StringTemplate["page-``.json"][IntegerString[pageIndex, 10, 4]]}];
  hashFile = pageFile <> ".sha256";
  (* resume-friendly skipping *)
  If[FileExistsQ[pageFile] && FileExistsQ[hashFile],
    Return[<|"page_index" -> pageIndex, "page_file" -> pageFile,
      "status" -> "skipped_existing"|>]];
  mem0 = MemoryInUse[];
  {timing, res} = AbsoluteTiming[Catch[
    msgs = loadEdgeMessagesFromSlice[nx, ny, msgLen];
    val = validateEdgeMessages[msgs, nx, ny, msgLen];
    If[FailureQ[val], Throw[val]];
    plaquetteResiduals[val, thetaDial, nx, ny]]];
  mem1 = MemoryInUse[];
  If[FailureQ[res],
    logFailure[<|"page_index" -> pageIndex, "failure" -> res[[1]],
      "detail" -> ToString[res[[2]], InputForm], "time_s" -> timing|>];
    Return[<|"page_index" -> pageIndex, "status" -> "failed",
      "failure" -> res[[1]]|>]];
  rec = <|
    "page_index" -> pageIndex,
    "run_id" -> manifest["run_id"],
    "manifest_sha256" -> manifestHash,
    "n_residuals" -> Length[res],
    "residual_mean" -> Mean[res],
    "residual_max" -> Max[res],
    "residuals" -> res,
    "time_s" -> timing,
    "memory_delta_bytes" -> mem1 - mem0
  |>;
  json = ExportString[rec, "JSON", "Compact" -> False];
  Export[pageFile, json, "Text"];
  Export[hashFile, Hash[json, "SHA256", "HexString"], "Text"];
  <|"page_index" -> pageIndex, "page_file" -> pageFile, "status" -> "ok",
    "sha256" -> Hash[json, "SHA256", "HexString"], "time_s" -> timing|>
];

pageResults = processPage /@ manifest["pages"];
Dataset[pageResults]

(* ---------------------------------------------------------------------------
   CELL 5 — Control battery + separation statistics
   --------------------------------------------------------------------------- *)

realMsgs = validateEdgeMessages[loadEdgeMessagesFromSlice[nx, ny, msgLen], nx, ny, msgLen];
If[FailureQ[realMsgs], Print[realMsgs]; Abort[]];
realResiduals = plaquetteResiduals[realMsgs, thetaDial, nx, ny];

(* Control 1: shuffled edge assignment (keys fixed, values permuted).
   NOTE (Assistant bug-catch): build via AssociationThread over fixed key list;
   Map over an association would silently keep key->value pairings. *)
shuffledMsgs = AssociationThread[Keys[realMsgs], RandomSample[Values[realMsgs]]];
shuffledResiduals = plaquetteResiduals[shuffledMsgs, thetaDial, nx, ny];

(* Control 2: fresh random ternary heads *)
randomMsgs = validateEdgeMessages[loadEdgeMessagesFromSlice[nx, ny, msgLen], nx, ny, msgLen];
randomResiduals = plaquetteResiduals[randomMsgs, thetaDial, nx, ny];

(* Control 3: permuted clocks (orientation flips: message sign inversion on a
   random edge subset ~ reversing traversal for this exponential map) *)
permutedMsgs = Association@KeyValueMap[
  #1 -> If[RandomReal[] < 0.5, -#2, #2] &, realMsgs];
permutedResiduals = plaquetteResiduals[permutedMsgs, thetaDial, nx, ny];

conditions = <|
  "real" -> realResiduals,
  "shuffled_edges" -> shuffledResiduals,
  "random_heads" -> randomResiduals,
  "permuted_clocks" -> permutedResiduals
|>;

summary = Dataset@KeyValueMap[
  <|"condition" -> #1, "n" -> Length[#2], "mean" -> Mean[#2],
    "median" -> Median[#2], "max" -> Max[#2],
    "stddev" -> StandardDeviation[#2]|> &, conditions];
summary

ksTable = Association@Map[
  # -> KolmogorovSmirnovTest[conditions["real"], conditions[#]] &,
  {"shuffled_edges", "random_heads", "permuted_clocks"}];
Print["KS p-values (real vs control): ", ksTable];

Histogram[Values[conditions], Automatic,
  ChartLegends -> Keys[conditions],
  AxesLabel -> {"plaquette residual (Frobenius)", "count"}]

(* ---------------------------------------------------------------------------
   CELL 6 — Results record: hashed JSON for the manifest ledger
   --------------------------------------------------------------------------- *)

resultsRecord = <|
  "run_id" -> manifest["run_id"],
  "manifest_sha256" -> manifestHash,
  "summary" -> Normal[summary],
  "ks_pvalues" -> ksTable,
  "timestamp" -> DateString["ISODateTime"],
  "pages" -> pageResults,
  "verdict" -> "harness demonstration only; synthetic stub loader, no separation claim"
|>;
resultsJSON = ExportString[resultsRecord, "JSON", "Compact" -> False];
resultsHash = Hash[resultsJSON, "SHA256", "HexString"];
Export[FileNameJoin[{outputPageDir, "results-" <> manifest["run_id"] <> ".json"}],
  resultsJSON, "Text"];
Print["results sha256: ", resultsHash];

(* ---------------------------------------------------------------------------
   CELL 7 — Notebook Assistant questions (paste into the CHAT notebook, as
             chat prompts — NOT as code cells; see CHAT_FEEDBACK_2026-08-02.md)
   ---------------------------------------------------------------------------

   Q-A. Hostile re-derivation: derive the plaquette residual statistic
        independently from the SU(3) exponential-map construction above; flag
        any step where the Frobenius norm choice changes the ordering of
        conditions.
   Q-B. Does the ternary edge alphabet {-1,0,+1}^8 under this exponential map
        admit a group or groupoid structure, and what does its closure (or
        failure of closure) imply for composing edge messages?
   Q-C. Prior art: transfer-operator / Koopman spectral methods applied to
        quantized neural-network heads; anything resembling eigenvalue-gap
        forensics across head surgery?
   Q-D. What additional side-conditions should the τ-series gate (Bernstein
        complete monotonicity + Gram PSD) impose before any mesh-trajectory
        correlator is quoted?
   Q-E. Scaling: how to stream plaquette batteries over a 49 GB safetensors
        mesh without loading it — header-indexed slice lookup, page iterator,
        ternary quantizer, resume/skip, per-page timing + error ledger?
   --------------------------------------------------------------------------- *)
