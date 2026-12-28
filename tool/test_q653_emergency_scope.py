#!/usr/bin/env python3
"""Q-653: an emergency revocation is not blocked by problems in files it does not change; every other change is.

Runs the tools on a temp copy of this repository with a broken guideline that the manifest still lists, and a listed
file that is missing. Temp git repositories only.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV = {**{k: v for k, v in os.environ.items() if not k.startswith("CDA_")}, "PYTHONDONTWRITEBYTECODE": "1"}
BRANCH = "content-review/emergency-revocation-20260101000000"
REVOCATION = {"contentType": "guideline", "contentId": "q653-revoked", "action": "disable", "reason": "Fixture",
              "affectedVersions": {"minimum": "0.0.1", "maximum": "0.0.1"}}
BROKEN = [{"id": f"q653-{kind}", "title": kind, "version": "0.0.1", "file": f"guidelines/q653-{kind}.json"}
          for kind in ("broken", "missing")]


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.autocrlf=false", *args],
                          check=True, capture_output=True, text=True).stdout.strip()


def run(repo, script, *args, **env):
    r = subprocess.run([sys.executable, "-B", str(repo / "tool" / script), *args], cwd=repo,
                       capture_output=True, text=True, env={**ENV, **env})
    return r.returncode, r.stdout + r.stderr


def manifest(repo):
    return json.loads((repo / "manifest.json").read_text(encoding="utf-8"))


def revoke(repo, **changes):
    document = {**manifest(repo), **changes}
    document["emergencyRevocations"] = [*document["emergencyRevocations"], REVOCATION]
    (repo / "manifest.json").write_bytes((json.dumps(document, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))


def check(name, ok, out):
    if not ok:
        sys.exit(f"FAILED: {name}\n{out}")


def main():
    with tempfile.TemporaryDirectory() as tmp:
        repo, trusted = Path(tmp) / "r", Path(tmp) / "trusted"
        shutil.copytree(ROOT, repo, ignore=shutil.ignore_patterns(".git", "graphify-out", "__pycache__"))
        (repo / "guidelines").mkdir(exist_ok=True)
        (repo / "guidelines" / "q653-broken.json").write_bytes(b"{\n")
        listed = manifest(repo)
        listed["guidelines"] += BROKEN
        (repo / "manifest.json").write_bytes((json.dumps(listed, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
        git(repo, "init", "-q")
        git(repo, "config", "core.autocrlf", "false")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "base")
        git(repo, "branch", "-M", "main")
        git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
        base = git(repo, "rev-parse", "HEAD")
        git(Path(tmp), "clone", "-q", str(repo), str(trusted))

        def fresh(branch):
            git(repo, "reset", "-q", "--hard")
            git(repo, "clean", "-q", "-fd")
            git(repo, "checkout", "-q", "-B", branch, base)

        # The same change on an ordinary branch stays as strict as before.
        fresh("content-review/clinical-review")
        revoke(repo)
        code, out = run(repo, "sync_manifest.py", "--write")
        check("ordinary branch: sync refuses the broken file", code != 0, out)

        # Emergency branch, but a content file changes too: strict.
        fresh(BRANCH)
        revoke(repo)
        (repo / "guidelines" / "q653-extra.json").write_bytes(b"{}\n")
        code, out = run(repo, "sync_manifest.py", "--write")
        check("extra file: sync stays strict", code != 0, out)

        # Emergency branch, but the manifest also drops an entry: strict.
        fresh(BRANCH)
        revoke(repo, guidelines=listed["guidelines"][:-1])
        code, out = run(repo, "sync_manifest.py", "--write")
        check("dropped entry: sync stays strict", code != 0, out)

        # The real thing, as CDM prepares it.
        fresh(BRANCH)
        revoke(repo)
        code, out = run(repo, "generate_reference_usage.py")
        check("reference usage does not fail", code == 0, out)
        code, out = run(repo, "sync_manifest.py", "--write")
        check("sync writes", code == 0 and "WARNING" in out, out)
        written = manifest(repo)
        check("every entry is kept as it was", {**written, "emergencyRevocations": []} == {**listed, "emergencyRevocations": []}, out)
        check("revocation is carried", REVOCATION in written["emergencyRevocations"], out)
        code, out = run(repo, "sync_manifest.py", "--check")
        check("sync check passes", code == 0, out)
        check("only the manifest changed", git(repo, "status", "--porcelain").split() == ["M", "manifest.json"], git(repo, "status", "--porcelain"))
        git(repo, "commit", "-q", "-am", "content: emergency revocation")
        head = git(repo, "rev-parse", "HEAD")

        # CDM's rebuild runs on a detached origin/<branch>.
        git(repo, "update-ref", f"refs/remotes/origin/{BRANCH}", head)
        git(repo, "checkout", "-q", "--detach", head)
        code, out = run(repo, "sync_manifest.py", "--check")
        check("detached emergency head passes", code == 0, out)

        # CDM's conflict rebuild: main has moved and is being merged into the detached branch head.
        git(repo, "checkout", "-q", "main")
        (repo / "guidelines" / "q653-later.json").write_bytes(b"{\n")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "main moved")
        git(repo, "checkout", "-q", "--detach", head)
        git(repo, "merge", "-q", "--no-commit", "--no-ff", "main")
        code, out = run(repo, "sync_manifest.py", "--check")
        check("conflict rebuild passes", code == 0, out)
        git(repo, "merge", "--abort")
        git(repo, "branch", "-q", "-f", "main", base)

        # CI: detached head, identity from the workflow's variables.
        git(repo, "update-ref", "-d", f"refs/remotes/origin/{BRANCH}")
        ci = {"CDA_BASE_SHA": base, "CDA_PR_HEAD_REF": BRANCH}
        other = {"CDA_BASE_SHA": base, "CDA_PR_HEAD_REF": "content-review/clinical-review"}
        code, out = run(repo, "sync_manifest.py", "--check", "--base-ref", base, **ci)
        check("CI sync check passes", code == 0, out)
        for script, args in (("validate_content.py", ["--base-ref", base]), ("validate_references.py", ["--strict"])):
            code, out = run(repo, "emergency_scope.py", str(trusted), f"tool/{script}", *args, **ci)
            check(f"CI emergency: {script} does not block", code == 0, out)
        code, out = run(repo, "emergency_scope.py", str(trusted), "tool/validate_content.py", **ci)
        check("CI emergency: the broken file is warned about", "::warning::" in out and "q653-broken" in out, out)
        code, out = run(repo, "emergency_scope.py", str(trusted), "tool/validate_content.py", **other)
        check("CI ordinary PR: validate_content still blocks", code == 1 and "::warning::" not in out, out)

        # A failure the base checkout does not share still blocks.
        for root, status in ((repo, 1), (trusted, 0)):
            (root / "tool" / "test_q653_probe.py").write_text(f"raise SystemExit({status})\n", encoding="utf-8")
        code, out = run(repo, "emergency_scope.py", str(trusted), "tool/test_q653_probe.py", **ci)
        check("CI emergency: a new test failure blocks", code == 1 and "BLOCKED" in out, out)

    workflow = (ROOT / ".github" / "workflows" / "validate-clinical-content.yml").read_text(encoding="utf-8")
    for command in ("tool/validate_content.py", "tool/validate_references.py", '"$t"', "tool/validate_remote_engines.py"):
        check(f"workflow scopes {command}", f"tool/emergency_scope.py ../trusted {command}" in workflow, "")
    for name in ("CDA_BASE_SHA", "CDA_PR_HEAD_REF"):
        check(f"workflow sets {name}", f"{name}: " in workflow, "")

    sys.path.insert(0, str(ROOT / "tool"))
    sys.dont_write_bytecode = True
    from emergency_scope import content_findings_are_unrelated as unrelated
    header = "Clinical content validation failed:\n"
    check("named content file is unrelated", unrelated(ROOT, header + "- references/references.json: bad"), "")
    for finding in ("manifest.json: bad", "Duplicate reference IDs exist.", "guidelines/not-there.json: bad"):
        check(f"blocks: {finding}", not unrelated(ROOT, header + f"- {finding}"), "")
    check("a crash blocks", not unrelated(ROOT, "Traceback (most recent call last):"), "")
    print("test_q653_emergency_scope: all passed")


if __name__ == "__main__":
    main()
