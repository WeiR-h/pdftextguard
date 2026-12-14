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
    "encrypted.pdf", "quote-encrypted.pdf", "inherited-cmap.pdf",
    "invalid-rotate.pdf", "invalid-unit.pdf", "marked-actualtext.pdf",
    "nested-form-missing-resource.pdf", "recursive-form.pdf",
    "pdfbox-hybrid-control.pdf", "pdfbox-incremental-control.pdf", "pdfbox-size-control.pdf",
    "qpdf-xref-columns-control.pdf", "qpdf-xref-length-control.pdf", "qpdf-xref-row-control.pdf",
}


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
    if matches != 40 or blocked.keys() != BLOCKED:
        raise ValueError(f"Unexpected coverage: {matches} matched, blocked: {sorted(blocked)}")
    return {"toolVersion": version, "matched": matches, "inconclusive": blocked}


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
