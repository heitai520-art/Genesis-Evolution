"""Tester-only receipts. No command dispatch or transcript access."""
from pathlib import Path
from contextlib import closing
import sys,sqlite3,json,time
HERE=Path(__file__).resolve().parent
ROOT=HERE if (HERE/"ge_paths.py").is_file() else HERE.parent
sys.path.insert(0,str(ROOT))
import ge_paths, ge_session
ge_paths.activate()
import daily,vault,aftertask,lifecycle
from daily import need

def receive(x):
    need(ge_paths.profile()=="advanced")
    need(x["hook_event_name"]=="SubagentStop" and x["agent_type"]=="tester"
         and x["stop_hook_active"] is False)
    if not isinstance(x.get("last_assistant_message"),str) or '"nonce"' not in x["last_assistant_message"]:return
    child=x["agent_id"]
    parent=x["session_id"]
    need(isinstance(child,str) and child!=parent)
    uri=ge_session.state_uri()
    with closing(sqlite3.connect(uri,uri=True,timeout=1.5)) as db:
        row=db.execute("SELECT agent_path,agent_role,source,cwd,created_at FROM threads WHERE id=?",(child,)).fetchone()
    need(row and row[0] not in (None,"/root") and row[1]=="tester")
    source=json.loads(row[2])["subagent"]["thread_spawn"]
    need(source["parent_thread_id"]==parent and source["depth"]==1 and source["agent_role"]=="tester")
    project,session=aftertask.context(dict(session_id=parent,cwd=x["cwd"]))
    need(daily.canonical(row[3])==project[0])
    path=daily.location()
    need(path.exists())
    with closing(sqlite3.connect(path,timeout=1.5)) as db,db:
        db.execute("BEGIN IMMEDIATE")
        key,owner=daily.keys(db,project,session)
        need(not daily.paused(db,key) and aftertask.opened(db,key))
        data=lifecycle.load(db,key)
        need(data and data.get("autonomous") and data.get("auto") and data["enabled"])
        _,actor=daily.keys(db,project,child)
        import handoff
        handoff.accept(db,key,owner,actor,data,x["last_assistant_message"],int(time.time()),row[4])
        lifecycle.save(db,key,data)

if __name__=="__main__":
    try:
        need(sys.argv[1:]==["hook"])
        raw=sys.stdin.buffer.read(65537)
        need(len(raw)<=65536)
        receive(json.loads(raw,object_pairs_hook=vault.unique))
    except Exception:
        pass
