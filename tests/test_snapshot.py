"""Exercise installed snapshot analysis using only disposable Git repositories."""
import os
import shutil
import subprocess
import unittest

import test_context


@unittest.skipUnless(shutil.which("git"), "Git is required for snapshot integration tests")
class Snapshot(unittest.TestCase):
    cli = test_context.Context.cli
    install = test_context.Context.install
    call = test_context.Context.call

    def setUp(self):
        test_context.Context.setUp(self)
        self.env = {k: v for k, v in self.env.items() if not k.upper().startswith("GIT_")}
        self.env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)

    def git(self, *args, root=None):
        result = subprocess.run(
            ["git", "-c", "user.name=Fixture", "-c", "user.email=test@example.invalid",
             "-c", "commit.gpgSign=false", *args],
            cwd=root or self.src, env=self.env, capture_output=True, timeout=15, check=True,
        )
        return result.stdout.decode("utf8").strip()

    def commit(self, root=None):
        self.git("init", "--quiet", root=root)
        self.git("add", "--all", root=root)
        self.git("commit", "--quiet", "-m", "Fixture", root=root)
        return self.git("rev-parse", "HEAD", root=root)

    def test_hardlink_alias_is_never_the_source_of_edges(self):
        (self.src / "other.py").write_text("pass", encoding="utf8")
        revision = self.commit()
        outside = self.home / "outside.py"
        outside.write_text("import other", encoding="utf8")
        entry = self.src / "main.py"
        entry.unlink()
        os.link(outside, entry)
        os.link(outside, self.src / "linked.log")
        live = self.call("map", "src", "main.py")["rows"][0]
        self.assertTrue(live["name_only"])
        self.assertEqual(live["imports"], [])
        self.call("log", "src/linked.log", "other", denied=True)
        view = self.call("map-head", "src", "main.py")
        self.assertEqual(view["source"], "git-head")
        self.assertEqual(view["commit"], revision)
        self.assertEqual(view["rows"][0]["imports"], ["util.py"])
        self.assertEqual(outside.read_bytes(), b"import other")
        self.assertTrue(entry.samefile(outside))

    def test_snapshot_is_filtered_and_does_not_execute_project_code(self):
        marker = self.home / "unexpected.txt"
        (self.src / "main.py").write_text(
            f"import util\nopen({str(marker)!r},'w').close()\n", encoding="utf8")
        (self.src / "removed.py").touch()
        revision = self.commit()
        (self.src / "removed.py").unlink()
        (self.src / "untracked.py").touch()
        (self.src / "main.py").write_text("import untracked", encoding="utf8")
        self.git("add", "main.py")
        view = self.call("map-head", "src")
        rows = {row["file"]: row for row in view["rows"]}
        self.assertEqual(set(rows), {"README.md", "main.py", "util.py", "test_util.py"})
        self.assertEqual(rows["main.py"]["imports"], ["util.py"])
        self.assertEqual(view["commit"], revision)
        self.assertFalse(marker.exists())

    def test_git_environment_does_not_redirect_snapshot(self):
        expected = self.commit()
        other = self.home / "external"
        other.mkdir()
        (other / "main.py").write_text("import test_util", encoding="utf8")
        self.assertNotEqual(expected, self.commit(other))
        self.env.update(GIT_DIR=str(other / ".git"), GIT_WORK_TREE=str(other),
                        GIT_OBJECT_DIRECTORY=str(other / ".git" / "objects"),
                        GIT_COMMON_DIR=str(other / ".git"))
        view = self.call("map-head", "src", "main.py")
        self.assertEqual(view["commit"], expected)
        self.assertEqual(view["rows"][0]["imports"], ["util.py"])

    def test_scope_and_identity_are_mandatory(self):
        self.call("map-head", "src", denied=True)
        self.commit()
        (self.src / "child").mkdir()
        for path in ("..", "../src", "src/child", "src/.git", str(self.src)):
            self.call("map-head", path, denied=True)
        self.env["CODEX_THREAD_ID"] = "foreign"
        self.call("map-head", "src", denied=True)
        self.env["CODEX_THREAD_ID"] = "next"
        self.install("--profile", "basic")
        self.call("map-head", "src", denied=True)

    def test_gitfile_cannot_point_outside_project(self):
        outside = self.home / "external"
        outside.mkdir()
        (outside / "main.py").write_text("import util", encoding="utf8")
        self.commit(outside)
        (self.src / ".git").write_text(f"gitdir: {outside / '.git'}\n", encoding="utf8")
        self.call("map-head", "src", denied=True)

    def test_project_bin_is_never_selected(self):
        expected = self.commit()
        folder = self.project / "bin"
        folder.mkdir()
        placeholder = folder / ("git.exe" if os.name == "nt" else "git")
        placeholder.touch()
        placeholder.chmod(0o755)
        self.env["PATH"] = str(folder) + os.pathsep + self.env["PATH"]
        self.assertEqual(self.call("map-head", "src")["commit"], expected)

    def test_external_object_stores_are_rejected(self):
        self.commit()
        marker = self.src / ".git/objects/info/alternates"
        marker.write_text(str(self.home), encoding="utf8")
        self.call("map-head", "src", denied=True)
