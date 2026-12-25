#!/usr/bin/env python3
"""Refuse a publication pull request that changes anything off the publication allowlist.

Mirrors `publicationAllowlist` in cdm-content-manager `src/lib/repository/pr-content-rules.ts`.
Keep the two in step: a path or change type accepted by one side and refused by the other is a contract drift.
Usage: check_publication_paths.py BASE_SHA HEAD_SHA   (run inside the PR head checkout; needs full history)
Stricter than CDM in one respect: symlinks (mode 120000) and submodules (160000) are refused.
"""
import re
import subprocess
import sys

ID = r"[a-z0-9][a-z0-9_-]*"
CONTENT = [
    rf"(assessments|guidelines|scoring_tools|blood_panels|medications|procedures|shared_learning)/{ID}\.json",
    rf"prescribing/{ID}/{ID}\.json",
]
DERIVED = {"manifest.json", "manifest.signed.json", "reference-usage.json", "references/references.json", "categories/assessment-categories.json"}
COMPANION = [
    rf"publication_reports/{ID}/{ID}\.md",
    rf"attachments/{ID}/{ID}-v[0-9]+(\.[0-9]+)*\.(pdf|png|jpg|jpeg|webp|txt|md|csv|docx|xlsx|pptx)",
]
ALLOWED_STATUS = {"content": "AMD", "derived": "AM", "companion": "AMD"}


def kind_of(path: str):
    if any(re.fullmatch(p, path) for p in CONTENT):
        return "content"
    if path in DERIVED:
        return "derived"
    if any(re.fullmatch(p, path) for p in COMPANION):
        return "companion"
    return None


def refusals(raw_diff: str) -> list[str]:
    """raw_diff is `git diff --raw --no-renames -z` output."""
    parts = raw_diff.split("\0")
    out = []
    i = 0
    while i + 1 < len(parts) and parts[i].startswith(":"):
        meta, path = parts[i].split(), parts[i + 1]
        i += 2
        old_mode, new_mode, status = meta[0][1:], meta[1], meta[4][0]
        kind = kind_of(path)
        if kind is None:
            out.append(f"{path} ({status}): not on the publication allowlist")
        elif status not in ALLOWED_STATUS[kind]:
            out.append(f"{path} ({status}): change type not allowed for {kind} files")
        elif {old_mode, new_mode} & {"120000", "160000"}:
            out.append(f"{path} ({status}): symlinks and submodules are refused")
    return out


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: check_publication_paths.py BASE_SHA HEAD_SHA", file=sys.stderr)
        return 2
    base, head = sys.argv[1:]
    merge_base = subprocess.run(["git", "merge-base", base, head], capture_output=True, text=True, check=True).stdout.strip()
    raw = subprocess.run(
        ["git", "diff", "--raw", "--no-renames", "-z", f"{merge_base}...{head}"], capture_output=True, text=True, check=True
    ).stdout
    bad = refusals(raw)
    for line in bad:
        print(f"REFUSED: {line}")
    if bad:
        return 1
    print("Publication path check passed: every changed path is on the allowlist.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
