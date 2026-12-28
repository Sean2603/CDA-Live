#!/usr/bin/env python3
"""Self-test: reference-usage.json lists attachment referenceId citations."""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
# In-test documents only: CI runs this against PR content, which may change any real item.
listed, attached = "FIXTURE-LISTED", "FIXTURE-ATTACHED"
catalogue = {"references": [{"id": listed}, {"id": attached}]}
panel = {"id": "stub-panel", "title": "Stub panel", "referenceIds": [listed],
         "attachments": [{"referenceId": value} for value in (attached, listed, None)]}
procedure = {"id": "p", "title": "P", "references": [], "attachments": [{"referenceId": attached}]}

with tempfile.TemporaryDirectory() as temp:
    root = Path(temp)
    for folder, document in (("tool", None), ("references", catalogue), ("blood_panels", panel), ("procedures", procedure)):
        (root / folder).mkdir()
        if document:
            (root / folder / "item.json").write_text(json.dumps(document), encoding="utf-8")
    (root / "references" / "item.json").rename(root / "references" / "references.json")
    script = shutil.copy(REPO / "tool" / "generate_reference_usage.py", root / "tool")
    shutil.copy(REPO / "tool" / "emergency_scope.py", root / "tool")
    subprocess.run([sys.executable, "-B", script], check=True, capture_output=True)
    output = json.loads((root / "reference-usage.json").read_text(encoding="utf-8"))

usage = {entry["referenceId"]: [item["id"] for item in entry["usedBy"]] for entry in output["references"]}
assert usage[attached] == [panel["id"], "p"], f"attachment citations missing: {usage[attached]}"
assert usage[listed] == [panel["id"]], "an item citing a reference twice is listed once"
assert None not in usage, "a null referenceId is not a citation"
print("test_q539_attachment_reference_usage: all passed")
