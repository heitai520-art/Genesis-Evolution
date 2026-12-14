"""Local, project-scoped candidate registry. No auto-promotion or code loading."""
import argparse
import hashlib
import json
import re
import sqlite3
from pathlib import Path

from analyze import analyze

ROOT = Path(__file__).resolve().parent
PROJECT = "genesis-log-pilot"
LOG = "batch-log@1"


def catalog():
    for p in sorted((ROOT / "skills").glob("*/*.json")):
        if not re.fullmatch("[a-z0-9-]+", p.parent.name) or not p.stem.isdecimal():
            continue
        if p.is_symlink() or p.parent.is_symlink() or not p.resolve().is_relative_to(ROOT):
            continue
        meta = json.loads(p.read_text("utf8"))
        if meta["project"] == PROJECT and meta["permission"] == "read-only":
            yield f"{p.parent.name}@{p.stem}", meta, p


def candidates(query, role, lines, fmt):
    for key, meta, p in catalog():
        if (role in meta["roles"] and fmt == meta["format"] and lines >= meta["min_lines"]
                and any((re.search(r"\b"+re.escape(t)+r"\b",query.lower(),re.ASCII)
                         if t.isascii() else t in query) for t in meta["tags"])):
            yield key, meta, p


def instruction(p):
    f = p.with_suffix(".md")
    if f.is_symlink() or not f.resolve().is_relative_to(ROOT):
        raise ValueError("unsafe skill path")
    return f.read_text("utf8")


def connect(root=ROOT):
    # Dedicated ledger, not a global memory store. Never store input contents.
    folder = root / ".local"
    folder.mkdir(exist_ok=True)
    if folder.is_symlink() or folder.resolve().parent != root.resolve():
        raise ValueError("unsafe local storage")
    path = folder / "events.sqlite3"
    if path.is_symlink():
        raise ValueError("unsafe ledger path")
    db = sqlite3.connect(path)
    db.execute("""CREATE TABLE IF NOT EXISTS events (
       id INTEGER PRIMARY KEY, stamp TEXT DEFAULT CURRENT_TIMESTAMP,
       skill TEXT NOT NULL, action TEXT NOT NULL, digest TEXT NOT NULL,
       lesson TEXT NOT NULL, UNIQUE(skill,action,digest,lesson))""")
    return db


LESSONS = {
    "multiline": "缩进异常需回查原因行，不能凭首行下结论",
    "retry": "重试成功不能替代终态，缺少终态应报未知",
    "replace": "按内容指纹复核同名输入",
    "scope": "精确区分批次，避免其他批次终态干扰",
}


def remember(db, lesson, source):
    if lesson not in LESSONS:
        raise ValueError("unknown lesson")
    digest = hashlib.sha256(source).hexdigest()
    with db:
        db.execute("INSERT OR IGNORE INTO events(skill,action,digest,lesson) VALUES(?,?,?,?)",
                   (LOG, "candidate", digest, lesson))
    return digest


def history(db):
    return [dict(id=i, utc=t, skill=s, state=a, evidence=h, note=LESSONS[k])
            for i,t,s,a,h,k in db.execute("SELECT * FROM events ORDER BY id")]


def compare(path, batch):
    base = analyze(path, batch, "A")
    matches = {k for k,_,_ in candidates("batch","tester",base["lines"],"batch-v1")}
    if LOG not in matches:
        return dict(baseline=base, shadow=None, adopted=False)
    trial = analyze(path, batch, "B")
    if base["sha256"] != trial["sha256"]:
        raise ValueError("input changed, repeat comparison")
    return dict(baseline=base, shadow=trial, adopted=False)


def public_view(item):
    """Do not echo arbitrary source text from a user's log into a chat."""
    if not item or "evidence" not in item:
        return item
    safe = {k:v for k,v in item.items() if k not in ("cause","evidence")}
    safe["cause_found"] = bool(item["cause"])
    safe["evidence_lines"] = [int(line.split(":")[0])
                              for line in item["evidence"].split("\n") if line]
    return safe


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="action",required=True)
    find = sub.add_parser("find")
    find.add_argument("query")
    find.add_argument("--role",default="tester")
    find.add_argument("--lines",type=int,required=True)
    find.add_argument("--format",default="batch-v1")
    find.add_argument("--show",action="store_true")
    for name in ("baseline","compare"):
        cmd = sub.add_parser(name)
        cmd.add_argument("file",type=Path)
        cmd.add_argument("batch")
    sub.add_parser("history")
    rec = sub.add_parser("record")
    rec.add_argument("lesson",choices=LESSONS)
    args = parser.parse_args()
    if args.action == "find":
        result = [dict(candidate=k,**m,body=instruction(p) if args.show else None)
                  for k,m,p in candidates(args.query,args.role,args.lines,args.format)]
    elif args.action == "baseline":
        result = public_view(analyze(args.file,args.batch,"A"))
    elif args.action == "compare":
        result = compare(args.file,args.batch)
        for key in ("baseline","shadow"):
            result[key] = public_view(result[key])
    else:
        db = connect()
        try:
            if args.action == "record":
                data = (ROOT/"results.json").read_bytes()
                report = json.loads(data)
                for name in ("analyze.py","evaluate.py"):
                    if hashlib.sha256((ROOT/name).read_bytes()).hexdigest() != report["source_sha256"][name]:
                        raise ValueError("stale evaluation")
                case = {"multiline":"multiline","scope":"interleaved",
                        "retry":"missing_final","replace":"replace"}[args.lesson]
                rows = [x for x in report["runs"] if x["case"]==case and x["mode"]=="B"]
                if {x["trial"] for x in rows if x["passed"]} != {1,2,3} or len(rows)!=3:
                    raise ValueError("missing or failed candidate evidence")
                remember(db,args.lesson,data)
            result = history(db)
        finally:
            db.close()
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__ == "__main__":
    main()
