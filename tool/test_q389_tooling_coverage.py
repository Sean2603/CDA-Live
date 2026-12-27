#!/usr/bin/env python3
"""Q-389: coverage for tooling the audit found untested. Temp git repos only; nothing is written in this repo.

(a) sync_manifest.py raises minimumAppVersion for content that needs a higher floor, and --check refuses a lower one.
(b) sync_manifest.py --write bumps contentVersion for generated content changes, not for revocation/updatedAt changes.
(c) validate_content.py refuses a CR byte in a committed JSON file (the app hashes raw bytes, sync hashes LF-normalised text).
(d) validate_cross_links refuses a missing medication id and a missing backlink; sync_manifest refuses an orphan category assignment.

Mutation check: Q389_BREAK=<floor|bump|nobump|nobump_rev|crlf|links|backlink|orphan> breaks that rule in the temp copy;
the test must then fail through an assertion (exit 1). Exit 2 = crashed some other way, exit 0 = did not fail.
"""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BREAK = os.environ.get("Q389_BREAK", "")
ENV = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
       "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
BREAKS = {  # name: (tool file, old, new)
    "floor": ("sync_manifest.py", '"0.76.3" if scoring_tools_use_escalations(', '"0.49.0" if scoring_tools_use_escalations('),
    "bump": ("sync_manifest.py", 'candidate["contentVersion"] = bump_patch(previous_version)', 'candidate["contentVersion"] = previous_version'),
    # updatedAt-only change: stop excluding updatedAt from the comparison.
    "nobump": ("sync_manifest.py", 'if k not in {"contentVersion", "updatedAt"}\n    }\n    candidate_semantic',
               'if k not in {"contentVersion"}\n    }\n    candidate_semantic'),
    # revocation-only change: stop carrying current revocations into the candidate.
    "nobump_rev": ("sync_manifest.py", 'if k not in generated_keys and k != "updatedAt"',
                   'if k not in generated_keys and k != "updatedAt" and k != "emergencyRevocations"'),
    "crlf": ("validate_content.py", 'if b"\\r" in blob:', "if False:"),
    # links / backlink: drop only that rule's errors.append, so the failure must come from the assertion.
    "links": ("validate_content.py",
              'errors.append(f"prescribing/{pathway_id}: component medicationId {medication_id!r} does not resolve to medications/{medication_id}.json")',
              "pass"),
    "backlink": ("validate_content.py",
                 'errors.append(f"prescribing/{pathway_id}: component {medication_id!r} in choice {choice_label!r} has no matching indication regimen in medications/{medication_id}.json.")',
                 "pass"),
    "orphan": ("sync_manifest.py", "if orphan_assignments:", "if False:"),
}


def escalation_fixture():
    """In-test fixture: a sum calculator with one escalation. No dependency on real content."""
    criterion = lambda cid: {"id": cid, "label": cid, "description": "", "inputType": "boolean", "unit": "",
                             "scoreWhenTrue": 1, "rules": [], "choices": []}
    return {
        "id": "q389-fixture-tool", "title": "Fixture tool", "subtitle": "Synthetic fixture", "version": "0.0.1",
        "minimumAppVersion": "0.63.6", "status": "active", "mode": "calculator", "typeLabel": "Test fixture",
        "summary": "Synthetic tool used only by tooling self-tests.", "population": ["Synthetic test population."],
        "exclusions": ["Synthetic test exclusion."], "criteria": [criterion("a-criterion"), criterion("b-criterion")],
        "results": [
            {"id": "low", "minimumScore": 0, "maximumScore": 1, "label": "Low", "interpretation": ["Low."], "actions": ["Act low."]},
            {"id": "high", "minimumScore": 2, "maximumScore": 2, "label": "High", "interpretation": ["High."], "actions": ["Act high."]},
        ],
        "overrides": [], "limitations": [], "calculationStrategy": "sum", "referenceIds": [],
        "evaluation": {"kind": "sum", "scoreCriteria": ["a-criterion", "b-criterion"], "requiredTrue": [],
                       "failureResultId": None, "failureScore": None, "groups": [], "decisionRules": []},
        "parityCases": [],
    }


