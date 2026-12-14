"""Exercise the command line against disposable, synthetic Codex state."""

import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing


ROOT = Path(__file__).resolve().parents[1]


sys.path.insert(0,str(ROOT))
from ge_paths import source_path


class LearningTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.tools = self.home / ".codex" / "genesis-v2"
        self.tools.mkdir(parents=True)
        for filename in ("daily.py", "engineering.py", "vault.py", "ge_locale.py", "ge_session.py", "ge_paths.py"):
            shutil.copyfile(source_path(ROOT, filename), self.tools / filename)
        shutil.copytree(ROOT / "library", self.tools / "library")
        self.projects = {"a": self.home / "工程 A", "b": self.home / "工程 B"}
        with closing(sqlite3.connect(self.tools.parent / "state_5.sqlite")) as db:
            db.execute("CREATE TABLE threads(id TEXT PRIMARY KEY, agent_path TEXT,"
                       "agent_role TEXT, source TEXT, cwd TEXT)")
            for lead in ("a", "a2", "b"):
                folder = self.projects[lead[0]]
                folder.mkdir(exist_ok=True)
                db.execute("INSERT INTO threads VALUES (?, '/root', NULL, NULL, ?)",
                           (lead, str(folder)))
                source = json.dumps({"subagent": {"thread_spawn": {"parent_thread_id": lead}}})
                for role in ("tester", "reviewer"):
                    db.execute("INSERT INTO threads VALUES (?, ?, ?, ?, ?)",
                               (lead + role, "/root/" + role, role, source, str(folder)))
            db.commit()

    def cli(self, command, actor="a", denied=False, payload=None, project=None):
        script, *args = command.split()
        env = dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home),
                   CODEX_HOME=str(self.tools.parent), CODEX_THREAD_ID=actor)
        result = subprocess.run(
            [sys.executable, "-I", "-B", self.tools / (script + ".py"), *args],
            cwd=self.projects[project or actor[0]], env=env, capture_output=True,
            input=b"" if payload is None else json.dumps(payload, ensure_ascii=False).encode(),
            timeout=20,
        )
        self.assertEqual(result.returncode, int(denied), (command, result.stdout, result.stderr))
        reply = json.loads(result.stdout)
        if denied:
            self.assertEqual(reply, {"available": False})
        return reply

    def candidate(self, actor="a"):
        self.assertEqual(self.cli("daily observe bug boundary fail", actor)["state"], "failed")
        reply = self.cli("daily observe bug boundary pass", actor)
        self.assertEqual(reply["state"], "pending")
        return reply["id"]

    def test_review_required_and_project_isolation(self):
        self.cli("daily observe bug boundary pass", denied=True)
        ticket = self.candidate()
        status = self.cli("daily status")
        self.assertEqual(status["pending"], [{"id": ticket, "skill": "bug", "tag": "boundary"}])
        self.assertEqual(status["active"], [])
        verify = f"daily verify {ticket} accept"
        for actor in ("a", "areviewer", "btester"):
            self.cli(verify, actor, denied=True)
        self.assertEqual(self.cli(verify, "atester")["state"], "accepted")
        self.cli(verify, "atester", denied=True)
        guide = "daily guide lead bug"
        self.assertEqual([c["tag"] for c in self.cli(guide)["local_checks"]], ["boundary"])
        self.assertEqual(self.cli(guide, "b")["local_checks"], [])
        self.cli("daily status", project="b", denied=True)

    def test_pause_invalidates_pending_review(self):
        ticket = self.candidate()
        self.assertTrue(self.cli("daily pause")["paused"])
        self.cli("daily observe bug boundary fail", denied=True)
        self.cli("vault list", denied=True)
        self.assertFalse(self.cli("daily status", "b")["paused"])
        self.assertFalse(self.cli("daily resume")["paused"])
        self.cli(f"daily verify {ticket} accept", "atester", denied=True)
        self.assertEqual(self.cli("daily status")["pending"], [])

    def test_new_failure_voids_stale_review_and_rejection_blocks_advice(self):
        old = self.candidate()
        new = self.candidate()
        self.cli(f"daily verify {old} accept", "atester", denied=True)
        rejected = self.cli(f"daily verify {new} reject", "atester")
        self.assertEqual(rejected["state"], "quarantined")
        self.assertEqual(self.cli("daily status")["active"], [])

    def test_rejection_in_another_session_preserves_accepted_signal(self):
        self.cli("daily auto on")
        self.cli("daily auto bug boundary fail")
        first = self.cli("daily auto bug boundary pass")["id"]
        self.cli(f"daily verify {first} accept", "atester")
        self.cli("daily auto bug boundary fail", "a2")
        self.assertEqual([r["tag"] for r in self.cli("daily status")["active"]], ["boundary"])
        second = self.cli("daily auto bug boundary pass", "a2")["id"]
        self.assertNotEqual(first, second)
        self.cli(f"daily verify {second} reject", "atester", denied=True)
        self.cli(f"daily verify {second} reject", "a2tester")
        with closing(sqlite3.connect(self.tools / ".daily" / "events.sqlite3")) as db:
            accepted = db.execute("SELECT id FROM signals WHERE state='accepted'").fetchall()
        self.assertEqual(accepted, [(first,)])
        self.assertEqual([r["tag"] for r in self.cli("daily guide lead bug")["local_checks"]],
                         ["boundary"])
        self.assertEqual(self.cli("daily guide lead bug", "b")["local_checks"], [])

    def test_parallel_reviews_and_other_project_are_independent(self):
        first = self.candidate()
        second = self.candidate("a2")
        other = self.candidate("b")
        self.cli(f"daily verify {other} reject", "a2tester", denied=True)
        self.cli(f"daily verify {second} reject", "btester", denied=True)
        self.cli(f"daily verify {second} reject", "a2tester")
        for actor, ticket in (("a", first), ("b", other)):
            self.assertEqual([r["id"] for r in self.cli("daily status", actor)["pending"]],
                             [ticket])
            result = self.cli(f"daily verify {ticket} accept", actor + "tester")
            self.assertEqual(result["state"], "accepted")
        self.assertEqual(self.cli("daily status", "a2")["pending"], [])
        self.cli(f"daily verify {second} accept", "a2tester", denied=True)

    def test_auto_is_opt_in_per_project_and_requires_review(self):
        self.assertFalse(self.cli("daily auto status")["enabled"])
        self.cli("daily auto bug boundary fail", denied=True)
        self.cli("daily auto on", "atester", denied=True)
        self.assertTrue(self.cli("daily auto on")["enabled"])
        self.assertFalse(self.cli("daily auto status", "b")["enabled"])
        self.cli("daily auto bug boundary fail", "b", denied=True)
        self.cli("daily auto bug boundary pass", denied=True)
        self.assertEqual(self.cli("daily auto bug boundary fail")["state"], "failed")
        reply = self.cli("daily auto bug boundary pass")
        self.assertEqual(reply["state"], "pending")
        self.assertEqual(self.cli("daily status")["active"], [])
        verify = f"daily verify {reply['id']} accept"
        self.cli(verify, denied=True)
        self.assertEqual(self.cli(verify, "atester")["state"], "accepted")
        self.assertEqual(self.cli("daily status")["active"][0]["tag"], "boundary")

    def test_manual_and_auto_signals_cannot_be_mixed(self):
        self.cli("daily auto on")
        self.cli("daily observe bug boundary fail")
        self.cli("daily auto bug boundary pass", denied=True)
        self.cli("daily auto bug boundary fail", denied=True)
        manual = self.cli("daily observe bug boundary pass")["id"]
        self.cli("daily auto db restore fail")
        self.cli("daily observe db restore pass", denied=True)
        self.cli("daily observe db restore fail", denied=True)
        auto = self.cli("daily auto db restore pass")["id"]
        self.cli("daily auto off")
        self.assertEqual([p["id"] for p in self.cli("daily status")["pending"]], [manual])
        self.cli(f"daily verify {auto} accept", "atester", denied=True)
        self.assertEqual(self.cli(f"daily verify {manual} accept", "atester")["state"], "accepted")

    def test_auto_disable_pause_and_forget(self):
        self.cli("daily auto on")
        self.cli("daily auto test isolation fail")
        ticket = self.cli("daily auto test isolation pass")["id"]
        self.assertFalse(self.cli("daily auto off")["enabled"])
        self.cli("daily auto on")
        self.cli(f"daily verify {ticket} accept", "atester", denied=True)
        self.assertEqual(self.cli("daily status")["pending"], [])
        self.cli("daily pause")
        self.cli("daily auto test isolation fail", denied=True)
        self.cli("daily resume")
        self.cli("daily auto on")
        self.cli("daily forget")
        self.cli("daily resume")
        self.assertFalse(self.cli("daily auto status")["enabled"])
        self.cli("daily auto test isolation fail", denied=True)

    @unittest.skipUnless(os.name == "nt", "Vault encryption requires Windows DPAPI")
    def test_vault_review_promotion_and_rollback(self):
        example = dict(topic="空表检查", trigger="表格无数据", before=["核对合计"],
                       after=["确认行数", "核对合计"], check="空表合计为零", exclude="表格非空")
        self.cli("vault learn", payload=dict(example, topic="私人信息"), denied=True)
        record = self.cli("vault learn", payload=example)
        self.assertEqual(record["stage"], "candidate")
        key = record["id"]
        self.cli(f"vault promote {key}", denied=True)
        inspection = self.cli(f"vault inspect {key}", "atester")
        self.assertEqual(inspection["skill"]["steps"], example["after"])
        checks = dict(positive=True, negative=True, privacy=True)
        self.cli(f"vault verify {key}", denied=True, payload=checks)
        verified = self.cli(f"vault verify {key}", "atester", payload=checks)
        self.assertEqual(verified["stage"], "verified")
        self.assertEqual(self.cli("vault list")["active"], [])
        self.assertEqual(self.cli(f"vault promote {key}")["stage"], "active")
        self.assertEqual(self.cli(f"vault read {key}")["skill"]["topic"], example["topic"])
        self.cli(f"vault read {key}", "b", denied=True)
        self.cli(f"vault rollback {key}")
        self.assertEqual(self.cli("vault list")["active"], [])


if __name__ == "__main__":
    unittest.main()
