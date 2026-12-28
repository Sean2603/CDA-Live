#!/usr/bin/env python3
"""Self-test: reference-usage.json lists citations made by clinical notices."""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
# In-test documents only: CI runs this against PR content, which may change any real notice.
image_ref, attachment_ref, document_ref = "FIXTURE-IMAGE", "FIXTURE-ATTACHMENT", "FIXTURE-DOCUMENT"
catalogue = {"references": [{"id": value} for value in (image_ref, attachment_ref, document_ref)]}
notices = {
    "schemaVersion": 1,
    "notices": [{"id": "stub-notice", "title": "Stub notice",
                 "images": [{"referenceId": image_ref}, {"referenceId": None}],
                 "attachments": [{"referenceId": attachment_ref}]}],
    "attachments": [{"referenceId": document_ref}],
}

with tempfile.TemporaryDirectory() as temp:
    root = Path(temp)
    for folder in ("tool", "references", "clinical_notices"):
        (root / folder).mkdir()
    (root / "references" / "references.json").write_text(json.dumps(catalogue), encoding="utf-8")
    (root / "clinical_notices" / "clinical-notices.json").write_text(json.dumps(notices), encoding="utf-8")
    script = shutil.copy(REPO / "tool" / "generate_reference_usage.py", root / "tool")
    shutil.copy(REPO / "tool" / "emergency_scope.py", root / "tool")
    subprocess.run([sys.executable, "-B", script], check=True, capture_output=True)
    output = json.loads((root / "reference-usage.json").read_text(encoding="utf-8"))

usage = {entry["referenceId"]: [item["id"] for item in entry["usedBy"]] for entry in output["references"]}
assert usage[image_ref] == ["stub-notice"], f"notice image citation missing: {usage[image_ref]}"
assert usage[attachment_ref] == ["stub-notice"], f"notice attachment citation missing: {usage[attachment_ref]}"
assert usage[document_ref] == ["clinical-notices"], f"notice file attachment citation missing: {usage[document_ref]}"
assert None not in usage, "a null referenceId is not a citation"
print("test_q654_notice_reference_usage: all passed")
