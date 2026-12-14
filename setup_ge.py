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
    sys.exit("Genesis Evolution requires Python 3.11 or newer.")
import tomllib

SOURCE = Path(__file__).absolute().parent
ROLES = ("architect", "researcher", "implementer", "reviewer", "tester")
FILES = (
    "aftertask.py daily.py doctor.py engineering.py evolution.py flow.py handoff.py "
    "holdout.cjs holdout.py judge.py lifecycle.py matchskills.py relay.py route.py "
    "setup_ge.py training.cjs training.py trends.py vault.py "
    "engine/analyze.py engine/evaluate.py engine/evolve.py engine/pilot.py "
    "library/bug.md library/db.md library/review.md library/test.md library/web.md "
    "library/win.md integrations/rules.md"
).split() + [f"integrations/agents/{name}.toml" for name in ROLES]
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


def plan(codex, uninstall):
    dest = codex / "genesis-v2"
    manifest = dest / ".ge-install.json"
    raw = read(manifest)
    state = json.loads(raw) if raw is not None else {}
    if raw is not None and (not isinstance(state, dict) or state.get("schema") != 1):
        raise ValueError("Unrecognized install manifest")
    if not state and uninstall:
        return []
    if not uninstall:
        check_roles(codex)
        tree = ast.parse(read(SOURCE / "engineering.py", source=True))
        pins = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
                    and any(isinstance(t, ast.Name) and t.id == "PINS" for t in n.targets))
        for name in ("bug", "web", "review", "test", "db", "win"):
            if digest(read(SOURCE / "library" / (name + ".md"), source=True) or b"") != pins[name]:
                raise ValueError(f"Guide checksum mismatch: {name}")
    targets = {dest / rel: SOURCE / rel for rel in FILES}
    for role in ROLES:
        targets[codex / "agents" / (role + ".toml")] = SOURCE / "integrations/agents" / (role + ".toml")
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
        updated = json.dumps(dict(schema=1, managed=managed, block=digest(block),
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


def apply(changes):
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
                print(f"Manual recovery required: {exc}", file=sys.stderr)
        raise


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--home", type=Path, help="User home for isolated staging")
    p.add_argument("--uninstall", action="store_true", help="Remove only intact managed files and rules")
    args = p.parse_args()
    codex = (args.home or Path.home()).absolute() / ".codex"
    try:
        custom = os.environ.get("CODEX_HOME")
        if args.home is None and custom and Path(custom).absolute() != codex:
            raise ValueError("Custom CODEX_HOME is unsupported. No changes made.")
        changes = plan(codex, args.uninstall)
        if changes:
            dest = codex / "genesis-v2"
            dest.mkdir(parents=True, exist_ok=True)
            lock = dest / ".ge-install.lock"
            read(dest, directory=True)
            lock.touch(exist_ok=False)
            try:
                apply(changes)
            finally:
                lock.unlink()
        action = "Uninstalled" if args.uninstall else "Installed"
        print(f"{action} Genesis Evolution 2.1 ({len(changes)} files changed).")
        if not args.uninstall:
            print("Start a new Codex session to load the roles and rules.")
        return 0
    except (OSError, ValueError, TypeError, KeyError, SyntaxError, StopIteration) as exc:
        print(f"Setup stopped: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
