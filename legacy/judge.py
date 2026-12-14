"""Offline replay of redacted check evidence. Only verdicts leave this process."""

import json
import re
import sys


TOOLS = ("单元测试", "构建", "类型检查", "静态检查", "集成测试", "页面测试", "通用检查")
REF = re.compile("[0-9a-f]{64}")
EDIT = {"kind": "edit"}


def expected(tool):
    return {
        "topic": tool + "修复复验",
        "trigger": tool + "失败后修改",
        "before": [tool, "修改后直接交付"],
        "after": [tool, "核对失败位置", "修改后重跑同一检查", "重复执行确认稳定"],
        "check": "末次修改后连续两次通过",
        "exclude": "检查目标改变或结果不明",
    }


def sequence(events):
    broken = set()
    order = []
    for e in events:
        if e == EDIT:
            order.clear()
        elif not e["ok"]:
            broken.add(e["tool"])
        elif e["tool"] in broken and e["tool"] not in order:
            order.append(e["tool"])
    if len(order) < 2 or len(order) > 5:
        return None
    return dict(topic="".join(order)+"联合复验",trigger="多项检查失败后修改",
                before=["仅复测末项"],after=["定位各项失败", "修改后按序复测", *order, "逐项重复确认"],
                check="每项原检查均连续两次通过",exclude="漏测或更换检查目标")


def valid_event(event):
    return event == EDIT or (
        type(event) is dict
        and event.keys() == {"kind", "ref", "tool", "ok"}
        and event["kind"] == "check"
        and type(event["ref"]) is str
        and REF.fullmatch(event["ref"]) is not None
        and event["tool"] in TOOLS
        and type(event["ok"]) is bool
    )


def replay(events, tool):
    """Return a minimal witness only if every failed check has recovered."""
    edit = -1
    failed = {}
    passed = {}
    for index, event in enumerate(events):
        if event == EDIT:
            edit = index
            passed.clear()
            continue
        key = (event["ref"], event["tool"])
        if not event["ok"]:
            failed[key] = index
            passed.pop(key, None)
        elif key in failed:
            passed.setdefault(key, []).append(index)

    witness = None
    for key, failure in failed.items():
        successes = passed.get(key, ())
        if failure >= edit or len(successes) < 2:
            return None
        if key[1] == tool:
            witness = [events[i] for i in (failure, edit, *successes[-2:])]
    return witness


def rejects_mutations(witness, tool):
    # Mutate the witness so an unrelated success or a third run cannot mask a defect.
    failure, edit, first, last = witness
    ref = last["ref"]
    other = ("1" if ref[0] == "0" else "0") + ref[1:]
    cases = (
        [failure, first, last],
        [failure, edit, first, dict(last, ref=other)],
        [failure, edit, first, dict(last, ok=False)],
    )
    return all(replay(case, tool) is None for case in cases)


def judge(data):
    if (type(data) is not dict or data.keys() != {"events", "skill"}
            or type(data["events"]) is not list
            or not all(map(valid_event, data["events"]))):
        return False, False, False
    tool = next((t for t in TOOLS if data["skill"] == expected(t)), None)
    failed = {e["tool"] for e in data["events"] if e != EDIT and not e["ok"]}
    if len(failed) > 1:
        plan = sequence(data["events"])
        if not plan or plan != data["skill"]:
            return False, False, False
        proofs = [replay(data["events"], name) for name in failed]
        if not all(proofs):
            return False, False, True
        return True, all(rejects_mutations(w, w[0]["tool"]) for w in proofs), True
    if tool is None:
        return False, False, False
    witness = replay(data["events"], tool)
    if witness is None:
        return False, False, True
    return True, rejects_mutations(witness, tool), True


def unique_keys(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError
    return result


if __name__ == "__main__":
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8"), object_pairs_hook=unique_keys)
        positive, negative, privacy = judge(payload)
    except Exception:
        positive = negative = privacy = False
    print(json.dumps(dict(positive=positive, negative=negative, privacy=privacy)))
