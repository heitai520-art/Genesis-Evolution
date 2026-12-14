"""End-to-end checks of identity loss with disposable Codex homes only."""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class FallbackTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.project = self.home / "sample project"
        self.project.mkdir()
        self.codex = self.home / ".codex"
        self.installed = self.codex / "genesis-v2"
        self.env = dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home),
                        CODEX_HOME=str(self.codex), CODEX_THREAD_ID="synthetic-lead")

    def cli(self, script, *args, cwd=None, deny=False):
        run = subprocess.run([sys.executable, "-I", "-B", script, *args],
                             env=self.env, cwd=cwd or self.project,
                             capture_output=True, timeout=30)
        self.assertEqual(run.returncode, int(deny), (run.stdout, run.stderr))
        self.assertNotIn(b"Traceback", run.stderr)
        return run.stdout

    def install(self, profile="standard"):
        self.cli(ROOT / "setup_ge.py", "--home", self.home, "--profile", profile, "--lang", "en")

    def session(self, version, compatible=True):
        path = self.codex / f"state_{version}.sqlite"
        with closing(sqlite3.connect(path)) as db, db:
            if compatible:
                db.execute("CREATE TABLE threads(id TEXT PRIMARY KEY, agent_path, agent_role, source, cwd)")
                db.execute("INSERT INTO threads VALUES (?, '/root', NULL, NULL, ?)",
                           ("synthetic-lead", str(self.project)))
            else:
                db.execute("CREATE TABLE threads(id TEXT PRIMARY KEY, title)")
                db.execute("INSERT INTO threads VALUES ('synthetic-lead', 'private-placeholder')")
        return path

    def daily(self, *args, **kwargs):
        return json.loads(self.cli(self.installed / "daily.py", *args, **kwargs))

    def read_only(self, reason):
        result = self.daily("guide", "lead", "bug")
        self.assertEqual(result["mode"], "read_only")
        self.assertEqual(result["reason"], reason)
        self.assertIsNone(result["role"])
        self.assertEqual(result["local_checks"], [])
        self.assertEqual(result["guide"], (ROOT / "library/en/bug.md").read_bytes().decode())
        self.assertNotIn("private-placeholder", json.dumps(result))
        self.assertNotIn("synthetic-lead", json.dumps(result))
        self.daily("auto", "on", deny=True)
        self.assertFalse((self.installed / ".daily/events.sqlite3").exists())

    def test_missing_thread_or_database(self):
        self.install()
        self.read_only("no_database")
        self.session(5)
        self.env.pop("CODEX_THREAD_ID")
        self.read_only("no_thread")

    def test_incompatible_new_schema_never_uses_older_identity(self):
        self.install()
        old = self.session(5)
        self.assertEqual(self.daily("guide", "lead", "bug")["role"], "lead")
        new = self.session(10, compatible=False)
        snapshots = [f.read_bytes() for f in (old, new)]
        self.read_only("unsupported_schema")
        self.assertEqual([f.read_bytes() for f in (old, new)], snapshots)

    def test_compatible_new_database_and_wrong_identity(self):
        self.install()
        self.session(5, compatible=False)
        self.session(10)
        self.assertEqual(self.daily("guide", "lead", "bug")["role"], "lead")
        self.daily("guide", "tester", "bug", deny=True)
        self.daily("guide", "lead", "bug", cwd=self.home, deny=True)
        self.daily("auto", "on", cwd=self.home, deny=True)
        self.assertFalse((self.installed / ".daily/events.sqlite3").exists())
        self.assertTrue(self.daily("auto", "on")["enabled"])

    def test_profiles_gate_learning_even_with_valid_identity(self):
        self.install("basic")
        self.session(5)
        self.assertTrue(self.daily("guide", "lead", "bug")["guide"])
        self.daily("auto", "on", deny=True)
        self.cli(self.installed / "vault.py", "list", deny=True)
        self.assertFalse((self.installed / ".daily/events.sqlite3").exists())
        self.install("standard")
        self.cli(self.installed / "vault.py", "list", deny=True)
        self.install("advanced")
        self.assertEqual(json.loads(self.cli(self.installed / "vault.py", "list"))["active"], [])

    def test_project_missing_manifest_or_wrong_scope_cannot_learn(self):
        self.codex.mkdir()
        self.session(5)
        self.cli(ROOT / "setup_ge.py", "--project", self.project, "--profile", "basic")
        self.installed = self.project / ".codex/genesis-v2"
        manifest = self.installed / ".ge-install.json"
        manifest.unlink()
        self.daily("auto", "on", deny=True)
        manifest.write_text('{"schema":1,"profile":"advanced","scope":"global"}', encoding="utf8")
        self.daily("auto", "on", deny=True)
        self.assertFalse((self.installed / ".daily/events.sqlite3").exists())

    def test_untrusted_guide_not_loaded_in_fallback(self):
        self.install()
        guide = self.installed / "library/en/bug.md"
        guide.write_bytes(b"untrusted content")
        denied = self.daily("guide", "lead", "bug", deny=True)
        self.assertNotIn("guide", denied)
        self.assertFalse((self.installed / ".daily/events.sqlite3").exists())


if __name__ == "__main__":
    unittest.main()
