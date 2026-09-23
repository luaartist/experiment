#!/usr/bin/env python3
"""
C1-v2 three-way compare -- floor / baseline / profile, gate on qutrit.

Usage: python3 c1v2_compare.py [null_csv baseline_csv profile_csv]
Defaults: the three newest *_batch25/aggregates.csv. The orchestrator
(tmp/c1v2_run_all.sh) launches arms strictly sequentially (null, reservoir,
reservoir_profile), so chronological order of the batch dirs IS arm order;
the default relies on that and verifies it: the profile dir must contain
profile_provenance.json (written only by --agent reservoir_profile).

Gate (frozen, C1_V2_PREREGISTRATION.md): PASS iff
mean(qutrit_total_reward | profile, 25 games) > mean(qutrit_total_reward |
baseline, 25 games), strict. The null column is the behavioral floor of the
methods table and never enters the gate.

Fairness checks enforced before any number is believed: identical 25-game
sets across all three arms, zero errors anywhere, and identical
steps_budget per game across arms (same flags -> same budget -> the only
difference between arms is the action policy).

Secondary: escape_count gated only via Wilcoxon signed-rank p < 0.05
(scipy). Everything else descriptive; mean_agency_surprise's direction stays
uninterpreted (anomaly A2, open).

Output: artifacts/c1v2_compare_<stamp>.json and a printed verdict.
"""
import csv
import json
import os
import sys
from collections import Counter
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
ART = os.path.join(HERE, "artifacts")
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
TRIALS = os.path.join(REPO, "brain_integration_trials")

PRIMARY = "qutrit_total_reward"
SECONDARY = ["win_levels", "levels_completed", "escape_count",
             "success_proxy", "actions_taken", "orphan_count",
             "sieve_count", "errors"]
ARMS = ("null", "baseline", "profile")


def load(path):
    with open(path) as fh:
        return list(csv.DictReader(fh))


def default_paths():
    dirs = sorted(d for d in os.listdir(TRIALS) if d.endswith("_batch25"))
    if len(dirs) < 3:
        sys.exit("need >=3 batch dirs under %s, got %d" % (TRIALS, len(dirs)))
    newest = dirs[-3:]
    paths = [os.path.join(TRIALS, d, "aggregates.csv") for d in newest]
    prov = os.path.join(TRIALS, newest[2], "profile_provenance.json")
    if not os.path.exists(prov):
        sys.exit("ordering guard failed: %s lacks profile_provenance.json — "
                 "newest dir is not the profile arm; pass paths explicitly"
                 % newest[2])
    print("arm order by chronology (orchestrator runs 1->2->3):")
    for arm, d in zip(ARMS, newest):
        print("  %-9s %s" % (arm, d))
    return paths


def fnum(row, col):
    try:
        return float(row.get(col, "") or 0.0)
    except ValueError:
        return None


def fsum(rows, col):
    tot = 0.0
    for r in rows:
        v = fnum(r, col)
        if v is None:
            return None
        tot += v
    return tot


