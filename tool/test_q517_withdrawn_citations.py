#!/usr/bin/env python3
"""Self-test: a withdrawn item's citations are not strictly checked."""
import json
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate_references  # noqa: E402

REPO = validate_references.ROOT
item = json.loads((REPO / "scoring_tools" / "centor-criteria.json").read_text(encoding="utf-8"))
catalogue = json.loads((REPO / "references" / "references.json").read_text(encoding="utf-8"))

cited = validate_references.collect_reference_ids(item)
assert "CENTOR-1981" in cited and item["clinicalValidation"]["validated"] is True
catalogue["references"] = [r for r in catalogue["references"] if r["id"] in cited]
for record in catalogue["references"]:
    record["nextReviewDue"] = (date.today() + timedelta(days=365)).isoformat()
    if record["id"] == "CENTOR-1981":
        record["reviewStatus"] = "unverified"


def run(*statuses, records=catalogue["references"]):
    """Run --strict over one copy of the real item per status."""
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
assert run("withdrawn", records=[r for r in catalogue["references"] if r["id"] != "CENTOR-1981"]) == 1, "unknown cited id is still refused"
print("test_q517_withdrawn_citations: all passed")
