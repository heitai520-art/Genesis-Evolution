"""Local task feedback. Only accept bounded, user-authorized engineering signals."""
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
import re
import sqlite3
import sys
import time
from contextlib import closing

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import ge_locale, ge_paths
ge_paths.activate()

ROLES={"lead","architect","researcher","implementer","reviewer","tester"}
FOCUS={
    "bug":"修复前固定触发输入，再用原输入和相邻反例复测",
    "web":"在受影响视口重走用户操作并核对页面状态",
    "review":"用可达的输入复现问题，同时检查相邻正常路径",
    "test":"检查断言能否识别故障变体，并独立复测修复版本",
    "db":"在一致性副本中核对迁移前后的数据和恢复结果",
    "win":"在临时目录与新进程中验证变更及恢复效果",
}
CHECK={
    "privacy":"检查正常输出、错误流与落盘数据，敏感输入不得出现在其中",
    "boundary":"同时检查下界、上界、空输入和刚好越界的例子",
    "isolation":"用第二个隔离对象做反例，确认无跨项目影响",
    "replay":"以相同输入重复执行，检查重复写入和过期结论",
    "restore":"注入中断后核对恢复状态及原始内容",
    "compat":"交叉验证旧接口与新接口，并覆盖不支持的输入",
}
TTL=86400
VALID=90*TTL


def need(value):
    if not value:
        raise ValueError("denied")


from ge_session import canonical, identity


def location():
    area=ROOT/".daily"
    dbfile=area/"events.sqlite3"
    need(area.resolve()==area and not dbfile.is_symlink())
    if dbfile.exists():
        need(dbfile.stat().st_nlink==1)
    return dbfile


def init(db):
    db.executescript("""
    PRAGMA foreign_keys=ON;
    CREATE TABLE IF NOT EXISTS meta(secret BLOB NOT NULL);
    CREATE TABLE IF NOT EXISTS projects(project TEXT PRIMARY KEY,paused INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS auto_feedback(project TEXT PRIMARY KEY);
    CREATE TABLE IF NOT EXISTS auto_signals(id INTEGER PRIMARY KEY REFERENCES signals(id) ON DELETE CASCADE);
    CREATE TABLE IF NOT EXISTS signals(
      id INTEGER PRIMARY KEY AUTOINCREMENT, project TEXT, owner TEXT,
      skill TEXT, tag TEXT, state TEXT, stamp INTEGER);
    CREATE TABLE IF NOT EXISTS outcomes(
      signal INTEGER NOT NULL REFERENCES signals(id) ON DELETE CASCADE,
      viewer TEXT NOT NULL, shown INTEGER NOT NULL, adopted INTEGER,
      result TEXT CHECK(result IN ('success','failure')), finished INTEGER,
      negative INTEGER NOT NULL DEFAULT 0, before_errors INTEGER, after_errors INTEGER,
      PRIMARY KEY(signal,viewer));
    CREATE TABLE IF NOT EXISTS case_links(
      signal INTEGER PRIMARY KEY REFERENCES signals(id) ON DELETE CASCADE,
      case_id TEXT NOT NULL, started INTEGER NOT NULL, passed INTEGER);
    CREATE INDEX IF NOT EXISTS case_lookup ON case_links(case_id);
    CREATE TABLE IF NOT EXISTS review_evidence(
      signal INTEGER PRIMARY KEY REFERENCES signals(id) ON DELETE CASCADE,
      payload TEXT NOT NULL, seal TEXT NOT NULL);
    CREATE INDEX IF NOT EXISTS signal_lookup ON signals(project,owner,skill,tag,state);
        """)
    with db:
        # act() serializes the case-aware lookup and insert with BEGIN IMMEDIATE.
        db.execute("DROP INDEX IF EXISTS pending_once")
        db.execute("INSERT INTO meta SELECT ? WHERE NOT EXISTS(SELECT 1 FROM meta)",
                   (secrets.token_bytes(32),))


def keys(db,project,owner):
    secret=db.execute("SELECT secret FROM meta").fetchone()[0]
    def tag(value):
        return hmac.new(secret,json.dumps(value).encode(),hashlib.sha256).hexdigest()
    return tag(project),tag([project,owner])


