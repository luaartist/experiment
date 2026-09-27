import unittest

from arc_program_search import SearchConfig, search_symbolic
from arc_task_schema import ArcTask, TaskExample, validate_grid


class ArcSearchTests(unittest.TestCase):
    def task(self, output):
        return ArcTask(
            "rotate-task",
            (TaskExample(validate_grid([[1, 2], [3, 4]]), validate_grid(output), "train-0"),),
            (validate_grid([[1, 2], [3, 4]]),),
            {},
        )

    def test_empty_program_is_logged(self):
        report = search_symbolic(self.task([[1, 2], [3, 4]]), SearchConfig(max_depth=0, max_nodes=4))
        self.assertTrue(report.solved)
        self.assertEqual(report.nodes, 1)

    def test_rotation_search(self):
        report = search_symbolic(self.task([[3, 1], [4, 2]]), SearchConfig(max_depth=1, max_nodes=64))
        self.assertTrue(report.solved)
        self.assertIn("rotate90", [s.operator for c in report.candidates if c.train_exact_match for s in c.program.steps])

    def test_budget_is_explicit(self):
        report = search_symbolic(self.task([[9, 9], [9, 9]]), SearchConfig(max_depth=2, max_nodes=2))
        self.assertFalse(report.solved)
        self.assertTrue(report.budget_exhausted)
        self.assertEqual(report.nodes, 2)


if __name__ == "__main__":
    unittest.main()
