#!/usr/bin/env python3
"""The "Recovery records" workflow step refuses only the reserved record paths, not every name containing "recover"."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# In CI this tool/ is the base branch's, laid over a PR head that may be behind main, so read the base's workflow.
TRUSTED = ROOT.parent / "trusted"
WORKFLOW = (TRUSTED if TRUSTED.is_dir() else ROOT) / ".github" / "workflows" / "validate-clinical-content.yml"


class RecoveryRecordPaths(unittest.TestCase):
    def setUp(self):
        found = re.search(r"git ls-files \| grep -iE '([^']+)'; then", WORKFLOW.read_text(encoding="utf-8"))
        self.assertIsNotNone(found, "recovery step not found")
        self.pattern = re.compile(found[1], re.IGNORECASE)

    def test_record_paths_refused(self):
        for path in ["recovery/approval.json", "Recovery/x.txt", "recovery-records.json", "recovery_records/a.json",
                     "emergency-recovery-records.json", '"recovery/\\303\\251.json"']:
            self.assertTrue(self.pattern.search(path), path)

    def test_other_names_allowed(self):
        for path in ["procedures/recovery-position.json", "guidelines/post-exercise-recovery.json",
                     "assessments/recovery.json", "attachments/uncategorised/recovery-position-v0.0.1.pdf",
                     "publication_reports/procedure/recovery-position.md", "tool/test_q674_recovery_records.py"]:
            self.assertIsNone(self.pattern.search(path), path)


if __name__ == "__main__":
    unittest.main()
