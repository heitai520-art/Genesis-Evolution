"""Black-box tests for independent cases, evidence and per-record actions."""
from contextlib import closing
import shutil
import sqlite3
import time
import unittest

import test_learning


class CaseTests(unittest.TestCase):
    cli = test_learning.LearningTests.cli

    def setUp(self):
        test_learning.LearningTests.setUp(self)
        self.cli("daily auto on")

    def start(self, case="new", actor="a"):
        result = self.cli(f"daily auto bug boundary fail {case}", actor)
        self.assertRegex(result["case_id"], r"^[a-f0-9]{16}$")
        if case != "new":
            self.assertEqual(result["case_id"], case)
        return result["case_id"]

    def finish(self, case, actor="a"):
        result = self.cli(f"daily auto bug boundary pass {case}", actor)
        self.assertEqual(result["case_id"], case)
        return result["id"]

    def accept(self, case, ticket, actor="a"):
        result = self.cli(
            f"daily verify {ticket} accept {case} 1234abcd reproduced pass pass 42",
            actor+"tester")
        evidence = self.cli(f"daily evidence {ticket}", actor)
        self.assertTrue(evidence["chain_valid"])
        self.assertEqual(evidence["case_id"], case)
        self.assertEqual(evidence["revision"], "1234abcd")
        self.assertEqual(evidence["duration_ms"], 42)
        self.assertTrue(result["evidence_id"])
        self.assertEqual(evidence["evidence_id"], result["evidence_id"])
        return result["evidence_id"]

    def records(self):
        return {r["id"]: r["state"] for r in self.cli("daily stats")["records"]}

    def test_two_boundary_cases_one_owner_reverse_completion(self):
        first, second = self.start(), self.start()
        self.assertNotEqual(first, second)
        b, a = self.finish(second), self.finish(first)
        self.assertNotEqual(a, b)
        self.assertEqual({r["id"] for r in self.cli("daily status")["pending"]}, {a, b})
        self.accept(first, a)
        result = self.cli(f"daily verify {b} reject {second} 1234abcd reproduced fail pass 42",
                          "atester")
        self.assertTrue(result["evidence_id"])
        self.assertEqual(self.records(), {a: "accepted"})
        self.cli(f"daily restore {b}", denied=True)
        self.assertEqual(self.cli("daily guide lead bug")["local_checks"][0]["id"], a)

    def test_preview_and_retirement_do_not_affect_sibling(self):
        first = self.start()
        a = self.finish(first)
        self.accept(first, a)
        second = self.start()
        b = self.finish(second)
        self.accept(second, b)
        self.assertEqual(self.cli(f"daily preview {a}")["affected_policies"], [])
        self.assertEqual(self.records(), {a: "accepted", b: "accepted"})
        self.cli(f"daily retire {a}")
        self.assertEqual(self.records(), {a: "retired", b: "accepted"})
        self.assertEqual(self.cli("daily guide lead bug")["local_checks"][0]["id"], b)
        self.cli(f"daily restore {a}")
        self.assertEqual(self.records(), {a: "accepted", b: "accepted"})

    def test_identity_case_and_project_boundaries(self):
        self.cli("daily auto on", "b")
        case = self.start()
        self.cli(f"daily auto bug boundary fail {case}", "b", denied=True)
        self.cli(f"daily auto db boundary fail {case}", denied=True)
        self.cli(f"daily auto bug privacy fail {case}", denied=True)
        self.cli(f"daily auto bug boundary pass {case}", "a2", denied=True)
        ticket = self.finish(case)
        verify = f"daily verify {ticket} accept {case} 1234abcd reproduced pass pass 42"
        for actor in ("a", "areviewer", "a2tester", "btester"):
            self.cli(verify, actor, denied=True)
        other = self.start()
        self.cli(verify.replace(case, other), "atester", denied=True)
        self.accept(case, ticket)
        self.cli(verify, "atester", denied=True)
        for action in ("evidence", "preview", "retire"):
            self.cli(f"daily {action} {ticket}", "b", denied=True)

    def test_malformed_evidence_cannot_approve(self):
        case = self.start()
        ticket = self.finish(case)
        for fields in ("private-path reproduced pass pass 42",
                       "1234abcd reproduced fail pass 42",
                       "1234abcd reproduced pass fail 42",
                       "1234abcd reproduced pass pass -1",
                       "1234abcd reproduced pass pass 42 raw"):
            self.cli(f"daily verify {ticket} accept {case} {fields}", "atester", denied=True)
        self.cli(f"daily verify {ticket} accept", "atester", denied=True)
        self.assertEqual(self.records(), {})
        self.accept(case, ticket)

    def test_same_case_in_new_session_and_project_forget(self):
        case = self.start()
        a = self.finish(case)
        original = self.accept(case, a)
        self.start(case, "a2")
        b = self.finish(case, "a2")
        self.assertNotEqual(a, b)
        self.assertNotEqual(self.accept(case, b, "a2"), original)
        self.assertEqual(self.cli(f"daily evidence {a}")["evidence_id"], original)
        self.cli("daily forget")
        self.cli("daily resume")
        self.cli("daily auto on")
        for ticket in (a, b):
            self.cli(f"daily evidence {ticket}", denied=True)
        self.cli(f"daily auto bug boundary fail {case}", denied=True)

    def test_impact_tracks_policy_inputs_not_just_tags(self):
        for name in ("evolve_ge.py", "ge_optimizer.py"):
            shutil.copyfile(test_learning.ROOT / name, self.tools / name)
        first = self.start()
        a = self.finish(first)
        self.accept(first, a)
        now = int(time.time())
        with closing(sqlite3.connect(self.tools / ".daily/events.sqlite3")) as db, db:
            db.executemany(
                "INSERT INTO outcomes(signal,viewer,shown,adopted,result,finished) "
                "VALUES(?,?,?,?,'success',?)",
                [(a, f"{n:064x}", now, now, now) for n in range(16)],
            )
        policy = self.cli("evolve_ge run bug")["id"]
        self.cli(f"evolve_ge verify {policy}", "atester")
        self.cli(f"evolve_ge promote {policy}")
        second = self.start()
        b = self.finish(second)
        self.accept(second, b)
        self.assertEqual(self.cli(f"daily preview {a}")["affected_policies"], [policy])
        self.assertEqual(self.cli(f"daily preview {b}")["affected_policies"], [])
        self.cli(f"daily retire {b}")
        self.assertEqual(self.cli("evolve_ge status bug")["id"], policy)
        self.cli(f"daily retire {a}")
        self.assertIsNone(self.cli("evolve_ge status bug")["id"])

    def test_modified_evidence_is_not_valid(self):
        case = self.start()
        ticket = self.finish(case)
        self.accept(case, ticket)
        with closing(sqlite3.connect(self.tools / ".daily/events.sqlite3")) as db, db:
            db.execute("UPDATE review_evidence SET payload=replace(payload, '1234abcd', 'abcdef12') "
                       "WHERE signal=?", (ticket,))
        self.assertFalse(self.cli(f"daily evidence {ticket}")["chain_valid"])
        self.assertFalse(self.cli("daily status")["active"])
        self.cli(f"daily retire {ticket}")
        self.cli(f"daily restore {ticket}", denied=True)

    def test_preview_includes_unselected_training_inputs(self):
        for name in ("evolve_ge.py", "ge_optimizer.py"):
            shutil.copyfile(test_learning.ROOT / name, self.tools / name)
        case = self.start()
        a = self.finish(case)
        self.accept(case, a)
        self.cli("daily auto bug compat fail")
        b = self.cli("daily auto bug compat pass")["id"]
        self.cli(f"daily verify {b} accept","atester")
        self.assertEqual(self.cli(f"daily evidence {b}")["kind"],"role_only")
        now = int(time.time())
        with closing(sqlite3.connect(self.tools / ".daily/events.sqlite3")) as db, db:
            db.executemany(
                "INSERT INTO outcomes(signal,viewer,shown,adopted,result,finished) VALUES(?,?,?,?,?,?)",
                [(i, f"{n:064x}", now, now, result, now) for n in range(12)
                 for i,result in ((a,"success"),(b,"failure"))])
        policy = self.cli("evolve_ge run bug")["id"]
        self.cli(f"evolve_ge verify {policy}", "atester")
        self.assertEqual(self.cli(f"daily preview {b}")["affected_policies"],[policy])
        self.cli(f"daily retire {b}")
        self.cli(f"evolve_ge promote {policy}",denied=True)
