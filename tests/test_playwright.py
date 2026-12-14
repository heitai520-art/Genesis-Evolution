"""Optional browser resolution tests. Only synthetic dependencies are executed here."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import sys

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "experimental" if (ROOT / "experimental/playwright_runtime.cjs").exists() else ROOT
NODE = shutil.which("node")


@unittest.skipUnless(NODE, "Node.js is optional")
class PlaywrightDiscovery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.root = self.home / "安装 [A]"
        self.helper = self.root / "experimental/playwright_runtime.cjs"
        self.helper.parent.mkdir(parents=True)
        shutil.copyfile(SOURCE / self.helper.name, self.helper)
        self.local = self.root / "node_modules/playwright"
        self.cache = self.home / ".cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright"
        self.env = dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home))
        self.env.pop("GE_PLAYWRIGHT_PATH", None)
        self.env.pop("NODE_OPTIONS", None)
        self.env.pop("GE_BROWSER_PATH", None)

    def package(self, dest, content="throw Error('do not load during detection')"):
        dest.mkdir(parents=True, exist_ok=True)
        (dest / "package.json").write_text('{"name":"playwright"}', encoding="utf8")
        (dest / "index.js").write_text(content, encoding="utf8")

    def probe(self):
        output = subprocess.check_output([NODE, self.helper, "--check"], env=self.env,
                                         cwd=self.home, timeout=15)
        result = json.loads(output)
        self.assertEqual(set(result), {"available", "source", "reason"})
        return result

    def test_missing_and_no_working_directory_search(self):
        self.package(self.home / "node_modules/playwright")
        self.assertEqual(self.probe(), dict(available=False, source=None, reason="not_found"))

    def test_local_precedes_cache_in_both_layouts(self):
        self.package(self.cache)
        self.assertEqual(self.probe()["source"], "codex")
        self.package(self.local)
        self.assertEqual(self.probe()["source"], "local")
        self.helper = self.helper.rename(self.root / self.helper.name)
        self.assertEqual(self.probe()["source"], "local")

    def test_override_never_silently_falls_back(self):
        self.package(self.local)
        self.package(self.cache)
        for folder in (self.cache, self.cache / "index.js"):
            self.env["GE_PLAYWRIGHT_PATH"] = str(folder)
            self.assertEqual(self.probe()["source"], "explicit")
        for folder in ("node_modules/playwright", str(self.home / "missing")):
            self.env["GE_PLAYWRIGHT_PATH"] = folder
            self.assertEqual(self.probe(), dict(available=False, source=None, reason="invalid_override"))

    def test_fallback_to_bundled_chromium(self):
        self.package(self.local, """
const attempts = [];
exports.chromium = { launch(options) {
  attempts.push(options);
  if (options.channel === 'chrome') throw Error('Chrome unavailable');
  return attempts;
}};
""")
        attempts = subprocess.check_output([NODE, "-e",
            "require(process.argv[1]).launch().then(v=>console.log(JSON.stringify(v)))",
            self.helper], env=self.env, cwd=self.home, timeout=15)
        self.assertEqual(json.loads(attempts), [{"channel": "chrome", "headless": True},
                                                {"headless": True}])

    def deep(self, expected=1):
        result = subprocess.run([NODE, self.helper, "--deep"], env=self.env, cwd=self.home,
                                capture_output=True, timeout=15)
        self.assertEqual(result.returncode, expected)
        return json.loads(result.stdout)

    def test_discovered_package_can_fail_to_load(self):
        self.package(self.local)
        self.assertTrue(self.probe()["available"])
        self.assertEqual(self.deep(), dict(loaded=False, launched=False, page=False, reason="load_failed"))

    def test_explicit_path_never_falls_back(self):
        self.package(self.local, """
exports.chromium = { launch(options) {
  if (options.executablePath === process.env.GE_BROWSER_PATH) throw Error('explicit');
  return {};
}};
""")
        for value in ("relative.exe", str(self.home / "missing.exe"), str(self.home)):
            self.env["GE_BROWSER_PATH"] = value
            self.assertEqual(self.deep()["reason"], "invalid_browser_path")
        self.env["GE_BROWSER_PATH"] = NODE
        result = self.deep()
        self.assertTrue(result["loaded"])
        self.assertEqual(result["reason"], "explicit_launch_failed")
        self.assertFalse(result["launched"])

    def test_page_validated_and_browser_closed_on_failure(self):
        self.package(self.local, """
exports.chromium = { async launch(options) {
  return { async newPage() {
    return {async setContent(html) { if (!html.includes('Genesis')) throw Error(); },
            async evaluate() { return process.env.PAGE_TEXT; }};
  }, async close() {require('node:fs').writeFileSync('closed', 'yes');} };
}};
""")
        closed = self.home / "closed"
        self.env["PAGE_TEXT"] = "wrong"
        self.assertEqual(self.deep()["reason"], "page_failed")
        self.assertTrue(closed.exists())
        closed.unlink()
        self.env["PAGE_TEXT"] = "Genesis"
        self.assertEqual(self.deep(0), dict(loaded=True, launched=True, page=True, reason="ok"))
        self.assertTrue(closed.exists())

class DiagnosticTests(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, str(ROOT))
        self.addCleanup(sys.path.pop, 0)
        import doctor
        self.doctor = doctor

    def test_python_command_executes_instead_of_only_resolving(self):
        self.assertTrue(self.doctor.python_command([sys.executable]))
        with patch.object(self.doctor.subprocess, "run", side_effect=subprocess.TimeoutExpired("python", 5)):
            self.assertFalse(self.doctor.python_command([sys.executable]))
            self.assertEqual(self.doctor.deep_check(), {"reason": "timeout"})

    def test_shallow_never_loads_and_bad_page_fails_deep(self):
        with patch.object(self.doctor, "playwright", return_value=(True, "local")), \
             patch.object(self.doctor, "python_command", return_value=True), \
             patch.object(self.doctor, "deep_check", return_value=dict(
                 loaded=True, launched=True, page=False, reason="page_failed")) as run, \
             patch("builtins.print") as output:
            self.assertTrue(self.doctor.environment(False, False))
            run.assert_not_called()
            self.assertFalse(self.doctor.environment(True, True))
            run.assert_called_once()
            self.assertIn("page_failed", str(output.call_args_list))
