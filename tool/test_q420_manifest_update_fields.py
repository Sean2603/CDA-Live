#!/usr/bin/env python3
"""Self-test: manifest entries carry a content file's updatedOn and changeSummary, and never a bad date."""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sync_manifest as sm

SCHEMA = sm.ROOT / "schema" / "prescribing-schema.json"
# Inline, so withdrawing or editing published content cannot break this test.
FIXTURE = {"id": "q420-fixture", "title": "Fixture", "version": "0.0.1",
           "updatedOn": "2026-12-06", "changeSummary": "Fixture summary."}


def entry(changes: dict, previous: dict | None = None) -> dict:
    document = {**FIXTURE, **changes}
    with tempfile.TemporaryDirectory(dir=tmp_root) as tmp:
        directory = Path(tmp)
        (directory / "q420-fixture.json").write_text(json.dumps(document), encoding="utf-8")
        return sm.build_entries(directory, schema, "version", {document["id"]: previous or {}})[0]


with tempfile.TemporaryDirectory() as tmp_root:
    sm.ROOT = Path(tmp_root)
    schema = sm.ROOT / "schema.json"
    schema.write_bytes(SCHEMA.read_bytes())

    stale = {"updatedOn": "2000-01-01", "changeSummary": "stale"}
    got = entry({}, stale)
    assert (got.get("updatedOn"), got.get("changeSummary")) == (FIXTURE["updatedOn"], FIXTURE["changeSummary"]), got

    got = entry({"updatedOn": None, "changeSummary": "  "}, stale)
    assert "updatedOn" not in got and "changeSummary" not in got, got

    for bad in ("", "2026-02-30", "20261206", "2026-12-06T00:00:00Z", "06/12/2026", 20261206):
        try:
            entry({"updatedOn": bad})
        except SystemExit:
            continue
        raise AssertionError(f"accepted updatedOn {bad!r}")

print("Q-420 manifest update fields: ok")