def main():
    if len(sys.argv) == 4:
        paths = sys.argv[1:]
    elif len(sys.argv) == 1:
        paths = default_paths()
    else:
        sys.exit("usage: c1v2_compare.py [null_csv baseline_csv profile_csv]")

    data = {a: load(p) for a, p in zip(ARMS, paths)}
    n = {a: len(data[a]) for a in ARMS}

    # --- fairness checks ---------------------------------------------------
    sets = {a: sorted(r["game"] for r in data[a]) for a in ARMS}
    same_set = sets["null"] == sets["baseline"] == sets["profile"]
    errs = {a: fsum(data[a], "errors") for a in ARMS}
    zero_err = all(v == 0.0 for v in errs.values())

    budget_by_arm = {a: {r["game"]: r.get("steps_budget", "")
                         for r in data[a]} for a in ARMS}
    same_budget = budget_by_arm["null"] == budget_by_arm["baseline"] \
        == budget_by_arm["profile"]

    if PRIMARY not in data["baseline"][0] or PRIMARY not in data["profile"][0]:
        sys.exit("FAIL: primary column %r missing" % PRIMARY)
    if not (same_set and zero_err and same_budget):
        print("FAIRNESS FAILED: game_set=%s zero_errors=%s same_budget=%s"
              % (same_set, zero_err, same_budget))
        sys.exit(2)

    # --- totals per arm ----------------------------------------------------
    shared = [PRIMARY] + [c for c in SECONDARY
                          if all(c in data[a][0] for a in ARMS)]
    totals = {c: {a: fsum(data[a], c) for a in ARMS} for c in shared}
    for c in totals.values():
        c["delta_profile_baseline"] = c["profile"] - c["baseline"]
        c["delta_null_baseline"] = c["null"] - c["baseline"]

    means = {a: totals[PRIMARY][a] / n[a] for a in ARMS}
    gate_delta = means["profile"] - means["baseline"]
    verdict = "PASS" if gate_delta > 0 else "FAIL"

    # --- per-game primary --------------------------------------------------
    by = {a: {r["game"]: fnum(r, PRIMARY) for r in data[a]} for a in ARMS}
    per_game = []
    for g in sets["profile"]:
        dp = by["profile"][g] - by["baseline"][g]
        per_game.append({"game": g, "null": by["null"][g],
                         "baseline": by["baseline"][g],
                         "profile": by["profile"][g], "delta_profile": dp})

    # --- secondary gate: escape_count, Wilcoxon signed-rank ---------------
    wilcoxon = None
    if "escape_count" in shared:
        try:
            from scipy import stats as _st
            eb = [fnum(r, "escape_count") for r in data["baseline"]]
            ep = [fnum(r, "escape_count") for r in data["profile"]]
            diffs = [p - b for p, b in zip(ep, eb)]
            if any(d != 0 for d in diffs):
                w = _st.wilcoxon(ep, eb, alternative="greater")
                wilcoxon = {"statistic": float(w.statistic),
                            "p_value": float(w.pvalue),
                            "gate_pass": bool(w.pvalue < 0.05)}
            else:
                wilcoxon = {"statistic": 0.0, "p_value": 1.0,
                            "gate_pass": False, "note": "all diffs zero"}
        except Exception as exc:  # noqa: BLE001
            wilcoxon = {"error": str(exc)}

    states = {a: dict(Counter(r.get("final_state", "?")
                              for r in data[a])) for a in ARMS}
    full_budget = {a: sum(1 for r in data[a]
                          if r.get("steps_budget")
                          and int(r["actions_taken"]) >= int(r["steps_budget"]))
                   for a in ARMS}
    levels = {a: totals.get("levels_completed", {}).get(a) for a in ARMS}

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%SZ")
    rep = {
        "stamp": stamp, "gate": "C1-v2", "primary": PRIMARY,
        "csvs": dict(zip(ARMS, paths)), "n_games": n,
        "identical_game_set": same_set, "zero_errors": zero_err,
        "identical_step_budgets": same_budget,
        "means": means, "gate_delta": gate_delta, "verdict": verdict,
        "totals": totals, "escape_wilcoxon": wilcoxon,
        "levels_completed": levels, "final_state": states,
        "games_at_full_budget": full_budget,
        "per_game_primary": per_game,
        "notes": [
            "null never enters the gate (methods-table floor column)",
            "levels_completed floored at 0 in every arm incl. v1; env-side "
            "WIN/GAME_OVER termination ends runs before budget is spent "
            "(loop break in arc_reservoir_agent.run_game)",
            "anomaly A2 (surprise direction) open and uninterpreted",
        ],
    }
    os.makedirs(ART, exist_ok=True)
    out = os.path.join(ART, "c1v2_compare_%s.json" % stamp)
    with open(out, "w") as fh:
        json.dump(rep, fh, indent=2, default=float)

    print("\nFAIRNESS: set=%s zero_err=%s same_budget=%s"
          % (same_set, zero_err, same_budget))
    for a in ARMS:
        print("  %-9s mean(%s)=%8.4f  sum=%10.3f  levels=%s  "
              "full_budget_games=%d  states=%s"
              % (a, PRIMARY, means[a], totals[PRIMARY][a], levels[a],
                 full_budget[a], states[a]))
    if wilcoxon:
        print("  escape_count Wilcoxon (profile>baseline): %s" % wilcoxon)
    print("\nC1-v2 GATE: %s  (mean profile - baseline = %+.4f, strict > 0)"
          % (verdict, gate_delta))
    print("wrote %s" % out)
    sys.exit(0 if verdict == "PASS" else 1)


if __name__ == "__main__":
    main()
