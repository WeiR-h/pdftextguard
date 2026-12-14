"""Independent check of every reviewed FontFile2 program in the fixture set."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from license_audit import LOCK, snapshot


def verify():
    assets, audit = snapshot(ROOT)
    lock = json.loads(assets[LOCK])
    observed = set()
    for name, expected in lock["embeddedPrograms"].items():
        pdf = PdfReader(ROOT / "verification/fixtures" / name)
        references = set(pdf.xref.get(0, {})) | set(pdf.xref_objStm)
        programs = set()
        for number in references - {0}:
            obj = pdf.get_object(number)
            if hasattr(obj, "keys") and "/FontFile2" in obj:
                payload = obj["/FontFile2"].get_data()
                programs.add(sha256(payload).hexdigest())
        if programs != {expected}:
            raise ValueError(f"Unexpected decoded FontFile2 in {name}: {programs}")
        observed.update(programs)
    count = len(lock["embeddedPrograms"])
    if count != 50 or len(observed) != 6 or audit["pdfFixtures"] != 54:
        raise ValueError("Unexpected PDF fixture coverage")
    print(f"PASS: {count} PDF files, {len(observed)} distinct FontFile2 hashes, 4 excluded controls.")
    return {"verifiedPdfs": count, "programs": sorted(observed),
            "excludedControls": sorted(set(lock["liberation"]["fixtures"] + lock["quote"]["fixtures"])
                                       - lock["embeddedPrograms"].keys())}


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
