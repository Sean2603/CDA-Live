#!/usr/bin/env python3
"""Self-test for check_revocation_amendments.py: each refusal, the allowed cases, and a planted regression."""
import copy
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "check_revocation_amendments.py"
E = {"contentType": "assessment", "contentId": "x", "action": "block", "reason": "r",
     "affectedVersions": {"minimum": "0.0.2", "maximum": "0.0.5"}, "effectiveFrom": "2026-01-02T00:00:00Z"}


def run(base, head, raw_head=None):
    with tempfile.TemporaryDirectory() as tmp:
        b, h = Path(tmp) / "b.json", Path(tmp) / "h.json"
        b.write_text(json.dumps({"emergencyRevocations": base}), encoding="utf-8")
        h.write_text(raw_head if raw_head is not None else json.dumps({"emergencyRevocations": head}), encoding="utf-8")
        r = subprocess.run([sys.executable, str(SCRIPT), str(b), str(h)], capture_output=True, text=True,
                           env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    return r.returncode, r.stdout


def variant(**changes):
    e = copy.deepcopy(E)
    for k, v in changes.items():
        if k == "window":
            e["affectedVersions"] = v
        elif v is None:
            e.pop(k, None)
        else:
            e[k] = v
    return e


def refused(head, text, base=None):
    code, out = run([E] if base is None else base, head)
    assert code == 1 and text in out, f"expected refusal '{text}', got {code}: {out}"


def passes(head, base=None):
    code, out = run([E] if base is None else base, head)
    assert code == 0, f"expected pass, got {code}: {out}"


refused([], "is removed")
refused([variant(action="warn")], "less protective warn")
refused([variant(window={"minimum": "0.0.3", "maximum": "0.0.5"})], "window is narrowed")
refused([variant(window={"minimum": "0.0.2", "maximum": "0.0.4"})], "window is narrowed")
refused([variant(window={"minimum": "0.0.2", "maximum": None})], "window cannot be compared")
refused([variant(effectiveFrom="2026-02-01T00:00:00Z")], "effectiveFrom moves later")
refused([variant(effectiveFrom="garbage")], "effectiveFrom cannot be read")
refused([variant(action="nuke")], "not a known value")
refused([E, E], "appears 2 times")
refused([E, variant(action="warn")], "appears 2 times")  # weaker duplicate cannot hide behind equal copy
# weaker entry in a narrower window does not satisfy the base even next to an unrelated item
refused([variant(contentId="y"), variant(window={"minimum": "0.0.3", "maximum": "0.0.5"})], "narrowed")
# numeric, not string, compare: 0.0.10 is wider than 0.0.9
passes([variant(window={"minimum": "0.0.2", "maximum": "0.0.10"})])
refused([variant(window={"minimum": "0.0.2", "maximum": "0.0.10"})], "narrowed",
        base=[variant(window={"minimum": "0.0.2", "maximum": "0.0.11"})])

refused([variant(window={"minimum": "0.0.2", "maximum": "0.0.5\n"})], "cannot be compared")
refused([variant(window={"minimum": "0.0.2", "maximum": "0.0.\u0665"})], "cannot be compared")
refused([variant(action=["block"])], "not a known value")
refused(["junk"], "not an object")
refused([variant(window={"minimum": "0.0.1", "maximum": "0.0.9"}, action="warn")], "less protective")  # wider key, weaker action
passes([variant(window={"minimum": "0.0.1", "maximum": "0.0.9"}, action="disable")])  # fallback candidate, stronger

passes([E])
passes([E, variant(contentId="new")])                       # adding passes
passes([variant(action="disable")])                          # stronger passes
passes([variant(window={"minimum": "0.0.1", "maximum": "0.0.9"})])  # wider passes
passes([variant(effectiveFrom="2025-01-01T00:00:00Z")])      # earlier passes
passes([variant(effectiveFrom=None)])                        # absent = from the start
passes([E], base=[])                                         # nothing to protect
code, out = run([E], None, raw_head="not json")
assert code == 1 and "cannot be read" in out, "unreadable head must fail closed"
code, out = run([E], None, raw_head=json.dumps({"emergencyRevocations": None}))
assert code == 1 and "not a list" in out, "non-list head must fail closed"
code, out = run([E], None, raw_head="[]")
assert code == 1 and "not a JSON object" in out and "Traceback" not in out, "non-object head must fail closed with a message"
# Q-452: effectiveFrom is compared as an instant; a naive time is UTC; an absent time is the earliest.
ZULU = "2026-07-01T00:00:00Z"
passes([variant(effectiveFrom="2026-07-01T00:00:00")], base=[variant(effectiveFrom=ZULU)])  # naive = same UTC instant
refused([variant(effectiveFrom="2026-07-01T00:00:01")], "effectiveFrom moves later", base=[variant(effectiveFrom=ZULU)])
passes([variant(effectiveFrom=None)], base=[variant(effectiveFrom="1900-01-01T00:00:00Z")])  # absent is earliest
refused([variant(effectiveFrom="1900-01-01T00:00:00Z")], "effectiveFrom moves later", base=[variant(effectiveFrom=None)])
# Two entries for one content item with different windows: a covering stronger entry satisfies the base.
passes([variant(window={"minimum": "0.0.1", "maximum": "0.0.9"}, action="disable"),
        variant(window={"minimum": "0.0.3", "maximum": "0.0.5"}, action="warn")])

# Planted regression: a checker that always passes must be caught by this suite.
src = SCRIPT.read_text(encoding="utf-8").replace("problems = check(base, head)", "problems = []")
assert src != SCRIPT.read_text(encoding="utf-8")
with tempfile.TemporaryDirectory() as tmp:
    broken = Path(tmp) / "c.py"
    broken.write_text(src, encoding="utf-8")
    b, h = Path(tmp) / "b.json", Path(tmp) / "h.json"
    b.write_text(json.dumps({"emergencyRevocations": [E]}), encoding="utf-8")
    h.write_text(json.dumps({"emergencyRevocations": []}), encoding="utf-8")
    r = subprocess.run([sys.executable, str(broken), str(b), str(h)], capture_output=True, text=True)
    assert r.returncode == 0, "planted always-pass checker should pass a removal (proves the removal case above is meaningful)"
print("check_revocation_amendments self-test passed.")
