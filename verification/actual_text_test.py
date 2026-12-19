"""Exercise ActualText matching, uncertainty and diagnostic provenance."""
from pathlib import Path
from tempfile import TemporaryDirectory
from pypdf import PdfReader, PdfWriter
from pypdf.generic import ArrayObject, NameObject, DecodedStreamObject

from page_results_test import FIXED, FIXTURES, check


def stream(writer, data):
    obj = DecodedStreamObject()
    obj.set_data(data)
    return writer._add_object(obj)


def rewrite(target, source, transform, extra=None, double=False):
    writer = PdfWriter()
    page = writer.add_page(PdfReader(source).pages[0])
    data = transform(page.get_contents().get_data())
    if isinstance(data, tuple):
        contents = ArrayObject([stream(writer, x) for x in data])
    else:
        contents = stream(writer, data)
    page[NameObject("/Contents")] = contents
    if double:
        font = page["/Resources"]["/Font"]["/F2"]
        cmap = font["/ToUnicode"].get_data()
        assert cmap.count(b"<0036>") == 1
        font[NameObject("/ToUnicode")] = stream(writer, cmap.replace(b"<0036>", b"<0039>"))
    if extra:
        writer.add_page(PdfReader(extra).pages[0])
    writer.write(target)
    return target


def verify():
    # This part also runs in the offline source job without a Node dependency install.
    with TemporaryDirectory() as work:
        folder = Path(work)
        src = FIXTURES / FIXED

        def wrap(data, value, nested=False, split=False):
            end = data.index(b"] TJ") + 4
            start = data.rindex(b"[", 0, end)
            prefix = data[:start] + b"/Span << /ActualText " + value + b" >> BDC\n"
            body = data[start:end] + b"\nEMC\n" + data[end:]
            if split:
                return prefix, body
            if nested:
                return prefix + b"/Span BMC\n" + data[start:end] + b"\nEMC\nEMC\n" + data[end:]
            return prefix + body

        base = rewrite(folder/"base.pdf", src, lambda d: wrap(d, b"(A)"))
        same = rewrite(folder/"same.pdf", src, lambda d: wrap(d, b"<FEFF0041>"))
        changed = rewrite(folder/"changed.pdf", src, lambda d: wrap(d, b"<FEFFD83DDE00>"))
        assert check(base, same)["exit_code"] == 0
        report = check(base, changed, "--align-by-position")
        assert report["exit_code"] == 1 and report["mismatched_occurrences"] == 1
        issue = report["diagnostics"][0]
        assert issue["code"] == "actual_text_changed"
        for side, pdf, label, token in [("baseline", base, "U+0041", b"(A)"),
                                        ("candidate", changed, "U+1F600", b"<FEFFD83DDE00>")]:
            data = PdfReader(pdf).pages[0].get_contents().get_data()
            value = issue[side]["actual_text"]
            assert value["unicode"] == [label], value
            assert data[value["decoded_offset"]:value["decoded_end"]] == token
        for value, options in [(b"(A)", {"nested": True}), (b"(A)", {"split": True}),
                               (b"<FEFFD800>", {}), (b"<FF>", {}), (b"()", {}),
                               (b"(A) /ActualText (B)", {})]:
            bad = rewrite(folder/"bad.pdf", src, lambda d: wrap(d, value, **options))
            assert check(bad, bad)["exit_code"] == 2
        assert check(base, src)["exit_code"] == check(src, base)["exit_code"] == 2
        left = rewrite(folder/"left.pdf", base, lambda d: d, src)
        right = rewrite(folder/"right.pdf", changed, lambda d: d, FIXTURES/"marked-actualtext.pdf")
        mixed = check(left, right)
        assert mixed["exit_code"] == 2
        assert [p["outcome"] for p in mixed["page_results"]] == ["regression", "inconclusive"]
        assert any(i["code"] == "actual_text_changed" for i in mixed["diagnostics"])
        print("PASS: inline ActualText, byte offsets, UTF-16, unpaired and mixed pages.")


def verify_invoice(files):
    base = files["baseline"]
    with TemporaryDirectory() as work:
        folder = Path(work)
        md = folder / "invoice.md"
        changed = check(base, files["changed"], "--markdown-report", md)
        assert changed["exit_code"] == 1 and changed["compared_glyphs"] == 8
        assert changed["diagnostics"][0]["code"] == "actual_text_changed"
        assert "ActualText" in md.read_text(encoding="utf8") and "U+0038" in md.read_text(encoding="utf8")
        assert check(base, files["same"])["exit_code"] == 0
        assert check(base, files["unmarked"])["exit_code"] == 2
        both = rewrite(folder/"both.pdf", files["changed"], lambda d: d, double=True)
        result = check(base, both)
        assert result["exit_code"] == 1 and result["mismatched_occurrences"] == 1
        assert {i["code"] for i in result["diagnostics"]} == {"actual_text_changed", "mapping_changed"}
        return {"same": 0, "changed": 1, "unmarked": 2, "twoCausesOneOccurrence": 1,
                "diagnostic": changed["diagnostics"][0]}


if __name__ == "__main__":
    verify()
