#!/usr/bin/env python3
"""Q-386: sync_manifest.py --check --base-ref must refuse changed generated content without a higher contentVersion,
but let revocation, update-policy and updatedAt changes through, and compare against the merge-base."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
REF_FILE = "references/references.json"


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.autocrlf=false", *args],
                          check=True, capture_output=True, text=True).stdout.strip()


def sync(repo, *args):
    r = subprocess.run([sys.executable, "-B", str(repo / "tool" / "sync_manifest.py"), *args],
                       capture_output=True, text=True, env=ENV)
    return r.returncode, r.stdout + r.stderr


def dump(m):
    return json.dumps(m, indent=2, ensure_ascii=False) + "\n"


def main():
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp) / "r"
        shutil.copytree(ROOT, repo, ignore=shutil.ignore_patterns(".git", "graphify-out", "__pycache__"))
        mpath = repo / "manifest.json"
        # Fix the version, revocations and update policy in the copy, so the cases do not depend on what is published.
        m = json.loads(mpath.read_text(encoding="utf-8"))
        m.update(contentVersion="0.1.5", emergencyRevocations=[])
        m.pop("updatePolicy", None)
        mpath.write_text(dump(m), encoding="utf-8")
        code, out = sync(repo, "--write")  # restores the generator's key order
        assert code == 0, out
        git(repo, "init", "-q")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "base")
        git(repo, "branch", "-M", "main")
        rpath = repo / REF_FILE
        base_text = mpath.read_text(encoding="utf-8")
        ref_text = rpath.read_bytes()
        base = json.loads(base_text)
        major, minor, patch = (int(p) for p in base["contentVersion"].split("."))
        cur = base["contentVersion"]

        def check(*extra):
            return sync(repo, "--check", *extra)

        def variant(**over):
            m = dict(base)
            m.update(over)
            return m

        def content_head(version):
            """A self-consistent manifest for a real content change (references file edited), at the given version."""
            rpath.write_bytes(ref_text + b"\n")
            code, out = sync(repo, "--write")
            assert code == 0, out
            m = json.loads(mpath.read_text(encoding="utf-8"))
            rpath.write_bytes(ref_text)
            m["contentVersion"] = version
            mpath.write_text(dump(m), encoding="utf-8")
            return m

        def content_case(version):
            def run():
                content_head(version)
                rpath.write_bytes(ref_text + b"\n")  # files on disk match the manifest hashes
                try:
                    return check("--base-ref", "HEAD")
                finally:
                    rpath.write_bytes(ref_text)
            return run

        def manifest_case(m):
            def run():
                mpath.write_text(dump(m), encoding="utf-8")
                return check("--base-ref", "HEAD")
            return run

        extra_revocation = {"contentType": "prescribing", "contentId": "zzz-test-item", "action": "disable",
                            "reason": "Safety", "affectedVersions": {"minimum": "0.0.1", "maximum": "0.0.1"}}
        revoc = {}
        for k, v in variant(updatedAt="2099-01-01T00:00:00Z").items():  # keep key order: preserved keys sit before generated ones
            revoc[k] = base["emergencyRevocations"] + [extra_revocation] if k == "emergencyRevocations" else v
            if k == "emergencyRevocations":
                revoc["updatePolicy"] = {"mode": "required"}
        nominal = lambda: (mpath.write_text(base_text, encoding="utf-8"), check("--base-ref", "HEAD"))[1]
        # (name, run, should_pass)
        cases = [
            ("unchanged manifest", nominal, True),
            ("content changed, higher version", content_case(f"{major}.{minor}.{patch + 1}"), True),
            ("content changed, equal version", content_case(cur), False),
            ("content changed, lower version", content_case(f"{major}.{minor}.{patch - 1}"), False),
            ("revocation + updatePolicy + updatedAt change, equal version", manifest_case(revoc), True),
            ("updatedAt-only change, equal version", manifest_case(variant(updatedAt="2099-01-01T00:00:00Z")), True),
        ]
        failed = []

        def report(name, code, out, should_pass):
            ok = (code == 0) if should_pass else (code != 0 and "contentVersion" in out)
            print(f"{'ok  ' if ok else 'FAIL'} {name}: exit {code}")
            if not ok:
                failed.append(name)
                print(out)

        for name, run, should_pass in cases:
            code, out = run()
            report(name, code, out, should_pass)
            mpath.write_text(base_text, encoding="utf-8")

        # No base given: behaviour unchanged. Unresolvable base fails closed.
        code, out = check()
        report("no base-ref", code, out, True)
        code, out = check("--base-ref", "no-such-ref")
        report("unresolvable base-ref refused", 0 if code != 0 else 1, out, True)

        # Stale branch: main moved ahead with a manifest change; the PR branch did not touch the manifest.
        git(repo, "branch", "pr")
        mpath.write_text(dump(variant(contentVersion=f"{major}.{minor}.{patch + 1}", downloadSizeBytes=base["downloadSizeBytes"] + 1)), encoding="utf-8")
        git(repo, "commit", "-q", "-am", "main moves ahead")
        git(repo, "checkout", "-q", "-f", "pr")
        code, out = check("--base-ref", "main")
        report("stale branch, untouched manifest (merge-base)", code, out, True)

        # 0.0.9 -> 0.0.10 style: numeric, not string, comparison.
        mpath.write_text(dump(variant(contentVersion="0.0.9", downloadSizeBytes=base["downloadSizeBytes"] + 1)), encoding="utf-8")
        git(repo, "commit", "-q", "-am", "older numeric version")
        mpath.write_text(dump(variant(contentVersion="0.0.10")), encoding="utf-8")
        code, out = check("--base-ref", "HEAD")
        report("0.0.10 over 0.0.9 compares numerically", code, out, True)
    if failed:
        sys.exit(f"FAILED: {failed}")
    print("test_q386_content_version_base: all passed")


if __name__ == "__main__":
    main()
