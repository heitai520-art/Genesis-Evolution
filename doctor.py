"""Read-only installation diagnostics. Never print credentials or thread IDs."""
import json
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys

if sys.version_info < (3, 11):
    sys.exit("需要 Python 3.11 或更高版本。 Python 3.11+ required.")
import tomllib
sys.path.insert(0, str(Path(__file__).resolve().parent))
import engineering
import setup_ge
import ge_locale
from ge_session import probe


def playwright():
    """The helper inspects metadata only; never execute a discovered project package."""
    node = shutil.which("node")
    if not node:
        return False, "no_node"
    helper = setup_ge.source_path(setup_ge.SOURCE, "playwright_runtime.cjs")
    try:
        result = subprocess.run([node, str(helper), "--check"], capture_output=True, timeout=5,
                                env={k: v for k, v in os.environ.items() if k.upper() != "NODE_OPTIONS"})
        report = json.loads(result.stdout)
        if not result.returncode and report.get("available") is True:
            return True, report.get("source")
        return False, report.get("reason", "not_found")
    except (OSError, subprocess.TimeoutExpired, ValueError, AttributeError):
        return False, "probe_failed"


def main():
    zh = setup_ge.cli_language() == "zh"
    parser = setup_ge.Parser("zh" if zh else "en",
                             "只读检查安装文件、角色和可选依赖。" if zh else __doc__)
    args = parser.parse_args()
    home = (args.home or Path.home()).absolute()
    failures = []
    try:
        codex, scope = setup_ge.resolve_target(args)
        root = codex / "genesis-v2"
        raw = setup_ge.read(root / ".ge-install.json")
        state = json.loads(raw) if raw else {}
        if not isinstance(state, dict) or (raw and state.get("scope", "global") != scope):
            raise ValueError("Invalid scope")
        profile = state.get("profile", "advanced" if raw else "standard")
        if profile not in setup_ge.PROFILES:
            raise ValueError("Invalid profile")
        selected = ge_locale.language(root)
        templates = setup_ge.templates(root, selected)
    except (OSError, ValueError, TypeError, KeyError):
        print("[FAIL] 项目目录、安装清单或语言无效。" if zh else "[FAIL] Invalid project directory, manifest or language.")
        return 1

    def check(label, probe, hint, optional=False):
        try:
            ok = bool(probe())
        except (OSError, ValueError, KeyError, TypeError, SyntaxError, RuntimeError):
            ok = False
        if not ok and not optional:
            failures.append(label)
        print(("[OK] " if ok else "[WARN] " if optional else "[FAIL] ") +
              label + ("" if ok else " - " + hint))

    def role_ok(name):
        content = setup_ge.read(codex / "agents" / (name+".toml"))
        role = tomllib.loads(content.decode("utf-8-sig")) if content else {}
        return (role.get("name") == name and role.get("description") and
                role.get("developer_instructions") and
                content == setup_ge.render(setup_ge.read(templates / "agents" / (name+".toml")) or b"",
                                           name+".toml", scope, profile, selected))

    label = ("中文" if selected == "zh" else "英文") if zh else ("Chinese" if selected == "zh" else "English")
    print(f"Genesis Evolution 3.0 | Python {sys.version.split()[0]} | {label} | {scope} | {profile}")
    if scope == "project":
        print("项目角色仅在已信任的项目中加载。本检测只核对文件。" if zh else
              "Project roles require a trusted project. This check verifies files only.")
    check("Windows", lambda: os.name == "nt", "DPAPI 需要 Windows" if zh else "Windows required for DPAPI")
    check("安装文件" if zh else "Installation", lambda: setup_ge.read(root / ".ge-install.json") and
          not setup_ge.plan(codex, False, scope=scope), "运行 install.cmd 或检查本地修改" if zh else "Run install.cmd or resolve local changes")
    check("六类双语指南校验" if zh else "Six guides in both languages", lambda: all(
        hashlib.sha256(setup_ge.read(root / "library" / prefix / (k+".md")) or b"").hexdigest() == v
        for prefix, pins in (("", engineering.PINS), ("en", engineering.EN_PINS)) for k, v in pins.items()),
          "请恢复原始指南及换行格式" if zh else "Restore the original guides and line endings")
    rules = setup_ge.rules_path(codex, scope)
    check("主会话规则" if zh else "Lead rules", lambda: (
          setup_ge.BEGIN + b"\n" + setup_ge.render(setup_ge.read(templates / "rules.md") or b"",
          "rules.md", scope, profile, selected).strip() + b"\n" + setup_ge.END
          ) in (setup_ge.read(rules) or b"") and not rules.with_name("AGENTS.override.md").exists(),
          "检查项目或全局规则" if zh else "Check project or global instructions")
    for name in setup_ge.ROLES:
        check(name, lambda: role_ok(name), "检查角色 TOML 文件和模板" if zh else "Check agent TOML and template")
    valid, code = probe(home / ".codex")
    if valid and scope == "project" and not codex.parent.samefile(Path.cwd()):
        valid, code = False, "project_mismatch"
    help_text = {
        "no_thread": ("当前终端没有会话身份", "No Codex thread in this terminal"),
        "no_database": ("未找到本地会话库", "Local Codex state not found"),
        "unsupported_schema": ("会话库结构不兼容", "Incompatible Codex database schema"),
        "database_unavailable": ("会话库不可用", "Codex database unavailable"),
        "project_mismatch": ("当前目录与会话项目不一致", "Working directory differs from the project"),
    }.get(code, ("无法验证会话身份", "Unverified session identity"))
    degraded = code in ("no_thread", "no_database", "unsupported_schema", "database_unavailable")
    if degraded:
        fallback = ("只读指南模式。请从 Codex 会话项目根目录重试" if zh else
                    "Read-only guides only. Retry from the Codex project root")
    else:
        fallback = "拒绝访问。请检查实际角色和项目根目录。" if zh else "Access denied. Check your role and project root."
    check("Codex 项目会话" if zh else "Codex project session", lambda: valid,
          f"{help_text[0 if zh else 1]} [{code}]. {fallback}", degraded)
    check("可选组件 Node.js" if zh else "Optional Node.js", lambda: shutil.which("node"),
          "仅网页评估需要" if zh else "Only needed for web evaluation", True)
    available, detail = playwright()
    check(("可选组件 Playwright" if zh else "Optional Playwright") + f" [{detail}]", lambda: available,
          "检查 GE_PLAYWRIGHT_PATH 或本地 Playwright 安装" if zh else
          "Check GE_PLAYWRIGHT_PATH or the local Playwright installation", True)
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
