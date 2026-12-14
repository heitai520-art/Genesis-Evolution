"""Deterministic, bounded replay of project-local hint priorities."""
from collections import Counter


TAGS = frozenset(("privacy", "boundary", "isolation", "replay", "restore", "compat"))


def _split(events):
    # A returning training viewer must never leak into the newer evaluation set.
    viewers = list(dict.fromkeys(viewer for viewer, _, _ in events))
    cut = len(viewers) * 2 // 3
    newer = set(viewers[cut:])
    training, holdout, returning = [], [], []
    for event in events:
        if event[0] in newer:
            holdout.append(event)
        elif not holdout:
            training.append(event)
        else:
            returning.append(event)
    return training, holdout, returning


def _score(rows, active, candidate):
    old = new = regressions = 0
    for _, tag, success in rows:
        value = 1 if success else -1
        if tag in active:
            old += value
        if tag in candidate:
            new += value
            if not success and tag not in active:
                regressions += 1
    return dict(n=len(rows), viewers=len({v for v, _, _ in rows}),
                active_score=old, candidate_score=new, delta=new-old,
                regressions=regressions)


def _proposals(rows, active):
    wins = Counter(tag for _, tag, ok in rows if ok)
    losses = Counter(tag for _, tag, ok in rows if not ok)
    support = Counter(tag for _, tag in {(v, tag) for v, tag, ok in rows if ok})
    # Keep existing positive priorities eligible. New ones need independent
    # support, and even a single newly prioritized failure vetoes a proposal.
    choices = [tag for tag in wins if wins[tag] > losses[tag] and
               (tag in active or (support[tag] >= 2 and not losses[tag]))]
    choices.sort(key=lambda tag: (losses[tag]-wins[tag], -support[tag], tag))
    # Grow one successful priority at a time. Equal membership has equal
    # score, so never spend a trial or claim an improvement for a permutation.
    for index, tag in enumerate(choices):
        yield [tag]
        for earlier in choices[:index]:
            yield [earlier, tag]
    if active:
        yield []


def optimize(events, active, budget):
    """Replay ordered (viewer, tag, 0/1) events without exposing identifiers.

    The caller supplies one project and skill. A proposal is deployable only
    when decision is eligible. The score measures replay, not causal benefit.
    """
    if (type(budget) is not int or not 1 <= budget <= 24 or
            not isinstance(active, list) or len(active) > 2 or
            not all(isinstance(t, str) and t in TAGS for t in active) or
            len(set(active)) != len(active) or not isinstance(events, list)):
        raise ValueError("invalid optimization input")
    for row in events:
        if (not isinstance(row, (list, tuple)) or len(row) != 3 or
                not isinstance(row[0], str) or not row[0] or
                not isinstance(row[1], str) or row[1] not in TAGS or
                type(row[2]) is not int or row[2] not in (0, 1)):
            raise ValueError("invalid observation")

    train, reserved, returning = _split(events)
    candidate = active.copy()
    best = _score(train, active, candidate)
    trials = 0
    enough = best["viewers"] >= 4
    if enough:
        for proposal in _proposals(train, active):
            if set(proposal) == set(active):
                continue
            score = _score(train, active, proposal)
            trials += 1
            if not score["regressions"] and score["delta"] > best["delta"]:
                best, candidate = score, proposal
            if trials == budget:
                break

    # The winner is frozen before this single validation. No second attempt
    # is made if a different proposal would score better on the holdout.
    validation = _score(reserved, active, candidate)
    vetoes = sum(not ok and tag in candidate and tag not in active for _, tag, ok in returning)
    decision = "keep_active"
    if not enough or validation["viewers"] < 2:
        decision = "insufficient"
    elif not vetoes and best["delta"] > 0 and validation["delta"] > 0 and not validation["regressions"]:
        decision = "eligible"
    return dict(decision=decision, candidate=candidate, trials=trials,
                training=best, holdout=validation, returning_failures=vetoes)
