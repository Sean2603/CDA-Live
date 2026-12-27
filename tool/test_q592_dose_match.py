#!/usr/bin/env python3
"""Self-test: a medication regimen whose doses disagree with its linked pathway choice is refused."""
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate_content as v  # noqa: E402

# Copied from prescribing/primary-care/primary-care-acute-prostatitis.json, not read from it: CI runs this against PR content.
DOSE = {"dose": "200 mg BD", "route": "PO", "frequency": "Twice Daily", "duration": "14 days then review",
        "qualifier": "Adults unable to take a fluoroquinolone (guided by susceptibilities when available)"}
pathway = {"status": "active", "careSetting": "primary-care", "regimens": [{
    "label": "1st choice", "ageGroup": "adult",
    "components": [{"medicationId": "trimethoprim", "displayName": "Trimethoprim Tablets", **DOSE}]}]}
regimen = {"prescribingPathwayId": "prostatitis", "prescribingChoiceLabel": "1st choice",
           "population": "1st choice", "ageGroup": "adult", **DOSE}


def run(changes=None, pathway_changes=None, extra_components=()):
    path = {**copy.deepcopy(pathway), **(pathway_changes or {})}
    path["regimens"][0]["components"] += extra_components
    medication = {"status": "active", "indications": [{"regimens": [{**regimen, **(changes or {})}]}]}
    errors = []
    v.validate_cross_links({"medication": {"trimethoprim": medication}, "prescribing": {"prostatitis": path}}, errors)
    return errors


def dose_errors(errors):
    return [e for e in errors if "differ" in e]


assert run() == [], "a matching pair passes"
# Case and surrounding space are ignored, including the ones JavaScript trims and Python does not.
assert run({"dose": "\ufeff 200 MG bd ", "population": " 1ST CHOICE "}) == []

for field, value, name in (
    ("dose", "100 mg BD", "dose"), ("route", "IV", "route"), ("frequency", "Once daily", "frequency"),
    ("duration", "7 days", "duration"), ("qualifier", "Other patients", "qualifier"),
    ("ageGroup", "child", "age group"), ("population", "Adults", "population"),
    ("route", None, "route"), ("qualifier", None, "qualifier"),
):
    found = dose_errors(run({field: value}))
    assert found == [f"medications/trimethoprim: does not match prostatitis choice '1st choice': {name} differ."], (field, value, found)

assert run({"qualifier": None}, extra_components=[{"medicationId": "trimethoprim", **DOSE, "qualifier": None}]) == [], \
    "matching any component of the medication and choice is in step"
assert dose_errors(run({"dose": "1 g"}, extra_components=[{"medicationId": "other", **DOSE, "dose": "1 g"}])), \
    "another medication's component is not a match"

# A withdrawn or superseded pathway is refused for the link itself, never for its doses.
for status in ("withdrawn", "superseded"):
    errors = run({"dose": "1 g"}, {"status": status})
    assert errors and not dose_errors(errors), (status, errors)
print("test_q592_dose_match: all passed")
