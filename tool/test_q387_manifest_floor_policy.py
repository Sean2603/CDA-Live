#!/usr/bin/env python3
"""Self-test (Q-387): check_revocation_amendments.py refuses a lower minimumAppVersion or a weakened updatePolicy."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "check_revocation_amendments.py"
REQ = {"mode": "required", "severity": "high", "message": "Update now",
       "blockClinicalContentUntilUpdated": True, "effectiveFrom": "2026-01-02T00:00:00Z"}


def run(base, head):
    with tempfile.TemporaryDirectory() as tmp:
        b, h = Path(tmp) / "b.json", Path(tmp) / "h.json"
        for p, d in ((b, base), (h, head)):
            p.write_text(json.dumps({"emergencyRevocations": [], **d}), encoding="utf-8")
        r = subprocess.run([sys.executable, str(SCRIPT), str(b), str(h)], capture_output=True, text=True,
                           env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    return r.returncode, r.stdout


def refused(base, head, text):
    code, out = run(base, head)
    assert code == 1 and text in out, f"expected refusal '{text}', got {code}: {out}"


def allowed(base, head):
    code, out = run(base, head)
    assert code == 0, f"expected pass, got {code}: {out}"


V = lambda v: {"minimumAppVersion": v}
P = lambda **c: {"minimumAppVersion": "0.63.6", "updatePolicy": {**REQ, **c}}

# minimumAppVersion
refused(V("0.63.6"), V("0.63.5"), "minimumAppVersion")
refused(V("0.63.6"), V("0.9.0"), "minimumAppVersion")  # numeric, not string, compare
refused(V("0.63.6"), {}, "minimumAppVersion")
refused(V("0.63.6"), V("junk"), "minimumAppVersion")
refused(V("junk"), V("0.63.6"), "minimumAppVersion")
allowed(V("0.63.6"), V("0.63.6"))
allowed(V("0.63.6"), V("0.64.0"))
allowed(V("0.63.10"), V("0.63.10"))
allowed({}, V("0.63.6"))  # base without a floor

# updatePolicy
refused(P(), {"minimumAppVersion": "0.63.6"}, "updatePolicy")
refused(P(), {"minimumAppVersion": "0.63.6", "updatePolicy": None}, "updatePolicy")
refused(P(), {"minimumAppVersion": "0.63.6", "updatePolicy": {k: v for k, v in REQ.items() if k != "blockClinicalContentUntilUpdated"}}, "block")
refused(P(), P(blockClinicalContentUntilUpdated=False), "block")
refused(P(), P(mode="optional", blockClinicalContentUntilUpdated=False), "mode")
refused(P(), P(effectiveFrom="2027-01-01T00:00:00Z"), "effectiveFrom")
allowed(P(), P())
allowed(P(), P(message="New text"))
allowed(P(), P(effectiveFrom="2025-01-01T00:00:00Z"))
allowed({"minimumAppVersion": "0.63.6"}, P())  # adding a policy
allowed({"minimumAppVersion": "0.63.6", "updatePolicy": {"mode": "optional"}}, {"minimumAppVersion": "0.63.6"})

# Q-452: a revocation drop and a lowered floor in one pull request are both reported, in one run.
REVOKED = {"contentType": "assessment", "contentId": "x", "action": "block", "reason": "r",
           "affectedVersions": {"minimum": "0.0.2", "maximum": "0.0.5"}, "effectiveFrom": "2026-01-02T00:00:00Z"}
code, out = run({"minimumAppVersion": "0.63.6", "emergencyRevocations": [REVOKED]},
                {"minimumAppVersion": "0.63.5", "emergencyRevocations": []})
assert code == 1 and "is removed" in out and "minimumAppVersion is lowered" in out, f"both refusals expected: {code}: {out}"
print("test_q387_manifest_floor_policy: all passed")
