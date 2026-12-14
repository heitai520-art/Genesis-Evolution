"""Offline examples. True in a check means that the check reported a defect."""

import os
from pathlib import Path
import sqlite3
import subprocess
from tempfile import TemporaryDirectory


def _row(name, expected, basic, probe, extra):
    return {
        "id": "train_" + name,
        "expected": expected,
        "checks": {"basic": basic, "probe": probe, "strict": probe or extra},
    }


def _pagination():
    for name, bad, pages in (
        ("ceil", False, lambda n, k: (n + k - 1) // k),
        ("negative", False, lambda n, k: -(-n // k)),
        ("plus_one", True, lambda n, k: n // k + 1),
        ("extra_full", True, lambda n, k: (n + k) // k if n else 0),
        ("floor", True, lambda n, k: n // k),
    ):
        basic = pages(11, 10) != 2
        probe = basic or pages(20, 10) != 2 or pages(0, 10) != 0
        # A full last page is valid.
        yield _row("bug_" + name, bad, basic, probe, pages(20, 10) * 10 <= 20)


def _defaults():
    for name, bad, insert in (
        ("setdefault", False, lambda d: d.setdefault("key", 7)),
        ("membership", False, lambda d: d["key"] if "key" in d else 7),
        ("truth", True, lambda d: d.get("key") or 7),
        ("zero", True, lambda d: 7 if d.get("key", 0) == 0 else d["key"]),
        ("overwrite", True, lambda d: 7),
    ):
        def apply(mapping):
            mapping["key"] = insert(mapping)
            return mapping["key"]

        basic = apply({}) != 7 or apply({"key": 1}) != 1
        values = [0, "", None, False]
        observed = [apply({"key": v}) for v in values]
        probe = basic or any(a is not b for a, b in zip(observed, values))
        yield _row("review_" + name, bad, basic, probe, not all(observed))


def _writes(root):
    # Contract: return the record and persist exactly one line, LF or CRLF.
    for name, bad, copies, ending in (
        ("lf", False, 1, b"\n"),
        ("crlf", False, 1, b"\r\n"),
        ("double", True, 2, b"\n"),
        ("triple", True, 3, b"\r\n"),
        ("wrong_return", True, 1, b"\n"),
    ):
        path = root / (name + ".txt")

        def save(record):
            with path.open("ab") as stream:
                for _ in range(copies):
                    stream.write(record + ending)
            return None if name == "wrong_return" else record

        basic = save(b"event") != b"event"
        data = path.read_bytes()
        probe = basic or data.splitlines() != [b"event"]
        yield _row("test_" + name, bad, basic, probe, data != b"event\n")


def _migration():
    for name, bad, query in (
        ("direct", False, "SELECT id, owner FROM old"),
        ("reverse", False, "SELECT id, owner FROM old ORDER BY id DESC"),
        ("rotate", True, "SELECT id % 3 + 1, owner FROM old"),
        ("swap", True, "SELECT 4 - id, owner FROM old"),
        ("drop", True, "SELECT id, owner FROM old WHERE id < 3"),
    ):
        db = sqlite3.connect(":memory:")
        try:
            db.executescript("""
                CREATE TABLE old(id INTEGER PRIMARY KEY, owner TEXT);
                INSERT INTO old VALUES (1,'A'), (2,'B'), (3,'C');
                CREATE TABLE migrated(id INT PRIMARY KEY, owner TEXT);
            """)
            before = db.execute("SELECT * FROM old ORDER BY id").fetchall()
            db.execute("INSERT INTO migrated " + query)
            after = db.execute("SELECT * FROM migrated ORDER BY rowid").fetchall()
        finally:
            db.close()
        basic = len(after) != len(before)
        probe = basic or dict(after) != dict(before)
        # Physical order is not part of the migration contract.
        yield _row("db_" + name, bad, basic, probe, after != before)


def _paths(root):
    cases = (
        ("literal", False, "报告[12].txt", "报告1.txt", "-LiteralPath"),
        ("literal_cn", False, "数据[甲乙].txt", "数据乙.txt", "-LiteralPath"),
        ("wildcard", True, "报告[12].txt", "报告1.txt", "-Path"),
        ("wildcard_cn", True, "数据[甲乙].txt", "数据乙.txt", "-Path"),
    )
    commands = ["$ErrorActionPreference = 'Stop'"]
    for name, _, target, neighbor, option in cases:
        folder = root / name
        folder.mkdir()
        for leaf in ("plain.txt", target, neighbor):
            (folder / leaf).write_bytes(b"old")
        for leaf in ("plain.txt", target):
            commands.append(
                f"Set-Content {option} '.\\{name}\\{leaf}' -Value new -Encoding ASCII -NoNewline"
            )
    subprocess.run(
        [os.path.join(os.environ["SystemRoot"], "System32", "WindowsPowerShell",
                      "v1.0", "powershell.exe"),
         "-NoProfile", "-NonInteractive", "-Command", "\n".join(commands)],
        cwd=root, check=True, timeout=30, creationflags=subprocess.CREATE_NO_WINDOW,
    )
    for name, bad, target, neighbor, _ in cases:
        folder = root / name
        basic = (folder / "plain.txt").read_bytes() != b"new"
        actual = {p.name: p.read_bytes() for p in folder.iterdir()}
        probe = actual != {"plain.txt": b"new", target: b"new", neighbor: b"old"}
        # Rejecting all bracketed names would also flag safe literal writes.
        yield _row("win_" + name, bad, basic, probe, "[" in target)


def run():
    with TemporaryDirectory(prefix="stage5_train_") as tmp:
        root = Path(tmp)
        return {
            "bug": list(_pagination()),
            "review": list(_defaults()),
            "test": list(_writes(root)),
            "db": list(_migration()),
            "win": list(_paths(root)),
        }
