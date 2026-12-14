"""UTC day aggregates only. The caller owns encryption, locking and persistence."""
from datetime import date, timedelta
import re

RETENTION = 180
METRICS = frozenset("""
    paired matched gain neutral miss harm confirmed disputed retired submitted completed
    requested skipped limited context_bytes reason_bytes checked proposed verified
    rejected promoted rolled_back applied unrated
""".split())
EPOCH = date(1970, 1, 1)


def _need(condition):
    if not condition:
        raise ValueError("invalid aggregate")


def _day(now):
    _need(type(now) in (int, float) and 0 <= now < 253402300800)
    return EPOCH + timedelta(days=int(now) // 86400)


def _identity(ident, version):
    _need(type(ident) is str and re.fullmatch("[a-f0-9]{24}", ident))
    _need(type(version) is int and version > 0)


def _adjust(mapping, metric, delta):
    count = mapping.get(metric, 0) + delta
    _need(count >= 0)
    if count:
        mapping[metric] = count
    else:
        mapping.pop(metric, None)


def bump(data, now, metric, ident=None, version=None, delta=1):
    """Count an event once, optionally attributing it to one immutable skill ID.

    Negative corrections use the original event timestamp. Invalid corrections
    must leave the existing aggregate intact.
    """
    _need(type(data) is dict and type(metric) is str and metric in METRICS)
    _need(type(delta) is int and delta != 0)
    if ident is None:
        _need(version is None)
    else:
        _identity(ident, version)
    day = _day(now)
    key = day.isoformat()
    history = data.get("history", {})
    _need(type(history) is dict)
    newest = date.fromisoformat(max(history, default=key))
    cutoff = (max(day, newest) - timedelta(days=RETENTION - 1)).isoformat()
    _need(key >= cutoff)
    old = history.get(key, {})
    totals = dict(old.get("totals", {}))
    skills = dict(old.get("skills", {}))
    if ident is not None:
        for stamp, bucket in history.items():
            if stamp >= cutoff and ident in bucket["skills"]:
                _need(bucket["skills"][ident]["version"] == version)
        row = dict(skills.get(ident, {"version": version}))
        _adjust(row, metric, delta)
        if len(row) > 1:
            skills[ident] = row
        else:
            skills.pop(ident, None)
    _adjust(totals, metric, delta)
    if delta < 0:
        _need(totals.get(metric, 0) >= sum(s.get(metric, 0) for s in skills.values()))
    # Apply only after validation, including validation of both sides of a refund.
    for stamp in list(history):
        if stamp < cutoff:
            del history[stamp]
    if totals:
        history[key] = {"totals": totals, "skills": skills}
    else:
        history.pop(key, None)
    data["history"] = history


def _sum(target, source):
    for name, count in source.items():
        _need(name in METRICS and type(count) is int and count > 0)
        target[name] = target.get(name, 0) + count


def _window(history, end, days):
    start = end - timedelta(days=days - 1)
    totals, skills = {}, {}
    observed = 0
    for offset in range(days):
        bucket = history.get((start + timedelta(days=offset)).isoformat())
        if bucket is None:
            continue
        _sum(totals, bucket["totals"])
        observed += bool(bucket["totals"])
        for ident, source in bucket["skills"].items():
            version = source["version"]
            _identity(ident, version)
            row = skills.setdefault(ident, {"version": version})
            _need(row["version"] == version)
            _sum(row, {k: v for k, v in source.items() if k != "version"})
    return dict(start=start.isoformat(), end=end.isoformat(), observed_days=observed,
                has_data=bool(observed), totals=totals, skills=skills)


def report(data, now, days):
    """Compare adjacent inclusive UTC windows. Today is a partial day."""
    _need(type(data) is dict and type(days) is int and 1 <= days <= RETENTION // 2)
    end = _day(now)
    history = data.get("history", {})
    _need(type(history) is dict)
    return dict(current=_window(history, end, days),
                previous=_window(history, end - timedelta(days=days), days))
