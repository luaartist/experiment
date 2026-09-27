# Vendored prototype provenance

Vendored on 2026-09-25 into `quant_core/vendor/quant_prototypes/` so the app
core is portable (Modal and Kaggle offline cannot read external project paths).

**Source (quoted verbatim):**
`/home/ai-conceptions/workspace/MuonAnomalyStudy/quantum_research/00_Quantom_Prototypes/`

| File | sha256 |
|---|---|
| `base_quantum_core.py` | `08dff6e00fdf778f835805298933bb2393a0a2be7bf27a1d13eaf0ff61276649` |
| `quantum_bridge_prototype.py` | `a1ef510ef452484ed414e370ecf95ff3bc7af7164c2e99c31a81ab39fa3913d6` |
| `quantum_security_prototype.py` | `49644a9975df619d2d412e977ae89c58bf92d0ccad847e391efbec2137e7dc65` |
| `secure_error_correction_prototype.py` | `326505d23cb627163f206b9dd567806f4236a473cd73b868e88159a97d35e748` |
| `sqlquantum_prototype.py` | `af0d8649b3c7068bd398d6ed1f26ac3a513c97baffd607463e80d76a04b894ff` |
| `tesseract_prototype.py` | `97b1dd586b740628b366ebf960e2b62129f4d9373df88bedacca9851463067f3` |

Notes:

- Copies are unmodified. The set was checked for numpy-2-unsafe aliases
  (`np.float_`, `np.int_`, `np.NaN`, …): **none found** (grep clean), so the
  modules run under numpy 2.x as well as 1.26.
- Not vendored: `test_prototypes.py` — inspection showed it is a copy of
  CPython's ctypes pointer tests, **not** a prototype harness, so it is not
  evidence of anything. `quantum_security_prototype.py` **is** vendored because
  `secure_error_correction_prototype.py` imports it.
- The original directory name contains the historical typo "00_Quantom_Prototypes";
  kept verbatim in this provenance record per NAMING_POLICY.md.
- Claim level: these are `existing_standalone` prototypes. Vendoring is not
  validation; the smoke run measures only plumbing behaviour (round-trip error,
  syndrome determinism, byte counts, coordinates), never "quantum advantage".

## Third vendoring batch (2026-09-25, TPH merger probe)

Verbatim copies — nothing was rewritten, renamed, or adapted. md5-verified
identical to the originals at copy time.

| File | md5 |
|---|---|
| `tph_surgery/folder_surgery.py` | `95683f0f38a06bf84623eb8b5f831168` |
| `tph_surgery/vliw_5d_router.py` | `e1b1500b971eb44d3c592f90a0583136` |

Source (quoted verbatim):
`vessel-production/Prologue/05_Scripts/governance_tokens/iter_006/`

These are the exact modules the 156-clone Ray run uses
(`qubit_clone_ray_cluster.py` imports `extract_vliw_priorities_via_svd` from
`folder_surgery` and `BundleAware5DRouter` from `vliw_5d_router`; the Modal app
`quimb-ray-virtualized-test` in `modal_quimb_ray_test.py` runs that cluster
against the TPH_1667 volume). The Ray/Quimb orchestration layer itself was
deliberately NOT vendored: it stays in iter_006 untouched, and the merger probe
(`quant_core.tph_probe`) calls only the two verbatim functions above.


## Second vendoring batch (2026-09-25, plumbing bond)

| File | sha256 |
|---|---|
| `elite_forest/evolved_challenge1_forest_2187forests.py` | `35a0c83992f2bd23f5b4741eff28400f84158b613cd2c6cde206fdfdd6f0e355` |
| `plank_mesh/plank_mesh_core.py` | `aa96bb3ec508121d9ed49e379b8e352be4b971aa907c04541293bd4ad5294468` |
| `plank_mesh/plank_mesh_models.py` | `f8cec8b42626a46128742dd8f5140179cd6f50a92bb037cc137cbd92a33c9896` |

Sources (quoted verbatim):

- `elite_forest/…` ← `/home/ai-conceptions/workspace/validation_direct/00_MUTAGEN_GANK_CHALLENGE_1/evolved_challenge1_forest_2187forests.py`
  — the Mutagen-gank export: 2,187-forest EEG run culled to **22 elite trees**
  as pure Python `if/else` (`elite_tree_000` … `elite_tree_021`), numpy only,
  no import-time side effects (verified statically: no module-level calls).
- `plank_mesh/…` ← `/home/ai-conceptions/workspace/vessel-production/backend/internal/cloud/plank_mesh_core.py`
  and `plank_mesh_models.py` — the DynamicFlux 3×27×27 (2,187-cell) state
  transitions plus `QuantumMeshGateProjection` / `GateTensorSpec`.
  These import `torch` at module level, so `vendor/plank_mesh/__init__.py`
  does **not** import them eagerly; consumers import them lazily.

Claims: copies are unmodified. `plank_mesh_models.quantum_mesh_gate_projection`
explicitly carries `authoritative_full_inference: False` in its own manifest —
it drives the mesh, it is not full model inference, and vendoring does not
change that. Test reference: `vessel-production/tests/test_plank_mesh_core.py`
(tests exist upstream; running them is a Modal step, not a local one).

