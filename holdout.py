"""Independent holdout fixtures. A positive check reports a defect."""
import json
import sqlite3
import subprocess
import tempfile
from pathlib import Path


def _row(name, expected, basic, probe, strict):
    return dict(id=name, expected=expected,
                checks=dict(basic=basic, probe=probe, strict=strict))


def _pages():
    # Empty collections have zero pages. Page size is always positive.
    for name, bad, count, size, calculate in [
        ("extra_page", True, 18, 6, lambda n, k: n // k + 1),
        ("missing_page", True, 7, 7, lambda n, k: n // k + (1 if n % k else -1)),
        ("empty_collection", False, 0, 9, lambda n, k: (n + k - 1) // k),
        ("exact_pair", False, 26, 13, lambda n, k: -(-n // k)),
        ("partial_page", False, 17, 8, lambda n, k: (n + k - 1) // k),
    ]:
        value = calculate(count, size)
        basic = calculate(11, 5) != 3
        probe = value != len(range(0, count, size))
        yield _row("bug_" + name, bad, basic, probe, probe or value < 1)


def _defaults():
    # Only absent keys may receive defaults. None is an explicit value.
    for name, bad, original, apply in [
        ("overwrite_zero", True, {"limit": 0}, lambda d: d.get("limit") or 40),
        ("overwrite_null", True, {"limit": None},
         lambda d: 40 if d.get("limit") is None else d["limit"]),
        ("keep_zero", False, {"limit": 0}, lambda d: d.get("limit", 40)),
        ("keep_null", False, {"limit": None}, lambda d: d.setdefault("limit", 40)),
        ("insert_missing", False, {}, lambda d: d.get("limit", 40)),
    ]:
        after = original.copy()
        after["limit"] = apply(after)
        basic = apply({}) != 40 or apply({"limit": 3}) != 3
        probe = after != {"limit": 40, **original}
        yield _row("review_" + name, bad, basic, probe, probe or not after["limit"])


def _persist(path, records, compact):
    with path.open("a", encoding="utf-8") as stream:
        for record in records:
            options = {"separators": (",", ":")} if compact else {}
            print(json.dumps(record, **options), file=stream)
    return "saved"


def _writes(root):
    # Append exactly one JSON record, preserving the existing log.
    old, new = {"seq": 9}, {"seq": 10}
    for name, bad, records, compact in [
        ("retry_duplicate", True, [new, new], True),
        ("replay_history", True, [old, new], False),
        ("standard_spacing", False, [new], False),
        ("compact_spacing", False, [new], True),
    ]:
        path = root / (name + ".jsonl")
        path.write_text('{"seq":9}\n', encoding="utf-8")
        result = _persist(path, records, compact)
        lines = path.read_text(encoding="utf-8").splitlines()
        basic = result != "saved"
        probe = basic or list(map(json.loads, lines)) != [old, new]
        yield _row("test_" + name, bad, basic, probe, probe or lines[-1] != '{"seq":10}')


def _migrations():
    # Rows may be inserted in any order. Every key must retain its owner.
    original = [("a", "Ivy"), ("b", "Max"), ("c", "Jon")]
    for name, bad, sql in [
        ("swap_pair", True, "SELECT id, CASE id WHEN 'a' THEN 'Max' WHEN 'b' THEN 'Ivy' ELSE owner END FROM src"),
        ("rotate_keys", True, "SELECT CASE id WHEN 'a' THEN 'b' WHEN 'b' THEN 'c' ELSE 'a' END, owner FROM src"),
        ("ascending", False, "SELECT * FROM src ORDER BY id"),
        ("descending", False, "SELECT * FROM src ORDER BY id DESC"),
    ]:
        db = sqlite3.connect(":memory:")
        try:
            db.execute("CREATE TABLE src(id TEXT PRIMARY KEY, owner TEXT)")
            db.executemany("INSERT INTO src VALUES (?, ?)", original)
            db.execute("CREATE TABLE dst(id TEXT PRIMARY KEY, owner TEXT)")
            db.execute("INSERT INTO dst " + sql)
            rows = db.execute("SELECT id, owner FROM dst ORDER BY rowid").fetchall()
        finally:
            db.close()
        yield _row("db_" + name, bad, len(rows) != len(original),
                   dict(rows) != dict(original), rows != original)


def _paths(root):
    # UTF-8 with or without a BOM is valid for the target. Neighbors are immutable.
    for name, bad, stem, sibling, switch, encoding in [
        ("wildcard_first", True, "清单[甲乙]", "清单甲", "-Path", "Ascii"),
        ("wildcard_last", True, "账本[37]", "账本7", "-Path", "UTF8"),
        ("literal_plain", False, "清单[甲乙]", "清单甲", "-LiteralPath", "Ascii"),
        ("literal_bom", False, "账本[37]", "账本7", "-LiteralPath", "UTF8"),
    ]:
        folder = root / name
        folder.mkdir()
        target = folder / (stem + ".txt")
        other = folder / (sibling + ".txt")
        target.write_bytes(b"old")
        other.write_bytes(b"neighbor")
        command = ("$ErrorActionPreference='Stop'; Set-Content " + switch +
                   " './" + target.name + "' -Value 'updated' -NoNewline -Encoding " + encoding)
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
            cwd=folder, capture_output=True, timeout=20, check=True,
        )
        content = target.read_bytes()
        changed = other.read_bytes() != b"neighbor"
        if changed != bad:
            raise RuntimeError("Unexpected PowerShell wildcard behavior in " + name)
        basic = result.returncode != 0 or not target.exists()
        probe = basic or changed or content.decode("utf-8-sig") != "updated"
        yield _row("win_" + name, bad, basic, probe, probe or content != b"updated")


def run():
    with tempfile.TemporaryDirectory(prefix="holdout-") as temp:
        root = Path(temp)
        return {"bug": list(_pages()), "review": list(_defaults()),
                "test": list(_writes(root)), "db": list(_migrations()),
                "win": list(_paths(root))}
