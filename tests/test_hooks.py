"""Isolated regression checks for the optional V2.0 hook path."""
from contextlib import closing
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ge_paths
ge_paths.activate()
import aftertask
import daily
import lifecycle
import vault


class HookConsent(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "events.sqlite3"
        self.now = int(time.time())
        self.project = ["synthetic"]
        with closing(sqlite3.connect(self.path)) as db, db:
            aftertask.setup(db)
            self.key, self.owner = daily.keys(db, self.project, "owner")
            db.execute("CREATE TABLE open_reviews(project TEXT PRIMARY KEY)")
            for table in ("open_reviews", "auto_projects"):
                db.execute(f"INSERT INTO {table} VALUES(?)", (self.key,))
        # Crypto is orthogonal to consent; only synthetic values enter this store.
        fake = patch.object(vault, "crypt", side_effect=lambda raw, key, seal: raw)
        fake.start()
        self.addCleanup(fake.stop)

    def command(self, action):
        with patch.object(daily, "location", return_value=self.path), patch.object(
                daily, "identity", return_value=("lead", self.project, "owner")):
            return lifecycle.main([action])

    def submit(self, prompt="修复表格错位"):
        with closing(sqlite3.connect(self.path)) as db, db:
            data = lifecycle.load(db, self.key)
            event = dict(hook_event_name="UserPromptSubmit", prompt=prompt, turn_id="test")
            lifecycle.submit(db, self.key, self.owner, data, event, self.now)
            lifecycle.save(db, self.key, data)

    def collect(self, turn="test"):
        with closing(sqlite3.connect(self.path)) as db, db:
            tool = dict(hook_event_name="PostToolUse", turn_id=turn, tool_name="Edit",
                        tool_use_id="synthetic", tool_response={"exit_code": 0})
            aftertask.handle(db, tool, self.key, self.owner, self.now)
            count = db.execute("SELECT count(*) FROM auto_turns").fetchone()[0]
            stop = dict(hook_event_name="Stop", turn_id=turn, stop_hook_active=False,
                        last_assistant_message="已完成")
            response = aftertask.handle(db, stop, self.key, self.owner, self.now)
            return count, bool(response), db.execute("SELECT count(*) FROM auto_turns").fetchone()[0]

    def test_no_cycles_table(self):
        self.assertEqual(self.collect(), (0, False, 0))

    def test_disabled(self):
        self.command("on")
        self.submit()
        self.command("off")
        self.assertEqual(self.collect(), (0, False, 0))

    def test_missing_or_different_turn(self):
        self.command("on")
        self.assertEqual(self.collect(), (0, False, 0))
        self.submit()
        self.assertEqual(self.collect("other"), (0, False, 0))

    def test_opt_out_supersedes_submission(self):
        self.command("on")
        self.submit()
        self.submit("本次不要学习")
        self.assertEqual(self.collect(), (0, False, 0))

    def test_english_opt_out(self):
        self.command("on")
        for prompt in ("Please turn off learning for this task", "Do not ever save this",
                       "Disable automatic learning for this project",
                       "Do not collect anything from this project"):
            with self.subTest(prompt=prompt):
                self.submit(prompt)
                self.assertEqual(self.collect(), (0, False, 0))

    def test_consent_word_boundaries(self):
        import matchskills
        for request in ("No automatic learning", "No data collection", "Please opt me out",
                        "Please opt-out of automatic learning", "Please leave me out of training",
                        "This task should not be recorded", "Keep learning turned off",
                        "Don't use this for training", "Do not log this", "Please do not retain this"):
            with self.subTest(request=request):
                self.assertTrue(matchskills.skip(request))
        self.assertFalse(matchskills.skip("Do not change the login widget"))
        self.assertFalse(matchskills.skip("No logo changes please"))

    def test_authorized_turn_still_works(self):
        self.command("on")
        self.submit()
        self.assertEqual(self.collect(), (1, True, 1))

    def test_reactivation_requires_fresh_autonomous_choice(self):
        for leave, enter in (("off", "on"), ("classic", "auto")):
            with self.subTest(leave=leave):
                self.command("on")
                self.command("auto")
                self.assertTrue(self.command("autonomous")["autonomous"])
                self.command(leave)
                self.command(enter)
                with closing(sqlite3.connect(self.path)) as db:
                    self.assertFalse(lifecycle.load(db, self.key).get("autonomous"))
