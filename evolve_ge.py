"""Project-local, bounded experiments over a fixed bilingual checklist vocabulary."""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import secrets
import sqlite3
import sys
import time

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import daily
import ge_optimizer
from daily import need


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def experiment(db, key, skill, now, budget):
    current, tags = daily.active_policy(db, key, skill, now)
    records = db.execute("""
        SELECT s.id,s.tag,s.stamp,o.viewer,COALESCE(o.finished,o.shown),o.result,o.negative
        FROM signals s JOIN outcomes o ON o.signal=s.id AND (o.result IS NOT NULL OR o.negative=1)
        WHERE s.project=? AND s.skill=? AND s.state='accepted' AND s.stamp>?
        ORDER BY COALESCE(o.finished,o.shown),o.viewer,s.id LIMIT 10001
        """, (key, skill, now-daily.VALID)).fetchall()
    need(len(records) <= 10000)
    need(all(daily.usable(db,key,i,now) for i in {r[0] for r in records}))
    events = [(viewer, tag, int(result == "success" and not negative))
              for _, tag, _, viewer, _, result, negative in records if result is not None or negative]
    # The optimizer receives no paths, database connection, or executable candidate text.
    report = ge_optimizer.optimize(events, list(tags), budget)
    report.update(skill=skill, active=tags, budget=budget)
    code = [hashlib.sha256((ROOT / f).read_bytes()).hexdigest()
            for f in ("daily.py","ge_optimizer.py","evolve_ge.py","ge_locale.py")]
    proof = digest([key, current, records, code, report])
    expires = min((stamp+daily.VALID for _,tag,stamp,*_ in records
                   if tag in report["candidate"] or tag in tags), default=now+daily.VALID)
    return report, proof, current, expires, digest([key,skill,records,tags,sorted(report["candidate"])])


