"""Bounded literal search for authorized, non-sensitive project logs."""
import os
from pathlib import Path
import re
import stat
import unicodedata


MAX_BYTES = 16 * 1024 * 1024
MAX_LINE = 64 * 1024
MAX_ROWS = 20
# Exempt only *numeric* telemetry from broad token and digit checks. Never
# allow a metric on a line to suppress inspection of the rest of that line.
_METRIC = re.compile(
    r"\b(?:(?:input|output|prompt|completion|total)[ _-])?"
    r"(?:tokens|tokens?[ _-](?:count|usage|limit|budget|used|remaining))"
    r"""["']?\s*(?:[:=]\s*)?\d{1,12}(?=$|[\s,;}\]])"""
    r"|\b(?:elapsed|duration|latency|took|timeout)\s*(?:[:=]\s*)?\d{1,12}(?:\.\d{1,6})?"
    r"\s*(?:[munμ]?s|(?:milli|micro|nano)?seconds?)\b"
    r"""|\b\d{1,12}\s+tokens?\b(?!["']?\s*[:=])"""
    r"""|\b(?:tests?|checks?|assertions?)\s+pass\b(?!["']?\s*[:=])"""
    r"""|\btoken(?:izer|ization| bucket)\b(?!["']?\s*[:=])""", re.IGNORECASE,
)
# Metric units and counters must form a complete field. These exceptions
# affect classification only, never skip a second sensitive field on the line.
_COUNTER = re.compile(
    r"(?:\b(?:elapsed|latency|duration|time|timeout)[_-](?:ms|us|ns|seconds|millis)"
    r"|\b(?:bytes|records|rows|items|files|sessions?)[ _-](?:read|written|processed|count|total)"
    r"|\b(?:read|written|total|transferred|received|sent|processed)[ _-](?:bytes|records|rows|items|files)"
    r"|\b(?:size|length)[ _-](?:bytes|kb|mb)"
    r"|(?:用时|耗时|时长|延迟|大小|字节数|处理行数|记录数|请求数|会话数)"
    r")"
    r"""["']?\s*(?:[:=]\s*)?\d{1,15}(?:\.\d{1,6})?"""
    r"(?:\s*(?:毫秒|微秒|纳秒|秒|字节|[kmgt]?i?b|[munμ]?s|bytes?))?(?=$|[\s,;}\]，。])",
    re.IGNORECASE,
)
_PACKAGE = re.compile(r"(?<![\w.])@[a-z0-9_-]{1,40}/[a-z0-9._-]{1,80}(?=$|\s)", re.I)

# A count needs a unit and a reporting context, not just a long digit sequence.
_QUANTITY = re.compile(
    r"\b(?:processed|loaded|parsed|scanned|indexed|wrote|read|received|sent|"
    r"transferred|downloaded|uploaded|copied|(?:download|upload|transfer) complete)"
    r"\s{1,8}[0-9]{1,12}\s{1,8}(?:records?|rows?|files?|items?|entries|bytes?|[kmgt]i?b)"
    r"(?=$|[\s,;.)])"
    r"|(?:处理|扫描|加载|读取|写入|下载|上传|传输)了?\s{0,8}[0-9]{1,12}\s{0,8}(?:条记录|行|字节|个文件)"
    r"(?=$|[\s,;，。])", re.I,
)
_STATUS = re.compile(
    r"(?:\bsession[ _-](?:length|duration|timeout|lifetime|age)\s{0,8}(?:[:=]\s{0,8})?"
    r"[0-9]{1,9}(?:\.[0-9]{1,6})?\s{0,8}(?:ms|[smh]|seconds?|minutes?|hours?)"
    r"|\b(?:active|concurrent|open|max|closed)\s{1,8}sessions?\s{0,8}[:=]\s{0,8}[0-9]{1,9}"
    r"|\b(?:job|test|build|check|suite|pipeline)(?:[ _-](?:state|result|status))?"
    r"\s{0,8}[:=]\s{0,8}pass"
    r"|\bsession\s{1,8}(?:started|closed|ended|expired|initialized|created))"
    r"(?=$|[,;]|\s+(?:$|[,;]))", re.I,
)

