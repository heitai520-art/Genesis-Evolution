"""Read-only replay of UTF-8 batch logs. No process or network calls."""
import hashlib
import re
from pathlib import Path

ID = re.compile(r"(?<!\S)batch=([^\s]+)")
CAUSE = re.compile(r"^\s+cause\s*[:：]\s*(.+)", re.I)
FINAL = re.compile(r"\bFINAL\s+batch=\S+\s+(OK|FAILED)\b")


def analyze(path: Path, batch: str, mode: str):
    if mode not in ("A", "B") or not batch or any(c.isspace() for c in batch):
        raise ValueError("invalid mode or batch")
    # Hash and parse the same snapshot, never reuse a conclusion by pathname.
    raw = Path(path).read_bytes()
    lines = raw.decode("utf-8-sig").splitlines()
    extended = mode == "B" and len(lines) > 100
    out = dict(lines=len(lines), first=None, cause=None, retry=None, final="UNKNOWN",
               final_line=None, activated=extended,
               sha256=hashlib.sha256(raw).hexdigest())
    selected = set()
    for i, line in enumerate(lines):
        tag = ID.search(line)
        if not tag or tag[1] != batch:
            continue
        event = line[:tag.start()].strip().split()
        kind = event[-1] if event else ""
        if kind == "FINAL":
            if out["final_line"] is not None:
                raise ValueError("ambiguous final state; inspect source")
            match = FINAL.search(line)
            out.update(final=match[1] if match else "UNKNOWN", final_line=i+1)
            continue
        if kind == "RETRY":
            out["retry"] = i+1
        if out["first"] or kind not in ("ERROR","FAIL","FAILED","EXCEPTION"):
            continue
        # A uses adjacent evidence. B follows the indented exception block.
        reason = None
        for j in range(i+1, len(lines) if extended else min(i+2, len(lines))):
            part = lines[j]
            if not part.startswith((" ", "\t")) or ID.search(part):
                break
            hit = CAUSE.match(part)
            if hit:
                reason = hit[1].strip()
                selected.add(j+1)
                break
        if kind in ("ERROR", "FAIL", "FAILED", "EXCEPTION"):
            out.update(first=i+1, cause=reason)
    selected.update(out[k] for k in ("first","retry","final_line") if out[k])
    out["evidence"] = "\n".join(f"{i}: {lines[i-1]}" for i in sorted(selected))
    return out
