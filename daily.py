"""Local task feedback. Only accept bounded, user-authorized engineering signals."""
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
import sqlite3
import sys
import time
from contextlib import closing

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import ge_locale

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


def canonical(path):
    path=os.path.normcase(str(path))
    if os.name=="nt":
        path=path.removeprefix("\\\\?\\")
    return os.path.normcase(str(Path(path).resolve(strict=True)))


def identity():
    uri=(Path.home()/".codex/state_5.sqlite").as_uri()+"?mode=ro"
    token=os.environ.get("CODEX_THREAD_ID")
    with closing(sqlite3.connect(uri,uri=True,timeout=2)) as db:
        def read(t):
            row=db.execute("SELECT agent_path,agent_role,source,cwd FROM threads WHERE id=?",(t,)).fetchone()
            need(row and row[3])
            return row
        path,role,source,base=read(token)
        if path in (None,"/root") and not role:
            owner=token
            role="lead"
        else:
            need(role in ROLES-{"lead"})
            owner=json.loads(source)["subagent"]["thread_spawn"]["parent_thread_id"]
            parent=read(owner)
            need(parent[0] in (None,"/root") and not parent[1] and owner!=token)
            need(os.path.normcase(str(parent[3]))==os.path.normcase(str(base)))
    cwd=Path.cwd()
    # Never follow a task-supplied path to choose another project.
    need(cwd.parent!=cwd and canonical(cwd)==canonical(base))
    st=cwd.stat()
    need(st.st_ino)
    project=[canonical(cwd),st.st_dev,st.st_ino,getattr(st,"st_birthtime_ns",0)]
    return role,project,owner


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
    CREATE UNIQUE INDEX IF NOT EXISTS pending_once ON signals(project,owner,skill,tag)
      WHERE state IN ('failed','pending');
    """)
    with db:
        db.execute("INSERT INTO meta SELECT ? WHERE NOT EXISTS(SELECT 1 FROM meta)",
                   (secrets.token_bytes(32),))


def keys(db,project,owner):
    secret=db.execute("SELECT secret FROM meta").fetchone()[0]
    def tag(value):
        return hmac.new(secret,json.dumps(value).encode(),hashlib.sha256).hexdigest()
    return tag(project),tag([project,owner])


def paused(db,key):
    return bool(db.execute("SELECT 1 FROM projects WHERE project=? AND paused=1",(key,)).fetchone())


def hints(db,key,now,skill=None):
    if paused(db,key):
        return []
    rows=db.execute("""SELECT skill,tag,count(distinct owner),count(*) FROM signals
        WHERE project=? AND state='accepted' AND stamp>? AND (? IS NULL OR skill=?)
        GROUP BY skill,tag ORDER BY 3 DESC,max(stamp) DESC,tag""",(key,now-VALID,skill,skill))
    if ge_locale.language(ROOT)=="en":
        return [dict(skill=k,tag=t,threads=n,revision=v,
                     advice=ge_locale.FOCUS[k]+" "+ge_locale.CHECK[t]+
                     (" Confirmed independently more than once. Prioritize this case for regression testing." if n>=2 else ""))
                for k,t,n,v in rows]
    return [dict(skill=k,tag=t,threads=n,revision=v,
                 advice=FOCUS[k]+"。"+CHECK[t]+"。"+("多次独立确认，优先将该反例纳入回归测试。" if n>=2 else ""))
            for k,t,n,v in rows]


def act(db,args,who,now):
    role,project,owner=who
    db.execute("BEGIN IMMEDIATE")
    db.execute("""DELETE FROM signals WHERE stamp<=? OR
                  (state IN ('failed','pending','void') AND stamp<=?)""",(now-VALID,now-TTL))
    key,thread=keys(db,project,owner)
    action=args[0]
    automatic=action=="auto"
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
    if action=="rollback":
        db.execute("UPDATE signals SET state='void' WHERE project=? AND skill=? AND state IN ('pending','failed','accepted','suspended')",(key,args[1]))
        return dict(ok=True)
    need(not paused(db,key))
    if action=="observe":
        _,skill,t,result=args
        row=db.execute("""SELECT id,state FROM signals WHERE project=? AND owner=?
            AND skill=? AND tag=? AND state IN ('failed','pending')""",(key,thread,skill,t)).fetchone()
        if row:
            marked=db.execute("SELECT 1 FROM auto_signals WHERE id=?",(row[0],)).fetchone()
            need(bool(marked)==automatic)
        if result=="fail":
            # Never recommend an unresolved rule or accept a stale parallel review.
            db.execute("""UPDATE signals SET state='suspended' WHERE project=? AND skill=?
                          AND tag=? AND state='accepted'""",(key,skill,t))
            db.execute("""UPDATE signals SET state='void' WHERE project=? AND skill=?
                          AND tag=? AND owner<>? AND state IN ('pending','failed')""",
                       (key,skill,t,thread))
            if row and row[1]=="pending":
                db.execute("UPDATE signals SET state='void' WHERE id=?",(row[0],))
                row=None
            if not row:
                db.execute("INSERT INTO signals(id,project,owner,skill,tag,state,stamp) VALUES(?,?,?,?,?,'failed',?)",
                           (secrets.randbits(52)+1,key,thread,skill,t,now))
                if automatic:
                    db.execute("INSERT INTO auto_signals VALUES(last_insert_rowid())")
            return dict(state="failed")
        need(row)
        db.execute("UPDATE signals SET state='pending' WHERE id=?",(row[0],))
        return dict(state="pending",id=row[0],skill=skill,tag=t)
    _,number,decision=args
    row=db.execute("""SELECT skill,tag FROM signals WHERE id=? AND project=? AND owner=?
        AND state='pending' AND stamp>?""",(int(number),key,thread,now-TTL)).fetchone()
    need(row)
    if decision=="reject":
        db.execute("""UPDATE signals SET state='void' WHERE project=? AND skill=?
          AND tag=? AND state IN ('accepted','pending','failed','suspended')""",(key,*row))
        return dict(state="quarantined")
    db.execute("""UPDATE signals SET state='accepted' WHERE project=? AND skill=?
                  AND tag=? AND state='suspended'""",(key,*row))
    db.execute("UPDATE signals SET state='accepted',stamp=? WHERE id=?",(now,int(number)))
    return dict(state="accepted")


def validate(args):
    allowed=(len(args)==1 and args[0] in ("status","pause","resume","forget") or
             len(args)==2 and args[0]=="rollback" and args[1] in FOCUS or
             len(args)==3 and args[0]=="guide" and args[1] in ROLES and args[2] in FOCUS or
             len(args)==3 and args[0]=="verify" and args[1].isascii() and args[1].isdigit()
             and 0<len(args[1])<=18 and args[2] in ("accept","reject") or
             len(args)==2 and args[0]=="auto" and args[1] in ("on","off","status") or
             len(args)==4 and args[0] in ("auto","observe") and args[1] in FOCUS and
             args[2] in CHECK and args[3] in ("fail","pass"))
    need(allowed)


def guide(role,skill):
    import engineering
    out=engineering.select(skill,role,engineering.current_role())
    out["local_checks"]=[]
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
