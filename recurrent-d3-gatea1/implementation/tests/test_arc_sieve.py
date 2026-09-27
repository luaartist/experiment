"""Acceptance tests for the arc_sieve paired experiment.

The review's two-part acceptance test:
  1. Intervention: on at least some frozen tasks, the reservoir changes
     candidate order WITHOUT changing the candidate set.
  2. Utility: that order is measured against held-out outcomes (measured in the
     paired run, not here).

Encoded here as hard invariants:
  * both arms receive the IDENTICAL candidate IDs (same pool, same set);
  * both arms receive the IDENTICAL verifier budget and never exceed it;
  * the generator is deterministic with no early exit (no verification inside);
  * tie-breaking is deterministic (equal scores -> original order);
  * features carry no verifier outcome (deterministic, verifier-independent).
"""
import json
import unittest
from pathlib import Path

import numpy as np

from arc_sieve import (SieveConfig, candidate_features, enumerate_programs,
                       fit_sieve_ranker, paired_run, treatment_order)
from arc_sieve_paired_run import build_split_tasks, recolor_task
from arc_task_schema import ArcTask, TaskExample, validate_grid


class GeneratorTests(unittest.TestCase):
    def test_generator_deterministic_no_verification(self):
        a = enumerate_programs(SieveConfig().search)
        b = enumerate_programs(SieveConfig().search)
        self.assertEqual([p.signature() for p in a], [p.signature() for p in b])
        self.assertGreater(len(a), 1)  # pool is task-independent: no early exit
        self.assertTrue(all(p.source == "search" for p in a))

    def test_pool_size_respects_budget(self):
        pool = enumerate_programs(SieveConfig().search)
        self.assertLessEqual(len(pool), SieveConfig().search.max_nodes)


class PairedArmTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        split = json.loads(Path("SIEVE_FROZEN_SPLIT.json").read_text(encoding="utf-8"))
        cls.tasks = build_split_tasks(split)
        cls.cfg = SieveConfig()
        cls.ranker, cls.fit_info = fit_sieve_ranker(cls.tasks["train"], cls.cfg)
        cls.programs = enumerate_programs(cls.cfg.search)

    def test_both_arms_identical_candidate_ids(self):
        task = self.tasks["heldout_in_family"][0]
        res = paired_run(task, self.programs, self.ranker, self.cfg, {})
        ctrl_ids = [self.programs[i].signature() for i in res.control.order]
        treat_ids = [self.programs[i].signature() for i in res.treatment.order]
        self.assertEqual(sorted(ctrl_ids), sorted(treat_ids))   # identical SET
        self.assertEqual(len(ctrl_ids), len(set(ctrl_ids)))      # no duplicates
        self.assertEqual(res.candidate_pool_size, len(self.programs))
        # per-candidate records cover the full pool exactly once in both ranks
        self.assertEqual(sorted(c.candidate_id for c in res.candidates),
                         sorted({c.candidate_id for c in res.candidates}))
        for c in res.candidates:
            self.assertTrue(1 <= c.control_rank <= len(self.programs))
            self.assertTrue(1 <= c.treatment_rank <= len(self.programs))

    def test_both_arms_identical_verifier_budget(self):
        cache = {}
        for task in self.tasks["heldout_in_family"] + self.tasks["heldout_out_family"]:
            res = paired_run(task, self.programs, self.ranker, self.cfg, cache)
            self.assertLessEqual(res.control.verifier_calls, self.cfg.verifier_budget)
            self.assertLessEqual(res.treatment.verifier_calls, self.cfg.verifier_budget)
            if res.control.solved:
                self.assertEqual(res.control.first_correct_rank, res.control.verifier_calls)
            if res.treatment.solved:
                self.assertEqual(res.treatment.first_correct_rank, res.treatment.verifier_calls)

    def test_intervention_recorded(self):
        task = self.tasks["heldout_in_family"][0]
        res = paired_run(task, self.programs, self.ranker, self.cfg, {})
        self.assertEqual(res.order_changed, res.treatment.order != res.control.order)
        if res.order_changed:
            self.assertIsNotNone(res.first_divergence_rank)

    def test_tie_break_preserves_original_order(self):
        self.assertEqual(treatment_order(np.zeros(8)), tuple(range(8)))
        self.assertEqual(treatment_order(np.asarray([0.5, 0.9, 0.5, 0.1])), (1, 0, 2, 3))


class FeatureHygieneTests(unittest.TestCase):
    def test_features_deterministic_and_verifier_independent(self):
        task = recolor_task("hygiene", 1, 2)
        cfg = SieveConfig()
        programs = enumerate_programs(cfg.search)
        p_win = next(p for p in programs if p.signature() == "recolor([1,2])")
        p_lose = next(p for p in programs if p.signature() == "rotate90([])")
        f1 = candidate_features(task, p_win, cfg.reservoir)
        f2 = candidate_features(task, p_win, cfg.reservoir)
        self.assertTrue(np.array_equal(f1, f2))  # deterministic
        self.assertTrue(np.all(np.isfinite(f1)))
        other = recolor_task("hygiene2", 3, 4)
        f3 = candidate_features(other, p_win, cfg.reservoir)
        self.assertFalse(np.array_equal(f1, f3))  # task-sensitive
        f_lose = candidate_features(task, p_lose, cfg.reservoir)
        self.assertEqual(f1.shape, f_lose.shape)
        self.assertFalse(np.array_equal(f1, f_lose))


if __name__ == "__main__":
    unittest.main()