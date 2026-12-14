"""Install Genesis Evolution without replacing user-owned Codex settings."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile

if sys.version_info < (3, 11):
    sys.exit("需要 Python 3.11 或更高版本。 Genesis Evolution requires Python 3.11 or newer.")
import tomllib

SOURCE = Path(__file__).absolute().parent
sys.path.insert(0, str(SOURCE))
from ge_paths import source_path

SKILLS = ("bug", "web", "review", "test", "db", "win")
ROLES = ("architect", "researcher", "implementer", "reviewer", "tester")
FILES = (
    "aftertask.py daily.py doctor.py engineering.py evolution.py flow.py handoff.py "
    "evolve_ge.py ge_optimizer.py context_ge.py ge_snapshot.py ge_graph.py ge_logs.py ge_locale.py hook_text.py ge_session.py ge_paths.py playwright_runtime.cjs "
    "holdout.cjs holdout.py judge.py lifecycle.py matchskills.py relay.py route.py "
    "setup_ge.py training.cjs training.py trends.py vault.py "
    "engine/analyze.py engine/evaluate.py engine/evolve.py engine/pilot.py "
).split()
for prefix in ("", "en/"):
    FILES.extend(f"library/{prefix}{name}.md" for name in SKILLS)
    FILES.append(f"integrations/{prefix}rules.md")
    FILES.extend(f"integrations/{prefix}agents/{name}.toml" for name in ROLES)
BEGIN = b"<!-- Genesis Evolution:begin -->"
END = b"<!-- Genesis Evolution:end -->"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read(path, directory=False, *, source=False):
    """Reject junctions, symlinks (even broken ones), devices and hard-linked targets."""
    for part in (*reversed(path.parents), path):
        try:
            info = part.lstat()
        except FileNotFoundError:
            return None
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError(f"Unsafe link: {part}")
        if part != path or directory:
            if not stat.S_ISDIR(info.st_mode):
                raise ValueError(f"Directory required: {part}")
        elif not stat.S_ISREG(info.st_mode) or (not source and info.st_nlink != 1):
            raise ValueError(f"Unsafe file: {part}")
    return True if directory else path.read_bytes()


def check_roles(codex, rules_dir):
    if read(rules_dir / "AGENTS.override.md") is not None:
        raise ValueError("AGENTS.override.md may shadow AGENTS.md. Review the override first.")
    config = read(codex / "config.toml")
    if config:
        agents = tomllib.loads(config.decode("utf-8-sig")).get("agents", {})
        if any(name in agents for name in ROLES):
            raise ValueError("Existing role in config.toml. Resolve the conflict manually.")
    folder = codex / "agents"
    if read(folder, directory=True):
        for file in folder.glob("*.toml"):
            role = tomllib.loads(read(file).decode("utf-8-sig")).get("name")
            if role in ROLES and file.name != f"{role}.toml":
                raise ValueError(f"Existing role {role} in {file}")


def merge_rules(original, state, rules):
    """Only replace an intact managed block. Leave all other bytes unchanged."""
    text = original or b""
    text.decode("utf-8-sig")
    if state:
        if text.count(BEGIN) != 1 or text.count(END) != 1:
            raise ValueError("Missing or duplicate Genesis markers in AGENTS.md")
        start = text.index(BEGIN)
        stop = text.index(END) + len(END)
        if digest(text[start:stop]) != state["block"]:
            raise ValueError("Modified Genesis block in AGENTS.md")
        if rules is None:
            prefix = text[:start].removesuffix(b"\n\n")
            result = prefix + text[stop:].removeprefix(b"\n")
            return result if result or state["had_rules"] else None
        return text[:start] + rules + text[stop:]
    if BEGIN in text or END in text or b"genesis evolution" in text.lower() or b"genesis-v2" in text.lower():
        raise ValueError("Existing Genesis rules in AGENTS.md. Review them before installing.")
    return text + b"\n\n" + rules + b"\n"


def templates(root, language):
    if language not in ("zh", "en"):
        raise ValueError("Invalid language")
    return root / "integrations" / ("en" if language == "en" else "")


PROFILES = ("basic", "standard", "advanced")


def rules_path(codex, scope):
    return (codex.parent if scope == "project" else codex) / "AGENTS.md"


def render(data, name, scope, profile, language):
    """Localize installed instructions without modifying the reusable templates."""
    if scope == "project":
        data = data.replace(b"$HOME/.codex/genesis-v2", b"$PWD/.codex/genesis-v2")
    text = data.decode("utf-8")
    zh = language == "zh"
    if profile == "basic":
        if name == "rules.md":
            marker = "自动学习仅由主会话" if zh else "Only the lead may run"
            if marker not in text:
                raise ValueError("Unexpected rules template")
            text = text.split(marker, 1)[0].rstrip() + "\n"
            text += ("仅使用只读指南，不记录或核验学习候选。" if zh else
                     "Use read-only guides only. Do not record or verify learning candidates.")
        if name == "tester.toml":
            start, end = (("收到待审编号时", "只执行本次委派") if zh else
                          ("For a pending candidate", "Work only on your assignment"))
            if start not in text or end not in text:
                raise ValueError("Unexpected rules template")
            text = text[:text.index(start)] + text[text.index(end):]
    elif profile == "advanced" and name == "rules.md":
        text = text.rstrip() + "\n\n" + (
            "高级模式包含实验模块。仅在用户明确授权时使用，不自动启用钩子、共享或晋升。获准后用 evolve_ge.py run 类别 生成优先检查候选，直属测试员独立复核后由原主会话获准晋升。" if zh else
            "Advanced mode includes experimental modules. Use only with explicit permission. "
            "Never activate hooks, sharing or promotion automatically. With consent use evolve_ge.py run SKILL to propose priorities. Require a direct tester review and explicit approval before promotion by the original lead.")
    return text.encode("utf-8")


def plan(codex, uninstall, language=None, *, scope="global", profile=None):
    if scope not in ("global", "project"):
        raise ValueError("Invalid scope")
    agents = rules_path(codex, scope)
    dest = codex / "genesis-v2"
    manifest = dest / ".ge-install.json"
    raw = read(manifest)
    state = json.loads(raw) if raw is not None else {}
    if raw is not None and (not isinstance(state, dict) or state.get("schema") != 1):
        raise ValueError("Unrecognized install manifest")
    if state and state.get("scope", "global") != scope:
        raise ValueError("Installation scope mismatch")
    if scope == "project" and state and state.get("profile") not in PROFILES:
        raise ValueError("Invalid profile")
    if profile is None:
        profile = state.get("profile", "advanced") if state else "standard"
    if profile not in PROFILES:
        raise ValueError("Invalid profile")
    if not state and uninstall:
        return []
    if language is None:
        language = state.get("language", "zh")
    selected = templates(SOURCE, language)
    if not uninstall:
        check_roles(codex, agents.parent)
        tree = ast.parse(read(SOURCE / "engineering.py", source=True))
        constants = {t.id: n.value for n in tree.body if isinstance(n, ast.Assign)
                     for t in n.targets if isinstance(t, ast.Name)}
        for prefix, key in (("", "PINS"), ("en/", "EN_PINS")):
            pins = ast.literal_eval(constants[key])
            for name in SKILLS:
                guide = SOURCE / "library" / prefix / (name + ".md")
                if digest(read(guide, source=True) or b"") != pins[name]:
                    raise ValueError(f"Guide checksum mismatch: {prefix}{name}")
    targets = {dest / rel: source_path(SOURCE, rel) for rel in FILES}
    for role in ROLES:
        targets[codex / "agents" / (role + ".toml")] = selected / "agents" / (role + ".toml")
    previous = state["managed"] if state else {}
    if not isinstance(previous, dict) or set(previous) - {p.relative_to(codex).as_posix() for p in targets}:
        raise ValueError("Invalid managed files in install manifest")
    changes, managed = [], {}
    if scope == "project":
        # Keep the guard after uninstall: learning databases are intentionally retained.
        guard = dest / ".gitignore"
        current = read(guard)
        if current is not None and current.strip() != b"*":
            raise ValueError("Unsafe project ignore file")
        if current is None:
            changes.append((guard, None, b"*\n"))
    block = None
    for path, source in targets.items():
        key = path.relative_to(codex).as_posix()
        old = read(path)
        if key in previous and old is not None and digest(old) != previous[key]:
            raise ValueError(f"Locally modified file: {path}")
        if uninstall:
            if key in previous and old is not None:
                changes.append((path, old, None))
            continue
        data = read(source, source=True)
        if not data:
            raise ValueError(f"Missing or empty release file: {source}")
        if path.parent == codex / "agents":
            data = render(data, source.name, scope, profile, language)
        if source.suffix == ".py":
            compile(data, str(source), "exec")
        if source.suffix == ".toml":
            role = tomllib.loads(data.decode("utf-8-sig"))
            if role.get("name") != source.stem or not role.get("developer_instructions") or not role.get("description"):
                raise ValueError(f"Invalid role: {source}")
        if source.name == "rules.md":
            data.decode("utf-8")
            if BEGIN in data or END in data:
                raise ValueError("Unexpected markers in rules.md")
            if source == selected / "rules.md":
                rules = render(data, source.name, scope, profile, language)
                block = BEGIN + b"\n" + rules.strip() + b"\n" + END
        if old is not None and key not in previous:
            if old != data:
                raise ValueError(f"Existing user file: {path}")
            continue  # Identical pre-existing files belong to the user.
        managed[key] = digest(data)
        if old != data:
            changes.append((path, old, data))
    existing = read(agents)
    merged = merge_rules(existing, state, block)
    if not uninstall and len(merged) > 32768:
        raise ValueError("Combined AGENTS.md exceeds 32 KiB. Check instruction limits before installing.")
    if merged != existing:
        changes.append((agents, existing, merged))
    updated = None
    if not uninstall:
        updated = json.dumps(dict(schema=1, language=language, scope=scope, profile=profile,
                                  managed=managed, block=digest(block),
                                  had_rules=state.get("had_rules", existing is not None)),
                             sort_keys=True, indent=2).encode()
    if updated != raw:
        changes.append((manifest, raw, updated))
    return changes


def replace(path, before, after):
    if read(path) != before:
        raise ValueError(f"Concurrent edit: {path}")
    if after is None:
        path.unlink()
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    read(path.parent, directory=True)
    fd, temp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(after)
        if read(path) != before or read(Path(temp)) != after:
            raise ValueError(f"Conflict before replacement: {path}")
        os.replace(temp, path)
    finally:
        Path(temp).unlink(missing_ok=True)


def apply(changes, language="en"):
    undo = []
    try:
        for path, before, after in changes:
            replace(path, before, after)
            undo.append((path, after, before))
            if read(path) != after:
                raise OSError(f"Verification failed: {path}")
    except BaseException:
        for path, current, original in reversed(undo):
            try:
                replace(path, current, original)
            except (OSError, ValueError) as exc:
                warning = "需手动恢复" if language == "zh" else "Manual recovery required"
                print(f"{warning}: {explain(exc, language)}", file=sys.stderr)
        raise


ERRORS = {
    "Installation scope mismatch": "安装范围与原清单不一致，请检查项目目录和全局设置。",
    "Unsafe project ignore file": "运行目录已有其他 .gitignore 规则，无法保证数据隔离。",
    "Invalid scope": "安装范围无效。",
    "Invalid profile": "功能模式无效。",
    "Unexpected rules template": "角色规则模板不完整，请检查发布包。",
    "Invalid project directory": "请选择现有项目根目录，不能使用用户主目录或磁盘根目录。",
    "Unsafe link": "路径含不安全的链接",
    "Directory required": "此处必须是目录",
    "Unsafe file": "目标文件类型或链接数不安全",
    "AGENTS.override.md may shadow AGENTS.md. Review the override first.": "AGENTS.override.md 可能覆盖 AGENTS.md，请先检查。",
    "Existing role in config.toml. Resolve the conflict manually.": "config.toml 中已有同名角色，请先手动合并。",
    "Missing or duplicate Genesis markers in AGENTS.md": "AGENTS.md 中的 Genesis 标记缺失或重复",
    "Modified Genesis block in AGENTS.md": "AGENTS.md 中的 Genesis 规则已被修改，请先核对。",
    "Existing Genesis rules in AGENTS.md. Review them before installing.": "AGENTS.md 已包含 Genesis 规则，请先核对。",
    "Unrecognized install manifest": "无法识别安装清单",
    "Guide checksum mismatch": "指南校验失败",
    "Invalid managed files in install manifest": "安装清单中包含无效的托管文件",
    "Locally modified file": "本地文件已修改",
    "Missing or empty release file": "发布文件缺失或内容为空",
    "Invalid role": "角色配置无效",
    "Unexpected markers in rules.md": "rules.md 包含意外的规则标记",
    "Existing user file": "已有用户文件，请先核对",
    "Combined AGENTS.md exceeds 32 KiB. Check instruction limits before installing.": "合并后的 AGENTS.md 超过 32 KiB，请检查指令长度限制。",
    "Concurrent edit": "检测到并发修改",
    "Conflict before replacement": "替换前检测到文件冲突",
    "Verification failed": "写入后校验失败",
    "Custom CODEX_HOME is unsupported. No changes made.": "不支持自定义 CODEX_HOME，未进行任何修改。",
    "Invalid language": "语言仅支持 zh 或 en",
}


def explain(exc, language):
    if language == "en":
        return str(exc)
    prefix, sep, detail = str(exc).partition(": ")
    if prefix in ERRORS:
        return ERRORS[prefix] + sep + detail
    if prefix.startswith("Existing role "):
        role, _, path = str(exc)[14:].partition(" in ")
        return f"已有同名角色 {role}，请检查 {path}"
    if isinstance(exc, FileExistsError):
        return f"文件已存在，请检查是否正在安装：{exc.filename}"
    if isinstance(exc, OSError):
        return f"无法访问文件 {exc.filename or ''}，系统错误码 {exc.errno}"
    if isinstance(exc, tomllib.TOMLDecodeError):
        return "TOML 配置格式无效，请检查角色配置和 config.toml。"
    if isinstance(exc, UnicodeError):
        return "文件编码无效，请使用 UTF-8。"
    return "安装清单或源文件无效，请核对发布包和本地配置。"


def project_arg(value):
    if not value.strip():
        raise argparse.ArgumentTypeError("Project root required")
    return Path(value)


class Parser(argparse.ArgumentParser):
    def __init__(self, language, description):
        self.zh = language == "zh"
        super().__init__(description=description, add_help=False, allow_abbrev=False)
        if self.zh:
            self._optionals.title = "选项"
        self.add_argument("-h", "--help", action="help",
                          help="显示此帮助并退出" if self.zh else "Show this help and exit")
        self.add_argument("--home", type=Path, metavar="DIR",
                          help="指定隔离测试的用户目录" if self.zh else "Use a separate home for testing")
        self.add_argument("--project", type=project_arg, metavar="DIR",
                          help="指定项目根目录，仅在此项目生效" if self.zh else "Use a specific project root only")
        self.add_argument("--lang", choices=("zh", "en"),
                          help="界面语言，zh 中文，en 英文" if self.zh else "Language: zh for Chinese, en for English")

    def format_help(self):
        text = super().format_help()
        return text.replace("usage: ", "用法：", 1) if self.zh else text

    def error(self, message):
        if self.zh:
            self.exit(2, f"参数无效，请检查语言（zh 或 en）和路径。运行 {self.prog} --help 查看帮助。\n")
        super().error(message)


def resolve_target(args):
    """A command invoked from an installed project must never default to global writes."""
    home = (args.home or Path.home()).absolute()
    project = args.project
    if SOURCE.name == "genesis-v2" and SOURCE.parent.name == ".codex" and SOURCE.parent != home / ".codex":
        # An installer in a project copy is pinned to that project. Missing or malformed
        # state must never redirect an uninstall or language switch to the user home.
        raw = read(SOURCE / ".ge-install.json")
        state = json.loads(raw) if raw else None
        if (not isinstance(state, dict) or state.get("schema") != 1 or state.get("scope") != "project"
                or state.get("profile") not in PROFILES):
            raise ValueError("Unrecognized install manifest")
        if project is not None and Path(os.path.abspath(project)) != SOURCE.parent.parent:
            raise ValueError("Installation scope mismatch")
        project = SOURCE.parent.parent
    if project is not None:
        project = Path(os.path.abspath(project))
        if (project == project.parent or project in (home, Path.home(), home / ".codex", Path.home() / ".codex")
                or not read(project, directory=True)):
            raise ValueError("Invalid project directory")
        return project / ".codex", "project"
    return home / ".codex", "global"


def cli_language():
    """Select a display language without changing an existing installation."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    preliminary = argparse.ArgumentParser(add_help=False, allow_abbrev=False, exit_on_error=False)
    preliminary.add_argument("--home", type=Path)
    preliminary.add_argument("--lang")
    preliminary.add_argument("--project", type=project_arg)
    try:
        args, _ = preliminary.parse_known_args()
        if args.lang in ("zh", "en"):
            return args.lang
        root = resolve_target(args)[0] / "genesis-v2"
        raw = read(root / ".ge-install.json")
        if raw and isinstance(state := json.loads(raw), dict) and state.get("language") == "en":
            return "en"
    except (OSError, ValueError, argparse.ArgumentError):
        pass
    return "zh"


