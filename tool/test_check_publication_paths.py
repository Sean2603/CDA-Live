import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_publication_paths import refusals


def raw(status, path, mode="100644"):
    return f":{mode} {mode} 1111111 2222222 {status}\0{path}\0"


class PathAllowlist(unittest.TestCase):
    def test_allowed(self):
        for s, p in [("M", "assessments/centor.json"), ("A", "prescribing/primary-care/x.json"), ("D", "guidelines/a.json"),
                     ("M", "manifest.json"), ("A", "manifest.signed.json"), ("M", "manifest.signed.json"),
                     ("A", "publication_reports/scoring-tool/a.md"),
                     ("A", "attachments/uncategorised/a-v0.0.1.pdf")]:
            self.assertEqual(refusals(raw(s, p)), [], p)

    def test_refused(self):
        for s, p in [("M", "tool/validate_content.py"), ("M", ".github/workflows/x.yml"), ("M", "schema/a.json"),
                     ("M", "clinical_notices/clinical-notices.json"), ("M", "app_config/feature-availability.json"),
                     ("D", "manifest.json"), ("D", "manifest.signed.json"), ("A", "assessments/Upper.json"), ("A", "assessments/../x.json"),
                     ("A", "assessments/a.json\n"), ("A", "README.md"), ("A", "recovery/approval.json")]:
            self.assertEqual(len(refusals(raw(s, p))), 1, p)

    def test_symlink_refused(self):
        self.assertEqual(len(refusals(raw("A", "assessments/a.json", "120000"))), 1)


if __name__ == "__main__":
    unittest.main()