def paused(db,key):
    return bool(db.execute("SELECT 1 FROM projects WHERE project=? AND paused=1",(key,)).fetchone())


def statistics(db,key,now,skill=None):
    # Older databases can serve read-only guides before the first write.
    modern=db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='outcomes'").fetchone()
    cases=dict(db.execute("""SELECT c.signal,c.case_id FROM case_links c JOIN signals s ON s.id=c.signal
                             WHERE s.project=?""",(key,))) if db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='case_links'").fetchone() else {}
    join=("LEFT JOIN outcomes o ON o.signal=s.id" if modern else
          "LEFT JOIN (SELECT NULL viewer,NULL adopted,NULL result,NULL finished,"
          "NULL negative,NULL before_errors,NULL after_errors) o ON 0")
    rows=db.execute(f"""SELECT s.id,s.skill,s.tag,s.state,s.stamp,s.owner,
        COUNT(o.viewer),COUNT(o.adopted),COUNT(o.result),
        COUNT(CASE WHEN o.result='success' THEN 1 END),
        MAX(CASE WHEN o.result='success' THEN o.finished END),
        COALESCE(SUM(o.negative),0),COUNT(o.before_errors),
        SUM(o.before_errors-o.after_errors)
        FROM signals s {join}
        WHERE s.project=? AND s.stamp>? AND (? IS NULL OR s.skill=?)
        AND s.state IN ('accepted','retired','suspended','review')
        GROUP BY s.id ORDER BY s.stamp DESC,s.id DESC""",(key,now-VALID,skill,skill))
    for i,k,t,state,stamp,owner,seen,used,n,wins,last,neg,pairs,delta in rows:
        yield owner,dict(id=i,case_id=cases.get(i),skill=k,tag=t,state=state,accepted_at=stamp,
                         shown=seen,used=used,completed=n,successes=wins,
                         success_rate=wins/n if n else None,last_success=last,
                         negative=neg,comparisons=pairs,errors_reduced=delta)


def experiments_exist(db):
    return db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='experiments'").fetchone()


def active_policy(db,key,skill,now):
    if skill and experiments_exist(db) and ge_paths.profile()=="advanced":
        row=db.execute("""SELECT id,tags FROM experiments WHERE project=? AND skill=?
                          AND state='active' AND expires>?
                          AND EXISTS(SELECT 1 FROM auto_feedback WHERE project=?)""",
                       (key,skill,now,key)).fetchone()
        if row:
            tags=json.loads(row[1])
            need(type(tags) is list and len(tags)<=2 and all(t in CHECK for t in tags))
            return row[0],tags
    return None,[]


def affected(db,key,signal,skill,tag):
    if not experiments_exist(db):
        return [],[]
    mapped=db.execute("SELECT 1 FROM sqlite_master WHERE name='policy_inputs' AND type='table'").fetchone()
    hits,legacy=[],[]
    for i,raw,stage in db.execute("""SELECT id,tags,state FROM experiments WHERE project=? AND skill=?
                              AND state IN ('active','prior','verified','pending')""",(key,skill)):
        if stage in ("active","prior") and tag not in json.loads(raw):
            continue
        if mapped and db.execute("SELECT 1 FROM policy_inputs WHERE experiment=?",(i,)).fetchone():
            if not db.execute("SELECT 1 FROM policy_inputs WHERE experiment=? AND signal=?",(i,signal)).fetchone():
                continue
        else:
            legacy.append(i)
        hits.append(i)
    return sorted(hits),sorted(legacy)


def reset_policy(db,key,signal):
    skill,tag=db.execute("SELECT skill,tag FROM signals WHERE project=? AND id=?",(key,signal)).fetchone()
    for i in affected(db,key,signal,skill,tag)[0]:
        db.execute("UPDATE experiments SET state='reverted' WHERE id=? AND project=?",(i,key))


def seal(db,key,i,raw):
    secret=db.execute("SELECT secret FROM meta").fetchone()[0]
    return hmac.new(secret,json.dumps([key,i,raw]).encode(),hashlib.sha256).hexdigest()


