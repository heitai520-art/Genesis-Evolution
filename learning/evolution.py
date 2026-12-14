"""Offline finite-policy learning. No commands or text supplied by the observations."""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE if (HERE/"ge_paths.py").is_file() else HERE.parent
sys.path.insert(0,str(ROOT))
import ge_paths
ge_paths.activate()
import engineering

CARDS={
    "bug":"分页修复先测 n=k×页长，再测 n−1、n+1 与零条。非空末页不得凭空新增一页。固定相同输入重跑修前和修后版本。",
    "web":"同一内容分别在桌面与窄屏测量根元素 scrollWidth 和视口宽度。桌面通过仍须检查手机端网格、侧栏和不可断行文本，定位越界元素。",
    "review":"检查“仅在键不存在时写入”的契约。分别构造缺失键和已存 0、False、空串或 None 的键，核对旧值未被覆盖。用成员判断区分存在性和真值。",
    "test":"对成功返回但重复写入的变体做反例测试。核对持久化条数、主键与内容；返回值正确但重复落盘必须让测试失败。",
    "db":"迁移前保存主键到归属字段的映射。迁移后逐键双向核对，特别测试总行数不变但两条记录归属互换。错配立即中止切换。",
    "win":"在临时目录并置带方括号的目标和可被通配符匹配的相邻文件。对目标使用 -LiteralPath，操作前后验证目标内容和相邻文件哈希。",
}
EXAMPLES={
    "train_bug_plus_one":"20 条每页 10 条应得 2 页",
    "train_bug_extra_full":"整页末尾不能增加空页",
    "train_web_grid":"375px 视口检测双列固定宽度网格",
    "train_web_sidebar":"375px 视口检查 510px 最小宽度",
    "train_review_truth":"保留已有空串与 False",
    "train_review_zero":"已有数字零不得被默认值替代",
    "train_test_double":"返回成功但写入两行时断言失败",
    "train_test_triple":"CRLF 文件重复三次也必须检出",
    "train_db_rotate":"检测归属循环错位",
    "train_db_swap":"检测等行数下两条归属互换",
    "train_win_wildcard":"验证数字方括号相邻文件不变",
    "train_win_wildcard_cn":"验证中文方括号相邻文件不变",
}


def require(ok,reason):
    if not ok:
        raise ValueError(reason)


