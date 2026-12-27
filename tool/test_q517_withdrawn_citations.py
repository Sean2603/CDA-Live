#!/usr/bin/env python3
"""Self-test: a withdrawn item's citations are not strictly checked."""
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
        "nextReviewDue": (date.today() + timedelta(days=365)).isoformat(), "supersededBy": None,
        "notes": None, "relevantTopics": [],
    }


# In-test documents only: CI runs this against PR content, which may change any real item.
item = {"id": "stub-tool", "referenceIds": ["FIXTURE-UNVERIFIED", "FIXTURE-CURRENT"],
        "clinicalValidation": {"validated": True}}
catalogue = {"schemaVersion": 1, "lastChecked": date.today().isoformat(),
             "references": [reference("FIXTURE-UNVERIFIED", "unverified"), reference("FIXTURE-CURRENT", "current")]}


def run(*statuses, records=catalogue["references"]):
    """Run --strict over one copy of the fixture item per status."""
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        (root / "scoring_tools").mkdir()
        for index, status in enumerate(statuses):
            (root / "scoring_tools" / f"{index}.json").write_text(
                json.dumps({**item, "status": status}), encoding="utf-8"
            )
        path = root / "references.json"
        path.write_text(json.dumps({**catalogue, "references": records}), encoding="utf-8")
        validate_references.ROOT = root
        validate_references.REFERENCES_PATH = path
        sys.argv = ["validate_references.py", "--strict"]
        return validate_references.main()


assert run("withdrawn") == 0, "withdrawal with an unverified citation passes"
assert run("active") == 1, "live citation is still refused"
assert run("withdrawn", "active") == 1, "shared citation is still refused"
assert run("active", "withdrawn") == 1, "shared citation, either order"
assert run("withdrawn", records=[r for r in catalogue["references"] if r["id"] != "FIXTURE-UNVERIFIED"]) == 1, "unknown cited id is still refused"
print("test_q517_withdrawn_citations: all passed")
