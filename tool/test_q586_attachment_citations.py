#!/usr/bin/env python3
"""Self-test: a reference cited only by an attachment is strictly checked."""
import json
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate_references  # noqa: E402


def reference(reference_id, status):
    today = date.today().isoformat()
    return {
        "id": reference_id, "organisation": "Test", "shortOrganisation": "Test", "title": "Fixture reference",
        "referenceNumber": "T1", "type": "other", "url": "https://example.invalid/", "published": None,
        "lastUpdated": None, "accessed": today, "lastReviewed": today, "reviewStatus": status,
        "reviewedBy": "Test", "reviewerRole": "Test",
        "nextReviewDue": (date.today() + timedelta(days=365)).isoformat(),
        "supersededBy": "FIXTURE-CURRENT" if status == "superseded" else None,
        "notes": None, "relevantTopics": [],
    }


def run(status, cited="FIXTURE-ATTACHED", item_status="active"):
    """Run --strict over in-test documents only: CI runs this against PR content."""
    item = {"id": "stub-procedure", "status": item_status, "references": ["FIXTURE-CURRENT"],
            "attachments": [{"referenceId": cited}, {"referenceId": None}],
            "clinicalValidation": {"validated": True}}
    catalogue = {"schemaVersion": 1, "lastChecked": date.today().isoformat(),
                 "references": [reference("FIXTURE-CURRENT", "current"), reference("FIXTURE-ATTACHED", status)]}
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        (root / "procedures").mkdir()
        (root / "procedures" / "item.json").write_text(json.dumps(item), encoding="utf-8")
        path = root / "references.json"
        path.write_text(json.dumps(catalogue), encoding="utf-8")
        validate_references.ROOT = root
        validate_references.REFERENCES_PATH = path
        sys.argv = ["validate_references.py", "--strict"]
        return validate_references.main()


for status in ("withdrawn", "superseded", "unverified", "unavailable"):
    assert run(status) == 1, f"attachment-only {status} citation is refused"
    assert run(status, item_status="withdrawn") == 0, f"withdrawal with a {status} attachment citation passes"
assert run("current") == 0, "attachment citation of a current reference passes"
assert run("review-due") == 0, "attachment citation of a review-due reference passes"
assert run("current", cited="FIXTURE-UNKNOWN") == 1, "unknown attachment citation is refused"
print("test_q586_attachment_citations: all passed")