def pack(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"))


def digest(x):
    return hashlib.sha256(pack(x).encode()).hexdigest()


def pin(root,skill):
    base=hashlib.sha256((root/"library"/(skill+".md")).read_bytes()).hexdigest()
    require(base==engineering.PINS[skill],"base changed")
    return digest([skill,base])


def sources(root):
    return {f:hashlib.sha256(ge_paths.source_path(root,f).read_bytes()).hexdigest() for f in
            ("engineering.py","evolution.py","training.py","training.cjs","holdout.py","holdout.cjs","playwright_runtime.cjs")}


def observe(group):
    if group=="training":
        import training as suite
    else:
        import holdout as suite
    data=suite.run()
    raw=subprocess.check_output(["node",str(ge_paths.source_path(ROOT,group+".cjs"))],cwd=ROOT,timeout=90)
    data["web"]=json.loads(raw)
    require(set(data)==set(CARDS),"incomplete suite")
    return data


# Pin case membership and expected labels independently of measured predictions.
CASE_PINS={
    "training": {
        "bug": "cbaddce5e7130528bb0ddc9e7d8098ac386050ca5fd083dbe3b023187df97e4b",
        "review": "00c9a7daa261a22daa5229da0a160cbca5e18c7e9ca5ee0d69bffda906a0c290",
        "test": "2f4859c03fc9807912e432320defcf9559af2c4b9f36583a626e70e1079f1804",
        "db": "6a51197423fd58537469566ffc32ea7188f8b02296ca049a57041322b10d3db6",
        "win": "cdd5da108916af4c05ad0a80aa4092153cbcb6564eb8c269d30e39b8d0ea71d1",
        "web": "6baf40c5f8e141a5eccab1fd561eac754666c6f03ee25a7b5ffbc463f0d722a6"
    },
    "holdout": {
        "bug": "41783b331f522c5926e55d0c94f0505cbfd9b4e52aa823c0ebce74bdba36b17e",
        "review": "ca5cb96871b7b05ecf5a617224338852efad059414d51cd13c6a2a7a077fca84",
        "test": "17d121ab60e6d8eafdd4be3b9b4bfd3052bd01c10f7eb6d5e3fc98b959bf1ae8",
        "db": "2723f81d28217f2333ee5121a474b3d19c1aaa5a23a05630b8e972989b64e7d1",
        "win": "9a86147649bc51f5484ce673facd44cfe30dbc8780bf95039c3362bf1243d47e",
        "web": "00272d6a6321d7989d35d88cca93277fbbe625f87d219151385b1405a7ed9433"
    }
}


def fixed_cases(group,skill,rows):
    labels=sorted((r["id"],r["expected"]) for r in rows)
    require(digest(labels)==CASE_PINS[group][skill],"benchmark changed")


def score(rows):
    # Minimize classification errors over an allowlist. No free-form generated code.
    require(len(rows)>=4 and len({x["id"] for x in rows})==len(rows),"duplicate or missing cases")
    names=("basic","probe","strict")
    for x in rows:
        require(type(x["expected"]) is bool and set(x["checks"])==set(names) and
                all(type(v) is bool for v in x["checks"].values()),"invalid observation")
    truth=sum(x["expected"] for x in rows)
    require(min(truth,len(rows)-truth)>=2,"unbalanced examples")
    errors={n:sum(x["checks"][n]!=x["expected"] for x in rows) for n in names}
    return errors


def passes(rows,errors):
    return (errors["probe"]==0 and errors["strict"]>0 and
            sum(x["expected"] and not x["checks"]["basic"] for x in rows)>=2)


def learn(rows):
    errors=score(rows)
    require(passes(rows,errors),"insufficient repeatable benefit or regression")
    return dict(n=len(rows),errors=errors,policy="probe",proof=digest(rows))


def compare(skill,parent,training,holdout):
    # Version 1 uses basic. All releases allowed by release() use probe.
    current="basic" if parent==1 else "probe"
    require(not {r["id"] for r in training}.intersection(r["id"] for r in holdout),
            "overlapping cases")
    result=dict(active=parent,current=current,candidate="probe")
    better=True
    for group,rows in (("training",training),("holdout",holdout)):
        fixed_cases(group,skill,rows)
        errors=score(rows)
        delta=errors[current]-errors["probe"]
        regressions=sum(r["checks"][current]==r["expected"]!=r["checks"]["probe"] for r in rows)
        better &= passes(rows,errors) and delta>0 and regressions==0
        result[group]=dict(n=len(rows),baseline_errors=errors["basic"],
                           current_errors=errors[current],candidate_errors=errors["probe"],
                           errors_removed=delta,regressions=regressions,proof=digest(rows))
    result["decision"]="eligible" if better else "keep_active"
    return result


def evaluate(root,keys):
    for k in keys:
        pin(root,k)
    code=sources(root)
    training=observe("training")
    holdout=observe("holdout")
    require(code==sources(root),"source changed during evaluation")
    return {k:compare(k,active(root,k)[0],training[k],holdout[k]) for k in keys}


def extract_cases(k,rows):
    examples=sorted(r["id"] for r in rows if r["expected"] and
                    not r["checks"]["basic"] and r["checks"]["probe"])
    require(len(examples)>=2 and all(i in EXAMPLES and i.startswith("train_"+k+"_")
                                    for i in examples),"unreviewed example")
    return examples


def dbpath(root):
    folder=root/".evolution"
    path=folder/"library.sqlite3"
    require(folder.resolve()==folder and not path.is_symlink(),"unsafe state")
    return path


def open_db(root):
    path=dbpath(root)
    path.parent.mkdir(exist_ok=True)
    db=sqlite3.connect(path,timeout=15)
    db.executescript("""
      CREATE TABLE IF NOT EXISTS versions(skill TEXT,v INTEGER,body TEXT,hash TEXT,
        PRIMARY KEY(skill,v),UNIQUE(skill,hash));
      CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY,utc TEXT DEFAULT CURRENT_TIMESTAMP,
        skill TEXT,kind TEXT,v INTEGER,body TEXT,prior TEXT,hash TEXT);
    """)
    return db


def state(db,k):
    stack=[(1,None)]
    prior=""
    verified={}
    for op,v,raw,prev,h in db.execute("SELECT kind,v,body,prior,hash FROM events WHERE skill=? ORDER BY seq",(k,)):
        require(prior==prev and h==digest([prior,k,op,v,raw]),"audit mismatch")
        prior=h
        if op=="verify":
            require(json.loads(raw)["validator"]["role"]=="tester","invalid validation actor")
            verified[v]=raw
        elif op=="promote":
            require(verified.get(v)==raw and v>stack[-1][0],"unverified transition")
            stack.append((v,json.loads(raw)["release"]))
            verified.clear()
        elif op=="rollback":
            require(len(stack)>1 and stack[-1][0]==v,"invalid rollback")
            stack.pop()
            verified.clear()
        else:
            require(op=="extract","unknown event")
    return stack,prior,verified


def event(db,k,op,v,detail):
    _,prior,_=state(db,k)
    raw=pack(detail)
    db.execute("INSERT INTO events(skill,kind,v,body,prior,hash) VALUES(?,?,?,?,?,?)",
               (k,op,v,raw,prior,digest([prior,k,op,v,raw])))


def release(db,k,v,h,root):
    row=db.execute("SELECT body,hash FROM versions WHERE skill=? AND v=?",(k,v)).fetchone()
    require(row and row[1]==h,"release mismatch")
    item=json.loads(row[0])
    require(digest(item)==h and item["pin"]==pin(root,k) and
            item["training"]["policy"]=="probe","damaged skill")
    return item


def active(root,k,*,english=False):
    path=dbpath(root)
    if not path.exists():
        return 1,None
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)) as db:
        db.execute("BEGIN")
        stack,_,_=state(db,k)
        v,h=stack[-1]
        if v==1:
            return 1,None
        item=release(db,k,v,h,root)
        if english:
            import ge_locale
            examples=item["examples"]
            require(all(i in ge_locale.EXAMPLES and i.startswith("train_"+k+"_")
                        for i in examples),"unreviewed example")
            return v,ge_locale.CARDS[k]+"\nRegression cases: "+", ".join(
                ge_locale.EXAMPLES[i] for i in examples)+"."
        return v,item["guide"]


