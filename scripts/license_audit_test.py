"""Regression tests for the November font-license distribution failure."""

from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from license_audit import ROOT, LOCK, audit_archive, snapshot, verify_contents


class LicenseAuditTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assets, cls.report = snapshot(ROOT)

    def verify(self, updates=None, missing=None):
        files = dict(self.assets)
        files.update(updates or {})
        if missing:
            del files[missing]
        return verify_contents(files, files.__getitem__)

    def test_current_reviewed_inventory(self):
        self.assertEqual(self.verify()[1], self.report)

    def test_missing_historical_font_exception(self):
        with self.assertRaisesRegex(ValueError, "Missing locked asset"):
            self.verify(missing="verification/assets/legacy-liberation/License.txt")

    def test_same_name_wrong_license(self):
        with self.assertRaisesRegex(ValueError, "Locked asset hash mismatch"):
            self.verify({
                "verification/assets/LICENSE_LIBERATION":
                    self.assets["verification/assets/legacy-liberation/LICENSE_LIBERATION"],
            })

    def test_extra_font(self):
        with self.assertRaisesRegex(ValueError, "Unreviewed asset"):
            self.verify({"another/LiberationSans.ttf": b"unexpected"})

    def test_modified_pdf(self):
        with self.assertRaisesRegex(ValueError, "Locked asset hash mismatch"):
            self.verify({"verification/fixtures/subset-reordered.pdf": b"changed"})

    def test_git_checkout_preserves_locked_bytes(self):
        if not (ROOT / ".git").exists():
            self.skipTest("release archives have no Git checkout")
        values = subprocess.check_output(
            ["git", "check-attr", "-z", "text", "--", *sorted(self.assets)], cwd=ROOT
        ).split(b"\x00")
        self.assertEqual(len(values), 3 * len(self.assets) + 1)
        for path, attribute, value in zip(values[0::3], values[1::3], values[2::3]):
            self.assertEqual(attribute, b"text")
            self.assertEqual(value, b"unset", path.decode("utf-8"))

    def test_renamed_binary_is_rejected(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "candidate.zip"
            for content in (self.assets["verification/assets/LiberationSans-Regular.ttf"],
                            self.assets["verification/fixtures/quote-classic.pdf"]):
                with ZipFile(path, "w") as bundle:
                    bundle.writestr("sample.dat", content)
                with self.assertRaisesRegex(ValueError, "Unreviewed font or PDF signature"):
                    audit_archive(path, self.assets[LOCK])

    def test_ambiguous_paths_are_rejected(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "candidate.zip"
            for alias in ("license", "./LICENSE"):
                with ZipFile(path, "w") as bundle:
                    bundle.writestr("LICENSE", self.assets["LICENSE"])
                    bundle.writestr(alias, b"unreviewed")
                with self.assertRaisesRegex(ValueError, "Ambiguous archive member"):
                    audit_archive(path, self.assets[LOCK])

    def test_empty_or_partial_distribution(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "package.zip"
            with ZipFile(path, "w"):
                pass
            with self.assertRaisesRegex(ValueError, "Empty distribution"):
                audit_archive(path, self.assets[LOCK])
            with ZipFile(path, "w") as archive:
                archive.writestr("README.md", "Incomplete archive")
            with self.assertRaisesRegex(ValueError, "Missing license inventory"):
                audit_archive(path, self.assets[LOCK])

    def test_missing_historical_gpl_and_quote_license(self):
        for name in ("verification/assets/legacy-liberation/COPYING", "verification/assets/OFL-LXGW-WenKai.txt"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "Missing locked asset"):
                self.verify(missing=name)

    def test_missing_core_notice(self):
        with self.assertRaisesRegex(ValueError, "Missing locked asset"):
            self.verify(missing="LICENSE-MOONBIT-CORE-NOTICE")

    def test_archive_mismatch_is_rejected(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "candidate.zip"
            prefix = "PDFTextGuard-test/"
            with ZipFile(path, "w") as bundle:
                for name, content in self.assets.items():
                    bundle.writestr(prefix + name, content)
            self.assertEqual(audit_archive(path, self.assets[LOCK], prefix), self.report)
            with self.assertRaisesRegex(ValueError, "Archive license lock differs"):
                audit_archive(path, self.assets[LOCK] + b" ", prefix)


if __name__ == "__main__":
    unittest.main()
