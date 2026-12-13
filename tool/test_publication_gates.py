#!/usr/bin/env python3
"""Assert-based self-test for the publication gates in validate_content.py. Run: python tool/test_publication_gates.py"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate_content as v


def bands(*pairs, escalations=None):
    doc = {"results": [{"id": f"r{i}", "minimumScore": a, "maximumScore": b} for i, (a, b) in enumerate(pairs)]}
    if escalations:
        doc["escalations"] = escalations
    errs = []
    v.validate_result_bands(doc, "t", errs)
    return errs


assert bands((0, 2), (3, 4)) == []
assert any("overlaps" in e for e in bands((0, 3), (3, 4)))  # overlap rejected
assert any("overlaps" in e for e in bands((0, 3), (3, 4), escalations=[{"id": "e"}]))  # unlinked overlap rejected even with escalations
assert bands((0, 3), (3, 4), escalations=[{"id": "e", "fromResultIds": ["r0"], "toResultId": "r1"}]) == []  # linked overlap allowed
assert any("gap" in e for e in bands((0.0, 2.5), (2.7, 4.0)))  # decimal gap rejected (step 0.1)
assert bands((0.0, 2.5), (2.6, 4.0)) == []
assert any("gap" in e for e in bands((0, 2), (4, 5)))  # whole-number gap rejected


def notice(**kw):
    n = {"id": "n", "effectiveFrom": None, "expiresOn": None, "affectedContentType": None, "affectedContentId": None, **kw}
    errs = []
    v.validate_notice_gates(n, "t", {"scoring-tool": {"centor": {}}}, errs)
    return errs


assert any("before" in e for e in notice(effectiveFrom="2026-02-01T00:00:00Z", expiresOn="2026-01-01T00:00:00Z"))
assert notice(effectiveFrom="2026-01-01T00:00:00Z", expiresOn="2026-02-01T00:00:00Z") == []
assert any("required" in e for e in notice(affectedContentType="scoring-tool"))
assert any("does not match" in e for e in notice(affectedContentType="scoring-tool", affectedContentId="nope"))
assert any("below minimumScore" in e for e in bands((3, 1)))  # C3: reversed band rejected
assert bands((0, 2), (3, 4)) == [] and not any("below" in e for e in bands((0, 2)))
assert notice(affectedContentType="scoring-tool", affectedContentId="centor") == []

assert v.parse_rfc3339("2026-13-45T00:00:00Z") is None
assert v.parse_rfc3339("2026-02-30T00:00:00Z") is None
assert v.parse_rfc3339("2026-02-01T00:00:00") is None  # offset required
assert v.parse_rfc3339("2026-02-01T10:00:00+01:00") is not None
assert v.parse_rfc3339("2026-02-01T10:00:00+01:00") == v.parse_rfc3339("2026-02-01T09:00:00Z")  # C6: offsets compare as instants
assert v.parse_rfc3339("2026-02-01T10:00:00-01:00") > v.parse_rfc3339("2026-02-01T10:00:00Z")
# C6: datetime minus offset overflowed at the calendar edges; these must parse, not raise OverflowError.
assert v.parse_rfc3339("0001-01-01T00:00:00+01:00") is not None
assert v.parse_rfc3339("9999-12-31T23:59:59-01:00") is not None
assert not v.is_calendar_date("2026-02-30") and not v.is_calendar_date("20260230") and v.is_calendar_date("2026-02-28")

schema = v.ROOT / "schema" / "clinical-notices-schema.json"
errs = []
v.validate_date_fields({"notices": [{"expiresOn": "2026-13-45T00:00:00Z"}]}, schema, "t", errs)
assert errs, "nested bad date-time must be rejected"
errs = []
v.validate_date_fields({"notices": [{"expiresOn": "2026-12-01T00:00:00Z"}]}, schema, "t", errs)
assert not errs


# Notice images: schema resolves and the file/hash checks run on `images` like `attachments`.
import hashlib
from jsonschema import Draft202012Validator, FormatChecker

PNG = b"\x89PNG-test"


def image_notice(path, sha):
    img = {"id": "i1", "type": "image", "title": "t", "label": "l", "path": path, "caption": None, "source": None,
           "referenceId": None, "version": "0.0.1", "sha256": sha, "mediaType": "image/png",
           "originalFileName": "a.png", "fileSize": None, "width": None, "height": None,
           "uploadedOn": "2026-01-01T00:00:00Z", "uploadedBy": "u", "replacementGovernance": None}
    return {"id": "n", "title": "t", "severity": "information", "message": "m", "effectiveFrom": None, "expiresOn": None,
            "requiresAcknowledgement": False, "affectedContentType": None, "affectedContentId": None, "images": [img]}


def image_errors(path, sha):
    n = image_notice(path, sha)
    errs = [e.message for e in Draft202012Validator(json.loads(schema.read_text(encoding="utf-8")), format_checker=FormatChecker())
            .iter_errors({"schemaVersion": 1, "notices": [n]})]
    v.ROOT = Path(root)
    v._validate_attachments("clinical-notice", n, "t", set(), errs)
    return errs


original_root = v.ROOT
with tempfile.TemporaryDirectory() as root:
    (Path(root) / "attachments" / "notices").mkdir(parents=True)
    (Path(root) / "attachments" / "notices" / "a.png").write_bytes(PNG)
    good = hashlib.sha256(PNG).hexdigest()
    assert image_errors("attachments/notices/a.png", good) == []
    assert any("does not exist" in e for e in image_errors("attachments/notices/missing.png", good))
    assert any("sha256 does not match" in e for e in image_errors("attachments/notices/a.png", "0" * 64))
    v.ROOT = original_root


def run_procedure(status):
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "x.json").write_text(json.dumps({"id": "x", "status": status}), encoding="utf-8")
        errs = []
        v.validate_collection("procedure", {**v.COLLECTIONS["procedure"], "directory": Path(d)}, set(), set(), errs)
        return errs


def run_collection(kind, path_text, name="x.json"):
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / name).write_text(path_text, encoding="utf-8")
        errs = []
        v.validate_collection(kind, {**v.COLLECTIONS[kind], "directory": Path(d)}, set(), set(), errs)
        return errs


# C8: a non-object item is reported, not a crash.
assert any("must be a JSON object" in e for e in run_collection("procedure", "[1, 2]"))
# Whole-file null is reported; a parse error is reported once, as invalid JSON.
assert any("must be a JSON object" in e for e in run_collection("procedure", "null"))
bad_json = run_collection("procedure", "{oops")
assert any("Invalid JSON" in e for e in bad_json) and not any("JSON object" in e for e in bad_json)
# categoryIds of the wrong type is an error, not a crash.
for bad in (5, "x", False, [1], ["a", None]):
    assert any("categoryIds must be a list" in e for e in run_collection("assessment", json.dumps({"id": "a", "categoryIds": bad}))), bad
# Offsets beyond 23:59 are invalid date-times.
assert v.parse_rfc3339("2026-02-01T10:00:00+24:00") is None
assert v.parse_rfc3339("2026-02-01T10:00:00+01:60") is None
assert v.parse_rfc3339("2026-02-01T10:00:00-23:59") is not None
# C8: null categoryIds is treated as [], so no unknown-category error and no crash.
assert not any("unknown category" in e for e in run_collection("assessment", json.dumps({"id": "a", "categoryIds": None})))

assert any("draft procedures" in e for e in run_procedure("draft"))
assert not any("draft procedures" in e for e in run_procedure("active"))

legacy = {"id": "a", "title": "t", "version": "1.0.0", "targetEnvironment": "prod",
          "features": [{"id": i, "state": "enabled"} for i in sorted(v.KNOWN_APP_FEATURE_IDS - {"procedures"})]}
with tempfile.TemporaryDirectory() as d:
    path = Path(d) / "f.json"
    path.write_text(json.dumps(legacy), encoding="utf-8")
    original = v.FEATURE_AVAILABILITY_PATH
    v.FEATURE_AVAILABILITY_PATH = path
    errs = []
    v.validate_app_feature_availability(errs)
    v.FEATURE_AVAILABILITY_PATH = original
assert any("missing required feature ids: procedures" in e for e in errs), errs
print("publication gate self-test passed")