def interactive(args):
    """Read paths as data. Never interpolate an entered path into a shell command."""
    def choose(prompt, choices):
        while True:
            answer = input(prompt + " ").strip()
            if answer in choices:
                return choices[answer]
            if answer in ("", "0", "3"):
                raise KeyboardInterrupt

    if not sys.stdin.isatty() and hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8")
    print("Genesis Evolution 3.3")
    args.lang = choose("1 简体中文   2 English   3 取消 / Cancel", {"1": "zh", "2": "en"})
    zh = args.lang == "zh"
    scope = choose("1 项目级（推荐）   2 当前用户全局   3 取消" if zh else
                   "1 Project (recommended)   2 Global for this user   3 Cancel",
                   {"1": "project", "2": "global"})
    if scope == "project":
        path = input("项目根目录（回车取消） " if zh else "Project root (Enter to cancel) ").strip()
        if path.startswith('"') and path.endswith('"'):
            path = path[1:-1]
        if not path.strip():
            raise KeyboardInterrupt
        args.project = Path(path)
    args.profile = choose("1 基础版（只读指南）   2 标准版（可选回归提示）   3 高级版（实验功能）   0 取消" if zh else
                          "1 Basic (read-only guides)   2 Standard (optional regression hints)   "
                          "3 Advanced (experimental)   0 Cancel",
                          {"1": "basic", "2": "standard", "3": "advanced"})


