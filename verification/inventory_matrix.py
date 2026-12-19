"""Replay the supported-draw inventory, including all negative controls."""
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from license_audit import LOCK, snapshot
from font_origin import identify

BLOCKED = {
    "encrypted.pdf": "encrypted PDF",
    "quote-encrypted.pdf": "encrypted PDF",
    "inherited-cmap.pdf": "document scan incomplete",
    "invalid-rotate.pdf": "page Rotate must be an integer multiple of 90 (found 45)",
    "invalid-unit.pdf": "UserUnit must be positive",
    "marked-actualtext.pdf": "marked-content ActualText can override font mappings",
    "nested-form-missing-resource.pdf": "missing /Font in PDF dictionary",
    "recursive-form.pdf": "recursive Form XObject invocation",
    "pdfbox-hybrid-control.pdf": "incremental PDF or hybrid cross-reference data",
    "pdfbox-incremental-control.pdf": "incremental PDF or hybrid cross-reference data",
    "pdfbox-size-control.pdf": "PDF exceeds the object count limit",
    "qpdf-xref-columns-control.pdf": "cross-reference predictor columns differ from the entry width",
    "qpdf-xref-length-control.pdf": "cross-reference predictor row length differs from its index",
    "qpdf-xref-row-control.pdf": "cross-reference predictor row does not use PNG Up",
}


def check_matrix(result, version):
    if result.get("toolVersion") != version or result.get("matched") != 40:
        raise ValueError("Wrong inventory version or matched count")
    actual = result.get("inconclusive", {})
    if actual != BLOCKED:
        changed = sorted(k for k in actual.keys() | BLOCKED.keys() if actual.get(k) != BLOCKED.get(k))
        raise ValueError(f"Unexpected inventory reasons: {changed}")


def verify():
    assets, _ = snapshot(ROOT)
    lock = json.loads(assets[LOCK])
    version = re.search(r'^version = "([^"]+)"', (ROOT / "moon.mod").read_text(), re.M)[1]
    cli = ROOT / f"dist/pdftextguard-v{version}.cjs"
    blocked = {}
    matches = 0
    for name, digest in sorted(lock["files"].items()):
        if not name.endswith(".pdf"):
            continue
        result = subprocess.run(["node", cli, "pdf-fonts", ROOT / name], capture_output=True, timeout=60)
        report = json.loads(result.stdout)
        if (report["tool_version"] != version or report["pdf_sha256"] != digest
                or result.returncode != report["exit_code"]):
            raise ValueError(f"Unexpected input, version or exit status: {name}")
        origin = identify(report, lock)
        if result.returncode == 2 and origin["status"] == "inconclusive":
            blocked[Path(name).name] = origin["reason"]
        elif (result.returncode == 0 and origin["status"] == "matched_fixture"
              and origin["fixture"] == Path(name).name):
            matches += 1
        else:
            raise ValueError(f"Unverified inventory: {name}")
    result = {"toolVersion": version, "matched": matches, "inconclusive": blocked}
    check_matrix(result, version)
    return result


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
