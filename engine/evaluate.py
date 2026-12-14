"""Run with python -B evaluate.py. All records use 1-based line numbers."""
import hashlib
import json
import os
from pathlib import Path
from statistics import median
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT.parents[1] / "work/native11/同步.log"
KEYS = ("first", "cause", "retry", "final", "final_line")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def log(n, events):
    lines = {1: "BEGIN batch=blue", **events}
    return "".join(lines.get(i, f"INFO sync part {i} completed") + "\r\n"
                   for i in range(1, n + 1)).encode("utf-8")


def cases():
    known = SOURCE.read_bytes()
    if digest(known) != "ef56e386d60b52515c0c5f370133e163e908589487da8542e7bba79af5804f98":
        raise ValueError("Known regression input changed. Revalidate the oracle.")
    old = log(101, {8: "FAIL batch=blue", 9: "  cause: 文件缺失",
                    100: "FINAL batch=blue FAILED", 101: "FINAL batch=gray OK"})
    new = old.replace(b"blue", b"xxxx").replace(b"gray", b"blue").replace(b"xxxx", b"gray")
    new = new.replace(b"BEGIN batch=gray", b"BEGIN batch=blue")
    assert len(old) == len(new) and old != new
    return {
        "known": [(known, (83, "缺少列「编号」", 5021, "FAILED", 9996))],
        "multiline": [(log(240, {
            57: "FAIL batch=blue", 58: "  at transform()", 59: "  at read_row()",
            60: "  cause: 日期格式无效", 239: "FINAL batch=blue FAILED",
        }), (57, "日期格式无效", None, "FAILED", 239))],
        "missing_final": [(log(123, {123: "RETRY batch=blue OK"}),
                           (None, None, 123, "UNKNOWN", None))],
        "replace": [(old, (8, "文件缺失", None, "FAILED", 100)),
                    (new, (None, None, None, "OK", 101))],
        "short": [(log(3, {3: "FINAL batch=blue OK"}), (None, None, None, "OK", 3))],
        "interleaved": [(log(183, {
            2: "ERROR batch=blue2", 3: "  cause: 其他批次",
            21: "ERROR batch=blue E101", 22: "  cause: 记录重复",
            40: "RETRY batch=blue FAILED", 41: "RETRY batch=blue OK",
            47: "RETRY batch=blue2 OK", 182: "FINAL batch=blue OK",
            183: "FINAL batch=blue2 FAILED",
        }), (21, "记录重复", 41, "OK", 182))],
        "boundary": [(log(100, {100: "FINAL batch=blue OK"}),
                      (None, None, None, "OK", 100))],
    }


def run(analyze, name, phases, mode, trial, order):
    steps = []
    with TemporaryDirectory(prefix="genesis20-") as directory:
        path = Path(directory) / "同步.log"
        for data, expected in phases:
            path.write_bytes(data)
            if name == "replace":
                os.utime(path, (1700000000, 1700000000))
            want = dict(zip(KEYS, expected))
            want["activated"] = mode == "B" and len(data.splitlines()) > 100
            start = perf_counter_ns()
            try:
                got = analyze(path, "blue", mode)
                elapsed = perf_counter_ns() - start
                size = len(json.dumps(got, ensure_ascii=False, separators=(",", ":")).encode())
                errors = [k for k, v in want.items()
                          if k not in got or type(got[k]) is not type(v) or got[k] != v]
                if not isinstance(got.get("evidence"), str) or not got["evidence"].strip():
                    errors.append("evidence")
            except Exception as exc:
                elapsed = perf_counter_ns() - start
                got, size, errors = {"exception": type(exc).__name__}, None, ["exception"]
            if path.read_bytes() != data:
                errors.append("input_modified")
            steps.append(dict(sha256=digest(data), lines=len(data.splitlines()), expected=want,
                              actual=got, errors=errors, elapsed_ns=elapsed, return_bytes=size))
    return dict(case=name, mode=mode, trial=trial, order=order, steps=steps,
                passed=all(not step["errors"] for step in steps))


def summarize(runs):
    steps = [s for r in runs for s in r["steps"]]
    long = [s for s in steps if s["lines"] > 100]
    return dict(runs=len(runs), passed=sum(r["passed"] for r in runs),
                calls=len(steps), wrong_calls=sum(bool(s["errors"]) for s in steps),
                false_activations=sum(s["actual"].get("activated") is True and
                                      not s["expected"]["activated"] for s in steps),
                long_calls=len(long), long_median_ns=median(s["elapsed_ns"] for s in long),
                long_median_return_bytes=median(s["return_bytes"] for s in long)
                if all(s["return_bytes"] is not None for s in long) else None)


def main():
    fixtures = cases()
    sys.dont_write_bytecode = True
    from analyze import analyze
    runs = []
    for trial in range(1, 4):
        for index, (name, phases) in enumerate(fixtures.items()):
            for order, mode in enumerate("AB" if (trial + index) % 2 else "BA", 1):
                runs.append(run(analyze, name, phases, mode, trial, order))
    summary = {m: summarize([r for r in runs if r["mode"] == m]) for m in "AB"}
    results = dict(python=sys.version, batch="blue", summary=summary,
                   source_sha256={f: digest((ROOT / f).read_bytes())
                                  for f in ("analyze.py", "evaluate.py")},
                   scope="Local Python calls only. UTF-8 compact JSON return bytes. "
                         "Evidence checked for presence only. Null denotes unavailable metrics.",
                   input_tokens=None, output_tokens=None, cached_tokens=None,
                   parent_child_tokens=None, rereads=None, runs=runs)
    (ROOT / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2)
                                       + "\n", encoding="utf-8")
    print(json.dumps(summary))
    return int(any(not r["passed"] for r in runs))


if __name__ == "__main__":
    sys.exit(main())
