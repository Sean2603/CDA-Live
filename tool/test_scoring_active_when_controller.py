#!/usr/bin/env python3
"""Assert-based self-test for the activeWhen controller rule. Run: python tool/test_scoring_active_when_controller.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate_content as v


def check(controller_required=True, omitted=None, controller_type="choice", status="active"):
    """In-test document (CI runs this against PR content): 'fever' conditional on an added choice criterion."""
    fever = {"id": "fever", "inputType": "boolean", "required": True}
    purulence = {"id": "purulence", "inputType": "boolean", "required": True}
    doc = {"status": status, "criteria": [fever, purulence], "results": []}
    doc["criteria"].append({**purulence, "id": "selector", "inputType": controller_type, "required": controller_required,
                            "choices": [{"id": "a", "label": "A", "score": 0}]})
    fever["activeWhen"] = {"criterionId": "selector", "equalsChoiceId": "a"}
    if omitted:
        purulence["required"] = False
        doc["alternateModes"] = [{"id": "m", "label": "M", "whenOmittedCriterionIds": [omitted], "results": doc["results"]}]
    errs = []
    v._validate_scoring_active_when(doc, "t", errs)
    return errs


errs = check(controller_required=False)
assert len(errs) == 1 and "'selector'" in errs[0] and "optional" in errs[0], errs
errs = check(omitted="selector")
assert len(errs) == 1 and "'selector'" in errs[0] and "whenOmittedCriterionIds" in errs[0], errs
errs = check(controller_type="boolean")
assert len(errs) == 1 and "'selector'" in errs[0] and "inputType choice" in errs[0], errs
assert check() == []  # required controller
assert check(omitted="purulence") == []  # optional non-controller with an alternate mode
# A withdrawn tool is not held to the controller rules, but the older resolution rules still apply.
for change in ({"controller_required": False}, {"omitted": "selector"}, {"controller_type": "boolean"}):
    assert check(status="withdrawn", **change) == [], change
errs = []
v._validate_scoring_active_when({"status": "withdrawn", "criteria": [
    {"id": "fever", "activeWhen": {"criterionId": "gone", "equalsChoiceId": "a"}}]}, "t", errs)
assert len(errs) == 1 and "does not resolve" in errs[0], errs
print("scoring activeWhen controller tests passed")
