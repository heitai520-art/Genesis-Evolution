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


def diagnostic_args(zh):
    parser = setup_ge.Parser("zh" if zh else "en",
                             "只读检查安装文件、角色和可选依赖。" if zh else __doc__)
    parser.add_argument("--deep", action="store_true",
                        help="加载可信 Playwright 并实际启动浏览器检查本地页面" if zh else
                        "Load trusted Playwright and launch a browser to check a local page")
    return parser.parse_args()


def python_command(command):
    exe = shutil.which(command[0])
    if not exe:
        return False
    try:
        result = subprocess.run([exe, *command[1:], "-I", "-B", "-S", "-c",
                                 "import sys; print(int(sys.version_info >= (3,11)))"],
                                capture_output=True, timeout=5)
        return result.returncode == 0 and result.stdout.strip() == b"1"
    except (OSError, subprocess.TimeoutExpired):
        return False


def deep_check():
    helper = setup_ge.source_path(setup_ge.SOURCE, "playwright_runtime.cjs")
    try:
        proc = subprocess.run([shutil.which("node") or "node", str(helper), "--deep"],
                              capture_output=True, timeout=32,
                              env={k: v for k, v in os.environ.items() if k.upper() != "NODE_OPTIONS"})
        report = json.loads(proc.stdout)
        if not isinstance(report, dict):
            return {}
        if proc.returncode and report.get("reason") == "ok":
            return {}
        return report
    except subprocess.TimeoutExpired:
        return {"reason": "timeout"}
    except (OSError, ValueError):
        return {}


def environment(zh, deep):
    def report(label, ok, optional=True):
        print(("[OK] " if ok else "[WARN] " if optional else "[FAIL] ") + label)

    commands = []
    for command in (["python"], ["py", "-3"]):
        ok = python_command(command)
        commands.append(ok)
        report(" ".join(command) + (" 命令实测 3.11+" if zh else " command test 3.11+"), ok)
    if not any(commands):
        print("[WARN] 请安装 Python 3.11+ 并重新打开终端。" if zh else
              "[WARN] Install Python 3.11+ and reopen the terminal.")
    report("可选组件 Node.js" if zh else "Optional Node.js", bool(shutil.which("node")))
    available, detail = playwright()
    report(("Playwright 包发现" if zh else "Playwright package discovery") + f" [{detail}]", available)
    if not available:
        print("[WARN] 检查 Node.js、GE_PLAYWRIGHT_PATH 或 Playwright 安装。" if zh else
              "[WARN] Check Node.js, GE_PLAYWRIGHT_PATH or the Playwright installation.")
    if "GE_BROWSER_PATH" in os.environ:
        path = Path(os.environ["GE_BROWSER_PATH"])
        valid = path.is_absolute() and path.is_file() and os.access(path, os.X_OK)
        report("GE_BROWSER_PATH " + ("绝对可执行文件路径" if zh else "absolute executable path"),
               valid and (os.name != "nt" or path.suffix.lower() == ".exe"))
    else:
        report("Chrome " + ("标准位置" if zh else "standard location"), bool(shutil.which("chrome") or any(
            (Path(os.environ[key]) / "Google/Chrome/Application/chrome.exe").is_file()
            for key in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA") if key in os.environ)))
    if not deep:
        print("[INFO] 未加载 Playwright 或启动浏览器。仅在可信环境中运行 --deep。" if zh else
              "[INFO] Package loading and browser launch untested. Use --deep only in a trusted environment.")
        return True
    data = deep_check() if available else {}
    reason = data.get("reason")
    hints = {
        "load_failed": ("检查 Playwright 模块与依赖", "Check Playwright module and dependencies"),
        "invalid_browser_path": ("检查 GE_BROWSER_PATH 绝对路径", "Check absolute GE_BROWSER_PATH"),
        "explicit_launch_failed": ("指定浏览器启动失败，不自动回退", "Explicit browser failed, no fallback"),
        "launch_failed": ("检查 Chrome 或配套 Chromium", "Check Chrome or bundled Chromium"),
        "page_failed": ("本地页面验证失败", "Local page verification failed"),
        "close_failed": ("浏览器关闭失败", "Browser close failed"),
        "timeout": ("检测超时", "Diagnostic timed out"),
    }
    loaded = data.get("loaded") is True
    started = loaded and data.get("launched") is True
    verified = started and data.get("page") is True and reason == "ok"
    report("Playwright 模块加载" if zh else "Playwright module load", loaded, False)
    report("浏览器实际启动" if zh else "Browser launch", started, False)
    report("本地页面与关闭" if zh else "Local page and shutdown", verified, False)
    if not verified:
        code = reason if isinstance(reason, str) and reason in hints else "probe_failed"
        hint = hints.get(code, ("检查 Node.js 和 Playwright", "Check Node.js and Playwright"))
        print(f"[FAIL] {code} - {hint[0 if zh else 1]}")
    return verified


def main():
    zh = setup_ge.cli_language() == "zh"
    args = diagnostic_args(zh)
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
    print(f"Genesis Evolution 3.3 | Python {sys.version.split()[0]} | {label} | {scope} | {profile}")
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
        if code == "unsupported_schema":
            fallback += "。请检查 Genesis 与 Codex 版本兼容性，不要修改会话库" if zh else (
                ". Check Genesis/Codex compatibility. Do not edit the session database")
        elif code == "database_unavailable":
            fallback += "。请检查会话库权限与可用性" if zh else ". Check session database permissions and availability"
    else:
        fallback = "拒绝访问。请检查实际角色和项目根目录。" if zh else "Access denied. Check your role and project root."
    check("Codex 项目会话" if zh else "Codex project session", lambda: valid,
          f"{help_text[0 if zh else 1]} [{code}]. {fallback}", degraded)
    env_ok = environment(zh, args.deep)
    if failures:
        print("核心检查失败。" if zh else "Core checks failed.")
    else:
        print("核心文件校验通过。请新建 Codex 会话。" if zh else "Core files verified. Start a new Codex session.")
    return int(bool(failures) or not env_ok)


if __name__ == "__main__":
    sys.exit(main())
