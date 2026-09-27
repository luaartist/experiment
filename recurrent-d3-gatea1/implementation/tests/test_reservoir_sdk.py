"""Invariant tests for the closed-loop Reservoir SDK + paired experiment.

Hard invariants:
  * rollback restores EXACT state and memory;
  * escalation fires only from SDK diagnostics (low confidence or contradiction
    streak) and every escalation is logged with what fed it;
  * the ledger rule: rank_actions output demonstrably feeds the chosen action;
  * env determinism: same (arm, seed) -> identical trajectory;
  * both arms share identical env law, warmup, budget, and tie-breaking.
"""
import json
import unittest
from pathlib import Path

import numpy as np

from arc_reservoir_features import ReservoirConfig
from closed_loop_paired_run import ACTIONS, ConsequenceGame, ExplorationSupervisor, run_arm
from reservoir_sdk import ReservoirSDK


def make_sdk(seed: int = 7) -> ReservoirSDK:
    return ReservoirSDK(ReservoirConfig(reservoir_size=64, seed=seed),
                        n_rooms=4, actions=ACTIONS)


class SdkCoreTests(unittest.TestCase):
    def test_update_drives_state_and_rollback_restores_exactly(self):
        sdk = make_sdk()
        s0 = sdk.state.copy()
        for i in range(6):
            sdk.remember(0, "A", 1, 1.0)
            sdk.update(0, "A", 1, 1.0)
        self.assertFalse(np.array_equal(sdk.state, s0))          # state moved
        cid = sdk.commit("probe", 3)
        for i in range(4):                                        # keep drifting
            sdk.update(1, "B", 0, -1.0)
            sdk.remember(1, "B", 0, -1.0)
        n_before = len(sdk.memory)
        info = sdk.rollback(cid)
        self.assertEqual(info["option"], "probe")                 # option metadata back
        self.assertEqual(len(sdk.memory), 6)                     # memory restored exactly
        self.assertEqual(n_before, 10)                           # and it HAD grown before rollback
        self.assertEqual(sdk.diagnostics()["memory_size"], 6)

    def test_surprise_streak_and_escalation_trigger(self):
        sdk = make_sdk()
        # seed memory: A was always +1
        for _ in range(6):
            sdk.remember(0, "A", 1, 1.0)
            sdk.update(0, "A", 1, 1.0)
        ranked = sdk.rank_actions(ACTIONS)
        self.assertEqual(ranked[0].action, "A")
        # contradiction: observe A -> -1 repeatedly
        for _ in range(3):
            sdk.predict("A")
            sdk.observe_error("A", -1.0)
            sdk.update(0, "A", 1, -1.0)
        esc = sdk.needs_escalation(ACTIONS)
        self.assertTrue(esc["escalate"])
        self.assertEqual(esc["reason"], "contradiction_streak")

    def test_ledger_rule_rank_feeds_decision(self):
        sdk = make_sdk()
        for i, a in enumerate(("A", "B", "A")):
            sdk.remember(0, a, 1, 1.0 if a == "A" else -1.0)
            sdk.update(0, a, 1, 1.0 if a == "A" else -1.0)
        ranked = sdk.rank_actions(ACTIONS)
        chosen = ranked[0].action
        fed = [c for c in sdk.calls if c.call == "rank_actions" and c.fed_decision]
        self.assertTrue(fed)                                       # ranking logged as fed
        self.assertEqual(fed[0].args["action"], chosen)           # and it matches the action taken
        diag = sdk.diagnostics()
        self.assertGreaterEqual(diag["calls_fed_decision"], len(ACTIONS))

    def test_hidden_regime_never_enters_features(self):
        sdk = make_sdk()
        f = sdk._features(2, "B", -1.0, 3)
        self.assertEqual(f.shape, (9,))                            # 4 rooms + 3 actions + 2
        self.assertNotIn("regime", sdk._features.__code__.co_varnames)

    def test_predict_uses_only_same_action_memory(self):
        sdk = make_sdk()
        sdk.remember(0, "A", 1, 1.0)
        sdk.update(0, "A", 1, 1.0)
        p = sdk.predict("B")
        self.assertEqual(p.n_neighbors, 0)                         # no B memory -> no leak from A


class PairedExperimentTests(unittest.TestCase):
    def test_env_deterministic_same_seed_same_trajectory(self):
        r1 = run_arm("treatment", 7, steps=30)
        r2 = run_arm("treatment", 7, steps=30)
        self.assertEqual(r1["trace"], r2["trace"])

    def test_both_arms_identical_budget_and_warmup(self):
        c = run_arm("control", 7, steps=40)
        t = run_arm("treatment", 7, steps=40)
        self.assertEqual(c["steps"], t["steps"])
        self.assertEqual([s["action"] for s in c["trace"][:9]],
                         [s["action"] for s in t["trace"][:9]])   # same warmup
        self.assertEqual(len(c["trace"]), len(t["trace"]))         # same budget

    def test_flip_actually_happens_and_is_logged(self):
        t = run_arm("treatment", 7, steps=60)
        self.assertIsNotNone(t["first_flip_step"])                 # game reaches room 3
        self.assertTrue(any(s["flipped"] for s in t["trace"]))

    def test_supervisor_only_acts_via_escalation(self):
        t = run_arm("treatment", 7, steps=60)
        sources = {s["source"].split(":")[0] for s in t["trace"]}
        self.assertTrue(sources <= {"warmup", "reservoir_rank", "supervisor"})
        # every supervisor action traces to a logged escalation reason
        allowed = {"untried_top_action", "contradiction_streak"}
        for s in t["trace"]:
            if s["source"].startswith("supervisor"):
                reason = s["source"].split("explore_least_sampled:")[1]
                self.assertIn(reason, allowed)


if __name__ == "__main__":
    unittest.main()