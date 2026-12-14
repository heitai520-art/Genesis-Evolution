"""Optional browser resolution tests. Only synthetic dependencies are executed here."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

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
