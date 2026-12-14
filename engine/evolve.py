"""Genesis Evolution 2.0: local declarative skills, explicit promotion."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory

import evaluate
from analyze import analyze
from pilot import ROOT, PROJECT, connect, public_view


def require(ok, message):
    if not ok:
        raise ValueError(message)


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def engine():
    return {name: sha((ROOT/name).read_bytes()) for name in
            ("analyze.py", "evaluate.py", "pilot.py", "evolve.py")}


def setup(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS releases(
        version INTEGER PRIMARY KEY, digest TEXT UNIQUE NOT NULL, body TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS journal(
        seq INTEGER PRIMARY KEY, stamp TEXT DEFAULT CURRENT_TIMESTAMP,
        event TEXT NOT NULL, version INTEGER NOT NULL, detail TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS state(
        id INTEGER PRIMARY KEY CHECK(id=1), stack TEXT NOT NULL);
    INSERT OR IGNORE INTO state VALUES(1,'[0]');
    """)


def emit(db, action, v, detail):
    db.execute("INSERT INTO journal(event,version,detail) VALUES(?,?,?)",
               (action,v,encode(detail)))


def replay_report(report, fixtures):
    """Reproduce the frozen A/B runs, excluding nondeterministic timings."""
    runs = report["runs"]
    require(len(runs)==6*len(fixtures) and report["batch"]=="blue","incomplete report")
    indexed = {(r["case"],r["mode"],r["trial"]):r for r in runs}
    gains = {}
    fingerprint = []
    for mode in "AB":
        group = [r for r in runs if r["mode"]==mode]
        require(report["summary"][mode]==evaluate.summarize(group),"invalid summary")
        for name,phases in fixtures.items():
            for trial in range(1,4):
                saved = indexed[name,mode,trial]
                fresh = evaluate.run(analyze,name,phases,mode,trial,saved["order"])
                require(len(saved["steps"])==len(phases) and
                        saved["passed"]==fresh["passed"],"outcome mismatch")
                for s,t in zip(saved["steps"],fresh["steps"]):
                    require(all(s[k]==t[k] for k in t if k!="elapsed_ns"),
                            "evidence mismatch")
                    fingerprint.append([mode,trial,t["sha256"],t["errors"]])
                    if mode=="B":
                        require(not t["errors"],"candidate regression")
                    elif t["errors"]:
                        require(t["errors"]==["cause"] and not t["actual"]["cause"]
                                and t["expected"]["cause"] and t["lines"]>100,
                                "unrecognized failure; manual review required")
                        gains.setdefault(name,set()).add(trial)
    require(gains and all(len(x)==3 for x in gains.values()),"no repeatable improvement")
    # Never turn an error message, filename or runtime text into instructions.
    return dict(project=PROJECT, runtime=engine(), format="batch-v1",
                proof=sha(encode(fingerprint).encode()), improved=sorted(gains),
                when={"min_lines":101,"first_error":True,"missing_cause":True},
                operation="follow_indented_cause",
                instruction="长日志首次异常缺少直接原因时，沿缩进块回查。遇到新事件停止。")


def derive(min_lines):
    require(type(min_lines) is int and min_lines>=101,"unsafe trigger boundary")
    raw=(ROOT/"results.json").read_bytes()
    data=json.loads(raw)
    hashes=engine()
    for name in ("analyze.py","evaluate.py"):
        require(data["source_sha256"][name]==hashes[name],"stale source")
    spec=replay_report(data,evaluate.cases())
    spec["when"]["min_lines"]=min_lines
    return encode(spec),sha(raw)


def load(db,v):
    row=db.execute("SELECT body,digest FROM releases WHERE version=?",(v,)).fetchone()
    require(row and sha(row[0].encode())==row[1],"missing or damaged release")
    spec=json.loads(row[0])
    require(spec["runtime"]==engine() and spec["project"]==PROJECT and
            spec["operation"]=="follow_indented_cause","incompatible release")
    return spec


def apply(path,batch,spec):
    out=analyze(path,batch,"A")
    if not spec:
        return out
    rule=spec["when"]
    if (out["lines"]>=rule["min_lines"] and bool(out["first"])==rule["first_error"]
            and (out["cause"] is None)==rule["missing_cause"]):
        second=analyze(path,batch,"B")
        require(out["sha256"]==second["sha256"],"input changed")
        return second
    return out


def check(spec):
    """Exercise the exact dispatch path, including the no-match fallback."""
    fixtures=evaluate.cases()
    transfer=(ROOT/"transfer.log").read_bytes()
    fixtures["transfer"]=[(transfer,(70,"invalid date",171,"UNKNOWN",None))]
    passed=0
    with TemporaryDirectory() as tmp:
        p=Path(tmp)/"synthetic.log"
        for phases in fixtures.values():
            for data,expected in phases:
                p.write_bytes(data)
                got=apply(p,"blue",spec)
                require(tuple(got[k] for k in evaluate.KEYS)==expected,"verification failed")
                require(got["sha256"]==sha(data) and p.read_bytes()==data,"input changed")
                if len(data.splitlines())<=100:
                    require(not got["activated"],"short input misfire")
                passed+=1
    return dict(checks=passed,transfer=sha(transfer),release=sha(encode(spec).encode()))


