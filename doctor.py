"""Read-only installation diagnostics. Never print credentials or thread IDs."""
import argparse
from contextlib import closing
import hashlib
import os
from pathlib import Path
import shutil
import sqlite3
import sys

if sys.version_info < (3, 11):
    sys.exit("Python 3.11+ required")
import tomllib
sys.path.insert(0, str(Path(__file__).resolve().parent))
import engineering
import setup_ge


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=Path, default=Path.home())
    home = parser.parse_args().home.absolute()
    codex = home / ".codex"
    root = codex / "genesis-v2"
    failures = []

    def check(label, probe, hint, optional=False):
        try:
            ok = bool(probe())
        except (OSError, ValueError, KeyError, TypeError, sqlite3.Error, SyntaxError):
            ok = False
        if not ok and not optional:
            failures.append(label)
        print(("[OK] " if ok else "[WARN] " if optional else "[FAIL] ") +
              label + ("" if ok else " - " + hint))

    def session():
        with closing(sqlite3.connect((codex / "state_5.sqlite").as_uri()+"?mode=ro",
                                     uri=True, timeout=1)) as db:
            row = db.execute("SELECT agent_path,agent_role,cwd,source FROM threads WHERE id=?",
                             (os.environ.get("CODEX_THREAD_ID"),)).fetchone()
            return row and row[2] and Path(row[2]).resolve() == Path.cwd().resolve() and (
                (row[0] in (None, "/root") and not row[1]) or row[1] in setup_ge.ROLES)

    def role_ok(name):
        content = setup_ge.read(codex / "agents" / (name+".toml"))
        role = tomllib.loads(content.decode("utf-8-sig")) if content else {}
        return (role.get("name") == name and role.get("description") and
                role.get("developer_instructions") and
                content == setup_ge.read(root / "integrations/agents" / (name+".toml")))

    print("Genesis Evolution 2.1 | Python " + sys.version.split()[0])
    check("Windows", lambda: os.name == "nt", "Windows required for DPAPI")
    check("Installation", lambda: setup_ge.read(root / ".ge-install.json") and
          not setup_ge.plan(codex, False), "Run install.cmd or resolve local changes")
    check("Six guide checksums", lambda: all(
        hashlib.sha256(setup_ge.read(root / "library" / (k+".md")) or b"").hexdigest() == v
        for k, v in engineering.PINS.items()), "Restore original guide bytes")
    check("lead rules", lambda: setup_ge.BEGIN in (setup_ge.read(codex / "AGENTS.md") or b"")
          and not (codex / "AGENTS.override.md").exists(), "Check global instructions")
    for name in setup_ge.ROLES:
        check(name, lambda: role_ok(name), "Check agents TOML and template")
    check("Codex project session", session, "Run in a fresh Codex project from its root", True)
    check("Optional Node.js", lambda: shutil.which("node"), "Only for web evaluation", True)
    check("Optional Playwright", lambda: (home /
          ".cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright/package.json").is_file(),
          "Codex runtime missing; web evaluation also requires Chrome", True)
    check("Optional Chrome", lambda: shutil.which("chrome") or any(
        (Path(os.environ[key]) / "Google/Chrome/Application/chrome.exe").is_file()
        for key in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA") if key in os.environ),
        "Chrome not found in standard locations", True)
    print("Core checks failed." if failures else "Core files verified. Start a new Codex session.")
    return int(bool(failures))


if __name__ == "__main__":
    sys.exit(main())