def main():
    language = cli_language()
    zh = language == "zh"
    parser = Parser(language, "安装或切换 Genesis Evolution 语言，保留用户已有的 Codex 配置。" if zh
                    else "Install Genesis Evolution or switch languages while preserving user settings.")
    parser.add_argument("--uninstall", action="store_true",
                        help="只移除未修改的托管文件和规则" if zh else "Remove only intact managed files and rules")
    parser.add_argument("--profile", choices=PROFILES, help="选择功能模式，首次默认 standard" if zh else
                        "Select a feature profile. New installations default to standard.")
    parser.add_argument("--interactive", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.interactive:
        if args.project or args.lang or args.profile or args.uninstall:
            parser.error("Do not mix interactive mode with explicit selections")
        try:
            interactive(args)
        except (KeyboardInterrupt, EOFError):
            print("已取消 / Canceled")
            return 0
        language = args.lang
        zh = language == "zh"
    try:
        codex, scope = resolve_target(args)
        custom = os.environ.get("CODEX_HOME")
        if scope == "global" and args.home is None and custom and Path(custom).absolute() != codex:
            raise ValueError("Custom CODEX_HOME is unsupported. No changes made.")
        changes = plan(codex, args.uninstall, args.lang, scope=scope, profile=args.profile)
        if changes:
            dest = codex / "genesis-v2"
            dest.mkdir(parents=True, exist_ok=True)
            lock = dest / ".ge-install.lock"
            read(dest, directory=True)
            lock.touch(exist_ok=False)
            try:
                apply(changes, language)
            finally:
                lock.unlink()
        print(("安装范围 " if zh else "Scope ") + scope + " | " + str(codex))
        if zh:
            action = "已卸载" if args.uninstall else "已安装"
            print(f"{action} Genesis Evolution 3.3（变更 {len(changes)} 个文件）。")
        else:
            action = "Uninstalled" if args.uninstall else "Installed"
            print(f"{action} Genesis Evolution 3.3 ({len(changes)} files changed).")
        if not args.uninstall:
            if scope == "project":
                print("请在已信任的项目中使用专业角色。安装程序不更改项目的信任设置。" if zh else
                      "Specialist roles require a trusted project. Setup leaves trust settings unchanged.")
            print("请新建 Codex 会话以加载角色和规则。" if zh else "Start a new Codex session to load the roles and rules.")
        if args.interactive:
            command = [sys.executable, "-I", "-B", str(SOURCE / "doctor.py")]
            if args.home:
                command.extend(["--home", str(args.home)])
            if scope == "project":
                command.extend(["--project", str(codex.parent)])
            return subprocess.run(command).returncode
        return 0
    except (OSError, ValueError, TypeError, KeyError, SyntaxError) as exc:
        print(("操作已停止：" if zh else "Setup stopped: ") + explain(exc, language), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
