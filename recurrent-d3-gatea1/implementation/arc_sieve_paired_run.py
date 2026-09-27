"""Paired sieve runner: consumes SIEVE_FROZEN_SPLIT.json (frozen BEFORE fit).

Usage:
    python3 arc_sieve_paired_run.py --split SIEVE_FROZEN_SPLIT.json \
        --out sieve_results/paired_results.json

Flow:
  1. Build train tasks from frozen train families; fit ranker on them ONLY.
  2. Build held-out tasks (in-family compositions + out-family rules).
  3. For every task (train diagnostics + held-out evaluation), run BOTH arms on
     the IDENTICAL candidate pool under the IDENTICAL verifier budget.
  4. Write full per-candidate records; print the frozen-metric summary.

Local synthetic evidence ONLY — not competition evidence.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from arc_sieve import SieveConfig, enumerate_programs, fit_sieve_ranker, paired_run, write_paired_results
from arc_task_schema import ArcTask, TaskExample, validate_grid


def _task(task_id: str, family: str, pairs: list) -> ArcTask:
    train = tuple(TaskExample(validate_grid(i), validate_grid(o), f"e{k}") for k, (i, o) in enumerate(pairs))
    test = (validate_grid(pairs[0][0]),)
    return ArcTask(task_id, train, test, {"family_id": family})


def recolor_task(tid: str, a: int, b: int) -> ArcTask:
    return _task(tid, "recolor", [
        ([[a, a], [a, a]], [[b, b], [b, b]]),
        ([[a, 0], [0, a]], [[b, 0], [0, b]]),
    ])


def rot90_task(tid: str, grid: list, out: list) -> ArcTask:
    return _task(tid, "rotate90", [(grid, out)])


def reflect_task(tid: str, grid: list, out: list) -> ArcTask:
    return _task(tid, "reflect_vertical", [(grid, out)])


def translate_task(tid: str, dy: int, dx: int) -> ArcTask:
    base = [[1, 0, 0], [0, 0, 0], [0, 0, 0]]
    moved = [[0] * 3 for _ in range(3)]
    moved[dy][dx] = 1
    return _task(tid, "translate", [(base, moved)])


def build_split_tasks(split: dict) -> dict:
    train = [
        recolor_task("recolor-1-2", 1, 2),
        recolor_task("recolor-3-4", 3, 4),
        rot90_task("rot90-a", [[1, 2], [3, 4]], [[3, 1], [4, 2]]),
        reflect_task("refl-a", [[1, 2], [3, 4]], [[2, 1], [4, 3]]),
    ]
    heldout_in = [
        recolor_task("recolor-7-8", 7, 8),
        rot90_task("rot90-b", [[5, 6], [7, 8]], [[7, 5], [8, 6]]),
    ]
    heldout_out = [
        translate_task("translate-01", 0, 1),
        translate_task("translate-11", 1, 1),
    ]
    declared_train = {t for ids in split["train_families"].values() for t in ids}
    declared_in = {t for ids in split["heldout_in_family"].values() for t in ids}
    declared_out = {t for ids in split["heldout_out_family"].values() for t in ids}
    assert {t.task_id for t in train} == declared_train, "train task IDs drifted from frozen split"
    assert {t.task_id for t in heldout_in} == declared_in, "held-out in-family IDs drifted"
    assert {t.task_id for t in heldout_out} == declared_out, "held-out out-family IDs drifted"
    assert not (declared_train & (declared_in | declared_out)), "train/held-out overlap"
    return {"train": train, "heldout_in_family": heldout_in, "heldout_out_family": heldout_out}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", default="SIEVE_FROZEN_SPLIT.json")
    parser.add_argument("--out", default="sieve_results/paired_results.json")
    args = parser.parse_args()

    split = json.loads(Path(args.split).read_text(encoding="utf-8"))
    tasks = build_split_tasks(split)
    cfg = SieveConfig(verifier_budget=split["budgets"]["verifier_budget_per_arm"])

    # 1. Fit ranker on frozen train families ONLY.
    ranker, fit_info = fit_sieve_ranker(tasks["train"], cfg)

    programs = enumerate_programs(cfg.search)
    pool_ids = {p.signature() for p in programs}

    cache: dict = {}
    results = []
    rows = []
    for group, group_tasks in (("train_diag_in_sample", tasks["train"]),
                               ("heldout_in_family", tasks["heldout_in_family"]),
                               ("heldout_out_family", tasks["heldout_out_family"])):
        for task in group_tasks:
            res = paired_run(task, programs, ranker, cfg, cache)
            # Both arms MUST see the identical candidate pool.
            ctrl_ids = {programs[i].signature() for i in res.control.order}
            treat_ids = {programs[i].signature() for i in res.treatment.order}
            assert ctrl_ids == pool_ids and treat_ids == pool_ids, "candidate pool diverged between arms"
            assert res.control.verifier_calls <= cfg.verifier_budget
            assert res.treatment.verifier_calls <= cfg.verifier_budget
            results.append(res)
            rows.append({
                "group": group,
                "task_id": res.task_id,
                "family": res.family_id,
                "order_changed": res.order_changed,
                "control_solved": res.control.solved,
                "control_first_correct": res.control.first_correct_rank,
                "control_calls": res.control.verifier_calls,
                "treatment_solved": res.treatment.solved,
                "treatment_first_correct": res.treatment.first_correct_rank,
                "treatment_calls": res.treatment.verifier_calls,
            })

    out_path = Path(args.out)
    write_paired_results(results, out_path)
    summary = {
        "split_sha256": hashlib.sha256(Path(args.split).read_bytes()).hexdigest(),
        "fit_info": fit_info,
        "candidate_pool_size": len(programs),
        "verifier_budget": cfg.verifier_budget,
        "rows": rows,
    }
    summary_path = out_path.parent / "paired_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, sort_keys=True), encoding="utf-8")

    print(f"candidate pool: {len(programs)} programs (identical for both arms)")
    print(f"ranker fit on: {fit_info['train_tasks']} ({fit_info['positives']} pos / {fit_info['negatives']} neg)")
    for r in rows:
        c = f"{r['control_solved']}@{r['control_first_correct']}/{r['control_calls']}"
        t = f"{r['treatment_solved']}@{r['treatment_first_correct']}/{r['treatment_calls']}"
        print(f"{r['group']:22} {r['task_id']:14} ordchg={str(r['order_changed']):5} ctrl={c:>13} treat={t:>13}")
    print("wrote:", out_path, "and", summary_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())