def case_info(db,key,i,now,preview):
    row=db.execute("""SELECT s.skill,s.tag,s.state,c.case_id,c.started,c.passed,e.payload,e.seal
        FROM signals s LEFT JOIN case_links c ON c.signal=s.id
        LEFT JOIN review_evidence e ON e.signal=s.id
        WHERE s.project=? AND s.id=? AND s.stamp>?""",(key,i,now-VALID)).fetchone()
    need(row)
    skill,tag,state,case,started,passed,raw,mac=row
    result=dict(id=i,skill=skill,tag=tag,state=state,case_id=case)
    if preview:
        hits,legacy=affected(db,key,i,skill,tag)
        return dict(result,affected_policies=hits,legacy_tag_policies=legacy)
    if not raw and case:
        return dict(result,kind="missing",chain_valid=False)
    if not raw:
        return dict(result,kind="role_only" if state in ("accepted","retired","review","suspended") else "unverified",
                    chain_valid=False)
    if not hmac.compare_digest(seal(db,key,i,raw),mac):
        return dict(result,chain_valid=False)
    data=json.loads(raw)
    valid=(data["case_id"],data["skill"],data["tag"],data["started"],data["passed"])==(
        case,skill,tag,started,passed)
    return dict(result,**{k:v for k,v in data.items() if k not in result},chain_valid=valid)


def usable(db,key,i,now):
    # Pre-3.1 databases have no case metadata until their first write.
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='case_links'").fetchone():
        return True
    report=case_info(db,key,i,now,False)
    return report.get("kind")=="role_only" or (
        report["chain_valid"] and report.get("decision")=="accept")


def record_review(db,key,i,skill,tag,case,decision,details,now):
    supplied,revision,repro,retest,counter,elapsed=details
    need(case==supplied and case is not None)
    success=(repro,retest,counter)==("reproduced","pass","pass")
    need(success==(decision=="accept"))
    started,passed=db.execute("SELECT started,passed FROM case_links WHERE signal=?",(i,)).fetchone()
    need(passed and started<=passed<=now)
    evidence_id=secrets.token_hex(12)
    raw=json.dumps(dict(kind="tester_report",evidence_id=evidence_id,case_id=case,skill=skill,tag=tag,
        started=started,passed=passed,reviewed=now,decision=decision,revision=revision,
        reproduction=repro,retest=retest,counterexample=counter,duration_ms=int(elapsed)),sort_keys=True)
    db.execute("INSERT INTO review_evidence VALUES(?,?,?)",(i,raw,seal(db,key,i,raw)))
    return dict(case_id=case,evidence_id=evidence_id)


def hints(db,key,now,skill=None):
    if paused(db,key):
        return []
    groups={}
    for owner,item in statistics(db,key,now,skill):
        if item["state"]=="accepted" and usable(db,key,item["id"],now):
            groups.setdefault((item["skill"],item["tag"],item["case_id"] or ""),[]).append((owner,item))

    def rank(item):
        # One prior success and failure limit the impact of tiny samples.
        return ((item["successes"]+1)/(item["completed"]+item["negative"]+2),
                item["last_success"] or 0,item["accepted_at"],item["id"])

    policies={k:active_policy(db,key,k,now) for k in {k for k,_,_ in groups}}
    linked={}
    if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='policy_inputs'").fetchone():
        for k,(number,_) in policies.items():
            if number:
                linked[k]={i for i, in db.execute("SELECT signal FROM policy_inputs WHERE experiment=?",(number,))}

    def boosted(k,t,i):
        return t in policies[k][1] and (not linked.get(k) or i in linked[k])

    def representative(k,t,records):
        return max((item for _,item in records),key=lambda x:(boosted(k,t,x["id"]),rank(x)))

    def priority(pair):
        records=pair[1]
        score,last,stamp,_=max(rank(item) for _,item in records)
        k,tag,_=pair[0]
        boost=policies[k][1] if boosted(k,tag,representative(k,tag,records)["id"]) else []
        return (boost.index(tag) if tag in boost else 2,-score,-len({owner for owner,_ in records}),-last,-stamp,pair[0])

    rows=[]
    for (k,t,case),records in sorted(groups.items(),key=priority):
        best=representative(k,t,records)
        rows.append((k,t,len({owner for owner,_ in records}),len(records),best["id"],case))
    if ge_locale.language(ROOT)=="en":
        return [dict(id=i,case_id=case or None,skill=k,tag=t,threads=n,revision=v,priority=boosted(k,t,i),
                     advice=ge_locale.FOCUS[k]+" "+ge_locale.CHECK[t]+
                     (" Confirmed independently more than once. Prioritize this case for regression testing." if n>=2 else ""))
                for k,t,n,v,i,case in rows]
    return [dict(id=i,case_id=case or None,skill=k,tag=t,threads=n,revision=v,priority=boosted(k,t,i),
                 advice=FOCUS[k]+"。"+CHECK[t]+"。"+("多次独立确认，优先将该反例纳入回归测试。" if n>=2 else ""))
            for k,t,n,v,i,case in rows]


