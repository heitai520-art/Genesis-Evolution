import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ge_optimizer import optimize


def observations(tags):
    return [(f"synthetic-viewer-{index}", tag, 1) for index, tag in enumerate(tags)]


class OptimizerTests(unittest.TestCase):
    def test_minimum_replay_and_input_privacy(self):
        rows = observations(["boundary"] * 6)
        original = rows.copy()
        result = optimize(rows, [], 1)
        self.assertEqual(result["decision"], "eligible")
        self.assertEqual(result["candidate"], ["boundary"])
        self.assertEqual(result["trials"], 1)
        self.assertEqual(result["training"]["delta"], 4)
        self.assertEqual(result["holdout"]["delta"], 2)
        self.assertEqual(result, optimize(rows, [], 1))
        self.assertEqual(rows, original)
        self.assertNotIn("synthetic-viewer", json.dumps(result))

    def test_insufficient_viewers_and_repeated_viewer(self):
        rows = observations(["boundary"] * 5)
        for events in ([], rows, rows * 20):
            result = optimize(events, [], 24)
            self.assertEqual(result["decision"], "insufficient")
            self.assertEqual(result["trials"], 0)
        rows = observations(["privacy", "boundary", "restore", "replay", "privacy", "privacy"])
        rows.insert(1, rows[0])
        self.assertEqual(optimize(rows, [], 24)["decision"], "keep_active")

    def test_no_future_leakage_or_second_choice(self):
        rows = observations(["privacy", "privacy", "replay", "replay", "privacy", "replay"])
        self.assertEqual(optimize(rows, [], 24)["decision"], "eligible")
        rows.append((rows[0][0], "privacy", 0))
        result = optimize(rows, [], 24)
        self.assertEqual(result["decision"], "keep_active")
        self.assertEqual(result["returning_failures"], 1)
        self.assertEqual(result["training"]["n"], 4)
        self.assertEqual(result["holdout"]["n"], 2)
        self.assertEqual(result["candidate"], ["privacy", "replay"])
        rows[5] = (rows[5][0], "replay", 0)
        blocked = optimize(rows, [], 24)
        self.assertEqual(blocked["decision"], "keep_active")
        self.assertEqual(blocked["candidate"], result["candidate"])
        self.assertEqual(blocked["training"], result["training"])
        self.assertEqual(blocked["holdout"]["regressions"], 1)

    def test_positive_delta_cannot_hide_new_failure(self):
        rows = observations(["restore"] * 9)
        rows[-1] = (rows[-1][0], "restore", 0)
        result = optimize(rows, [], 24)
        self.assertEqual(result["holdout"]["delta"], 1)
        self.assertEqual(result["decision"], "keep_active")
        rows[0] = (rows[0][0], "restore", 0)
        self.assertEqual(optimize(rows, [], 24)["candidate"], [])

    def test_active_comparison_budget_and_negative_feedback(self):
        rows = observations(["restore", "compat", "restore", "compat", "restore", "compat"])
        self.assertEqual(optimize(rows, [], 1)["trials"], 1)
        self.assertEqual(optimize(rows, ["compat", "restore"], 24)["decision"], "keep_active")
        self.assertEqual(optimize(rows, ["compat"], 24)["candidate"], ["compat", "restore"])
        losses = [(v, "replay", 0) for v, _, _ in rows]
        result = optimize(losses, ["replay"], 24)
        self.assertEqual(result["decision"], "eligible")
        self.assertEqual(result["candidate"], [])
        self.assertEqual(result["holdout"]["active_score"], -2)

    def test_invalid_inputs(self):
        for args in (([], [], 0), ([], [], 25), ([], [], True), ([], ["unknown"], 1),
                     ([], ["boundary", "boundary"], 2), ([("v", "privacy", 2)], [], 2),
                     ([("v", "secret", 1)], [], 1), ([("", "privacy", 1)], [], 1)):
            with self.assertRaises(ValueError):
                optimize(*args)
