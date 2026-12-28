#!/usr/bin/env python3
"""Emergency revocation pull requests block only on problems they could have caused.

Everything else stays strict. A change is an emergency revocation only when ALL of these hold:
  - the branch is content-review/emergency-revocation-<14 digits> (CDM's name, see emergency-pr-rules.ts);
  - the only changed files are manifest.json and (optionally) manifest.signed.json;
  - manifest.json differs from the base only in emergencyRevocations, contentVersion and updatedAt,
    emergencyRevocations does differ, and contentVersion is not lowered.
Anything unreadable counts as "not an emergency".

CI passes CDA_BASE_SHA and CDA_PR_HEAD_REF (empty for a fork). Locally the branch is HEAD's, and the base is
MERGE_HEAD (CDM's conflict rebuild) or the merge base with origin/main.

Usage (CI): emergency_scope.py BASE_CHECKOUT SCRIPT [ARGS...]   runs SCRIPT from the current repository.
Outside an emergency the exit status is the script's own. Inside one a failure is only a warning when:
  - validate_content.py: every finding names a content file (CDM's rule in emergency-pr.ts);
  - tool/test_*.py: the same test also fails in BASE_CHECKOUT;
  - any other script: every line it prints is also printed by BASE_CHECKOUT, which also fails.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

BRANCH = re.compile(r"content-review/emergency-revocation-\d{14}", re.ASCII)
MANIFEST_FILES = {"manifest.json", "manifest.signed.json"}
MANIFEST_KEYS = {"emergencyRevocations", "contentVersion", "updatedAt"}


def _git(root: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True).stdout.decode("utf-8").strip()


def _version(document: dict) -> tuple[int, ...]:
    return tuple(int(part) for part in str(document["contentVersion"]).split("."))


def emergency_base(root: Path) -> str | None:
    """The base commit when `root` holds an emergency revocation change, else None (strict)."""
    try:
        ci_base = os.environ.get("CDA_BASE_SHA")
        if ci_base:
            branches = [os.environ.get("CDA_PR_HEAD_REF", "")]
        else:
            try:
                branches = [_git(root, "symbolic-ref", "-q", "--short", "HEAD")]
            except subprocess.CalledProcessError:  # detached: CDM rebuilds on a detached origin/<branch>
                branches = _git(root, "for-each-ref", "--points-at", "HEAD", "--format=%(refname:lstrip=3)", "refs/remotes/origin").split()
        if not any(BRANCH.fullmatch(name) for name in branches):
            return None
        if ci_base:
            # Committed changes only: the workflow overlays the base tool/ and schema/ on the working tree.
            base = _git(root, "merge-base", ci_base, "HEAD")
            changed = _git(root, "diff", "--name-only", "--no-renames", base, "HEAD")
        else:
            try:
                base = _git(root, "rev-parse", "-q", "--verify", "MERGE_HEAD")
            except subprocess.CalledProcessError:
                base = _git(root, "merge-base", "refs/remotes/origin/main", "HEAD")
            changed = _git(root, "diff", "--name-only", "--no-renames", base) + "\n" + _git(root, "ls-files", "--others", "--exclude-standard")
        files = set(changed.split("\n")) - {""}
        if "manifest.json" not in files or not files <= MANIFEST_FILES:
            return None
        before = json.loads(_git(root, "show", f"{base}:manifest.json"))
        after = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
        if {k: v for k, v in before.items() if k not in MANIFEST_KEYS} != {k: v for k, v in after.items() if k not in MANIFEST_KEYS}:
            return None
        if before.get("emergencyRevocations") == after.get("emergencyRevocations") or _version(after) < _version(before):
            return None
        return base
    except (OSError, ValueError, KeyError, AttributeError, subprocess.CalledProcessError):
        return None


def content_findings_are_unrelated(root: Path, output: str) -> bool:
    """Port of unrelatedContentFindings in cdm-content-manager: keep the two in step."""
    lines = [line for line in output.splitlines() if line.strip()]
    if len(lines) < 2 or lines[0] != "Clinical content validation failed:":
        return False
    prefix = f"{root.resolve().as_posix()}/"
    for line in lines[1:]:
        if not line.startswith("- ") or any(name in line for name in MANIFEST_FILES):
            return False
        text = line[2:].replace("\\", "/").replace(prefix, "")
        named = re.match(r"(?:Invalid JSON in )?([A-Za-z0-9_./-]+\.json):", text)
        if named:
            if ".." in named[1] or not (root / named[1]).exists():
                return False
        elif not re.match(r"(medications|prescribing)/[a-z0-9_-]+: ", text):
            return False
    return True


def _python() -> list[str]:
    return [sys.executable, "-I", "-B"] if sys.flags.isolated else [sys.executable, "-B"]  # as this script was started


def _run(root: Path, script: str, args: list[str], env: dict) -> tuple[int, str]:
    result = subprocess.run([*_python(), str(root / script), *args], cwd=root, env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return result.returncode, result.stdout.decode("utf-8", "replace")


def _lines(root: Path, output: str) -> set[str]:
    return {line.replace("\\", "/").replace(root.resolve().as_posix(), "") for line in output.replace("\\\\", "\\").splitlines() if line.strip()}


def main(argv: list[str]) -> int:
    if len(argv) < 3:
        print(__doc__)
        return 2
    root = Path(__file__).resolve().parent.parent
    base_root, script, args = Path(argv[1]).resolve(), argv[2], argv[3:]
    if not emergency_base(root):
        return subprocess.run([*_python(), str(root / script), *args], cwd=root).returncode
    # Tests build their own repositories, so they must not inherit this pull request's identity.
    env = {k: v for k, v in os.environ.items() if not k.startswith("CDA_")}
    name = Path(script).name
    code, output = _run(root, script, args, env if name.startswith("test_") else dict(os.environ))
    print(output, end="")
    if code == 0:
        return 0
    if name == "validate_content.py":
        unrelated = code == 1 and content_findings_are_unrelated(root, output)
    else:
        base_code, base_output = _run(base_root, script, args, env)
        unrelated = base_code == code and (name.startswith("test_") or _lines(root, output) <= _lines(base_root, base_output))
    if not unrelated:
        print(f"BLOCKED: emergency revocation, and {name} reports a problem that cannot be shown to be unrelated.")
        return code
    print(f"::warning::Emergency revocation: {name} found problems in files this pull request does not change. Fix them on main.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