def measure(db,key,thread,args,now):
    action=args[0]
    if action=="track":
        checks=hints(db,key,now,args[1])[:2]
        db.executemany("INSERT OR IGNORE INTO outcomes(signal,viewer,shown) VALUES(?,?,?)",
                       [(item["id"],thread,now) for item in checks])
        return dict(local_checks=checks)

    i=int(args[1])
    need(db.execute("SELECT 1 FROM signals WHERE id=? AND project=? AND state='accepted'",
                    (i,key)).fetchone())
    need(usable(db,key,i,now))
    pair=(i,thread)
    if action=="use":
        change=db.execute("""UPDATE outcomes SET adopted=? WHERE signal=? AND viewer=?
                             AND adopted IS NULL""",(now,*pair))
    elif action=="negative":
        change=db.execute("""UPDATE outcomes SET negative=1 WHERE signal=? AND viewer=?
                             AND negative=0""",pair)
        db.execute("UPDATE signals SET state='review' WHERE id=?",(i,))
    else:
        before,after=map(int,args[3:]) if len(args)==5 else (None,None)
        change=db.execute("""UPDATE outcomes SET result=?,finished=?,before_errors=?,after_errors=?
                             WHERE signal=? AND viewer=? AND adopted IS NOT NULL AND result IS NULL""",
                          (args[2],now,before,after,*pair))
    need(change.rowcount==1)
    if action=="negative" or (action=="outcome" and args[2]=="failure"):
        reset_policy(db,key,i)
    return dict(id=i,recorded=action)


