#!/usr/bin/env python3
"""Run the shared contract fixtures (tool/contract-fixtures/*.json) against CDA's validators.
Run: python -I -B tool/test_contract_fixtures.py
Exit 0 when every case matches its expected verdict (DECISION-PENDING cases match their pinned CDA verdict)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate_content as v

FIXTURES = Path(__file__).resolve().parent / "contract-fixtures"


def run_check(check: str, inp: dict) -> bool:
    """Return True when CDA accepts the input."""
    errors: list[str] = []
    if check == "result-bands":
        v.validate_result_bands(inp, "fixture", errors)
    elif check == "notice-gates":
        known = {kind: {i: {} for i in ids} for kind, ids in inp["known"].items()}
        v.validate_notice_gates(inp["notice"], "fixture", known, errors)
    elif check == "date-time":
        return v.parse_rfc3339(inp["value"]) is not None
    elif check == "calendar-date":
        return v.is_calendar_date(inp["value"])
    else:
        raise SystemExit(f"unknown check: {check}")
    return not errors


def main() -> int:
    seen: set[str] = set()
    failures: list[str] = []
    pending: list[str] = []
    total = 0
    for path in sorted(FIXTURES.glob("*.json")):
        family = json.loads(path.read_text(encoding="utf-8"))
        for case in family["cases"]:
            total += 1
            cid = case["id"]
            if cid in seen:
                failures.append(f"{cid}: duplicate id")
                continue
            seen.add(cid)
            verdict = "accept" if run_check(case["check"], case["input"]) else "reject"
            if case["expect"] == "DECISION-PENDING":
                pending.append(f"{cid} ({case.get('decision', '?')})")
                want = case["pinned"]["cda"]
            else:
                want = case["expect"]
            want = case.get("divergence", {}).get("cda", want)  # known, pinned CDA gap (none today)
            if verdict != want:
                failures.append(f"{cid}: CDA {verdict}, expected {want}")
    for line in failures:
        print("FAIL", line)
    for line in pending:
        print("OPEN", line)
    print(f"{total} cases, {len(failures)} failed, {len(pending)} open")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