def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, env=ENV)


def run(repo, script, *args):
    r = subprocess.run([sys.executable, "-B", str(repo / "tool" / script), *args], capture_output=True, text=True, env=ENV, cwd=repo)
    return r.returncode, r.stdout + r.stderr


@contextmanager
def temp_repo():
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp) / "r"
        shutil.copytree(ROOT, repo, ignore=shutil.ignore_patterns(".git", "graphify-out", "__pycache__"))
        if BREAK:
            name, old, new = BREAKS[BREAK]
            p = repo / "tool" / name
            text = p.read_text(encoding="utf-8")
            if old not in text:  # not an AssertionError, so BREAK mode reports it as a crash, not a proof
                raise RuntimeError(f"break {BREAK}: pattern not found in {name}: {old!r}")
            p.write_text(text.replace(old, new, 1), encoding="utf-8")
        git(repo, "init", "-q", "-b", "main")
        git(repo, "config", "core.autocrlf", "false")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "base")
        yield repo


def manifest(repo):
    return json.loads((repo / "manifest.json").read_text(encoding="utf-8"))


def area_a():
    with temp_repo() as repo:
        tool = repo / "scoring_tools" / "q389-fixture-tool.json"
        # Published tools and the published floor can already require as much as escalations do; start below, in the copy.
        for published in tool.parent.glob("*.json"):
            published.unlink()
        floor0 = "0.49.0"
        _rewrite(repo, {**manifest(repo), "minimumAppVersion": floor0})
        doc = escalation_fixture()
        doc["escalations"] = [{"id": "q389-escalate", "whenAnyCriterionScoresAtLeast": 1,
                               "fromResultIds": ["low"], "toResultId": "high"}]  # the gate only looks for a non-empty list
        tool.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
        code, out = run(repo, "sync_manifest.py", "--write")
        assert code == 0, out
        written = manifest(repo)
        # The expected floor is read from the real tree's source (never from the temp copy, which a break may alter).
        want = re.search(r'"(\d+\.\d+\.\d+)" if scoring_tools_use_escalations\(', (ROOT / "tool" / "sync_manifest.py").read_text(encoding="utf-8")).group(1)
        assert written["minimumAppVersion"] == want and floor0 != want, f"floor not raised: {floor0} -> {written['minimumAppVersion']} (want {want})"
        assert run(repo, "sync_manifest.py", "--check")[0] == 0
        written["minimumAppVersion"] = floor0
        (repo / "manifest.json").write_text(json.dumps(written, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        code, out = run(repo, "sync_manifest.py", "--check")
        assert code != 0 and "not synchronised" in out, f"lower committed floor must fail --check: {code} {out}"


def area_b():
    with temp_repo() as repo:
        base = manifest(repo)
        ref = repo / "references" / "references.json"
        ref.write_bytes(ref.read_bytes() + b"\n")
        assert run(repo, "sync_manifest.py", "--write")[0] == 0
        major, minor, patch = (int(p) for p in base["contentVersion"].split("."))
        got = manifest(repo)["contentVersion"]
        assert got == f"{major}.{minor}.{patch + 1}", f"generated content change must bump: {base['contentVersion']} -> {got}"


def _synced_manifest(repo):
    assert run(repo, "sync_manifest.py", "--write")[0] == 0
    return manifest(repo)


def _rewrite(repo, m):
    (repo / "manifest.json").write_text(json.dumps(m, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def area_b_updated_at():
    with temp_repo() as repo:
        m = _synced_manifest(repo)
        got = m["contentVersion"]
        m["updatedAt"] = "2099-01-01T00:00:00Z"
        _rewrite(repo, m)
        after = _synced_manifest(repo)
        assert after["contentVersion"] == got, f"updatedAt-only change must not bump: {got} -> {after['contentVersion']}"


def area_b_revocation():
    with temp_repo() as repo:
        m = _synced_manifest(repo)
        got = m["contentVersion"]
        # Replace the published list: sync sorts it, so appending to unknown entries would look like a reorder.
        m["emergencyRevocations"] = [{
            "contentType": "prescribing", "contentId": "zzz-test-item", "action": "disable", "reason": "Safety",
            "affectedVersions": {"minimum": "0.0.1", "maximum": "0.0.1"}}]
        _rewrite(repo, m)
        after = _synced_manifest(repo)
        assert after["contentVersion"] == got, f"revocation-only change must not bump: {got} -> {after['contentVersion']}"
        assert len(after["emergencyRevocations"]) == len(m["emergencyRevocations"]), "revocation must be kept"


def area_c():
    with temp_repo() as repo:
        code, out = run(repo, "validate_content.py")
        assert code == 0 and "carriage return" not in out, f"LF baseline must pass: {out}"
        # Dropping .gitattributes (its eol=lf would normalise the CRLF away on commit) tests the rule on committed
        # bytes only; it does not show that .gitattributes protects the repo.
        git(repo, "rm", "-q", ".gitattributes")
        git(repo, "commit", "-q", "-m", "drop gitattributes")
        ref = repo / "references" / "references.json"
        ref.write_bytes(ref.read_bytes().replace(b"\n", b"\r\n"))
        git(repo, "commit", "-q", "-am", "crlf")
        code, out = run(repo, "validate_content.py")
        assert code != 0 and "references/references.json: contains a carriage return" in out, f"CRLF must be refused: {code} {out}"


def area_d():
    with temp_repo() as repo:
        spec = importlib.util.spec_from_file_location("vc_q389", repo / "tool" / "validate_content.py")
        vc = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(vc)

        def links(meds, paths):
            errors = []
            vc.validate_cross_links({"medication": meds, "prescribing": paths}, errors)
            return errors

        def pathway(med):
            return {"status": "active", "regimens": [{"label": "A", "ageGroup": "adult", "components": [{"medicationId": med}]}]}

        good_med = {"status": "active", "indications": [{"regimens": [
            {"prescribingPathwayId": "p1", "prescribingChoiceLabel": "A", "ageGroup": "adult", "population": "A"}]}]}
        assert links({"m1": good_med}, {"p1": pathway("m1")}) == [], "valid link pair must pass"
        errs = links({}, {"p1": pathway("ghost")})
        assert any("does not resolve" in e for e in errs), f"missing medication id must be refused: {errs}"
        errs = links({"m1": {"status": "active", "indications": []}}, {"p1": pathway("m1")})
        assert any("no matching indication regimen" in e for e in errs), f"orphan link must be refused: {errs}"

        cats = repo / "categories" / "assessment-categories.json"
        doc = json.loads(cats.read_text(encoding="utf-8"))
        doc["assignments"] = {"ghost-assessment": [doc["categories"][0]["id"]]}
        cats.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
        code, out = run(repo, "sync_manifest.py", "--write")
        assert code != 0 and "reference missing assessments: ghost-assessment" in out, f"orphan assignment must be refused: {code} {out}"


AREAS = {"floor": area_a, "bump": area_b, "nobump": area_b_updated_at, "nobump_rev": area_b_revocation,
         "crlf": area_c, "links": area_d, "backlink": area_d, "orphan": area_d}

if BREAK:
    try:
        AREAS[BREAK]()
    except AssertionError as e:  # the only proof: the rule's own assertion fired
        print(f"BREAK {BREAK}: failed through assertion: {str(e).splitlines()[0][:200]}")
        sys.exit(1)
    except Exception as e:
        print(f"BREAK {BREAK}: break did not fail through an assertion (not proven): {type(e).__name__}: {str(e)[:200]}")
        sys.exit(2)
    print(f"BREAK {BREAK}: test did NOT fail")
    sys.exit(0)
for fn in (area_a, area_b, area_b_updated_at, area_b_revocation, area_c, area_d):
    fn()
print("test_q389_tooling_coverage: ok")
