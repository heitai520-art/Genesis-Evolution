"""End-to-end candidate lifecycle against synthetic, isolated Codex projects."""
from contextlib import closing
import json
import shutil
import sqlite3
import time
import unittest

import test_learning


class EvolutionCLI(unittest.TestCase):
    cli = test_learning.LearningTests.cli

    def setUp(self):
        test_learning.LearningTests.setUp(self)
        for name in ("evolve_ge.py", "ge_optimizer.py"):
            shutil.copyfile(test_learning.ROOT / name, self.tools / name)
        self.database = self.tools / ".daily/events.sqlite3"
        self.cli("daily auto on")
        self.cli("daily auto bug boundary fail")
        self.signal = self.cli("daily auto bug boundary pass")["id"]
        self.cli(f"daily verify {self.signal} accept", "atester")
        now = int(time.time())
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute("UPDATE signals SET stamp=? WHERE id=?", (now - 30, self.signal))
            db.executemany(
                "INSERT INTO outcomes(signal,viewer,shown,adopted,result,finished) "
                "VALUES(?,?,?,?,'success',?)",
                [(self.signal, f"{n:064x}", now-18+n, now-17+n, now-16+n) for n in range(16)],
            )

    def propose(self):
        data = self.cli("evolve_ge run bug")
        self.assertEqual(data["decision"], "eligible")
        self.assertIs(type(data["id"]), int)
        self.assertNotIn(f"{1:064x}", json.dumps(data))
        return data["id"]

    def assert_priority(self, enabled):
        active = self.cli("evolve_ge status bug")["active"]
        self.assertEqual(active, ["boundary"] if enabled else [])
        checks = self.cli("daily guide lead bug")["local_checks"]
        self.assertEqual([x["id"] for x in checks], [self.signal])
        self.assertEqual(checks[0].get("priority", False), enabled)
        self.assertEqual(self.cli("daily status")["active"][0]["priority"],enabled)

    def test_independent_review_scoped_promotion_and_rollback(self):
        self.cli("daily auto on", "b")
        ticket = self.propose()
        self.assert_priority(False)
        self.cli(f"evolve_ge promote {ticket}", denied=True)
        for actor in ("a", "areviewer", "a2tester", "btester"):
            self.cli(f"evolve_ge verify {ticket}", actor, denied=True)
        self.cli(f"evolve_ge verify {ticket}", "atester")
        self.assert_priority(False)
        for actor in ("a2", "atester", "b"):
            self.cli(f"evolve_ge promote {ticket}", actor, denied=True)
        self.cli(f"evolve_ge promote {ticket}")
        self.assert_priority(True)
        self.assertEqual(self.cli("evolve_ge status bug", "b")["active"], [])
        self.cli("evolve_ge rollback bug")
        self.assert_priority(False)
        self.cli(f"evolve_ge promote {ticket}", denied=True)

    def test_rejection_cannot_be_replayed(self):
        ticket = self.propose()
        self.cli(f"evolve_ge reject {ticket}", denied=True)
        self.cli(f"evolve_ge reject {ticket}", "atester")
        self.assertEqual(self.cli("evolve_ge run bug 24","a2")["decision"], "blocked")
        self.cli(f"evolve_ge verify {ticket}", "atester", denied=True)
        self.cli(f"evolve_ge promote {ticket}", denied=True)
        self.assert_priority(False)

    def test_real_failure_returns_to_baseline(self):
        ticket = self.propose()
        self.cli(f"evolve_ge verify {ticket}", "atester")
        self.cli(f"evolve_ge promote {ticket}")
        self.assert_priority(True)
        self.cli("daily track bug")
        self.cli(f"daily use {self.signal}")
        self.cli(f"daily outcome {self.signal} failure")
        self.assert_priority(False)
        self.assertEqual(self.cli("daily stats")["records"][0]["completed"], 17)
        self.cli(f"evolve_ge promote {ticket}", denied=True)

    def test_pause_invalidates_verified_candidate(self):
        ticket = self.propose()
        self.cli(f"evolve_ge verify {ticket}", "atester")
        self.cli("daily pause")
        self.cli("daily resume")
        self.cli("daily auto on")
        self.cli(f"evolve_ge promote {ticket}", denied=True)
        self.assert_priority(False)

    def test_candidate_expiry_preserves_original_hint(self):
        ticket = self.propose()
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute("UPDATE experiments SET created=1")
        self.cli(f"evolve_ge verify {ticket}", "atester", denied=True)
        self.assert_priority(False)

    def test_changed_evidence_blocks_promotion(self):
        ticket = self.propose()
        self.cli(f"evolve_ge verify {ticket}", "atester")
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute("UPDATE outcomes SET result='failure' WHERE viewer=?", (f"{1:064x}",))
        self.cli(f"evolve_ge promote {ticket}", denied=True)
        self.assert_priority(False)

    def test_switches_profiles_and_budget(self):
        for budget in ("0", "25", "-1", "1.0"):
            self.cli(f"evolve_ge run bug {budget}", denied=True)
        self.cli("evolve_ge run bug", "atester", denied=True)
        manifest = self.tools / ".ge-install.json"
        for mode in ("basic", "standard"):
            manifest.write_text(json.dumps(dict(schema=1, profile=mode)), "utf8")
            self.cli("evolve_ge run bug", denied=True)
        manifest.unlink()
        ticket = self.propose()
        self.cli("daily pause")
        self.cli("evolve_ge run bug", denied=True)
        self.cli("daily resume")
        self.cli("daily auto on")
        self.cli(f"evolve_ge verify {ticket}", "atester", denied=True)
        self.cli("daily auto off")
        self.cli("evolve_ge run bug", denied=True)
