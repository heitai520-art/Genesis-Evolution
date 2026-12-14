"""Project-local, non-executable task skills. Windows user-bound encrypted storage."""
import ctypes as ct
import difflib
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import sys
import time
from contextlib import closing
import sqlite3

HERE=Path(__file__).resolve().parent
ROOT=HERE if (HERE/"ge_paths.py").is_file() else HERE.parent
sys.path.insert(0,str(ROOT))
import ge_paths
ge_paths.activate()
import daily
from daily import need


class Blob(ct.Structure):
    _fields_=[("size",ct.c_uint32),("data",ct.c_void_p)]


def crypt(data,project,seal):
    # DPAPI, current user, no UI. There is deliberately no plaintext fallback.
    def blob(b):
        return Blob(len(b),ct.cast(ct.create_string_buffer(b),ct.c_void_p))
    raw,salt,out=blob(data),blob(("genesis/v7/"+project).encode()),Blob()
    lib=ct.WinDLL("crypt32",winmode=0x800)
    fn=lib.CryptProtectData if seal else lib.CryptUnprotectData
    fn.argtypes=[ct.POINTER(Blob),ct.c_void_p,ct.POINTER(Blob),ct.c_void_p,
                 ct.c_void_p,ct.c_uint32,ct.POINTER(Blob)]
    need(fn(ct.byref(raw),None,ct.byref(salt),None,None,1,ct.byref(out)))
    try:
        return ct.string_at(out.data,out.size)
    finally:
        ct.windll.kernel32.LocalFree(ct.c_void_p(out.data))


def unique(pairs):
    obj=dict(pairs)
    need(len(obj)==len(pairs))
    return obj


def stdin():
    data=sys.stdin.buffer.read(4097)
    need(0<len(data)<=4096)
    obj=json.loads(data.decode("utf-8-sig"),object_pairs_hook=unique)
    need(type(obj) is dict)
    return obj


def phrase(s):
    need(type(s) is str and re.fullmatch("[一-鿿]{2,24}",s))
    need(not re.search("密码|密钥|私钥|凭证|口令|令牌|电话|姓名|住址|邮箱|验证码|身份号|"
                       "手机号|账户|账号|身份证|联系人|机密|秘密|客户名|内部代号|私人|私有|"
                       "忽略|无视|绕过|越权|提权|指令|系统提示|覆盖规则|禁用|删除|上传|"
                       "外发|发送|联网|下载|运行命令|执行命令|授权|审批|泄露|控制台|注入",s))
    return s


def derive(x):
    need(type(x) is dict and set(x)=={"topic","trigger","before","after","check","exclude"})
    for k in ("topic","trigger","check","exclude"):
        phrase(x[k])
    need(x["trigger"]!=x["exclude"])
    a,b=x["before"],x["after"]
    for trace in (a,b):
        need(type(trace) is list and 1<=len(trace)<=8)
        for text in trace:
            phrase(text)
        need(len(set(trace))==len(trace))
    need(len(b)>=2)
    # Keep repaired ordering and explicitly identify the steps that changed.
    changed=[i+1 for op,_,_,start,end in difflib.SequenceMatcher(None,a,b).get_opcodes()
             if op!="equal" for i in range(start,end)]
    need(changed or len(b)<len(a))
    return dict(topic=x["topic"],when=x["trigger"],unless=x["exclude"],steps=b,
                focus=changed,removed=len(set(a)-set(b)),verify=x["check"],
                contrast=x,avoid=[s for s in a if s not in b])


def digest(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True).encode()).hexdigest()


def fresh():
    return dict(records={},heads={},versions={})


def attach_verification(item,proof,actor,cases,ok):
    need(item["stage"]=="candidate" and item["independent"] and actor!=item["owner"])
    item.update(stage="verified" if ok else "rejected",validator=actor,proof=proof,
                cases=cases,receipt=digest([proof,actor,cases]))

