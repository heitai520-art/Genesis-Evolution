"""Read-only Codex identity adapter. Never read messages or search older sessions."""
from contextlib import closing, contextmanager
import json
import os
from pathlib import Path
import re
import sqlite3


ROLES = frozenset(("architect", "researcher", "implementer", "reviewer", "tester"))
_COLUMNS = {"id", "agent_path", "agent_role", "source", "cwd"}


class SessionError(ValueError):
    """Stable, public reason codes only. Keep paths and identifiers out of reports."""

    def __init__(self, code):
        self.code = code
        super().__init__(code)


def canonical(path):
    value = os.path.normcase(str(path))
    if os.name == "nt":
        if value.startswith("\\\\?\\unc\\"):
            value = "\\\\" + value[8:]
        else:
            value = value.removeprefix("\\\\?\\")
    return os.path.normcase(str(Path(value).resolve(strict=True)))


def _latest_uri(codex_dir):
    root = Path(codex_dir) if codex_dir is not None else Path.home() / ".codex"
    versions = {}
    try:
        for path in root.iterdir():
            match = re.fullmatch(r"state_([1-9][0-9]*)\.sqlite", path.name)
            if match and int(match[1]) >= 5:
                versions[int(match[1])] = path
    except FileNotFoundError:
        raise SessionError("no_database") from None
    except OSError:
        raise SessionError("database_unavailable") from None
    if not versions:
        raise SessionError("no_database")
    # Never retry a failed check against a stale account or schema.
    newest = versions[max(versions)]
    if newest.is_symlink() or not newest.is_file():
        raise SessionError("database_unavailable")
    return newest.absolute().as_uri() + "?mode=ro"


@contextmanager
def _session_db(codex_dir):
    try:
        uri = _latest_uri(codex_dir)
        with closing(sqlite3.connect(uri, uri=True, timeout=2)) as db:
            db.execute("PRAGMA query_only=ON")
            db.execute("BEGIN")
            table = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='threads'").fetchone()
            if not table or not _COLUMNS.issubset(row[1] for row in db.execute("PRAGMA table_info(threads)")):
                raise SessionError("unsupported_schema")
            yield db, uri
    except (OSError, sqlite3.Error):
        raise SessionError("database_unavailable") from None


def state_uri():
    """For hooks that use their own explicit session ID rather than CODEX_THREAD_ID."""
    with _session_db(None) as (_, uri):
        return uri


def _read(db, token, error):
    rows = db.execute(
        "SELECT agent_path,agent_role,source,cwd FROM threads WHERE id=? LIMIT 2", (token,)
    ).fetchall()
    if len(rows) != 1:
        raise SessionError(error)
    return rows[0]


def _project(base):
    try:
        cwd = Path.cwd()
        if not isinstance(base, str) or not Path(base).is_absolute() or cwd.parent == cwd:
            raise SessionError("project_mismatch")
        normalized = canonical(cwd)
        stat = cwd.stat()
        if not stat.st_ino or normalized != canonical(base):
            raise SessionError("project_mismatch")
        # Preserve the exact V2.1 key input so existing project records remain accessible.
        return [normalized, stat.st_dev, stat.st_ino, getattr(stat, "st_birthtime_ns", 0)]
    except (OSError, ValueError, RuntimeError):
        raise SessionError("project_mismatch") from None


def _identity(codex_dir):
    token = os.environ.get("CODEX_THREAD_ID")
    if not token:
        raise SessionError("no_thread")
    with _session_db(codex_dir) as (db, _):
        path, role, source, base = _read(db, token, "unknown_thread")
        project = _project(base)
        if path in (None, "/root") and role in (None, ""):
            return "lead", project, token
        if role not in ROLES or not isinstance(path, str) or not path.startswith("/root/"):
            raise SessionError("invalid_role")
        try:
            spawn = json.loads(source)["subagent"]["thread_spawn"]
            owner = spawn["parent_thread_id"]
            if (not isinstance(owner, str) or not owner or owner == token
                    or spawn.get("depth", 1) != 1 or spawn.get("agent_role", role) != role):
                raise SessionError("invalid_parent")
        except (KeyError, TypeError, ValueError, RecursionError):
            raise SessionError("invalid_parent") from None
        parent_path, parent_role, _, parent_base = _read(db, owner, "invalid_parent")
        if parent_path not in (None, "/root") or parent_role not in (None, ""):
            raise SessionError("invalid_parent")
        if _project(parent_base) != project:
            raise SessionError("project_mismatch")
        return role, project, owner


def identity():
    """Fail closed on any unrecognized identity or project directory."""
    return _identity(None)


def probe(codex_dir=None):
    """Check the session without creating project state or disclosing its contents."""
    try:
        _identity(codex_dir)
        return True, "ok"
    except SessionError as exc:
        return False, exc.code


def current_role():
    try:
        return identity()[0]
    except SessionError:
        return None
