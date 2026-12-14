import json
import unittest

from font_origin import identify
from license_audit import ROOT, LOCK


class OriginTests(unittest.TestCase):
    def setUp(self):
        self.lock = json.loads((ROOT / LOCK).read_bytes())
        name = "quote-classic.pdf"
        self.report = {
            "outcome": "complete", "exit_code": 0,
            "pdf_sha256": self.lock["files"]["verification/fixtures/" + name],
            "fonts": [{"sha256": self.lock["embeddedPrograms"][name]}],
        }

    def test_both_hashes_required(self):
        result = identify(self.report, self.lock)
        self.assertEqual(result["sourceSha256"], self.lock["quote"]["font"]["sha256"])
        self.assertEqual(result["status"], "matched_fixture")
        self.report["fonts"].append({"sha256": "0" * 64})
        self.assertEqual(identify(self.report, self.lock)["status"], "inconclusive")

    def test_same_subset_does_not_prove_origin(self):
        self.report["pdf_sha256"] = "0" * 64
        self.assertEqual(identify(self.report, self.lock)["status"], "unknown")

    def test_partial_inventory_never_matches(self):
        self.report.update(exit_code=2, outcome="inconclusive", message="blocked")
        self.assertEqual(identify(self.report, self.lock)["status"], "inconclusive")


if __name__ == "__main__":
    unittest.main()