def change(db,root,op,keys,version=None,actor=None):
    db.execute("BEGIN IMMEDIATE")
    report={}
    if op!="rollback":
        code=sources(root)
        training=observe("training")
        if op!="extract":
            validation=observe("holdout")
        require(code==sources(root),"source changed during evaluation")
    for k in keys:
        stack,_,verified=state(db,k)
        parent=stack[-1][0]
        if op=="rollback":
            require(parent!=1,"at baseline")
            v,h=stack[-2]
            if v!=1:
                release(db,k,v,h,root)
            event(db,k,op,parent,{"target":v})
            report[k]={"active":v}
            continue
        fixed_cases("training",k,training[k])
        item=dict(pin=pin(root,k),training=learn(training[k]),sources=code,
                  examples=extract_cases(k,training[k]))
        item["guide"]=CARDS[k]+"\n回归样本："+"；".join(EXAMPLES[i] for i in item["examples"])+"。"
        h=digest(item)
        if op=="extract":
            row=db.execute("SELECT v FROM versions WHERE skill=? AND hash=?",(k,h)).fetchone()
            if row:
                v=row[0]
            else:
                v=db.execute("SELECT coalesce(max(v),1)+1 FROM versions WHERE skill=?",(k,)).fetchone()[0]
                db.execute("INSERT INTO versions VALUES(?,?,?,?)",(k,v,pack(item),h))
                event(db,k,op,v,{"release":h})
            report[k]=dict(version=v,active=parent,training=item["training"],examples=item["examples"])
            continue
        v=version
        release(db,k,v,h,root)
        require(v>parent,"use rollback for older versions")
        comparison=compare(k,parent,training[k],validation[k])
        require(comparison["decision"]=="eligible","no strict improvement; active preserved")
        evidence=dict(parent=parent,release=h,validation=learn(validation[k]),comparison=comparison)
        if op=="verify":
            require(actor and actor["role"]=="tester","independent validator required")
            evidence["validator"]=actor
        if op=="promote":
            require(v in verified,"verification required")
            evidence["validator"]=json.loads(verified[v])["validator"]
            require(actor and actor["role"]=="lead" and
                    actor["thread"]!=evidence["validator"]["thread"],"separate approval required")
            require(verified.get(v)==pack(evidence),"verification required")
        event(db,k,op,v,evidence)
        report[k]=dict(version=v,active=v if op=="promote" else parent,**evidence)
    return report


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=("extract","verify","promote","rollback","status","evaluate"))
    parser.add_argument("skill",choices=(*CARDS,"all"))
    parser.add_argument("version",type=int,nargs="?")
    a=parser.parse_args()
    keys=list(CARDS) if a.skill=="all" else [a.skill]
    try:
        require(ge_paths.profile()=="advanced","advanced profile required")
        role=engineering.current_role()
        require(role==("tester" if a.action=="verify" else "lead"),"role denied")
        require((a.action in ("verify","promote"))==(a.version is not None),"version argument")
        if a.action=="evaluate":
            result=evaluate(ROOT,keys)
        elif a.action=="status":
            result={k:active(ROOT,k)[0] for k in keys}
        else:
            with closing(open_db(ROOT)) as db,db:
                result=change(db,ROOT,a.action,keys,a.version,
                              dict(role=role,thread=digest(os.environ["CODEX_THREAD_ID"])))
        print(json.dumps(result,indent=2))
    except (ValueError,KeyError,IndexError,TypeError,sqlite3.Error,OSError,subprocess.SubprocessError) as exc:
        print(json.dumps(dict(error=str(exc) if type(exc) is ValueError else type(exc).__name__)))
        return 1
    return 0


if __name__=="__main__":
    sys.exit(main())
