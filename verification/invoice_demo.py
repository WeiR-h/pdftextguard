"""Cross-check one inline ActualText span with a real PDFKit export and two extractors."""
from contextlib import closing
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import os
import shutil
import subprocess
from tempfile import TemporaryDirectory

from pypdf import PdfReader
import pypdfium2 as pdfium

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
NAMES = ("baseline", "same", "changed", "unmarked")


def kit_package(directory):
    package = HERE / "pdfkit/package.json"
    if not (package.parent / "node_modules/pdfkit-good").is_dir():
        if os.environ.get("GITHUB_ACTIONS") != "true":
            raise RuntimeError("Install PDFKit with npm ci --ignore-scripts --prefix verification/pdfkit")
        # Only the isolated CI job may bootstrap dependencies automatically.
        deps = Path(directory) / "pdfkit"
        deps.mkdir()
        for name in ("package.json", "package-lock.json"):
            shutil.copyfile(HERE / "pdfkit" / name, deps / name)
        subprocess.run([shutil.which("npm"), "ci", "--ignore-scripts", "--no-audit", "--no-fund"],
                       cwd=deps, check=True, timeout=150, stdout=subprocess.DEVNULL)
        package = deps / "package.json"
    return package.resolve()


def generate(directory):
    folder = Path(directory) / "invoices"
    package = kit_package(directory)
    subprocess.run(["node", HERE / "invoices.cjs", folder, package], check=True, timeout=60)
    return {name: folder / (name + ".pdf") for name in NAMES}


def inspect(path):
    page = PdfReader(path, strict=True).pages[0]
    font = page["/Resources"]["/Font"]["/F2"]
    cmap = font["/ToUnicode"].get_data()
    program = font["/DescendantFonts"][0].get_object()["/FontDescriptor"]["/FontFile2"].get_data()
    marks = [str(args[1]["/ActualText"]) for args, op in page.get_contents().operations if op == b"BDC"]
    with closing(pdfium.PdfDocument(path)) as doc, closing(doc[0]) as pg:
        with closing(pg.render(scale=2)) as bitmap, closing(pg.get_textpage()) as text:
            return {
                "pdfSha256": sha256(path.read_bytes()).hexdigest(),
                "pixelsSha256": sha256(bytes(bitmap.buffer)).hexdigest(),
                "cmapSha256": sha256(cmap).hexdigest(),
                "subsetSha256": sha256(program).hexdigest(),
                "actualText": marks, "pdfium": text.get_text_bounded(), "pypdf": page.extract_text(),
            }


def verify():
    with TemporaryDirectory(prefix="pdftextguard-invoices-") as directory:
        files = generate(directory)
        rows = {name: inspect(path) for name, path in files.items()}
        for key in ("pixelsSha256", "cmapSha256", "subsetSha256"):
            if len({row[key] for row in rows.values()}) != 1:
                raise ValueError(f"Unexpected difference in {key}")
        if len({row["pdfSha256"] for row in rows.values()}) != len(rows):
            raise ValueError("Expected four distinct exports")
        for name, row in rows.items():
            expected = "8" if name == "changed" else "6"
            if (row["actualText"] != ([] if name == "unmarked" else [expected])
                    or row["pdfium"] != "INV-202" + expected or row["pypdf"] != "INV-2026"):
                raise ValueError(f"Unexpected extraction for {name}: {row}")
        from actual_text_test import verify_invoice
        return {"guard": verify_invoice(files), "pdfkit": "0.18.0", "pypdf": version("pypdf"), "pypdfium2": version("pypdfium2"),
                "exports": rows}


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
