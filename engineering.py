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
import ge_locale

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


EN_PINS = {
    "bug": "2e19b8dcfe6a204b861f502a55933f0aa9391175ff571b81ed35f7c69371aae1",
    "db": "8ad8b4192c38f7191aece608c79e21c253eb26ed71ad46aa4a636e266fa36e72",
    "review": "844e6b228c15a19b2c5479d044132b1a9f02e0f33626a8ec9502bc42c3b1ceed",
    "test": "355acc746b66305eca57d6a6095d74b6b9914c8016ce83005e3ff5bd39e675ce",
    "web": "e86919e752e10f5ab15c729e85fd502cdb10abe90573ac9da3988ae168d980c6",
    "win": "67e1cfef8d6ebac0977aef79a1635359b8b05b5fe3c2003e6b9c7f7a0d3b9341"
}


import ge_paths
import ge_session
from ge_session import current_role
ge_paths.activate()


def load_guide(skill, role):
    try:
        actual = ge_session.identity()[0]
    except ge_session.SessionError as exc:
        if exc.code not in {"no_thread", "no_database", "unsupported_schema", "database_unavailable"}:
            raise
        # Never grant a role, query learned data or return unverified instructions.
        if role not in ROLES:
            raise ValueError("invalid selection")
        english = ge_locale.language(ROOT) == "en"
        warning = ("Codex identity unavailable. Read-only guide. Learning and writes are disabled."
                   if english else "无法核验 Codex 会话，仅提供只读指南。学习与写入已禁用。")
        return dict(skill=skill, version=1, role=None, mode="read_only", reason=exc.code,
                    scope=warning, rule=warning, guide=base_guide(skill, english), local_checks=[])
    return select(skill,role,actual)


def base_guide(skill, english):
    if skill not in PINS:
        raise ValueError("invalid selection")
    library=ROOT/"library"
    f=(library/"en" if english else library)/(skill+".md")
    if f.resolve(strict=True)!=f or f.stat().st_size>8192:
        raise ValueError("invalid file")
    data=f.read_bytes()
    if hashlib.sha256(data).hexdigest()!=(EN_PINS if english else PINS)[skill]:
        raise ValueError("changed instructions")
    return data.decode("utf8")


def select(skill,role,actual):
    if role not in ROLES or role!=actual:
        raise ValueError("invalid selection")
    english=ge_locale.language(ROOT)=="en"
    guide=base_guide(skill,english)
    version=1
    if ge_paths.profile()!="basic" and (ROOT/".evolution").exists():
        import evolution
        version,extra=evolution.active(ROOT,skill,english=english)
        if extra:
            title="Verified supplementary checks" if english else "已验证的补充检查"
            guide+="\n## "+title+"\n"+extra+"\n"
    return dict(skill=skill,version=version,role=role,scope=(ge_locale.ROLE_SCOPE if english else ROLES)[role],
                rule="Use this guide only within the current task and permissions. It grants no write or sharing rights." if english else "仅按当前任务和权限使用，技能不授予写入或共享权限。",
                guide=guide)


def main():
    if sys.argv[1:] in (["--help"], ["-h"]):
        sys.stdout.reconfigure(encoding="utf-8")
        try:
            print(ge_locale.help_text("engineering"))
        except (OSError, ValueError):
            print('{"available":false}')
            return 1
        return 0
    p=argparse.ArgumentParser()
    p.add_argument("role",choices=ROLES)
    p.add_argument("skill",choices=PINS)
    args=p.parse_args()
    try:
        result=load_guide(args.skill,args.role)
    except (ValueError,OSError,sqlite3.Error,RuntimeError,KeyError,IndexError,TypeError,ImportError):
        print('{"available":false}')
        return 1
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return 0


if __name__=="__main__":
    sys.exit(main())
