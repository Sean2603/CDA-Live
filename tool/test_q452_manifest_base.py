#!/usr/bin/env python3
"""Q-452: sync_manifest.py --check --base-ref refuses an unusable base manifest with a message (no traceback),
and a git failure shows git's own reason."""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.autocrlf=false", *args],
                          check=True, capture_output=True, text=True).stdout.strip()


def check(repo, *args):
    r = subprocess.run([sys.executable, "-B", str(repo / "tool" / "sync_manifest.py"), "--check", *args],
                       capture_output=True, text=True, env=ENV)
    return r.returncode, r.stdout + r.stderr


def main():
    failed = []

    def expect(name, ok, out):
        print(f"{'ok  ' if ok else 'FAIL'} {name}")
        if not ok:
            failed.append(name)
            print(out)

    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp) / "r"
        shutil.copytree(ROOT, repo, ignore=shutil.ignore_patterns(".git", "graphify-out", "__pycache__"))
        git(repo, "init", "-q")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "base")
        git(repo, "branch", "-M", "main")
        mpath = repo / "manifest.json"
        head_text = mpath.read_text(encoding="utf-8")

        # bad base: a commit whose manifest.json is not what the tool can read; the PR head is its child.
        def base_with(text):
            git(repo, "checkout", "-q", "-B", "bad", "main")
            mpath.write_text(text, encoding="utf-8")
            git(repo, "commit", "-q", "--allow-empty", "-am", "bad base")
            git(repo, "checkout", "-q", "-B", "head", "bad")
            mpath.write_text(head_text, encoding="utf-8")
            git(repo, "commit", "-q", "--allow-empty", "-am", "head")

        base_with(head_text)
        code, out = check(repo, "--base-ref", "bad")
        expect("sane base passes (control)", code == 0, out)

        base_with("[]")
        code, out = check(repo, "--base-ref", "bad")
        expect("list base refused with a message", code == 1 and "is not a JSON object" in out and "Traceback" not in out, out)

        base_with("{not json")
        code, out = check(repo, "--base-ref", "bad")
        expect("unparsable base refused with a message", code == 1 and "cannot read manifest.json" in out and "Traceback" not in out, out)

        code, out = check(repo, "--base-ref", "no-such-ref")
        expect("unknown ref shows git's reason", code == 1 and "fatal" in out and "Traceback" not in out, out)

    if failed:
        sys.exit(f"FAILED: {failed}")
    print("test_q452_manifest_base: all passed")


if __name__ == "__main__":
    main()