def act(db,args,who,now):
    role,project,owner=who
    db.execute("BEGIN IMMEDIATE")
    key,thread=keys(db,project,owner)
    action=args[0]
    if action in ("preview","evidence"):
        return case_info(db,key,int(args[1]),now,action=="preview")
    if action not in ("stats","status") and args!=["auto","status"]:
        db.execute("""DELETE FROM signals WHERE project=? AND (stamp<=? OR
                      (state IN ('failed','pending','void') AND stamp<=?))""",
                   (key,now-VALID,now-TTL))
    automatic=action=="auto"
    if (action in ("forget","pause") or args==["auto","off"]) and experiments_exist(db):
        db.execute("DELETE FROM experiments WHERE project=?",(key,))
    if action=="forget" or args==["auto","off"]:
        db.execute("DELETE FROM auto_feedback WHERE project=?",(key,))
        db.execute("""UPDATE signals SET state='void' WHERE project=? AND state IN ('failed','pending')
                      AND id IN (SELECT id FROM auto_signals)""",(key,))
    if automatic:
        if args[1]=="on":
            need(not paused(db,key))
            db.execute("INSERT OR IGNORE INTO auto_feedback VALUES(?)",(key,))
        enabled=bool(db.execute("SELECT 1 FROM auto_feedback WHERE project=?",(key,)).fetchone())
        if len(args)==2:
            return dict(enabled=enabled and not paused(db,key),paused=paused(db,key))
        need(enabled)
        action="observe"
    if action=="status":
        pending=[dict(id=i,skill=k,tag=t) for i,k,t in db.execute(
            """SELECT id,skill,tag FROM signals WHERE project=? AND owner=?
            AND state='pending' AND stamp>?""",(key,thread,now-TTL))]
        for item in pending:
            case=db.execute("SELECT case_id FROM case_links WHERE signal=?",(item["id"],)).fetchone()
            if case:
                item["case_id"]=case[0]
        return dict(paused=paused(db,key),pending=pending,active=hints(db,key,now))
    if action in ("pause","resume","forget"):
        if action!="resume" and db.execute("SELECT 1 FROM sqlite_master WHERE name='cycles' AND type='table'").fetchone():
            if action=="forget":
                db.execute("DELETE FROM cycles WHERE project=?",(key,))
            else:
                import lifecycle
                lifecycle.reset(db,key)
        if action!="resume" and db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='auto_turns'").fetchone():
            db.execute("DELETE FROM auto_turns WHERE project=?",(key,))
            if action=="forget":
                db.execute("DELETE FROM auto_projects WHERE project=?",(key,))
                if db.execute("SELECT 1 FROM sqlite_master WHERE name='open_reviews' AND type='table'").fetchone():
                    db.execute("DELETE FROM open_reviews WHERE project=?",(key,))
        if action!="resume" and db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='learned'").fetchone():
            db.execute("CREATE TABLE IF NOT EXISTS vault_epochs(project TEXT PRIMARY KEY,nonce TEXT)")
            db.execute("INSERT OR REPLACE INTO vault_epochs VALUES(?,?)",(key,secrets.token_hex(12)))
            if action=="forget":
                db.execute("DELETE FROM learned WHERE project=?",(key,))
        if action=="forget":
            db.execute("DELETE FROM signals WHERE project=?",(key,))
        elif action=="pause":
            db.execute("UPDATE signals SET state='void' WHERE project=? AND state IN ('failed','pending')",(key,))
        db.execute("INSERT OR REPLACE INTO projects VALUES(?,?)",(key,int(action!="resume")))
        return dict(ok=True,paused=action!="resume")
    if action=="stats":
        return dict(records=[item for _,item in statistics(db,key,now)])
    need(not paused(db,key))
    if action in ("retire","restore"):
        if action=="restore":
            need(usable(db,key,int(args[1]),now))
        targets=("accepted","review","suspended") if action=="retire" else ("retired","review","suspended")
        state="retired" if action=="retire" else "accepted"
        changed=db.execute("""UPDATE signals SET state=? WHERE project=? AND id=?
                              AND state IN (?,?,?)""",(state,key,int(args[1]),*targets))
        need(changed.rowcount==1)
        if action=="retire":
            reset_policy(db,key,int(args[1]))
        return dict(id=int(args[1]),state=state)
    if action in ("track","use","outcome","negative"):
        need(db.execute("SELECT 1 FROM auto_feedback WHERE project=?",(key,)).fetchone())
        return measure(db,key,thread,args,now)
    if action=="observe":
        _,skill,t,result=args[:4]
        case=args[4] if len(args)==5 else None
        if case=="new":
            case=secrets.token_hex(8)
        elif case:
            need(db.execute("""SELECT 1 FROM case_links c JOIN signals s ON c.signal=s.id
                 WHERE s.project=? AND s.skill=? AND s.tag=? AND c.case_id=?""",(key,skill,t,case)).fetchone())
        extra={"case_id":case} if case else {}
        row=db.execute("""SELECT s.id,s.state FROM signals s LEFT JOIN case_links c ON c.signal=s.id
            WHERE s.project=? AND s.owner=? AND s.skill=? AND s.tag=? AND c.case_id IS ?
            AND s.state IN ('failed','pending')""",(key,thread,skill,t,case)).fetchone()
        if row:
            marked=db.execute("SELECT 1 FROM auto_signals WHERE id=?",(row[0],)).fetchone()
            need(bool(marked)==automatic)
        if result=="fail":
            if row and row[1]=="pending":
                db.execute("UPDATE signals SET state='void' WHERE id=?",(row[0],))
                row=None
            if not row:
                db.execute("INSERT INTO signals(id,project,owner,skill,tag,state,stamp) VALUES(?,?,?,?,?,'failed',?)",
                           (secrets.randbits(52)+1,key,thread,skill,t,now))
                if automatic:
                    db.execute("INSERT INTO auto_signals VALUES(last_insert_rowid())")
                if case:
                    db.execute("INSERT INTO case_links VALUES(last_insert_rowid(),?,?,NULL)",(case,now))
            return dict(state="failed",**extra)
        need(row)
        db.execute("UPDATE signals SET state='pending' WHERE id=?",(row[0],))
        if case:
            db.execute("UPDATE case_links SET passed=COALESCE(passed,?) WHERE signal=?",(now,row[0]))
        return dict(state="pending",id=row[0],skill=skill,tag=t,**extra)
    _,number,decision=args[:3]
    row=db.execute("""SELECT skill,tag FROM signals WHERE id=? AND project=? AND owner=?
        AND state='pending' AND stamp>?""",(int(number),key,thread,now-TTL)).fetchone()
    need(row)
    link=db.execute("SELECT case_id FROM case_links WHERE signal=?",(int(number),)).fetchone()
    need(bool(link)==(len(args)==9))
    extra=record_review(db,key,int(number),*row,link[0],decision,args[3:],now) if link else {}
    if decision=="reject":
        db.execute("UPDATE signals SET state='void' WHERE id=?",(int(number),))
        return dict(state="quarantined",**extra)
    db.execute("UPDATE signals SET state='accepted',stamp=? WHERE id=?",(now,int(number)))
    return dict(state="accepted",**extra)


