# VLIW Stagger Analysis — Composed-Arm Recovery Hazard (checklist 11.10)
Date: 2026-09-20 · Inputs: 11.5 stress results (stress_long_horizon_20260920T124926Z),
R.3b contraction theory, vessel-production VLIW framework terminology
(Prologue/VLIW_OPTIMIZATION, Prologue/vliw_submission_1314 — staggered stores,
pipelined stores, critical-path analysis).

## 1. Input measurements (all seeded, 16/16 Gate A.1 PASS, zero breaches)

| Arm / Cell | \|p\| | Predicted recovery | Measured | Stagger contribution |
|---|---|---|---|---|
| epoch2_brain baseline | 0.7725 | ln(.25)/ln(.7725) = 5.4 | 5–6 | fast |
| epoch2_brain edge | 0.9200 | **16.6** | **17** | critical-path candidate |
| tph baseline | ~0.79 | ~6.4 | 8–9 | fast |
| tph edge | **implied 0.9554** | — | **30–31** | **bottleneck** |

Theory validation: epoch2_brain edge measured 17 vs predicted 16.6 — the
transient decay rate confirms the same spectral radius the boundary formula
used (two orthogonal axes: asymptotic bound + time-domain recovery).
tph edge's implied pole 0.25^(1/30) = 0.9554 exceeds its nominal |p|=0.92 —
tph's effective memory decay is slower than its carry pole (backbone
contribution; consistent with 11.8(a)'s >p² excess).

## 2. The hazard: misaligned recovery states in a composed readout

If the binaural readout composes arms (e.g., epoch2_brain left + tph right,
or any projection/averaging over arm states):
- A perturbation at step k recovers on epoch2_brain edge by k+17, but tph
  edge is still >25% deviated until k+31.
- During the k+17 .. k+31 window the two arms are in DIFFERENT recovery
  stages. A combined readout produces a mixed signal — neither fully
  perturbed nor fully recovered. This is a data hazard in VLIW terms:
  a consumer instruction reading operands whose producers completed at
  different times (RAW hazard across unsynchronized slots).

## 3. Required stagger parameters (the 11.10 output)

- **STAGGER_WINDOW = 31 steps** (max measured recovery across all composed
  routes). Any pipeline that can route through tph edge must budget 31 steps
  of recovery latency before treating arm states as converged.
- **HOLD_SIGNAL = max_recovery − min_recovery = 31 − 5 = 26 steps**: when any
  composed arm is perturbed, the readout must either (a) hold the
  combination for 26 extra steps (synchronized-recovery design), or (b)
  explicitly document tolerance to mixed-recovery operands (no-hold design
  with the mixed-signal budget below).
- **Critical path**: tph edge recovery (30–31 steps) — matches the
  critical_path_analyzer role in the vessel-production VLIW work: the
  slowest producer sets the schedule; faster arms idle or prefetch.

## 4. Mixed-signal budget (empirical, from 11.5 separation traces)

Separation during recovery windows (perturbed runs, window [k, k+recovery]):
- tph edge: steady ~0.123–0.295, trough **0.158** (H=100) / 0.279 (H=1000).
- epoch2_brain edge: steady ~0.0003–0.0004, trough 0.00102.
- epoch2_brain separation is ~100x smaller than tph's at the same cells:
  the arms have different separation magnitudes IN ADDITION to different
  recovery times. A composed readout must normalize per-arm separation
  scales or route epoch2_brain as the memory backbone and tph as the
  separation channel.

## 5. 11.8(c) separation floor — empirical anchor

The task floor must be anchored at the TROUGH during the worst-case recovery
window, not steady state: **floor_candidate = 0.158** (tph edge, 31-step
recovery, H=100 run — the minimum instantaneous separation observed while
Gate A.1 held). The readout must discriminate at or above this floor during
perturbation recovery. Final floor value pending task-side confirmation
(11.8(c)); this is the anchor.

## 6. Gate criteria for the 11.6 interface (what 11.10 adds)

The binaural interface design MUST state, before wiring:
(a) which arms are composed and their recovery rows from the table above;
(b) synchronized-recovery (HOLD=26) vs mixed-tolerance design, with the
    mixed-signal budget from §4 if the latter;
(c) per-arm separation normalization if arms with different separation
    magnitudes are combined (§4);
(d) the stagger window (31) as a hard latency budget in the readout contract.

## 7. Alignment with the vessel-production VLIW framework

Terminology and structure deliberately mirror the production framework:
- staggered stores / pipelined stores (perf_takehome_1327_staggered_stores.py,
  ARCHITECTURAL_REVIEW_PIPELINED_STORES.md) → staggered arm scheduling.
- critical_path_analyzer.py → tph edge recovery as the critical path.
- SoftwareSystemModel (Lean 4 project) → where T1's recovery-decay lemma
  (11.12) will be formalized; the 17 ≈ ln(.25)/ln(.92) validation is exactly
  the lemma's empirical anchor.
- IPFS-hash_locker (infrastructure) → unrelated to this analysis; the 11.9.3
  deferred design target.

## Verdict
The composed-arm binaural readout is FEASIBLE with an explicit stagger
contract: STAGGER_WINDOW=31, HOLD=26 (or documented mixed-tolerance), trough
floor 0.158, per-arm separation normalization. Without the contract, the
mixed-recovery hazard is unbounded — the 11.6 gate requires this document.
