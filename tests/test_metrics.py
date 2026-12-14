"""Exercise real commands against temporary V2.3 and V2.4 databases."""
import sqlite3
import unittest
from contextlib import closing
import test_learning


class Metrics(unittest.TestCase):
    setUp = test_learning.LearningTests.setUp
    cli = test_learning.LearningTests.cli

    def accepted(self, actor="a"):
        self.cli("daily auto on", actor)
        self.cli("daily auto bug boundary fail", actor)
        i = self.cli("daily auto bug boundary pass", actor)["id"]
        self.cli(f"daily verify {i} accept", actor+"tester")
        return i

    def records(self):
        return {r["id"]:r for r in self.cli("daily stats")["records"]}

    def test_explicit_tracking_and_paired_results(self):
        i = self.accepted()
        self.cli("daily guide lead bug")
        self.assertEqual(self.records()[i]["shown"], 0)
        self.cli(f"daily use {i}", denied=True)
        for actor in ("a","a2"):
            for _ in range(2):
                self.assertEqual(self.cli("daily track bug",actor)["local_checks"][0]["id"], i)
            self.cli(f"daily outcome {i} success",actor,denied=True)
            self.cli(f"daily use {i}",actor)
            self.cli(f"daily use {i}",actor,denied=True)
        self.assertIsNone(self.records()[i]["success_rate"])
        self.cli(f"daily outcome {i} success 4 1")
        self.cli(f"daily outcome {i} failure",denied=True)
        self.cli(f"daily outcome {i} failure 0 2","a2")
        r = self.records()[i]
        self.assertEqual([r[k] for k in ("shown","used","completed","successes","comparisons","errors_reduced")],
                         [2,2,2,1,2,1])
        self.assertEqual(r["success_rate"], 0.5)
        self.assertTrue(r["last_success"])

    def test_negative_and_retirement_only_affect_one_id(self):
        ids = {self.accepted(),self.accepted("a2")}
        i = self.cli("daily track bug")["local_checks"][0]["id"]
        other, = ids-{i}
        self.cli(f"daily negative {i}")
        self.assertEqual(self.records()[i]["state"], "review")
        self.assertEqual(self.cli("daily status")["active"][0]["id"], other)
        self.cli(f"daily restore {i}")
        self.cli(f"daily negative {i}",denied=True)
        self.cli(f"daily retire {other}")
        self.assertEqual(self.cli("daily status")["active"][0]["id"], i)
        self.cli(f"daily restore {other}")
        self.assertEqual(self.records()[i]["negative"], 1)
        self.assertEqual(self.records()[other]["negative"], 0)
        self.assertEqual(self.cli("daily status")["active"][0]["id"], other)
        self.cli("daily rollback bug",denied=True)

    def test_project_role_and_pause_boundaries(self):
        i = self.accepted()
        self.cli("daily track bug")
        self.cli("daily auto on","b")
        self.assertEqual(self.cli("daily stats","b")["records"], [])
        for actor in ("b","atester","areviewer"):
            for action in ("retire","negative","use","restore"):
                self.cli(f"daily {action} {i}",actor,denied=True)
        self.cli("daily auto off")
        self.cli("daily track bug",denied=True)
        self.cli(f"daily use {i}",denied=True)
        self.cli("daily pause")
        self.cli(f"daily retire {i}",denied=True)
        self.cli("daily resume")
        self.cli("daily forget")
        self.assertEqual(self.records(), {})
        with closing(sqlite3.connect(self.tools/".daily/events.sqlite3")) as db:
            self.assertEqual(db.execute("select count(*) from outcomes").fetchone()[0], 0)

    def test_legacy_read_only_upgrade_and_expiry(self):
        i = self.accepted()
        path = self.tools/".daily/events.sqlite3"
        with closing(sqlite3.connect(path)) as db:
            db.execute("DROP TABLE outcomes")
            old = db.execute("SELECT * FROM signals").fetchall()
            self.assertEqual(self.cli("daily guide lead bug")["local_checks"][0]["id"], i)
            self.assertFalse(db.execute("SELECT 1 FROM sqlite_master WHERE name='outcomes'").fetchone())
            self.cli("daily track bug")
            self.assertEqual(db.execute("SELECT * FROM signals").fetchall(), old)
            self.cli(f"daily retire {i}")
            db.execute("UPDATE signals SET stamp=1")
            db.commit()
            self.cli(f"daily restore {i}",denied=True)
            self.assertEqual(self.records(), {})
            self.cli("daily auto on","b")
            self.assertEqual(db.execute("SELECT count(*) FROM outcomes").fetchone()[0], 1)
            self.cli("daily auto on")
            self.assertEqual(db.execute("SELECT count(*) FROM outcomes").fetchone()[0], 0)

    def test_no_unreviewed_restores_or_free_text(self):
        self.cli("daily auto on")
        self.cli("daily auto bug boundary fail")
        i = self.cli("daily auto bug boundary pass")["id"]
        self.cli(f"daily restore {i}",denied=True)
        self.cli(f"daily verify {i} reject","atester")
        self.cli(f"daily restore {i}",denied=True)
        j = self.accepted()
        self.cli("daily track bug")
        self.cli(f"daily use {j}")
        for bad in ("success 1", "success 10000 0", "failure -1 2", "success private text"):
            self.cli(f"daily outcome {j} {bad}",denied=True)
        self.cli(f"daily outcome {j} success")
        self.assertIsNone(self.records()[j]["errors_reduced"])