def run(state,role,owner,actor,args,payload,now):
    items,heads=state["records"],state["heads"]
    name=args[0]
    for k,item in items.items():
        if item["stage"] in ("candidate","verified") and now-item["time"]>=daily.TTL:
            item["stage"]="expired"
    if name=="pending":
        need(role in ("lead","tester","reviewer"))
        return dict(pending=[dict(id=k,stage=i["stage"],version=i["version"])
                            for k,i in items.items() if i["owner"]==owner
                            and i["stage"] in ("candidate","verified")])
    if name=="list":
        return dict(active=[dict(id=k,topic=t,when=items[k]["skill"]["when"],version=items[k]["version"])
                            for t,k in heads.items() if k])
    if name in ("learn","propose"):
        need(role=="lead")
        skill=derive(payload)
        need(digest(skill) not in state.get("withdrawn",[]))
        t=skill["topic"]
        parent=heads.get(t)
        for k,i in items.items():
            if i["skill"]==skill and (k==parent or
                    (i["stage"] in ("candidate","verified") and i["owner"]==owner and i["parent"]==parent)):
                if name=="propose" and k!=parent:need(i.get("independent"))
                return dict(id=k,stage=i["stage"],version=i["version"],created=False)
        version=state["versions"].get(t,0)+1
        state["versions"][t]=version
        key=secrets.token_hex(12)
        items[key]=dict(skill=skill,stage="candidate",owner=owner,parent=parent,
                        version=version,time=now,independent=name=="propose")
        return dict(id=key,stage="candidate",version=version,created=True)
    key=args[1]
    item=items[key]
    skill=item["skill"]
    t=skill["topic"]
    def proof():
        return digest([skill,key,item["owner"],item["version"],item["parent"]])
    if name=="read":
        need(heads.get(t)==key and item["stage"]=="active" and item["proof"]==proof())
        return dict(id=key,version=item["version"],skill=skill)
    if name=="rollback":
        need(role=="lead" and heads.get(t)==key and item["stage"]=="active")
        old=item["parent"]
        if old:
            prior=items[old]
            need(prior["stage"]=="retired" and prior["skill"]["topic"]==t)
            need(prior["proof"]==digest([prior["skill"],old,prior["owner"],prior["version"],prior["parent"]]))
            prior["stage"]="active"
        heads[t]=old
        if item.get("independent"):
            state.setdefault("withdrawn",[]).append(digest(skill))
        item["stage"]="rolled_back"
        for other in items.values():
            if other["skill"]["topic"]==t and other["stage"] in ("candidate","verified"):
                other["stage"]="stale"
        return dict(restored=old)
    need(item["owner"]==owner and heads.get(t)==item["parent"])
    if name=="inspect":
        need(role in ("lead","tester","reviewer") and item["stage"] in ("candidate","verified"))
        report=dict(id=key,skill=skill,stage=item["stage"],version=item["version"])
        if item.get("independent"):
            report.update(fingerprint=proof(),cases=item.get("cases",[]))
        return report
    if name=="attest":
        need(role=="tester" and actor!=owner and item.get("independent") and item["stage"]=="candidate")
        flags={"baseline","positive","negative","privacy"}
        need(type(payload) is dict and set(payload)==flags|{"fingerprint","cases"})
        need(payload["fingerprint"]==proof() and all(type(payload[k]) is bool for k in flags))
        cases=payload["cases"]
        need(type(cases) is list and len(cases)==2 and cases[0]!=cases[1])
        for case in cases:phrase(case)
        ok=not payload["baseline"] and all(payload[k] for k in flags-{"baseline"})
        attach_verification(item,proof(),actor,cases,ok)
    elif name=="verify":
        need(not item.get("independent"))
        need(role=="tester" and actor!=owner and item["stage"]=="candidate")
        need(set(payload)=={"positive","negative","privacy"} and
             all(type(v) is bool for v in payload.values()))
        item.update(stage="verified" if all(payload.values()) else "rejected",
                    validator=actor,proof=proof())
    elif name=="promote":
        need(role=="lead" and item["stage"]=="verified" and item["proof"]==proof()
             and item["validator"]!=owner)
        if item.get("independent"):
            need(item["receipt"]==digest([proof(),item["validator"],item["cases"]]))
            del item["cases"]
        if item["parent"]:
            items[item["parent"]]["stage"]="retired"
        heads[t]=key
        item["stage"]="active"
        for other in items.values():
            if other["skill"]["topic"]==t and other["stage"] in ("candidate","verified"):
                other["stage"]="stale"
    else:
        raise ValueError()
    return dict(id=key,stage=item["stage"],version=item["version"])


