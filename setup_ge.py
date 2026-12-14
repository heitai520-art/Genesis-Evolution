"""Install Genesis Evolution without replacing user-owned Codex settings."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import tempfile

if sys.version_info < (3, 11):
    sys.exit("需要 Python 3.11 或更高版本。 Genesis Evolution requires Python 3.11 or newer.")
import tomllib

SOURCE = Path(__file__).absolute().parent
SKILLS = ("bug", "web", "review", "test", "db", "win")
ROLES = ("architect", "researcher", "implementer", "reviewer", "tester")
FILES = (
    "aftertask.py daily.py doctor.py engineering.py evolution.py flow.py handoff.py "
    "ge_locale.py hook_text.py "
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


def check_roles(codex):
    if read(codex / "AGENTS.override.md") is not None:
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


def plan(codex, uninstall, language=None):
    dest = codex / "genesis-v2"
    manifest = dest / ".ge-install.json"
    raw = read(manifest)
    state = json.loads(raw) if raw is not None else {}
    if raw is not None and (not isinstance(state, dict) or state.get("schema") != 1):
        raise ValueError("Unrecognized install manifest")
    if not state and uninstall:
        return []
    if language is None:
        language = state.get("language", "zh")
    selected = templates(SOURCE, language)
    if not uninstall:
        check_roles(codex)
        tree = ast.parse(read(SOURCE / "engineering.py", source=True))
        constants = {t.id: n.value for n in tree.body if isinstance(n, ast.Assign)
                     for t in n.targets if isinstance(t, ast.Name)}
        for prefix, key in (("", "PINS"), ("en/", "EN_PINS")):
            pins = ast.literal_eval(constants[key])
            for name in SKILLS:
                guide = SOURCE / "library" / prefix / (name + ".md")
                if digest(read(guide, source=True) or b"") != pins[name]:
                    raise ValueError(f"Guide checksum mismatch: {prefix}{name}")
    targets = {dest / rel: SOURCE / rel for rel in FILES}
    for role in ROLES:
        targets[codex / "agents" / (role + ".toml")] = selected / "agents" / (role + ".toml")
    previous = state["managed"] if state else {}
    if not isinstance(previous, dict) or set(previous) - {p.relative_to(codex).as_posix() for p in targets}:
        raise ValueError("Invalid managed files in install manifest")
    changes, managed = [], {}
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
                block = BEGIN + b"\n" + data.strip() + b"\n" + END
        if old is not None and key not in previous:
            if old != data:
                raise ValueError(f"Existing user file: {path}")
            continue  # Identical pre-existing files belong to the user.
        managed[key] = digest(data)
        if old != data:
            changes.append((path, old, data))
    agents = codex / "AGENTS.md"
    existing = read(agents)
    merged = merge_rules(existing, state, block)
    if not uninstall and len(merged) > 32768:
        raise ValueError("Combined AGENTS.md exceeds 32 KiB. Check instruction limits before installing.")
    if merged != existing:
        changes.append((agents, existing, merged))
    updated = None
    if not uninstall:
        updated = json.dumps(dict(schema=1, language=language, managed=managed, block=digest(block),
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
        self.add_argument("--lang", choices=("zh", "en"),
                          help="界面语言，zh 中文，en 英文" if self.zh else "Language: zh for Chinese, en for English")

    def format_help(self):
        text = super().format_help()
        return text.replace("usage: ", "用法：", 1) if self.zh else text

    def error(self, message):
        if self.zh:
            self.exit(2, f"参数无效，请检查语言（zh 或 en）和路径。运行 {self.prog} --help 查看帮助。\n")
        super().error(message)


def cli_language():
    """Select a display language without changing an existing installation."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    preliminary = argparse.ArgumentParser(add_help=False, allow_abbrev=False, exit_on_error=False)
    preliminary.add_argument("--home", type=Path)
    preliminary.add_argument("--lang")
    try:
        args, _ = preliminary.parse_known_args()
        if args.lang in ("zh", "en"):
            return args.lang
        root = (args.home or Path.home()).absolute() / ".codex/genesis-v2"
        raw = read(root / ".ge-install.json")
        if raw and isinstance(state := json.loads(raw), dict) and state.get("language") == "en":
            return "en"
    except (OSError, ValueError, argparse.ArgumentError):
        pass
    return "zh"


def main():
    language = cli_language()
    zh = language == "zh"
    parser = Parser(language, "安装或切换 Genesis Evolution 语言，保留用户已有的 Codex 配置。" if zh
                    else "Install Genesis Evolution or switch languages while preserving user settings.")
    parser.add_argument("--uninstall", action="store_true",
                        help="只移除未修改的托管文件和规则" if zh else "Remove only intact managed files and rules")
    args = parser.parse_args()
    codex = (args.home or Path.home()).absolute() / ".codex"
    try:
        custom = os.environ.get("CODEX_HOME")
        if args.home is None and custom and Path(custom).absolute() != codex:
            raise ValueError("Custom CODEX_HOME is unsupported. No changes made.")
        changes = plan(codex, args.uninstall, args.lang)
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
        if zh:
            action = "已卸载" if args.uninstall else "已安装"
            print(f"{action} Genesis Evolution 2.2（变更 {len(changes)} 个文件）。")
        else:
            action = "Uninstalled" if args.uninstall else "Installed"
            print(f"{action} Genesis Evolution 2.2 ({len(changes)} files changed).")
        if not args.uninstall:
            print("请新建 Codex 会话以加载角色和规则。" if zh else "Start a new Codex session to load the roles and rules.")
        return 0
    except (OSError, ValueError, TypeError, KeyError, SyntaxError) as exc:
        print(("操作已停止：" if zh else "Setup stopped: ") + explain(exc, language), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
