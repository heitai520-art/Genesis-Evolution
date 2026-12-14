"""Project-scoped adapter to the verified stage-2 batch skill. Run with python -I -B."""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import time

ROOT = Path(__file__).resolve().parent
ENGINE = ROOT / "engine"
sys.path.insert(0, str(ENGINE))
import evolve
from pilot import public_view

ROLES = ("lead","architect","researcher","implementer","reviewer","tester")
HINT = dict(lead="区分最终状态与重试结果", architect="核对批次标识和终态契约",
            researcher="回查原因行和来源", implementer="限定修复范围并保留原始证据",
            reviewer="检查批次混淆和缺失终态", tester="对照行号并补充反例")


def guard(ok, code):
    if not ok:
        raise ValueError(code)


def enforce_role(args):
    # The installed adapter verifies the local Codex thread. Portable copies
    # have independent empty registries and are for fixture tests only.
    home=Path.home()/".codex"
    if ROOT != home/"genesis-v2":
        return
    uri=(home/"state_5.sqlite").as_uri()+"?mode=ro"
    with closing(sqlite3.connect(uri,uri=True)) as db:
        row=db.execute("SELECT agent_path,agent_role FROM threads WHERE id=?",
                       (os.environ.get("CODEX_THREAD_ID"),)).fetchone()
    guard(row is not None,"unknown_thread")
    role="lead" if row[0] in (None,"/root") and not row[1] else row[1]
    guard(role in ROLES and role==(args.role if args.action=="lookup" else "lead"),
          "role_mismatch")


def identity(path):
    path=path.resolve(strict=True)
    s=path.stat()
    guard(path.is_dir() and path.parent!=path and s.st_ino,"invalid_project")
    key=os.path.normcase(str(path))
    return hashlib.sha256(f"{key}|{s.st_dev}|{s.st_ino}|{getattr(s,'st_birthtime_ns',0)}".encode()).hexdigest()


def registry():
    folder=ROOT/".local"
    folder.mkdir(exist_ok=True)
    file=folder/"projects.sqlite3"
    guard(folder.resolve()==folder and not file.is_symlink(),"unsafe_registry")
    db=sqlite3.connect(file,timeout=10)
    db.executescript("""
    CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY, pin TEXT);
    CREATE TABLE IF NOT EXISTS owner(id TEXT PRIMARY KEY);
    CREATE TABLE IF NOT EXISTS grants(
      src TEXT,dst TEXT,role TEXT,pin TEXT,expires INTEGER,
      token TEXT UNIQUE DEFAULT (lower(hex(randomblob(12)))),PRIMARY KEY(src,dst,role));
    CREATE TABLE IF NOT EXISTS audit(
      seq INTEGER PRIMARY KEY,utc TEXT DEFAULT CURRENT_TIMESTAMP,
      action TEXT,src TEXT,dst TEXT,role TEXT,pin TEXT);
    """)
    return db


def current(db):
    stack,approved,_=evolve.audited_stack(db)
    v=stack[-1]
    if not v:
        return None,None
    spec=evolve.load(db,v)
    digest=evolve.sha(evolve.encode(spec).encode())
    guard(approved[v]==digest,"unapproved")
    # A rollback/re-promotion of even the same digest requires new consent.
    seq=db.execute("SELECT max(seq) FROM journal WHERE event IN ('promote','rollback')").fetchone()[0]
    return f"{v}:{seq}:{digest}",spec


def local_file(name):
    p=Path(name)
    guard(not p.anchor and ".." not in p.parts and ":" not in name,"outside_project")
    root=Path.cwd().resolve()
    f=(root/p).resolve(strict=True)
    guard(f.is_relative_to(root) and f==root/p and f.is_file() and
          f.suffix.lower()==".log" and f.stat().st_nlink==1,"unsafe_input")
    # A nested registered project is not part of its parent's data.
    return f


def known(db,key):
    row=db.execute("SELECT pin FROM projects WHERE id=?",(key,)).fetchone()
    guard(row is not None,"not_registered")
    return row[0]


