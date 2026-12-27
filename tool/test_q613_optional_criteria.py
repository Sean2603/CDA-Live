#!/usr/bin/env python3
"""Assert-based self-test: one optional criterion at most, with an alternate mode listing exactly it. Run: python tool/test_q613_optional_criteria.py"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate_content as v


def check(required=False, omitted=None, status="active", first_required=True):
    """Shaped like scoring_tools/centor-criteria.json, in-test because CI runs this against PR content."""
    criteria = [{"id": name, "inputType": "boolean", "scoreWhenTrue": 1, "rules": [], "choices": []}
                for name in ("tonsillar-exudate", "fever-history")]
    criteria[0]["required"], criteria[1]["required"] = first_required, required
    doc = {"id": "tool", "status": status, "criteria": criteria, "results": []}
    if omitted:
        doc["alternateModes"] = [{"id": f"m{n}", "label": "M", "whenOmittedCriterionIds": ids, "results": []}
                                 for n, ids in enumerate(omitted)]
    errors = []
    with tempfile.TemporaryDirectory() as folder:
        Path(folder, "tool.json").write_text(json.dumps(doc), encoding="utf-8")
        v.validate_collection("scoring-tool", {"schema": v.ROOT / "schema" / "scoring-tool-schema.json",
                                               "directory": Path(folder)}, set(), set(), errors)
    return [error for error in errors if "optional (required: false)" in error or "optional criterion" in error]


ONE, OTHER = "fever-history", "tonsillar-exudate"
for omitted in (None, [[OTHER]], [[ONE, OTHER]]):
    errs = check(omitted=omitted)
    assert len(errs) == 1 and "'fever-history'" in errs[0], (omitted, errs)
assert check(omitted=[[ONE]]) == []
assert check(omitted=[[ONE, OTHER], [ONE]]) == []
errs = check(first_required=False, omitted=[[ONE], [OTHER], [ONE, OTHER]])
assert len(errs) == 1 and "only one criterion" in errs[0], errs
assert check(required=True) == []
for status in ("withdrawn", "superseded"):
    assert check(status=status) == [], status
    assert check(status=status, first_required=False) == [], status
print("scoring optional criteria tests passed")
