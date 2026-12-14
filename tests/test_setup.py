"""Installation tests never target the current user's Codex home."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import setup_ge as ge


class Setup(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name) / "新用户 [A]"
        self.codex = self.home / ".codex"
        self.codex.mkdir(parents=True)
        self.dest = self.codex / "genesis-v2"
        self.rules = self.codex / "AGENTS.md"
        self.rules.write_bytes(b"# existing\r\n")

    def run_cli(self, name, *args, code=0):
        cmd = [sys.executable, "-I", "-B", str(ROOT / name)]
        if name.endswith(".cmd"):
            cmd = [str(ROOT / name)]
        r = subprocess.run([*cmd, "--home", str(self.home), *args],
                           capture_output=True, timeout=30)
        self.assertEqual(r.returncode, code, (r.stdout, r.stderr))
        return r.stdout

    def test_roundtrip(self):
        self.run_cli("setup_ge.py")
        self.assertIn("变更 0 个文件".encode(), self.run_cli("setup_ge.py"))
        self.assertIn("核心文件校验通过".encode(), self.run_cli("doctor.py"))
        data = self.dest / ".daily"
        data.mkdir()
        (data / "example").write_bytes(b"keep")
        self.rules.write_bytes(self.rules.read_bytes() + b"extra")
        self.run_cli("setup_ge.py", "--uninstall")
        self.assertEqual(self.rules.read_bytes(), b"# existing\r\nextra")
        self.assertEqual((data / "example").read_bytes(), b"keep")
        self.assertFalse((self.codex / "agents/tester.toml").exists())
        self.assertFalse((self.dest / "daily.py").exists())
        self.assertIn("变更 0 个文件".encode(), self.run_cli("setup_ge.py", "--uninstall"))

    @unittest.skipUnless(os.name == "nt", "Windows launcher")
    def test_launcher(self):
        self.run_cli("install.cmd")
        self.assertTrue((self.dest / "doctor.py").exists())

    def test_conflicting_role_and_existing_rules(self):
        agents = self.codex / "agents"
        agents.mkdir()
        other = agents / "user.toml"
        other.write_bytes(b'name = "tester"')
        self.run_cli("setup_ge.py", code=1)
        self.assertFalse(self.dest.exists())
        self.assertEqual(other.read_bytes(), b'name = "tester"')
        other.unlink()
        self.rules.write_bytes(b"# Genesis Evolution V2.0")
        self.run_cli("setup_ge.py", code=1)
        self.assertFalse(self.dest.exists())

    def test_local_edit_protected_and_reported(self):
        self.run_cli("setup_ge.py")
        file = self.dest / "daily.py"
        file.write_bytes(b"# customized")
        self.run_cli("doctor.py", code=1)
        self.run_cli("setup_ge.py", code=1)
        self.run_cli("setup_ge.py", "--uninstall", code=1)
        self.assertEqual(file.read_bytes(), b"# customized")

    def test_override_blocks_install(self):
        (self.codex / "AGENTS.override.md").write_bytes(b"# custom")
        self.run_cli("setup_ge.py", code=1)
        self.assertFalse(self.dest.exists())

    def test_modified_rules_stop_uninstall(self):
        self.run_cli("setup_ge.py")
        edited = self.rules.read_bytes().replace(b"Genesis Evolution", b"modified")
        self.rules.write_bytes(edited)
        self.run_cli("setup_ge.py", "--uninstall", code=1)
        self.assertEqual(self.rules.read_bytes(), edited)
        self.assertTrue((self.dest / "daily.py").is_file())

    def test_recovery_on_write_failure(self):
        changes = ge.plan(self.codex, False)
        original = ge.replace
        def inject(path, before, after):
            if path.name == ".ge-install.json":
                raise OSError("simulated write failure")
            original(path, before, after)
        with patch.object(ge, "replace", inject), self.assertRaises(OSError):
            ge.apply(changes)
        self.assertEqual(self.rules.read_bytes(), b"# existing\r\n")
        self.assertFalse(any(f.is_file() for f in self.dest.rglob("*")))

    def test_release_upgrade_and_checksum(self):
        self.run_cli("setup_ge.py")
        release = self.home / "new"
        shutil.copytree(self.dest, release)
        with patch.object(ge, "SOURCE", release):
            f = release / "daily.py"
            f.write_bytes(f.read_bytes() + b"\n# update\n")
            ge.apply(ge.plan(self.codex, False))
            self.assertEqual(f.read_bytes(), (self.dest / "daily.py").read_bytes())
            (release / "library/test.md").write_bytes(b"bad")
            with self.assertRaisesRegex(ValueError, "checksum"):
                ge.plan(self.codex, False)

    def test_hardlink_source_only(self):
        link = self.home / "copy"
        os.link(self.rules, link)
        self.assertEqual(ge.read(link, source=True), b"# existing\r\n")
        with self.assertRaises(ValueError):
            ge.plan(self.codex, False)

    def test_in_place_uninstall_preserves_source(self):
        self.dest.mkdir()
        for name in ge.FILES:
            file = self.dest / name
            file.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(ge.source_path(ROOT, name), file)
        with patch.object(ge, "SOURCE", self.dest):
            ge.apply(ge.plan(self.codex, False))
            ge.apply(ge.plan(self.codex, True))
        self.assertTrue(all((self.dest / f).is_file() for f in ge.FILES))
