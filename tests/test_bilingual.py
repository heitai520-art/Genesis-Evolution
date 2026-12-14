"""Black-box language switching tests using synthetic Codex users and threads."""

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
ROLES = ("lead", "architect", "researcher", "implementer", "reviewer", "tester")
GUIDES = ("bug", "web", "review", "test", "db", "win")


class BilingualInstallation(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name).resolve() / "双语 user"
        self.project = self.home / "project"
        self.codex = self.home / ".codex"
        self.dest = self.codex / "genesis-v2"
        self.manifest = self.dest / ".ge-install.json"
        self.rules = self.codex / "AGENTS.md"
        self.project.mkdir(parents=True)
        self.codex.mkdir()
        self.original = b"# My instructions\r\n"
        self.rules.write_bytes(self.original)
        with closing(sqlite3.connect(self.codex / "state_5.sqlite")) as db, db:
            db.execute("CREATE TABLE threads(id TEXT PRIMARY KEY, agent_path TEXT,"
                       "agent_role TEXT, source TEXT, cwd TEXT)")
            parent = json.dumps({"subagent": {"thread_spawn": {"parent_thread_id": "lead"}}})
            for role in ROLES:
                child = role != "lead"
                db.execute("INSERT INTO threads VALUES (?, ?, ?, ?, ?)",
                           (role, "/root/" + role if child else "/root",
                            role if child else None, parent if child else None, str(self.project)))

    def command(self, script, *args, actor="lead", denied=False):
        env = dict(os.environ, USERPROFILE=str(self.home), HOME=str(self.home),
                   CODEX_HOME=str(self.codex), CODEX_THREAD_ID=actor)
        result = subprocess.run([sys.executable, "-I", "-B", script, *args],
                                env=env, cwd=self.project, capture_output=True, timeout=30)
        self.assertEqual(result.returncode, int(denied), (args, result.stdout, result.stderr))
        return result.stdout

    def install(self, *args, denied=False):
        self.command(ROOT / "setup_ge.py", "--home", self.home, *args, denied=denied)

    def daily(self, *args, actor="lead", denied=False):
        return json.loads(self.command(self.dest / "daily.py", *args, actor=actor, denied=denied))

    def assert_language(self, text, lang):
        self.assertTrue(text.strip())
        if lang == "zh":
            self.assertRegex(text, r"[一-鿿]")
        else:
            self.assertRegex(text, r"[A-Za-z]")
            self.assertNotRegex(text, r"[一-鿿]")

    def assert_install(self, lang):
        self.assertEqual(json.loads(self.manifest.read_bytes())["language"], lang)
        templates = ROOT / "integrations" / ("en" if lang == "en" else "")
        rules = self.rules.read_bytes()
        self.assertTrue(rules.startswith(self.original))
        self.assertEqual(rules.count(b"<!-- Genesis Evolution:begin -->"), 1)
        self.assertIn((templates / "rules.md").read_bytes().strip(), rules)
        self.assert_language(rules.decode("utf-8"), lang)
        for role in ROLES[1:]:
            installed = (self.codex / "agents" / (role + ".toml")).read_bytes()
            self.assertEqual(installed, (templates / "agents" / (role + ".toml")).read_bytes())
            self.assert_language(installed.decode("utf-8"), lang)

    def test_both_languages_all_roles_and_guides(self):
        for lang in ("en", "zh"):
            self.install("--lang", lang)
            self.assert_install(lang)
            library = ROOT / "library" / ("en" if lang == "en" else "")
            for role in ROLES:
                for skill in GUIDES:
                    with self.subTest(lang=lang, role=role, skill=skill):
                        data = self.daily("guide", role, skill, actor=role)
                        self.assertEqual((data["role"], data["skill"]), (role, skill))
                        expected = (library / (skill + ".md")).read_bytes().decode("utf-8")
                        self.assertEqual(data["guide"], expected)
                        for field in ("scope", "rule", "guide"):
                            self.assert_language(data[field], lang)
            self.daily("guide", "tester", "bug", denied=True)

    def test_default_reinstall_switch_and_uninstall(self):
        self.install()
        self.assert_install("zh")
        for lang in ("en", "zh"):
            self.install("--lang", lang)
            self.assert_install(lang)
            state = self.manifest.read_bytes()
            self.install()
            self.assert_install(lang)
            self.assertEqual(self.manifest.read_bytes(), state)
        self.install("--uninstall")
        self.assertEqual(self.rules.read_bytes(), self.original)

    def test_switch_reuses_project_feedback_and_localizes_advice(self):
        self.install("--lang", "zh")
        self.daily("auto", "on")
        self.daily("auto", "bug", "boundary", "fail")
        ticket = self.daily("auto", "bug", "boundary", "pass")["id"]
        self.daily("verify", str(ticket), "accept", actor="tester")
        database = self.dest / ".daily" / "events.sqlite3"
        for lang in ("zh", "en", "zh"):
            before = database.read_bytes()
            self.install("--lang", lang)
            self.assertEqual(database.read_bytes(), before)
            self.assertTrue(self.daily("auto", "status")["enabled"])
            checks = self.daily("guide", "lead", "bug")["local_checks"]
            self.assertEqual([item["tag"] for item in checks], ["boundary"])
            self.assert_language(checks[0]["advice"], lang)
            self.assertEqual(self.daily("status")["active"], checks)

    def test_diagnostics_and_help_follow_language(self):
        for lang in ("zh", "en"):
            self.install("--lang", lang)
            for tool in ("daily", "vault", "engineering", "doctor", "setup_ge"):
                message = self.command(self.dest / (tool + ".py"), "--help")
                self.assert_language(message.decode("utf-8"), lang)
            report = self.command(self.dest / "doctor.py").decode("utf-8")
            self.assert_language(report, lang)
            self.assertNotIn("[FAIL]", report)
            self.assertIn("[OK] Codex", report)

    def test_invalid_selection_is_non_destructive(self):
        self.install("--lang", "en")
        before = self.manifest.read_bytes(), self.rules.read_bytes()
        result = subprocess.run(
            [sys.executable, "-I", "-B", ROOT / "setup_ge.py", "--home", self.home, "--lang", "xx"],
            capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 2)
        self.assertEqual((self.manifest.read_bytes(), self.rules.read_bytes()), before)

    def test_verified_supplements_follow_language_without_rewriting_history(self):
        import sys
        from unittest.mock import patch
        with patch.object(sys, "path", [str(ROOT), *sys.path]):
            import ge_paths
            ge_paths.activate()
            import evolution
        self.install("--lang", "zh")
        with closing(evolution.open_db(self.dest)) as db, db:
            for skill in GUIDES:
                examples = sorted(k for k in evolution.EXAMPLES if k.startswith("train_" + skill + "_"))
                item = dict(pin=evolution.pin(self.dest, skill), training={"policy": "probe"},
                            examples=examples, guide=evolution.CARDS[skill])
                h = evolution.digest(item)
                db.execute("INSERT INTO versions VALUES(?,?,?,?)", (skill, 2, evolution.pack(item), h))
                detail = {"validator": {"role": "tester"}, "release": h}
                for action in ("verify", "promote"):
                    evolution.event(db, skill, action, 2, detail)
        path = evolution.dbpath(self.dest)
        before = path.read_bytes()
        for lang in ("en", "zh"):
            self.install("--lang", lang)
            for skill in GUIDES:
                data = self.daily("guide", "lead", skill)
                self.assertEqual(data["version"], 2)
                self.assert_language(data["guide"].split("## ")[-1], lang)
                self.assertIn("Verified supplementary checks" if lang == "en" else "已验证的补充检查",
                              data["guide"])
            self.assertEqual(path.read_bytes(), before)

    def test_modified_english_guide_blocks_read_and_switch(self):
        self.install("--lang", "en")
        file = self.dest / "library" / "en" / "bug.md"
        file.write_bytes(file.read_bytes() + b"\nUnexpected edit\n")
        self.assertEqual(self.daily("guide", "lead", "bug", denied=True), {"available": False})
        protected = (file, self.manifest, self.rules, self.codex / "agents" / "tester.toml")
        before = [path.read_bytes() for path in protected]
        self.install("--lang", "zh", denied=True)
        self.assertEqual([path.read_bytes() for path in protected], before)


if __name__ == "__main__":
    unittest.main()
