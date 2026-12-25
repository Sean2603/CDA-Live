#!/usr/bin/env python3
"""Self-test (Q-388): validate_manifest_safety.py rejects duplicate revocation keys (type, id, window)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "validate_manifest_safety.py"
E = {"contentType": "assessment", "contentId": "x", "action": "block", "reason": "r",
     "affectedVersions": {"minimum": "0.0.1", "maximum": "0.0.2"}}


def run(entries):
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "tool").mkdir()
        shutil.copy(SCRIPT, Path(tmp) / "tool" / SCRIPT.name)
        (Path(tmp) / "manifest.json").write_text(json.dumps({"emergencyRevocations": entries}), encoding="utf-8")
        r = subprocess.run([sys.executable, str(Path(tmp) / "tool" / SCRIPT.name)], capture_output=True, text=True,
                           env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    return r.returncode, r.stdout


def w(**c):
    return {**E, **c}


code, out = run([E, w(action="disable")])
assert code == 1 and "duplicate" in out, f"same key, different action must fail: {code} {out}"
code, out = run([E, E])
assert code == 1 and "duplicate" in out, f"exact duplicate must fail: {code} {out}"
assert run([E, w(contentId="y")])[0] == 0, "different id passes"
assert run([E, w(contentType="guideline")])[0] == 0, "different type passes"
assert run([E, w(affectedVersions={"minimum": "0.0.1", "maximum": "0.0.3"})])[0] == 0, "different window passes"
assert run([E, w(affectedVersions={"minimum": "0.0.1", "maximum": "0.0.2"}, effectiveFrom="2026-01-01T00:00:00Z", action="warn")])[0] == 1, "effectiveFrom does not make a key unique"
print("test_q388_duplicate_revocations: all passed")