def audited_stack(db):
    stack=json.loads(db.execute("SELECT stack FROM state WHERE id=1").fetchone()[0])
    require(stack and stack[0]==0 and all(type(x) is int for x in stack),"invalid stack")
    rebuilt=[0]
    approved={}
    pending={}
    for event,v,raw in db.execute("SELECT event,version,detail FROM journal ORDER BY seq"):
        if event=="verify":
            pending[v]=raw
        elif event=="promote":
            d=json.loads(raw)
            require(pending.get(v)==raw and d["parent"]==rebuilt[-1] and v>rebuilt[-1],
                    "unverified journal entry")
            approved[v]=d["release"]
            rebuilt.append(v)
            pending.clear()
        elif event=="rollback":
            require(len(rebuilt)>1 and rebuilt.pop()==v,"invalid rollback journal")
            target=json.loads(raw)["restored"]
            if target==0:
                rebuilt=[0]
            require(rebuilt[-1]==target,"unknown rollback target")
            pending.clear()
        else:
            require(event=="extract","invalid event")
    require(rebuilt==stack,"state does not match promotion history")
    return stack,approved,pending


def execute(db,args):
    db.execute("BEGIN IMMEDIATE")
    stack,approved,pending=audited_stack(db)
    action=args.action
    active=stack[-1]
    if active and action not in ("status","rollback"):
        require(sha(encode(load(db,active)).encode())==approved[active],"unapproved release")
    out={}
    if action=="extract":
        body,proof=derive(args.min_lines)
        db.execute("INSERT OR IGNORE INTO releases(digest,body) VALUES(?,?)",
                   (sha(body.encode()),body))
        v=db.execute("SELECT version FROM releases WHERE digest=?",(sha(body.encode()),)).fetchone()[0]
        spec=load(db,v)
        if not db.execute("SELECT 1 FROM journal WHERE version=? AND event='extract' AND detail=?",
                          (v,encode({"report":proof}))).fetchone():
            emit(db,action,v,{"report":proof})
        out.update(version=v,skill=spec)
    elif action in ("verify","promote"):
        v=args.version
        spec=load(db,v)
        body,proof=derive(spec["when"]["min_lines"])
        require(encode(spec)==body,"candidate stale")
        evidence=dict(check(spec),report=proof,parent=active)
        if action=="promote":
            require(pending.get(v)==encode(evidence),"verify this release against current evidence first")
            require(v>active,"use rollback for an older release")
            stack.append(v)
        emit(db,action,v,evidence)
        out.update(version=v,validation=evidence)
    elif action=="rollback":
        require(len(stack)>1,"already at baseline")
        old=stack.pop()
        if stack[-1]:
            try:
                prior=load(db,stack[-1])
                require(sha(encode(prior).encode())==approved[stack[-1]],"unapproved rollback")
                check(prior)
            except (ValueError,KeyError,TypeError,OSError):
                stack=[0]
        emit(db,action,old,{"restored":stack[-1]})
    elif action=="run":
        spec=load(db,active) if active else None
        out["result"]=public_view(apply(args.file,args.batch,spec))
    elif action=="status":
        out["versions"]=[dict(version=v,digest=h) for v,h in
                         db.execute("SELECT version,digest FROM releases ORDER BY version")]
        out["events"]=[dict(seq=i,utc=t,event=e,version=v,detail=json.loads(d))
                       for i,t,e,v,d in db.execute("SELECT * FROM journal ORDER BY seq")]
    if action in ("promote","rollback"):
        db.execute("UPDATE state SET stack=? WHERE id=1",(encode(stack),))
    return dict(active=stack[-1],**out)


def main():
    parser=argparse.ArgumentParser()
    sub=parser.add_subparsers(dest="action",required=True)
    sub.add_parser("extract").add_argument("--min-lines",type=int,default=101)
    for cmd in ("rollback","status"):
        sub.add_parser(cmd)
    for cmd in ("verify","promote"):
        sub.add_parser(cmd).add_argument("version",type=int)
    run=sub.add_parser("run")
    run.add_argument("file",type=Path)
    run.add_argument("batch")
    args=parser.parse_args()
    active=None
    try:
        with closing(connect()) as db:
            setup(db)
            active=json.loads(db.execute("SELECT stack FROM state WHERE id=1").fetchone()[0])[-1]
            with db:
                result=execute(db,args)
        print(json.dumps(result,ensure_ascii=False,indent=2))
    except (ValueError,KeyError,TypeError,IndexError,OSError,sqlite3.Error) as exc:
        # Do not expose user data embedded in parser errors.
        print(json.dumps({"active":active,"error":str(exc) if type(exc) is ValueError else type(exc).__name__}))
        return 1
    return 0


if __name__=="__main__":
    sys.exit(main())