def numeric(value,limit=18):
    return value.isascii() and value.isdigit() and len(value)<=limit


def validate(args):
    if len(args)==5 and args[0] in ("auto","observe"):
        need((args[4]=="new" and args[3]=="fail") or re.fullmatch("[0-9a-f]{16}",args[4]))
        return validate(args[:4])
    if len(args)==9 and args[0]=="verify":
        need(re.fullmatch("[0-9a-f]{16}",args[3]) and re.fullmatch("[0-9a-f]{7,64}",args[4])
             and args[5] in ("reproduced","not_reproduced") and args[6] in ("pass","fail")
             and args[7] in ("pass","fail") and numeric(args[8],8) and 0<int(args[8])<=86400000)
        return validate(args[:3])
    allowed=(len(args)==1 and args[0] in ("status","stats","pause","resume","forget") or
             len(args)==2 and args[0]=="track" and args[1] in FOCUS or
             len(args)==2 and args[0] in ("retire","restore","use","negative","preview","evidence") and numeric(args[1]) or
             len(args) in (3,5) and args[0]=="outcome" and numeric(args[1])
             and args[2] in ("success","failure") and all(numeric(x,4) for x in args[3:]) or
             len(args)==3 and args[0]=="guide" and args[1] in ROLES and args[2] in FOCUS or
             len(args)==3 and args[0]=="verify" and args[1].isascii() and args[1].isdigit()
             and 0<len(args[1])<=18 and args[2] in ("accept","reject") or
             len(args)==2 and args[0]=="auto" and args[1] in ("on","off","status") or
             len(args)==4 and args[0] in ("auto","observe") and args[1] in FOCUS and
             args[2] in CHECK and args[3] in ("fail","pass"))
    need(allowed)


def guide(role,skill):
    import engineering
    out=engineering.load_guide(skill,role)
    out["local_checks"]=[]
    if out.get("mode")=="read_only" or ge_paths.profile()=="basic":
        return out
    try:
        path=location()
        if path.exists():
            actual,project,owner=identity()
            need(actual==role)
            with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True,timeout=2)) as db:
                db.execute("BEGIN")
                key,_=keys(db,project,owner)
                out["local_checks"]=hints(db,key,int(time.time()),skill)[:2]
    except Exception:
        pass  # Fallback is the unchanged, verified Stage 5 guide.
    return out


def main():
    try:
        args=sys.argv[1:]
        if args in (["--help"], ["-h"]):
            sys.stdout.reconfigure(encoding="utf-8")
            print(ge_locale.help_text("daily"))
            return 0
        validate(args)
        if args[0]=="guide":
            result=guide(*args[1:])
        else:
            need(ge_paths.profile()!="basic")
            who=identity()
            need(who[0]==("tester" if args[0]=="verify" else "lead"))
            path=location()
            path.parent.mkdir(exist_ok=True)
            with closing(sqlite3.connect(path,timeout=3)) as db:
                init(db)
                with db:
                    result=act(db,args,who,int(time.time()))
        if args[0]=="guide":
            sys.stdout.reconfigure(encoding="utf-8")
        print(json.dumps(result,ensure_ascii=args[0]!="guide"))
        return 0
    except Exception:
        print('{"available":false}')
        return 1


if __name__=="__main__":
    sys.exit(main())
