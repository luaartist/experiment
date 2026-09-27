import json
import tempfile
import unittest
from pathlib import Path

from arc_baselines import color_map, crop_bbox, run_baselines
from arc_exact_eval import exact_grid_match, score_predictions
from arc_task_loader import load_task_file, load_split, task_manifest_hash
from arc_task_schema import Program, ProgramStep, validate_grid


class ArcPhase1Tests(unittest.TestCase):
    def setUp(self):
        self.task_data = {
            "train": [{"input": [[1, 1], [0, 0]], "output": [[2, 2], [0, 0]]}],
            "test": [{"input": [[1, 1], [0, 0]]}],
        }

    def write_task(self, root, split="train", name="task.json"):
        path = Path(root) / split / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.task_data))
        return path

    def test_grid_validation(self):
        self.assertEqual(validate_grid([[1, 2], [3, 4]]), ((1, 2), (3, 4)))
        with self.assertRaises(ValueError):
            validate_grid([[1, 2], [3]])
        with self.assertRaises(ValueError):
            validate_grid([[1.0, 2], [3, 4]])

    def test_loader_rejects_test_output_leakage(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "task.json"
            path.write_text(json.dumps({"train": self.task_data["train"], "test": [{"input": [[1]], "output": [[1]]}]}))
            with self.assertRaisesRegex(ValueError, "test leakage"):
                load_task_file(path)

    def test_loader_and_manifest(self):
        with tempfile.TemporaryDirectory() as root:
            self.write_task(root)
            tasks = load_split(root, "train")
            self.assertEqual(len(tasks), 1)
            self.assertEqual(len(task_manifest_hash(tasks)), 64)

    def test_exact_match_and_baselines(self):
        self.assertTrue(exact_grid_match([[1, 2]], [[1, 2]]))
        self.assertFalse(exact_grid_match([[1, 2]], [[1, 3]]))
        task = load_task_file_from_dict(self.task_data)
        predictions = run_baselines(task, ("identity", "color_map", "crop"))
        self.assertEqual(score_predictions(predictions)["total_predictions"], 3)

    def test_crop(self):
        self.assertEqual(crop_bbox(((0, 0, 0), (0, 1, 0), (0, 0, 0))), ((1,),))


def load_task_file_from_dict(data):
    from arc_task_schema import ArcTask, TaskExample
    return ArcTask(
        task_id="fixture",
        train_examples=(TaskExample(validate_grid(data["train"][0]["input"]), validate_grid(data["train"][0]["output"]), "train-0"),),
        test_inputs=(validate_grid(data["test"][0]["input"]),),
        metadata={},
    )


if __name__ == "__main__":
    unittest.main()
