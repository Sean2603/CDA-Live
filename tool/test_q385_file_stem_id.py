#!/usr/bin/env python3
"""Self-test: a published item copied to a new file name (same id, edited, same version) must be refused.

Builds a temp git repo from the current tree, so nothing is written inside this repo.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
       "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}


FIXTURE = "q385-fixture-tool.json"  # in-test fixture: no dependency on real content


def fixture_doc():
    criterion = lambda cid: {"id": cid, "label": cid, "description": "", "inputType": "boolean", "unit": "",
                             "scoreWhenTrue": 1, "rules": [], "choices": []}
    return {
        "id": "q385-fixture-tool", "title": "Fixture tool", "subtitle": "Synthetic fixture", "version": "0.0.1",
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


def scenario(edit):
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp) / "r"
        shutil.copytree(ROOT, repo, ignore=shutil.ignore_patterns(".git", "graphify-out", "__pycache__"))
        (repo / "scoring_tools" / FIXTURE).write_text(json.dumps(fixture_doc(), indent=2) + "\n", encoding="utf-8")
        git(repo, "init", "-q", "-b", "main")
        git(repo, "config", "core.autocrlf", "false")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "base")
        git(repo, "checkout", "-q", "-b", "pr")
        edit(repo)
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "pr")
        r = subprocess.run([sys.executable, str(repo / "tool" / "validate_content.py"), "--base-ref", "main"],
                           capture_output=True, text=True, env=ENV, cwd=repo)
        return r.returncode, r.stdout + r.stderr


def rename_and_edit(repo):
    old = repo / "scoring_tools" / FIXTURE
    doc = json.loads(old.read_text(encoding="utf-8"))
    doc["title"] = doc["title"] + " (edited)"  # version left at the published value
    (repo / "scoring_tools" / "q385-fixture-tool-copy.json").write_bytes((json.dumps(doc, indent=2) + "\n").encode("utf-8"))
    old.unlink()


def edit_in_place_no_bump(repo):
    p = repo / "scoring_tools" / FIXTURE
    doc = json.loads(p.read_text(encoding="utf-8"))
    doc["title"] += " (edited)"
    p.write_bytes((json.dumps(doc, indent=2) + "\n").encode("utf-8"))


code, out = scenario(rename_and_edit)
assert code == 1, f"rename-and-edit must fail, got {code}:\n{out}"
assert "file name must match id" in out, out
code, out = scenario(edit_in_place_no_bump)
assert code == 1 and "was not increased" in out, f"in-place edit without bump must still fail:\n{out}"
print("test_q385_file_stem_id: ok")
