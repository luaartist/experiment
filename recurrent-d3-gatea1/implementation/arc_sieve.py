"""arc_sieve: controlled paired test — does reservoir ranking change candidate
order (intervention) and improve held-out outcomes (utility)?

Design (per external review, 2026-09-27):
    task + demonstrations
        -> FIXED candidate generator (deterministic, NO early exit, NO verification)
        -> candidate IDs and programs, cached once per task
        -> ranker:
             control:   existing enumeration order
             treatment: reservoir-derived scores (ties broken by original rank)
        -> SAME verifier, SAME per-arm verifier budget
        -> first verified solution or budget exhaustion

Both arms consume the IDENTICAL candidate set. If the two orders are the same,
that is a valid no-effect result, recorded as such.

Honesty constraints encoded here:
  * The ranker is fit ONLY on frozen train-family tasks; held-out tasks are
    scored from features alone (demonstration grids + program prefix). Verifier
    outcomes on held-out tasks never touch the ranker.
  * Features contain no verifier output: build_reservoir_trace drives on
    demonstration input/output grids (legitimate ARC task input) and the
    program prefix only.
  * Verifier results are cached per (task_id, candidate_id) so both arms measure
    ORDER quality over the same underlying facts; per-arm `verifier_calls`
    counts candidates walked in that arm's order until first exact match or
    budget exhaustion.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from itertools import product

import numpy as np

from arc_program_search import SearchConfig, _steps
from arc_ranker import RidgeRanker
from arc_reservoir_features import ReservoirConfig, _prefix_features, build_reservoir_trace, extract_lagged_states
from arc_task_schema import ArcTask, Program


def _candidate_id(program: Program) -> str:
    return hashlib.sha256(program.signature().encode()).hexdigest()[:16]


def enumerate_programs(config: SearchConfig | None = None) -> tuple[Program, ...]:
    """Deterministic enumeration, capped at config.max_nodes programs.

    Order is fixed: depth 0 (identity) first, then depth 1 in _steps order,
    then depth 2 lexicographically. Identical for both arms by construction.
    No verification, no early exit.
    """
    config = config or SearchConfig()
    pool = tuple(_steps(config))
    programs: list[Program] = []
    seen: set[str] = set()
    for depth in range(0, config.max_depth + 1):
        if len(programs) >= config.max_nodes:
            break
        for prefix in product(pool, repeat=depth):
            if len(programs) >= config.max_nodes:
                break
            program = Program(tuple(prefix), "search", 0)
            sig = program.signature()
            if sig in seen:
                continue
            seen.add(sig)
            programs.append(program)
    return tuple(programs)


# ---------------------------------------------------------------------------
# Verifier (cached; identical facts for both arms)
# ---------------------------------------------------------------------------

def verify_candidate(task: ArcTask, program: Program, cache: dict) -> bool:
    """Exact match on ALL train examples. Cached per (task_id, candidate_id)."""
    key = (task.task_id, _candidate_id(program))
    if key in cache:
        return cache[key]
    from arc_operators import _grid, apply_operator
    exact = True
    for ex in task.train_examples:
        try:
            value = ex.input_grid
            for step in program.steps:
                value = apply_operator(step, value)
            if _grid(value) != ex.output_grid:
                exact = False
                break
        except Exception:
            exact = False
            break
    cache[key] = exact
    return exact


# ---------------------------------------------------------------------------
# Features (no verifier leakage)
# ---------------------------------------------------------------------------

def candidate_features(task: ArcTask, program: Program, config: ReservoirConfig) -> np.ndarray:
    """Reservoir state after the demonstration sequence + program prefix.

    Uses demonstration input AND output grids (legitimate task input) and the
    program prefix. Contains no verifier outcome.
    """
    trace = build_reservoir_trace(task, program, config)
    lag = extract_lagged_states(trace)
    return np.concatenate([lag[-1].astype(np.float64), _prefix_features(program).astype(np.float64)])


# ---------------------------------------------------------------------------
# Ranker fitting (train families only)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class SieveConfig:
    search: SearchConfig = SearchConfig(max_depth=1, max_nodes=160)
    reservoir: ReservoirConfig = ReservoirConfig(reservoir_size=64, seed=7)
    verifier_budget: int = 40
    ridge: float = 1e-3


def fit_sieve_ranker(train_tasks, config: SieveConfig) -> tuple[RidgeRanker, dict]:
    """Fit the ridge ranker on frozen train-family tasks only."""
    cache: dict = {}
    features: list = []
    labels: list = []
    programs = enumerate_programs(config.search)
    for task in train_tasks:
        for program in programs:
            features.append(candidate_features(task, program, config.reservoir))
            labels.append(1.0 if verify_candidate(task, program, cache) else 0.0)
    x = np.stack(features)
    y = np.asarray(labels, dtype=np.float64)
    ranker = RidgeRanker.fit(x, y, ridge=config.ridge)
    info = {
        "train_tasks": [t.task_id for t in train_tasks],
        "train_families": sorted({str(t.metadata.get("family_id", "unknown")) for t in train_tasks}),
        "candidate_pool_size": len(programs),
        "feature_dim": int(x.shape[1]),
        "positives": int(y.sum()),
        "negatives": int(len(y) - y.sum()),
    }
    return ranker, info


# ---------------------------------------------------------------------------
# Paired arms
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ArmResult:
    arm: str
    order: tuple
    solved: bool
    first_correct_rank: int | None
    verifier_calls: int
    budget_exhausted: bool


def _run_arm(task: ArcTask, programs: tuple, order: tuple, budget: int, cache: dict) -> ArmResult:
    solved = False
    first_correct_rank = None
    calls = 0
    for arm_rank, idx in enumerate(order):
        if calls >= budget:
            break
        calls += 1
        if verify_candidate(task, programs[idx], cache):
            solved = True
            first_correct_rank = arm_rank + 1  # 1-based within the arm
            break
    return ArmResult(
        arm="",
        order=tuple(order),
        solved=solved,
        first_correct_rank=first_correct_rank,
        verifier_calls=calls,
        budget_exhausted=(calls >= budget and not solved),
    )


@dataclass(frozen=True)
class CandidateRecord:
    candidate_id: str
    signature: str
    original_rank: int
    control_rank: int
    treatment_rank: int
    ranker_score: float
    exact_match: bool


@dataclass(frozen=True)
class PairedResult:
    task_id: str
    family_id: str
    candidate_pool_size: int
    order_changed: bool
    first_divergence_rank: int | None
    control: ArmResult
    treatment: ArmResult
    candidates: tuple = field(default_factory=tuple)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["control"]["order"] = list(self.control.order)
        d["treatment"]["order"] = list(self.treatment.order)
        d["candidates"] = [asdict(c) for c in self.candidates]
        return d


def treatment_order(scores: np.ndarray) -> tuple:
    """Descending ranker score; ties broken by original index (stable)."""
    return tuple(int(i) for i in np.argsort(-scores, kind="stable"))


def paired_run(task: ArcTask, programs: tuple, ranker: RidgeRanker,
               config: SieveConfig, cache: dict) -> PairedResult:
    """Control (enumeration order) vs treatment (reservoir order), IDENTICAL
    candidate set, IDENTICAL verifier budget."""
    if not programs:
        raise ValueError("empty candidate pool")
    control_order = tuple(range(len(programs)))
    scores = np.stack([candidate_features(task, p, config.reservoir) for p in programs])
    ranker_scores = ranker.score(scores)
    t_order = treatment_order(ranker_scores)

    c = _run_arm(task, programs, control_order, config.verifier_budget, cache)
    control = ArmResult("control", c.order, c.solved, c.first_correct_rank, c.verifier_calls, c.budget_exhausted)
    t = _run_arm(task, programs, t_order, config.verifier_budget, cache)
    treatment = ArmResult("treatment", t.order, t.solved, t.first_correct_rank, t.verifier_calls, t.budget_exhausted)

    order_changed = t_order != control_order
    first_div = None
    if order_changed:
        for pos, (c_idx, t_idx) in enumerate(zip(control_order, t_order)):
            if c_idx != t_idx:
                first_div = pos + 1
                break

    t_rank_of = {idx: r for r, idx in enumerate(t_order, start=1)}
    records = []
    for orig_rank, program in enumerate(programs, start=1):
        records.append(CandidateRecord(
            candidate_id=_candidate_id(program),
            signature=program.signature(),
            original_rank=orig_rank,
            control_rank=orig_rank,
            treatment_rank=t_rank_of[orig_rank - 1],
            ranker_score=float(ranker_scores[orig_rank - 1]),
            exact_match=verify_candidate(task, program, cache),
        ))

    return PairedResult(
        task_id=task.task_id,
        family_id=str(task.metadata.get("family_id", "unknown")),
        candidate_pool_size=len(programs),
        order_changed=order_changed,
        first_divergence_rank=first_div,
        control=control,
        treatment=treatment,
        candidates=tuple(records),
    )


def write_paired_results(results, path) -> None:
    from pathlib import Path
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema": "arc_sieve_paired_v1",
        "results": [r.to_dict() for r in results],
    }
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")

