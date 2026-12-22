#!/usr/bin/env python3
"""Self-test: manifest entries carry a content file's updatedOn and changeSummary, and never a bad date."""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sync_manifest as sm

SOURCE = sm.ROOT / "prescribing" / "primary-care" / "primary-care-sore-throat-acute.json"
SCHEMA = sm.ROOT / "schema" / "prescribing-schema.json"
REAL = json.loads(SOURCE.read_text(encoding="utf-8"))


def entry(changes: dict, previous: dict | None = None) -> dict:
    document = {**REAL, **changes}
    with tempfile.TemporaryDirectory(dir=tmp_root) as tmp:
        directory = Path(tmp)
        (directory / SOURCE.name).write_text(json.dumps(document), encoding="utf-8")
        return sm.build_entries(directory, schema, "version", {document["id"]: previous or {}})[0]


with tempfile.TemporaryDirectory() as tmp_root:
    sm.ROOT = Path(tmp_root)
    schema = sm.ROOT / "schema.json"
    schema.write_bytes(SCHEMA.read_bytes())

    stale = {"updatedOn": "2000-01-01", "changeSummary": "stale"}
    got = entry({}, stale)
    assert (got.get("updatedOn"), got.get("changeSummary")) == (REAL["updatedOn"], REAL["changeSummary"]), got

    got = entry({"updatedOn": None, "changeSummary": "  "}, stale)
    assert "updatedOn" not in got and "changeSummary" not in got, got

    for bad in ("", "2026-02-30", "20261206", "2026-12-06T00:00:00Z", "06/12/2026", 20261206):
        try:
            entry({"updatedOn": bad})
        except SystemExit:
            continue
        raise AssertionError(f"accepted updatedOn {bad!r}")

print("Q-420 manifest update fields: ok")