_PARSER = re.compile(
    r"\b(?:unexpected|invalid|unknown|missing|unrecognized)\s+token\b"
    r"(?=(?:\s+in\s+(?:source|input|expression|document))?"
    r"\s+(?:at|in|on|near)\s+(?:line|column|position|offset)\b)",
    re.IGNORECASE,
)


# Allow static documentation shapes, never userinfo, queries or free-form
# fragments. Check the rest of the URL for sensitive values before masking.
_DOC_URL = re.compile(
    r"\bhttps?://(?=(?:[a-z0-9-]{1,63}\.){1,8}[a-z]{2,24}/"
    r"(?:docs?|guides?|manual|reference|help|documentation|tutorial|readme|faq|rfc)"
    r"(?:/[a-z0-9._-]{1,48}){0,8}/?(?:#[a-z][a-z0-9_-]{0,39})?(?:\s|$))", re.IGNORECASE,
)
_RISK = re.compile(
    r"pass(?:word|wd|phrase)|pwd\b|auth(?:orization)?\b|cookie|session|secret|token|credential"
    r"|(?:api|access|private|ssh|client|signing)[ _-]?key|bearer\b|basic\s+[a-z0-9+/=]{8,}"
    r"|(?:pass|pin|passwd|otp)\b|key[\"']?\s*[:=]|https?://|@|[a-z]:[\\/]|[/\\](?:users|home|root)[/\\]"
    r"|(?:access|auth|recovery|security|verification|login|one[ _-]?time|backup)[ _-]?code"
    r"|(?:phone|mobile|tel|email|e-mail|ssn|passcode|cvv|totp|mfa|2fa|jwt|proxy)[ _-]?(?:number|no|id)?[\"']?\s*[:=]"
    r"|(?<!\d)(?:\+?\d{1,3}[ .-]?)?\(?\d{2,4}\)?[ .-]\d{3,4}[ .-]\d{4}(?!\d)"
    r"|(?:\d{4}[ -]){3}\d{4}|-----BEGIN\b"
    r"|sk-|gh[pousr]_|github_pat_|akia[0-9a-z]{16}|[a-z0-9_+/=-]{28,}"
    r"|\b(?:\d{1,3}\.){3}\d{1,3}\b|\d{7}|密码|密钥|令牌|凭据|手机|邮箱"
    r"|口令|密碼|密鑰|验证码|驗證碼|校验码|授权码|访问码|动态码|安全码|通行码|暗号"
    r"|私钥|秘钥|身份证|银行卡|电话|電話|手機|郵箱|电子邮件|護照|护照"
    r"|contraseña|senha\b|mot de passe|passwort|пароль|パスワード|비밀번호",
    re.IGNORECASE,
)


def _sensitive(line):
    if any(not c.isprintable() and c != "\t" for c in line):
        return True
    probe = unicodedata.normalize("NFKC", line)
    if "://" in probe:
        probe = re.sub(r"\bhttps?://(?=docs\.(?:[a-z0-9-]{1,63}\.){1,6}[a-z]{2,24}/[a-z0-9._/-]{1,200}(?:\s|$))",
                       " ", probe, flags=re.IGNORECASE)
        probe = _DOC_URL.sub(" ", probe)
    probe = _METRIC.sub(" ", probe)
    probe = _COUNTER.sub(" ", probe)
    probe = _QUANTITY.sub(" ", probe)
    probe = _STATUS.sub(" ", probe)
    probe = _PARSER.sub(" ", probe)
    if "@" in probe:
        probe = _PACKAGE.sub(" ", probe)
    return bool(_RISK.search(probe))


def _visible_parts(line):
    # Never let matches or adjacent excerpts identify a host or its anchors.
    normalized = unicodedata.normalize("NFKC", line)
    if "://" in normalized:
        return re.split(r"https?://\S+", normalized, flags=re.IGNORECASE)
    return [line]


def _excerpt(line):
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
            marker = _sensitive(line)
            hidden = in_key or continuation or marker
            continuation = ((marker and line.rstrip().endswith((":", "=", "：", "＝", ": |", ": >"))) or
                            (continuation and (not line.strip() or line[0].isspace())))
            parts = [] if hidden else _visible_parts(line)
            safe = "[redacted]" if hidden else "[link]".join(parts)
            hit = any(needle in part.casefold() for part in parts)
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
