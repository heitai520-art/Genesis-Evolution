"""Scope, mode and upgrade checks. All state lives under a disposable user home."""
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing


ROOT = Path(__file__).resolve().parents[1]


class Scope(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve() / "用户 A"
        self.codex = self.home / ".codex"
        self.project = self.home / "试验 [X] & example"
        self.project.mkdir(parents=True)
        self.codex.mkdir()
        self.env = dict(os.environ, USERPROFILE=str(self.home), HOME=str(self.home),
                        CODEX_HOME=str(self.codex), CODEX_THREAD_ID="test-thread")
        self.runtime = self.project / ".codex/genesis-v2"
        self.rules = self.project / "AGENTS.md"
        self.manifest = self.runtime / ".ge-install.json"
        self.tester = self.project / ".codex/agents/tester.toml"

    def cli(self, *args, script=ROOT / "setup_ge.py", code=0, stdin=None):
        cmd = [sys.executable, "-I", "-B", script] if script.suffix == ".py" else [script]
        result = subprocess.run([*cmd, *args], cwd=self.project, env=self.env,
                                input=stdin, capture_output=True, timeout=30)
        self.assertEqual(result.returncode, code, (args, result.stdout, result.stderr))
        return result.stdout.decode("utf-8", errors="replace")

    def install(self, *args, **kwargs):
        return self.cli("--project", str(self.project), *args, **kwargs)

    def test_project_isolation_and_data_retention(self):
        original = b"# Original\r\n"
        self.rules.write_bytes(original)
        self.install()
        self.assertFalse(any(self.codex.iterdir()))
        self.assertEqual(json.loads(self.manifest.read_bytes())["scope"], "project")
        self.assertEqual(json.loads(self.manifest.read_bytes())["profile"], "standard")
        self.assertIn(b"$PWD/.codex/genesis-v2", self.rules.read_bytes())
        for file in self.tester.parent.glob("*.toml"):
            self.assertIn(b"$PWD/.codex/genesis-v2", file.read_bytes())
            self.assertNotIn(b"$HOME/.codex/genesis-v2", file.read_bytes())
        self.assertIn(b"auto on", self.rules.read_bytes())
        data = self.runtime / ".daily"
        data.mkdir(exist_ok=True)
        (data / "example").write_bytes(b"retained")
        self.assertIn("变更 0 个文件", self.install())
        self.cli("--lang", "en", script=self.runtime / "setup_ge.py")
        self.assertIn("Core files verified", self.cli(script=self.runtime / "doctor.py"))
        self.cli("--uninstall", script=self.runtime / "setup_ge.py")
        self.assertFalse(self.tester.exists())
        self.assertEqual(self.rules.read_bytes(), original)
        self.assertEqual((data / "example").read_bytes(), b"retained")
        self.assertEqual((self.runtime / ".gitignore").read_bytes().strip(), b"*")
        self.assertFalse(any(self.codex.iterdir()))

    def test_profiles_in_both_languages(self):
        for language in ("zh", "en"):
            for mode in ("basic", "standard", "advanced"):
                with self.subTest(language=language, profile=mode):
                    self.install("--lang", language, "--profile", mode)
                    manifest = self.manifest.read_bytes()
                    self.assertEqual(json.loads(manifest)["profile"], mode)
                    self.assertEqual(b"auto on" in self.rules.read_bytes(), mode != "basic")
                    self.assertEqual(b" verify <" in self.tester.read_bytes(), mode != "basic")
                    self.install()
                    self.assertEqual(self.manifest.read_bytes(), manifest)
                    self.assertNotIn("[FAIL]", self.install(script=ROOT / "doctor.py"))

    def test_reject_override_conflicting_ignore_and_home(self):
        self.cli("--project", str(self.home), code=1)
        self.assertFalse(any(self.codex.iterdir()))
        override = self.project / "AGENTS.override.md"
        override.write_bytes(b"override")
        self.install(code=1)
        self.assertFalse(self.rules.exists())
        override.unlink()
        self.runtime.mkdir(parents=True)
        guard = self.runtime / ".gitignore"
        guard.write_bytes(b"*.log\n")
        self.install(code=1)
        self.assertEqual(guard.read_bytes(), b"*.log\n")
        self.assertFalse(self.rules.exists())

    def test_legacy_manifest_and_explicit_change(self):
        self.cli()
        path = self.codex / "genesis-v2/.ge-install.json"
        state = json.loads(path.read_bytes())
        del state["scope"], state["profile"]
        path.write_text(json.dumps(state), encoding="utf-8")
        self.cli()
        self.assertEqual(json.loads(path.read_bytes())["profile"], "advanced")
        self.cli("--profile", "standard")
        self.assertEqual(json.loads(path.read_bytes())["profile"], "standard")

    def test_project_manifest_loss_never_retargets_global(self):
        self.cli("--lang", "en")
        self.install("--lang", "zh")
        saved = json.loads(self.manifest.read_bytes())
        original = {f: f.read_bytes() for f in self.codex.rglob("*") if f.is_file()}
        project_setup = self.runtime / "setup_ge.py"
        for value in (None, {}, dict(saved, scope="global"), dict(saved, profile="unknown")):
            with self.subTest(scope=value and value.get("scope")):
                if value is None:
                    self.manifest.unlink()
                else:
                    self.manifest.write_text(json.dumps(value), encoding="utf-8")
                self.cli("--uninstall", script=project_setup, code=1)
                self.cli("--lang", "en", script=project_setup, code=1)
                self.assertTrue(self.tester.is_file())
                self.assertEqual(original, {f: f.read_bytes() for f in self.codex.rglob("*") if f.is_file()})

    def test_invalid_identity_cannot_fall_back_to_read_only(self):
        self.install("--lang", "en")
        with closing(sqlite3.connect(self.codex / "state_6.sqlite")) as db, db:
            db.execute("CREATE TABLE threads(id,agent_path,agent_role,source,cwd)")
            db.execute("INSERT INTO threads VALUES ('test-thread','/root',NULL,NULL,?)", (str(self.home),))
        for code in ("project_mismatch", "invalid_role"):
            report = self.install(script=ROOT / "doctor.py", code=1)
            self.assertIn(code, report)
            self.assertNotIn("Read-only", report)
            with closing(sqlite3.connect(self.codex / "state_6.sqlite")) as db, db:
                db.execute("UPDATE threads SET agent_role='unsupported', cwd=?", (str(self.project),))

    def test_schema_downgrade_warning(self):
        self.install("--lang", "en")
        with closing(sqlite3.connect(self.codex / "state_6.sqlite")) as db:
            db.execute("CREATE TABLE threads(id)")
        report = self.install(script=ROOT / "doctor.py")
        self.assertIn("unsupported_schema", report)
        self.assertIn("Read-only", report)
        self.assertFalse((self.runtime / ".daily").exists())

    @unittest.skipUnless(os.name == "nt", "Windows launcher")
    def test_launcher_select_and_cancel(self):
        self.cli(script=ROOT / "install.cmd", stdin=b"3\n")
        self.assertFalse(self.runtime.exists())
        self.assertFalse(any(self.codex.iterdir()))
        text = f'2\n1\n"{self.project}"\n1\n\n'
        self.cli(script=ROOT / "install.cmd", stdin=text.encode())
        state = json.loads(self.manifest.read_bytes())
        self.assertEqual((state["scope"], state["language"], state["profile"]),
                         ("project", "en", "basic"))
        self.assertFalse(any(self.codex.iterdir()))
