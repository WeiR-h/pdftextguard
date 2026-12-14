"""Reassemble real PDFKit/PDFBox exports in memory. No new font is bundled."""
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from pypdf import PdfReader, PdfWriter
from pypdf.generic import NameObject
import pypdfium2 as pdfium


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "verification/fixtures"
VERSION = re.search(r'^version = "([^"]+)"', (ROOT / "moon.mod").read_text(), re.M)[1]
CLI = ROOT / f"dist/pdftextguard-v{VERSION}.cjs"


def run(status, *args):
    result = subprocess.run(["node", CLI, *args], capture_output=True, timeout=45)
    report = json.loads(result.stdout)
    assert report["tool_version"] == VERSION
    assert result.returncode == status == report["exit_code"], (args, report)
    return report


def combine(target, first, quote, mutation=None):
    writer = PdfWriter()
    for name in (first, quote):
        writer.append(PdfReader(FIXTURES / (name + ".pdf")), import_outline=False)
    fonts = writer.pages[1]["/Resources"]["/Font"]
    if mutation == "missing":
        descendant = fonts["/F1"]["/DescendantFonts"][0].get_object()
        del descendant["/FontDescriptor"]["/FontFile2"]
    if mutation == "unused":
        fonts[NameObject("/Unused")] = writer.pages[0]["/Resources"]["/Font"].raw_get("/F2")
    writer.write(target)
    return target


def render(path):
    pdf = pdfium.PdfDocument(path)
    try:
        result = []
        for i in range(len(pdf)):
            page = pdf[i]
            bitmap = page.render(scale=1)
            text = page.get_textpage()
            result.append((sha256(bytes(bitmap.buffer)).hexdigest(), text.get_text_bounded()))
            text.close()
            bitmap.close()
            page.close()
        return result
    finally:
        pdf.close()


def verify():
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        original, old = "pdfkit-0.18.0-300", "pdfkit-0.17.2-300"
        classic, wrong = "quote-classic", "quote-wrong-unicode"
        base = combine(folder / "base.pdf", original, classic)
        clean = combine(folder / "clean.pdf", "subset-reordered", "quote-compressed")
        changed = combine(folder / "changed.pdf", "subset-reordered", wrong)
        legacy = combine(folder / "legacy.pdf", old, classic)
        double = combine(folder / "double.pdf", old, wrong)
        unused = combine(folder / "unused.pdf", original, classic, "unused")
        missing = combine(folder / "missing.pdf", original, classic, "missing")
        expected = render(base)
        assert len(expected) == 3 and expected == render(clean) == render(unused)
        after = render(changed)
        assert [x[0] for x in expected] == [x[0] for x in after]
        assert expected[:2] == after[:2] and "合计" in expected[2][1] and "台计" in after[2][1]
        assert "台计" in PdfReader(changed).pages[2].extract_text()
        for name in (base, clean, unused, changed):
            report = run(0, "pdf-fonts", name)
            assert report["page_count"] == 3
            assert [(f["pages"], f["draws"]) for f in report["fonts"]] == [([1], 300), ([2, 3], 224)]
            assert report["fonts"][0]["distinct_gids"] == 300
            pdf = PdfReader(name)
            for font in report["fonts"]:
                data = pdf.get_object(font["font_file_object"]["number"]).get_data()
                assert sha256(data).hexdigest() == font["sha256"]
        partial = run(2, "pdf-fonts", missing)
        assert partial["outcome"] == "inconclusive" and len(partial["fonts"]) == 1
        assert partial["fonts"][0]["pages"] == [1]
        for name in (clean, unused):
            assert run(0, "check", base, name, "--json")["compared_glyphs"] == 524
        for name, expected_issues in [
            (changed, [(3, "mapping_changed")]),
            (legacy, [(1, "cmap_syntax")]),
            (double, [(1, "cmap_syntax"), (3, "mapping_changed")]),
        ]:
            report = run(1, "check", base, name, "--json")
            assert sorted((issue["page"], issue["code"]) for issue in report["diagnostics"]) == expected_issues
        print("PASS: 7 mixed exports, 524 draws, 2 font programs, 3 pages and independent pixels/text.")


if __name__ == "__main__":
    verify()
