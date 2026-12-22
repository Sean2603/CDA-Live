#!/usr/bin/env python3
"""Refuse a pull request that drops or weakens an existing emergencyRevocations entry,
lowers minimumAppVersion, or weakens updatePolicy (required mode, block flag, later effectiveFrom).

Usage: check_revocation_amendments.py BASE_MANIFEST HEAD_MANIFEST

Mirrors CDM src/lib/repository/emergency-pr-rules.ts amendmentRefusals. Revocations are
cumulative: every base entry must still be in the head, with an action at least as strong
(warn < block < disable), a window at least as wide, and an effectiveFrom no later.
Adding entries is always allowed. Anything unreadable or ambiguous refuses (fails closed).
No recovery-record format exists in CDA yet, so there is no removal exception.
"""
import json
import re
import sys
from datetime import datetime, timezone

RANK = {"warn": 1, "block": 2, "disable": 3}
DOCS = {}  # path -> parsed manifest, filled by load()
VERSION = re.compile(r"\d+(\.\d+)*", re.ASCII)


def load(path):
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError) as error:
        return None, f"{path} cannot be read: {error}"
    if not isinstance(data, dict):
        return None, f"{path} is not a JSON object"
    entries = data.get("emergencyRevocations", [])
    if not isinstance(entries, list):
        return None, f"{path}: emergencyRevocations is not a list"
    DOCS[path] = data
    return entries, None


def versions(entry):
    window = entry.get("affectedVersions") if isinstance(entry, dict) else None
    return window if isinstance(window, dict) else {}


def key(entry):
    e = entry if isinstance(entry, dict) else {}
    w = versions(e)
    return f"{e.get('contentType', '')}:{e.get('contentId', '')}:{w.get('minimum') or ''}:{w.get('maximum') or ''}"


def parts(value):
    return tuple(int(p) for p in value.split(".")) if isinstance(value, str) and VERSION.fullmatch(value) else None


def cmp(a, b):
    n = max(len(a), len(b))
    a, b = a + (0,) * (n - len(a)), b + (0,) * (n - len(b))
    return (a > b) - (a < b)


def covers(base, head):
    """True/False, or None when a bound cannot be compared (null is never 'unbounded')."""
    for field, sign in (("minimum", -1), ("maximum", 1)):
        b, h = parts(versions(base).get(field)), parts(versions(head).get(field))
        if b is None or h is None:
            return None
        if cmp(h, b) * sign < 0:
            return False
    return True


def when(entry):
    """Earliest when absent; None when unreadable. Naive times count as UTC."""
    value = entry.get("effectiveFrom")
    if value is None:
        return float("-inf")
    try:
        moment = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.timestamp()


def refusals_for(base, head_entries):
    k = key(base)
    same = [e for e in head_entries if key(e) == k]
    if any(not isinstance(e, dict) for e in head_entries):
        return [f"the head holds a revocation entry that is not an object, so {k} cannot be checked"]
    if len(same) > 1:
        return [f"{k} appears {len(same)} times in the head: duplicate window keys are refused"]
    if len(same) == 1 and same[0] == base:
        return []
    candidates = same or [
        e for e in head_entries
        if isinstance(e, dict) and e.get("contentType") == base.get("contentType") and e.get("contentId") == base.get("contentId")
    ]
    if not candidates:
        return [f"existing revocation {k} is removed: revoked versions stay revoked"]
    problems = []
    for head in candidates:
        if not isinstance(head, dict):
            return [f"existing revocation {k}: a head entry is not an object"]
        why = []
        act_b, act_h = base.get("action"), head.get("action")
        rb = RANK.get(act_b) if isinstance(act_b, str) else None
        rh = RANK.get(act_h) if isinstance(act_h, str) else None
        if rb is None or rh is None:
            why.append("the action is not a known value")
        elif rh < rb:
            why.append(f"the action changes from {base['action']} to the less protective {head['action']}")
        wide = covers(base, head)
        if wide is None:
            why.append("the version window cannot be compared")
        elif not wide:
            why.append("the version window is narrowed")
        tb, th = when(base), when(head)
        if tb is None or th is None:
            why.append("effectiveFrom cannot be read")
        elif th > tb:
            why.append("effectiveFrom moves later")
        if not why:
            return []
        problems.append(f"existing revocation {k} is amended less protectively ({'; '.join(why)})")
    return problems[:1]


def policy_refusals(base, head):
    """minimumAppVersion must not fall; a required/blocking updatePolicy must stay at least as strict."""
    out = []
    floor_b = base.get("minimumAppVersion")
    if floor_b is not None:
        b, h = parts(floor_b), parts(head.get("minimumAppVersion"))
        if b is None or h is None:
            out.append("minimumAppVersion cannot be compared with the base value")
        elif cmp(h, b) < 0:
            out.append(f"minimumAppVersion is lowered from {floor_b} to {head['minimumAppVersion']}")
    pb = base.get("updatePolicy")
    if isinstance(pb, dict):
        ph = head.get("updatePolicy")
        ph = ph if isinstance(ph, dict) else {}
        if pb.get("mode") == "required" and ph.get("mode") != "required":
            out.append("updatePolicy.mode is no longer required")
        if pb.get("blockClinicalContentUntilUpdated") is True and ph.get("blockClinicalContentUntilUpdated") is not True:
            out.append("updatePolicy.blockClinicalContentUntilUpdated is removed or no longer true")
        if pb.get("mode") == "required" and ph.get("mode") == "required":
            tb, th = when(pb), when(ph)
            if tb is None or th is None:
                out.append("updatePolicy.effectiveFrom cannot be read")
            elif th > tb:
                out.append("updatePolicy.effectiveFrom moves later")
    return out


def check(base_entries, head_entries):
    out = []
    for base in base_entries:
        if not isinstance(base, dict):
            out.append("a base revocation entry is not an object, so it cannot be compared")
            continue
        out.extend(refusals_for(base, head_entries))
    return out


def main(argv):
    if len(argv) != 3:
        print(__doc__)
        return 2
    base, error = load(argv[1])
    head, error2 = (None, None) if error else load(argv[2])
    if error or error2:
        print(f"Revocation amendment check failed: {error or error2}")
        return 1
    problems = check(base, head) + policy_refusals(DOCS[argv[1]], DOCS[argv[2]])
    if problems:
        print("Revocation amendment check failed:")
        for problem in problems:
            print(f"- {problem}")
        return 1
    print(f"Revocation amendment check passed: {len(base)} base entries kept, {len(head)} in head.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
