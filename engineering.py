"""Read a single built-in playbook. Does not accept project paths or task data."""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
ROLES = {
    "lead": "确定范围、责任人与验收条件，核验关键证据后交付。",
    "architect": "明确契约、数据不变量、兼容与回退；未分配实现工作时只读。",
    "researcher": "只读核实环境、版本与原始证据，标明推断。",
    "implementer": "只修改获分配文件，保留他人改动，运行针对性验证。",
    "reviewer": "只读寻找反例和回归，用触发条件和位置支持结论。",
    "tester": "在隔离环境独立确定预期和失败样本，不修改业务源码。",
}
PINS = {
    "bug":"64e60ab02e8f41256d912e6b4fb370556200205c0395c189a60536bef2f1f661",
    "web":"ee65d7c131cb61c88087cbe0560854375e305b8ed726672d5629e521d15004f4",
    "review":"8321fdfe054cc2b1475df1c6bcc18636d8c941e60b60499daae11f4bf7f27f75",
    "test":"c7c2c4ec4e8951b82a777d42c101931e91cea9a5d80208dc16eef597a4f2fad8",
    "db":"a606b92062f3d2491641dab7dc0f0475233b964289934661836f262c89710a01",
    "win":"8feb248158274382aaec692de2f1816059af03174659d3b9d0084874191f06b2",
}


def current_role():
    uri=(Path.home()/".codex/state_5.sqlite").as_uri()+"?mode=ro"
    with closing(sqlite3.connect(uri,uri=True,timeout=2)) as db:
        row=db.execute("SELECT agent_path,agent_role FROM threads WHERE id=?",
                       (os.environ.get("CODEX_THREAD_ID"),)).fetchone()
    if not row:
        return None
    return "lead" if row[0] in (None,"/root") and not row[1] else row[1]


def select(skill, role, actual):
    if role not in ROLES or role!=actual or skill not in PINS:
        raise ValueError("invalid selection")
    f=ROOT/"library"/(skill+".md")
    if f.resolve(strict=True)!=f or f.stat().st_size>8192:
        raise ValueError("invalid file")
    data=f.read_bytes()
    if hashlib.sha256(data).hexdigest()!=PINS[skill]:
        raise ValueError("changed instructions")
    guide=data.decode("utf8")
    version=1
    if (ROOT/".evolution").exists():
        import evolution
        version,extra=evolution.active(ROOT,skill)
        if extra:
            guide+="\n## 已验证的补充检查\n"+extra+"\n"
    return dict(skill=skill,version=version,role=role,scope=ROLES[role],
                rule="仅按当前任务和权限使用，技能不授予写入或共享权限。",
                guide=guide)


def main():
    p=argparse.ArgumentParser()
    p.add_argument("role",choices=ROLES)
    p.add_argument("skill",choices=PINS)
    args=p.parse_args()
    try:
        result=select(args.skill,args.role,current_role())
    except (ValueError,OSError,sqlite3.Error,RuntimeError,KeyError,IndexError,TypeError,ImportError):
        print('{"available":false}')
        return 1
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return 0


if __name__=="__main__":
    sys.exit(main())
