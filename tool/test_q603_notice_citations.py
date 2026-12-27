#!/usr/bin/env python3
"""Self-test: --strict covers the citations of clinical notices."""
import contextlib
import io
import json
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate_references  # noqa: E402

today = date.today()


def reference(status):
    return {
        "id": "FIXTURE", "organisation": "Test", "shortOrganisation": "Test", "title": "Fixture reference",
        "referenceNumber": "T1", "type": "other", "url": "https://example.invalid/", "published": None,
        "lastUpdated": None, "accessed": today.isoformat(), "lastReviewed": today.isoformat(), "reviewStatus": status,
        "reviewedBy": "Test", "reviewerRole": "Test", "nextReviewDue": (today + timedelta(days=365)).isoformat(),
        "supersededBy": "FIXTURE" if status == "superseded" else None, "notes": None, "relevantTopics": [],
    }


# A notice cites only through an attachment or image; it has no validation or status field.
notices = {"schemaVersion": 1, "notices": [{"id": "stub-notice", "images": [{"id": "a", "referenceId": "FIXTURE"}]}]}


def run(status):
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        (root / "clinical_notices").mkdir()
        (root / "clinical_notices" / "clinical-notices.json").write_text(json.dumps(notices), encoding="utf-8")
        path = root / "references.json"
        path.write_text(json.dumps({"schemaVersion": 1, "lastChecked": today.isoformat(),
                                    "references": [reference(status)] if status else []}), encoding="utf-8")
        validate_references.ROOT = root
        validate_references.REFERENCES_PATH = path
        sys.argv = ["validate_references.py", "--strict"]
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            return validate_references.main(), output.getvalue()


for status in ("superseded", "withdrawn", "unavailable", "unverified"):
    code, out = run(status)
    assert code == 1 and f"cited reference status is '{status}'" in out, (status, out)
code, out = run("review-due")
assert code == 0 and "WARNING: FIXTURE: cited reference review is due" in out, out
code, out = run("current")
assert code == 0 and "WARNING" not in out, out
code, out = run(None)
assert code == 1 and "Unknown cited reference IDs: FIXTURE" in out, out
print("test_q603_notice_citations: all passed")
