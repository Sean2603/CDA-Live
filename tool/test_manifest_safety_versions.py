#!/usr/bin/env python3
"""Self-test: revocation affectedVersions minimum must not be after maximum.

Runs validate_manifest_safety.py from a temp copy against a temp manifest, so
nothing is written inside the repo.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "validate_manifest_safety.py"


OK = {"minimum": "0.0.1", "maximum": "0.0.2"}


def run(versions=OK, effective_from=None, manifest=None, **overrides):
    revocation = {
        "contentType": "assessment",
        "contentId": "x",
        "action": "block",
        "reason": "r",
    }
    if versions is not None:
        revocation["affectedVersions"] = versions
    revocation.update(overrides)
    if effective_from is not None:
        revocation["effectiveFrom"] = effective_from
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "tool").mkdir()
        shutil.copy(SCRIPT, Path(tmp) / "tool" / SCRIPT.name)
        (Path(tmp) / "manifest.json").write_text(
            json.dumps(manifest if manifest is not None else {"emergencyRevocations": [revocation]}), encoding="utf-8"
        )
        env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        result = subprocess.run(
            [sys.executable, str(Path(tmp) / "tool" / SCRIPT.name)],
            capture_output=True, text=True, env=env,
        )
    return result.returncode, result.stdout


code, out = run({"minimum": "0.0.2", "maximum": "0.0.1"})
assert code == 1 and "minimum is after maximum" in out, "inverted must fail"
code, out = run({"minimum": "0.0.10", "maximum": "0.0.9"})
assert code == 1 and "minimum is after maximum" in out, "numeric, not string, compare"
assert run({"minimum": "0.0.1", "maximum": "0.0.1"})[0] == 0, "equal passes"
assert run({"minimum": "0.0.1", "maximum": "0.0.10"})[0] == 0, "normal passes"
for bad in ({"minimum": "0.0.1", "maximum": None}, {"minimum": None, "maximum": "0.0.1"},
            {"minimum": "0.0.1"}, {"maximum": "0.0.1"}, {}, {"minimum": "1.0", "maximum": "0.0.1"},
            {"minimum": "0.0.1", "maximum": "v1.0.0"}, {"minimum": 1, "maximum": 2}):
    assert run(bad)[0] == 1, f"{bad} must fail"
code, out = run(None)
assert code == 1 and "affectedVersions must be an object" in out, "missing affectedVersions"
code, out = run(None, affectedVersions=None)
assert code == 1, "null affectedVersions"
for m in ({}, {"emergencyRevocations": None}, {"emergencyRevocations": {}}, {"emergencyRevocations": "x"}):
    code, out = run(manifest=m)
    assert code == 1 and "emergencyRevocations must be an array" in out, f"{m} must fail"
for cid in ("", "   ", " x", "x ", "\tx", None, 5):
    assert run(contentId=cid)[0] == 1, f"contentId {cid!r} must fail"
for key in ("action", "reason", "contentType", "contentId"):
    assert run(**{key: None})[0] == 1, f"null {key} must fail"
assert run(action="nope")[0] == 1 and run(contentType="nope")[0] == 1
assert run(manifest={"emergencyRevocations": []})[0] == 0, "empty array passes"
assert run(manifest={"emergencyRevocations": [{"contentType": "guideline", "contentId": "g-1", "action": "warn", "reason": "r",
        "affectedVersions": {"minimum": "0.0.1", "maximum": "0.0.1"}}]})[0] == 0, "valid list passes"
for bad in ("2026-12-06T10:00:00+25:00", "2026-12-06T10:00:00+01:60",
            "2026-12-06T24:00:00Z", "2026-12-06T10:60:00Z", "2026-12-06T10:00:60Z"):
    code, out = run(effective_from=bad)
    assert code == 1 and "effectiveFrom" in out and ("offset" in out or "out of range" in out or "valid ISO-8601" in out), f"{bad} must fail with a validation error: {out}"
for good in ("2026-12-06T10:00:00+01:00", "2026-12-06T10:00:00Z", "2026-12-06T10:00:00-23:59"):
    assert run(effective_from=good)[0] == 0, f"{good} must pass"
print("test_manifest_safety_versions: all passed")
