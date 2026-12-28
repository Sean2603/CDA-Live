#!/usr/bin/env python3
"""Assert-based self-test: interaction severity is severe, moderate or null, and each serious caution is a caution. Run: python tool/test_q362_medication_marks.py"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate_content as v


def check(severity="severe", serious=None):
    """Shaped like a CDM medication export, in-test because no medication is published and CI runs this against PR content."""
    doc = {"id": "med", "title": "Med", "version": "0.0.1", "status": "active", "formularyGroup": "g", "medicineType": "t",
           "drugClass": "c", "summary": "", "indications": [{"title": "I", "notes": [], "regimens": []}],
           "contraindications": [], "cautions": ["Renal impairment", "  Elderly patients "], "sideEffects": [],
           "interactions": [{"drug": "d", "description": "x", "severity": severity, "evidence": None}],
           "renalConsiderations": [], "hepaticConsiderations": [], "pregnancyBreastfeeding": [], "practicalPoints": [],
           "references": [], "aliases": [], "updatedOn": None, "changeSummary": None, "effectiveFrom": None}
    if serious is not None:
        doc["seriousCautions"] = serious
    errors = []
    with tempfile.TemporaryDirectory() as folder:
        Path(folder, "med.json").write_text(json.dumps(doc), encoding="utf-8")
        v.validate_collection("medication", {"schema": v.ROOT / "schema" / "medication-schema.json",
                                             "directory": Path(folder)}, set(), set(), errors)
    return errors


for severity in ("severe", "moderate", None):
    assert check(severity) == [], (severity, check(severity))
for severity in ("Severe", "mild", "Watch-closely", "", "severe "):
    assert any("interactions.0.severity" in e for e in check(severity)), severity
# Both sides are trimmed, as the App trims both.
for serious in ([], ["Renal impairment"], ["Elderly patients"], [" Renal impairment\u00a0"]):
    assert check(serious=serious) == [], (serious, check(serious=serious))
for serious in (["renal impairment"], ["Renal"], ["Renal impairment", "Hepatic impairment"]):
    errors = check(serious=serious)
    assert len(errors) == 1 and "does not match any cautions entry" in errors[0], (serious, errors)
for serious in ("Renal impairment", [1], [""]):
    assert check(serious=serious), serious
print("medication severity and serious caution tests passed")
