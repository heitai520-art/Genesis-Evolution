"""Bounded literal search for authorized, non-sensitive project logs."""
import os
from pathlib import Path
import re
import stat


MAX_BYTES = 16 * 1024 * 1024
MAX_LINE = 64 * 1024
MAX_ROWS = 20
_RISK = re.compile(
    r"pass(?:word|wd|phrase)|pwd\b|auth(?:orization)?\b|cookie|session|secret|token|credential"
    r"|(?:api|access|private|ssh|client|signing)[ _-]?key|bearer\b|basic\s+[a-z0-9+/=]{8,}"
    r"|(?:pass|pin|passwd|otp)\b|key[\"']?\s*[:=]|https?://|@|[a-z]:[\\/]|[/\\](?:users|home|root)[/\\]"
    r"|sk-|gh[pousr]_|github_pat_|akia[0-9a-z]{16}|[a-z0-9_+/=-]{28,}"
    r"|\b(?:\d{1,3}\.){3}\d{1,3}\b|\d{7}|密码|密钥|令牌|凭据|手机|邮箱",
    re.IGNORECASE,
)


def _excerpt(line):
    # Redact the whole line before clipping. A matching prefix or suffix alone
    # can hide the marker that identifies a secret in the middle.
    if _RISK.search(line) or any(not c.isprintable() and c != "\t" for c in line):
        return "[redacted]"
    text = " ".join(line.split())
    return text[:120] + ("…" if len(text) > 120 else "")


def _check(info):
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
            or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
            or info.st_size > MAX_BYTES):
        raise ValueError("unsupported_log")


def search(path: Path, query: str, limit: int) -> dict:
    """Read one prevalidated project file. Count literal matches once per line."""
    if (path.suffix.lower() != ".log" or type(limit) is not int or not 1 <= limit <= MAX_ROWS
            or not isinstance(query, str) or not 1 <= len(query) <= 128
            or not query.strip() or not query.isprintable()):
        raise ValueError("invalid_search")
    needle = query.casefold()
    rows = {}
    size = matches = 0
    previous = ""
    pending = None
    in_key = continuation = False
    original = path.lstat()
    _check(original)
    with path.open("rb") as stream:
        opened = os.fstat(stream.fileno())
        _check(opened)
        if not os.path.samestat(original, opened):
            raise ValueError("log_changed")
        number = 0
        while raw := stream.readline(MAX_LINE + 1):
            size += len(raw)
            number += 1
            if len(raw) > MAX_LINE or size > MAX_BYTES or b"\x00" in raw:
                raise ValueError("unsupported_log")
            try:
                line = raw.decode("utf-8" if number > 1 else "utf-8-sig").rstrip("\r\n")
            except UnicodeDecodeError:
                raise ValueError("unsupported_log") from None
            if "-----BEGIN" in line:
                in_key = True
            marker = bool(_RISK.search(line))
            hidden = in_key or continuation or marker or any(
                not c.isprintable() and c != "\t" for c in line)
            continuation = ((marker and line.rstrip().endswith((":", "="))) or
                            (continuation and (not line.strip() or line[0].isspace())))
            safe = "[redacted]" if hidden else line
            hit = not hidden and needle in line.casefold()
            if "-----END" in line:
                in_key = False
            if pending is not None:
                pending["after"] = _excerpt(safe)
                pending = None
            if hit:
                matches += 1
                text = _excerpt(safe)
                if text in rows:
                    rows[text]["count"] += 1
                    rows[text]["last_line"] = number
                elif len(rows) < limit:
                    pending = dict(line=number, text=text, count=1, last_line=number,
                                   before=_excerpt(previous), after="")
                    rows[text] = pending
            previous = safe
        final = os.fstat(stream.fileno())
        if size != opened.st_size or size != final.st_size or opened.st_mtime_ns != final.st_mtime_ns:
            raise ValueError("log_changed")
    return dict(input_bytes=size, matches=matches, rows=list(rows.values()),
                omitted=matches-sum(r["count"] for r in rows.values()))
