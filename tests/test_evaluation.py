"""Exercise the fixed-policy evaluator without any live session or browser."""
from contextlib import closing
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "learning"))
import evolution as ev
import training
import holdout


class EvalTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        shutil.copytree(ROOT / "library", self.root / "library")
        self.datasets = {
            "training": {"bug": list(training._pagination()), "review": list(training._defaults())},
            "holdout": {"bug": list(holdout._pages()), "review": list(holdout._defaults())},
        }
        self.enterContext(patch.object(ev, "observe", side_effect=self.datasets.__getitem__))
        self.enterContext(patch.object(ev, "sources", return_value={"fixture": "fixed"}))
        self.skills = ["bug", "review"]

    def change(self, db, action, version=None):
        role = "tester" if action == "verify" else "lead"
        with db:
            return ev.change(db, self.root, action, self.skills, version, dict(role=role, thread=role))

    def test_damaged_guide_blocks_baseline(self):
        (self.root / "library" / "bug.md").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "base changed"):
            ev.evaluate(self.root, self.skills)

    def test_readonly_comparison_and_equal_policy(self):
        report = ev.evaluate(self.root, self.skills)
        self.assertEqual(report["bug"]["decision"], "eligible")
        self.assertEqual(report["bug"]["holdout"]["errors_removed"], 2)
        self.assertFalse(ev.dbpath(self.root).exists())
        with closing(ev.open_db(self.root)) as db:
            self.change(db, "extract")
            self.change(db, "verify", 2)
            self.change(db, "promote", 2)
            equal = ev.evaluate(self.root, self.skills)["bug"]
            self.assertEqual(equal["decision"], "keep_active")
            self.assertEqual(equal["training"]["errors_removed"], 0)
            self.assertEqual(equal["active"], 2)
            self.change(db, "rollback")
            self.assertEqual(ev.active(self.root, "bug"), (1, None))

    def test_regression_after_verification_rolls_back_whole_batch(self):
        with closing(ev.open_db(self.root)) as db:
            self.change(db, "extract")
            self.change(db, "verify", 2)
            row = next(r for r in self.datasets["holdout"]["review"] if not r["expected"])
            row["checks"]["probe"] = True
            report = ev.evaluate(self.root, self.skills)["review"]
            self.assertEqual(report["holdout"]["regressions"], 1)
            self.assertEqual(report["decision"], "keep_active")
            with self.assertRaisesRegex(ValueError, "active preserved"):
                self.change(db, "promote", 2)
            self.assertEqual(db.execute("SELECT count(*) FROM events WHERE kind='promote'").fetchone()[0], 0)
            for skill in self.skills:
                self.assertEqual(ev.active(self.root, skill), (1, None))

    def test_overlapping_and_relabeled_cases_rejected(self):
        row = self.datasets["holdout"]["bug"][0]
        old_id = row["id"]
        row["id"] = self.datasets["training"]["bug"][0]["id"]
        with self.assertRaisesRegex(ValueError, "overlapping"):
            ev.evaluate(self.root, self.skills)
        row["id"] = old_id
        row["expected"] = not row["expected"]
        with self.assertRaisesRegex(ValueError, "benchmark changed"):
            ev.evaluate(self.root, self.skills)


if __name__ == "__main__":
    unittest.main()