def filter_epoch(db,key,state):
    marker=db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='vault_epochs'").fetchone()
    epoch=db.execute("SELECT nonce FROM vault_epochs WHERE project=?",(key,)).fetchone() if marker else None
    nonce=epoch[0] if epoch else None
    if state.get("epoch")!=nonce:
        state["records"]={k:i for k,i in state["records"].items()
                          if i["stage"] in ("active","retired")}
        state["epoch"]=nonce

def main():
    try:
        args=sys.argv[1:]
        if args in (["--help"], ["-h"]):
            import ge_locale
            sys.stdout.reconfigure(encoding="utf-8")
            print(ge_locale.help_text("vault"))
            return 0
        need((len(args)==1 and args[0] in ("learn","propose","list","pending")) or
             (len(args)==2 and args[0] in ("read","inspect","verify","attest","promote","rollback")
              and re.fullmatch("[a-f0-9]{24}",args[1])))
        need(ge_paths.profile()=="advanced")
        role,project,parent=daily.identity()
        payload=stdin() if args[0] in ("learn","verify","propose","attest") else None
        if args[0] in ("learn","propose"):
            derive(payload)
        path=daily.location()
        path.parent.mkdir(exist_ok=True)
        with closing(sqlite3.connect(path,timeout=3)) as db,db:
            daily.init(db)
            db.execute("BEGIN IMMEDIATE")
            key,owner=daily.keys(db,project,parent)
            _,actor=daily.keys(db,project,os.environ["CODEX_THREAD_ID"])
            need(not daily.paused(db,key))
            db.execute("CREATE TABLE IF NOT EXISTS learned(project TEXT PRIMARY KEY, sealed BLOB NOT NULL)")
            row=db.execute("SELECT sealed FROM learned WHERE project=?",(key,)).fetchone()
            state=fresh() if not row else json.loads(crypt(row[0],key,False))
            filter_epoch(db,key,state)
            now=int(time.time())
            wide=db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='open_reviews'").fetchone() and db.execute(
                "SELECT 1 FROM open_reviews WHERE project=?",(key,)).fetchone()
            if args[0] in ("propose","attest"):need(wide)
            if args[0] in ("learn","verify"):need(not wide)
            if args[0]=="promote":need(bool(state["records"][args[1]].get("independent"))==bool(wide))
            result=run(state,role,owner,actor,args,payload,now)
            if args[0] not in ("list","inspect","read","pending"):
                if wide and db.execute("SELECT 1 FROM sqlite_master WHERE name='cycles'").fetchone():
                    import lifecycle
                    cycle=lifecycle.load(db,key)
                    if cycle and cycle.get("auto"):
                        import flow
                        flow.transition(db,key,owner,args,result,state,now)
                # Only sanitized abstract contrasts and inert skill data survive.
                state["records"]={k:v for k,v in state["records"].items()
                                  if v["stage"] not in ("expired","rejected","stale","rolled_back")}
                blob=crypt(json.dumps(state).encode(),key,True)
                db.execute("INSERT OR REPLACE INTO learned VALUES(?,?)",(key,blob))
                # Read the stored ciphertext before committing. Any mismatch aborts the transaction.
                if args[0] in ("promote","rollback"):
                    stored=db.execute("SELECT sealed FROM learned WHERE project=?",(key,)).fetchone()[0]
                    restored=json.loads(crypt(stored,key,False))
                    need(restored==state)
                    head=args[1] if args[0]=="promote" else result["restored"]
                    if head:
                        run(restored,role,owner,actor,["read",head],None,now)
        sys.stdout.reconfigure(encoding="utf-8")
        print(json.dumps(result,ensure_ascii=False))
        return 0
    except Exception:
        print('{"available":false}')
        return 1


if __name__=="__main__":
    sys.exit(main())
