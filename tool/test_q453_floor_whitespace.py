#!/usr/bin/env python3
"""Self-test for the manifest floor and blank/padded text rules. Run: python tool/test_q453_floor_whitespace.py"""
import copy
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sync_manifest as sm
import validate_content as v

# In-test documents only: CI runs this against PR content, which may retire any real item.
DOC = {"id": "stub-tool", "title": "Stub tool", "criteria": [{"id": "fever", "label": "Fever"}]}


def floor(document: dict) -> str:
    """Manifest floor for a pack holding only the given scoring tool."""
    path = sm.ROOT / "scoring_tools" / "stub-tool.json"
    real = sm.load_json, sm.build_entries, sm.payload_paths
    sm.load_json = lambda p: document if p == path else {"categories": []} if p == sm.CATEGORIES_PATH else real[0](p)
    sm.build_entries = lambda directory, *_: (
        [{"id": "stub-tool", "file": "scoring_tools/stub-tool.json"}] if directory.name == "scoring_tools" else []
    )
    sm.payload_paths = lambda _: set()
    try:
        return sm.build_manifest({})[0]["minimumAppVersion"]
    finally:
        sm.load_json, sm.build_entries, sm.payload_paths = real


conditional = copy.deepcopy(DOC)
conditional["criteria"][0]["activeWhen"] = {"criterionId": "x", "equalsChoiceId": "y"}
assert floor(DOC) != "0.77.0", floor(DOC)
assert floor(conditional) == "0.77.0", floor(conditional)


def check(change) -> list[str]:
    document = copy.deepcopy(DOC)
    change(document)
    errors = []
    v.validate_text_whitespace(document, "t", errors)
    return errors


assert check(lambda d: None) == []
assert check(lambda d: d.update(title="")) == []  # empty is left to the schema
for change, expected in (
    (lambda d: d["criteria"][0].update(label=" \t\n"), "criteria[0].label: text must not be only whitespace."),
    (lambda d: d.update(title=d["title"] + " "), "title: must not have leading or trailing spaces."),
    (lambda d: d["criteria"][0].update(id=" fever"), "criteria[0].id: must not have leading or trailing spaces."),
):
    errors = check(change)
    assert errors == ["t:" + expected], errors

# The collection pass must apply the rule, not only define it.
with tempfile.TemporaryDirectory() as directory:
    (Path(directory) / "stub-tool.json").write_text(json.dumps({**DOC, "title": " padded"}), encoding="utf-8")
    errors = []
    settings = {**v.COLLECTIONS["scoring-tool"], "directory": Path(directory)}
    v.validate_collection("scoring-tool", settings, set(), set(), errors)
assert any("stub-tool.json:title: must not have leading" in e for e in errors), errors
print("Q-453 floor and whitespace: ok")