def act(db,args,engine):
    db.execute("BEGIN IMMEDIATE")
    key=identity(Path.cwd())
    cmd=args.action
    now=int(time.time())
    dst=role=pin=None
    if cmd=="register":
        db.execute("INSERT OR IGNORE INTO projects(id) VALUES(?)",(key,))
    else:
        own=known(db,key)
        if cmd=="disable":
            db.execute("UPDATE projects SET pin=NULL WHERE id=?",(key,))
            db.execute("DELETE FROM grants WHERE src=? OR dst=?",(key,key))
        elif cmd=="revoke-id":
            row=db.execute("SELECT dst,role FROM grants WHERE src=? AND token=?",
                           (key,args.token)).fetchone()
            guard(row,"unknown_grant")
            dst,role=row
            db.execute("DELETE FROM grants WHERE src=? AND token=?",(key,args.token))
        elif cmd in ("grant","revoke"):
            guard(args.target.is_absolute(),"absolute_target_required")
            dst=identity(args.target)
            guard(dst!=key,"same_project")
            known(db,dst)
            role=args.role
            if cmd=="grant":
                pin,_=current(engine)
                guard(pin and pin==own,"no_local_release")
                guard(1<=args.hours<=168,"expiry_out_of_range")
                db.execute("INSERT OR REPLACE INTO grants(src,dst,role,pin,expires) VALUES(?,?,?,?,?)",
                           (key,dst,role,pin,now+args.hours*3600))
            else:
                db.execute("DELETE FROM grants WHERE src=? AND dst=? AND role=?",(key,dst,role))
        elif cmd=="enable":
            owner=db.execute("SELECT id FROM owner").fetchone()
            guard(not owner or owner[0]==key,"recipient_cannot_enable")
            db.execute("INSERT OR IGNORE INTO owner VALUES(?)",(key,))
            pin,spec=current(engine)
            guard(pin,"no_release")
            db.execute("UPDATE projects SET pin=? WHERE id=?",(pin,key))
        elif cmd=="status":
            pin,_=current(engine)
            grants=db.execute("""SELECT role,expires,src=?,token FROM grants
                WHERE (src=? OR dst=?) AND expires>? AND pin=?""",(key,key,key,now,pin))
            return dict(enabled=bool(pin and own==pin),grants=[
                dict(role=r,expires_utc_unix=t,outgoing=bool(o),id=g) for r,t,o,g in grants])
        elif cmd=="lookup":
            pin,spec=current(engine)
            shared=db.execute("""SELECT 1 FROM grants g JOIN projects p ON p.id=g.src
                WHERE dst=? AND role=? AND g.pin=? AND p.pin=g.pin AND expires>?""",
                (key,args.role,pin,now)).fetchone()
            if not pin or (own!=pin and not shared):
                return dict(hit=False)
            f=local_file(args.file)
            for parent in f.parents:
                if parent==Path.cwd().resolve():
                    break
                guard(not db.execute("SELECT 1 FROM projects WHERE id=?",
                                     (identity(parent),)).fetchone(),"nested_project")
            result=evolve.apply(f,args.batch,spec)
            if not result["activated"]:
                return dict(hit=False)
            return dict(hit=True,role=args.role,origin="local" if own==pin else "shared",
                        skill="batch-log",version=int(pin.split(":")[0]),
                        guidance=HINT[args.role],result=public_view(result))
    db.execute("INSERT INTO audit(action,src,dst,role,pin) VALUES(?,?,?,?,?)",
               (cmd,key,dst,role,pin))
    return dict(ok=True,action=cmd)


def main():
    p=argparse.ArgumentParser()
    sub=p.add_subparsers(dest="action",required=True)
    for cmd in ("register","enable","disable","status"):
        sub.add_parser(cmd)
    sub.add_parser("revoke-id").add_argument("token")
    for cmd in ("grant","revoke"):
        item=sub.add_parser(cmd)
        item.add_argument("target",type=Path)
        item.add_argument("role",choices=ROLES)
        if cmd=="grant":
            item.add_argument("--hours",type=int,default=24)
    lookup=sub.add_parser("lookup")
    lookup.add_argument("role",choices=ROLES)
    lookup.add_argument("file")
    lookup.add_argument("batch")
    args=p.parse_args()
    try:
        enforce_role(args)
        with closing(registry()) as db, db:
            if args.action in ("register","disable","revoke","revoke-id"):
                result=act(db,args,None)
            else:
                uri=(ENGINE/".local/events.sqlite3").as_uri()+"?mode=ro"
                with closing(sqlite3.connect(uri,uri=True)) as engine:
                    engine.execute("BEGIN")
                    result=act(db,args,engine)
        print(json.dumps(result,ensure_ascii=True))
    except (ValueError,KeyError,IndexError,TypeError,sqlite3.Error,OSError) as error:
        print(json.dumps(dict(hit=False,error=str(error) if type(error) is ValueError else "unavailable")))
        return 1
    return 0


if __name__=="__main__":
    sys.exit(main())