def act(db, args, who, now):
    action, target = args[:2]
    role, project, owner = who
    key, thread = daily.keys(db, project, owner)
    need(not daily.paused(db,key))
    need(db.execute("SELECT 1 FROM auto_feedback WHERE project=?", (key,)).fetchone())
    db.execute("""CREATE TABLE IF NOT EXISTS experiments(
        id INTEGER PRIMARY KEY, project TEXT NOT NULL, skill TEXT NOT NULL, owner TEXT NOT NULL,
        created INTEGER NOT NULL, expires INTEGER NOT NULL, budget INTEGER NOT NULL,
        fingerprint TEXT NOT NULL, parent INTEGER, tags TEXT NOT NULL, proof TEXT NOT NULL, state TEXT NOT NULL)""")
    db.execute("""CREATE UNIQUE INDEX IF NOT EXISTS single_live_policy
                  ON experiments(project,skill) WHERE state='active'""")
    db.execute("""CREATE TABLE IF NOT EXISTS policy_inputs(
        experiment INTEGER NOT NULL REFERENCES experiments(id) ON DELETE CASCADE,
        signal INTEGER NOT NULL, PRIMARY KEY(experiment,signal))""")
    if action in ("run","rollback","status"):
        skill = target
        current, tags = daily.active_policy(db,key,skill,now)
        if action == "status":
            return dict(skill=skill, active=tags, id=current)
        if action == "rollback":
            need(current is not None)
            parent = db.execute("SELECT parent FROM experiments WHERE id=?", (current,)).fetchone()[0]
            db.execute("UPDATE experiments SET state='rolled_back' WHERE id=?", (current,))
            db.execute("""UPDATE experiments SET state='active' WHERE id=? AND project=? AND skill=?
                          AND state='prior' AND expires>?""", (parent,key,skill,now))
            db.execute("""UPDATE experiments SET state='stale' WHERE project=? AND skill=?
                          AND state IN ('pending','verified')""",(key,skill))
            return dict(active=daily.active_policy(db,key,skill,now)[1])
        budget = int(args[2]) if len(args)==3 else 12
        report, proof, parent, expires, fingerprint = experiment(db,key,skill,now,budget)
        if report["decision"] == "eligible":
            db.execute("""DELETE FROM experiments WHERE project=? AND
                          (expires<=? OR (state!='active' AND state!='prior' AND created<=?))""",
                       (key,now,now-daily.TTL))
            blocked = db.execute("""SELECT 1 FROM experiments WHERE project=? AND skill=?
                                  AND fingerprint=? AND state IN ('rejected','rolled_back','reverted')""",
                                 (key,skill,fingerprint)).fetchone()
            if blocked:
                return dict(report,decision="blocked")
            old = db.execute("""SELECT id FROM experiments WHERE project=? AND skill=? AND owner=?
                              AND proof=? AND state IN ('pending','verified')""",
                             (key,skill,thread,proof)).fetchone()
            if old:
                return dict(report,id=old[0])
            number = secrets.randbits(52)+1
            db.execute("""INSERT INTO experiments VALUES(?,?,?,?,?,?,?,?,?,?,?,'pending')""",
                       (number,key,skill,thread,now,expires,budget,fingerprint,parent,json.dumps(report["candidate"]),proof))
            db.execute("""INSERT INTO policy_inputs SELECT DISTINCT ?,s.id
                          FROM signals s JOIN outcomes o ON s.id=o.signal
                          WHERE s.project=? AND s.skill=? AND s.state='accepted' AND s.stamp>?
                          AND (o.result IS NOT NULL OR o.negative=1)""",(number,key,skill,now-daily.VALID))
            report["id"] = number
        return report

    number = int(target)
    row = db.execute("""SELECT skill,budget,tags,proof,state,parent,expires,fingerprint FROM experiments
                        WHERE id=? AND project=? AND owner=? AND created>? AND expires>?""",
                     (number,key,thread,now-daily.TTL,now)).fetchone()
    need(row)
    skill,budget,tags,proof,state,parent,expires,fingerprint = row
    need(state == ("verified" if action == "promote" else "pending"))
    if action == "reject":
        db.execute("""UPDATE experiments SET state='rejected' WHERE project=? AND skill=?
                      AND fingerprint=? AND state IN ('pending','verified')""",(key,skill,fingerprint))
        state = "rejected"
    else:
        report, actual, current, limit, signature = experiment(db,key,skill,now,budget)
        need(signature == fingerprint and proof == actual and report["decision"] == "eligible" and parent == current
             and json.loads(tags) == report["candidate"] and limit == expires)
        state = "verified"
        if action == "promote":
            db.execute("""UPDATE experiments SET state='prior' WHERE project=? AND skill=?
                          AND state='active'""",(key,skill))
            db.execute("""UPDATE experiments SET state='stale' WHERE project=? AND skill=?
                          AND state IN ('pending','verified')""",(key,skill))
            state = "active"
    db.execute("UPDATE experiments SET state=? WHERE id=?",(state,number))
    return dict(id=number,state=state,skill=skill,candidate=json.loads(tags))


def main(args):
    try:
        if args in (["-h"], ["--help"]):
            sys.stdout.reconfigure(encoding="utf-8")
            print("evolve_ge.py run SKILL [1-24] | status SKILL | rollback SKILL")
            print("evolve_ge.py verify ID | reject ID | promote ID")
            print("Advanced only. Tester verifies, original lead promotes with permission."
                  if daily.ge_locale.language()=="en" else "仅高级版。直属测试员独立复核，原主会话获准后启用。")
            return 0
        need(daily.ge_paths.profile()=="advanced")
        need(len(args) in (2,3))
        action,target = args[:2]
        if action in ("run","rollback","status"):
            need(target in daily.FOCUS)
        else:
            need(action in ("verify","reject","promote") and daily.numeric(target))
        if len(args)==3:
            need(action=="run" and daily.numeric(args[2],2) and 1<=int(args[2])<=24)
        who = daily.identity()
        need(who[0] == ("tester" if action in ("verify","reject") else "lead"))
        path = daily.location()
        need(path.is_file())
        with closing(sqlite3.connect(path.as_uri()+"?mode=rw",uri=True,timeout=3)) as db, db:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE")
            result = act(db,args,who,int(time.time()))
        print(json.dumps(result))
        return 0
    except Exception:
        print('{"available":false}')
        return 1


if __name__=="__main__":
    sys.exit(main(sys.argv[1:]))
