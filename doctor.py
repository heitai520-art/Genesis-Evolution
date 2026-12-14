"""Read-only installation diagnostics. Never print credentials or thread IDs."""
from contextlib import closing
import hashlib
import os
from pathlib import Path
import shutil
import sqlite3
import sys

if sys.version_info < (3, 11):
    sys.exit("需要 Python 3.11 或更高版本。 Python 3.11+ required.")
import tomllib
sys.path.insert(0, str(Path(__file__).resolve().parent))
import engineering
import setup_ge
import ge_locale


def main():
    zh = setup_ge.cli_language() == "zh"
    parser = setup_ge.Parser("zh" if zh else "en",
                             "只读检查安装文件、角色和可选依赖。" if zh else __doc__)
    home = (parser.parse_args().home or Path.home()).absolute()
    codex = home / ".codex"
    root = codex / "genesis-v2"
    failures = []
    try:
        setup_ge.read(root / ".ge-install.json")
        selected = ge_locale.language(root)
        templates = setup_ge.templates(root, selected)
    except (OSError, ValueError, TypeError, KeyError):
        print("[FAIL] 安装清单无效，无法确定当前语言。" if zh else "[FAIL] Invalid installation manifest or language.")
        return 1

    def check(label, probe, hint, optional=False):
        try:
            ok = bool(probe())
        except (OSError, ValueError, KeyError, TypeError, sqlite3.Error, SyntaxError, RuntimeError):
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
            return row and row[2] and Path(row[2]).samefile(Path.cwd()) and (
                (row[0] in (None, "/root") and not row[1]) or row[1] in setup_ge.ROLES)

    def role_ok(name):
        content = setup_ge.read(codex / "agents" / (name+".toml"))
        role = tomllib.loads(content.decode("utf-8-sig")) if content else {}
        return (role.get("name") == name and role.get("description") and
                role.get("developer_instructions") and
                content == setup_ge.read(templates / "agents" / (name+".toml")))

    label = ("中文" if selected == "zh" else "英文") if zh else ("Chinese" if selected == "zh" else "English")
    print(f"Genesis Evolution 2.2 | Python {sys.version.split()[0]} | {label}")
    check("Windows", lambda: os.name == "nt", "DPAPI 需要 Windows" if zh else "Windows required for DPAPI")
    check("安装文件" if zh else "Installation", lambda: setup_ge.read(root / ".ge-install.json") and
          not setup_ge.plan(codex, False), "运行 install.cmd 或检查本地修改" if zh else "Run install.cmd or resolve local changes")
    check("六类双语指南校验" if zh else "Six guides in both languages", lambda: all(
        hashlib.sha256(setup_ge.read(root / "library" / prefix / (k+".md")) or b"").hexdigest() == v
        for prefix, pins in (("", engineering.PINS), ("en", engineering.EN_PINS)) for k, v in pins.items()),
          "请恢复原始指南及换行格式" if zh else "Restore the original guides and line endings")
    check("主会话规则" if zh else "Lead rules", lambda: (
          setup_ge.BEGIN + b"\n" + (setup_ge.read(templates / "rules.md") or b"").strip() + b"\n" + setup_ge.END
          ) in (setup_ge.read(codex / "AGENTS.md") or b"") and not (codex / "AGENTS.override.md").exists(),
          "检查全局规则" if zh else "Check global instructions")
    for name in setup_ge.ROLES:
        check(name, lambda: role_ok(name), "检查角色 TOML 文件和模板" if zh else "Check agent TOML and template")
    check("Codex 项目会话" if zh else "Codex project session", session,
          "请在新建 Codex 会话的项目根目录运行" if zh else "Run in a new Codex session at its project root", True)
    check("可选组件 Node.js" if zh else "Optional Node.js", lambda: shutil.which("node"),
          "仅网页评估需要" if zh else "Only needed for web evaluation", True)
    check("可选组件 Playwright" if zh else "Optional Playwright", lambda: (home /
          ".cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright/package.json").is_file(),
          "未检测到 Codex 中的 Playwright，网页评估还需要 Chrome" if zh else
          "Playwright missing from Codex runtime. Web evaluation also requires Chrome", True)
    check("可选组件 Chrome" if zh else "Optional Chrome", lambda: shutil.which("chrome") or any(
        (Path(os.environ[key]) / "Google/Chrome/Application/chrome.exe").is_file()
        for key in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA") if key in os.environ),
        "标准路径下未检测到 Chrome" if zh else "Chrome not found in standard locations", True)
    if failures:
        print("核心检查失败。" if zh else "Core checks failed.")
    else:
        print("核心文件校验通过。请新建 Codex 会话。" if zh else "Core files verified. Start a new Codex session.")
    return int(bool(failures))


if __name__ == "__main__":
    sys.exit(main())
