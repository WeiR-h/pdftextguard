"""Trace an inventory to the reviewed fixture set, never by a font name alone."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

from license_audit import ROOT, LOCK, snapshot


def identify(report, lock):
    if report["outcome"] != "complete" or report["exit_code"] != 0:
        return {"status": "inconclusive", "reason": report["message"]}
    prefix = "verification/fixtures/"
    programs = sorted({font["sha256"] for font in report["fonts"]})
    for group in ("liberation", "quote"):
        item = lock[group]
        for name in item["fixtures"]:
            if lock["files"][prefix + name] != report["pdf_sha256"]:
                continue
            expected = lock["embeddedPrograms"].get(name)
            if not expected or programs != [expected]:
                return {"status": "inconclusive", "reason": "unverified embedded program"}
            source = item["font"]
            full_hash = lock["files"][source] if group == "liberation" else source["sha256"]
            return {
                "status": "matched_fixture", "fixture": name,
                "sourceSha256": full_hash, "licenseFile": item["licenseFile"],
                "licenseSha256": lock["files"][item["licenseFile"]],
                "sourceVersion": item["nameVersion"] if group == "liberation" else source["version"],
            }
    return {"status": "unknown", "reason": "PDF is outside the reviewed fixture set"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    args = parser.parse_args()
    assets, _ = snapshot(ROOT)
    version = next(line.split('"')[1] for line in (ROOT / "moon.mod").read_text().splitlines()
                   if line.startswith("version = "))
    cmd = ["node", ROOT / f"dist/pdftextguard-v{version}.cjs", "pdf-fonts", args.pdf]
    result = subprocess.run(cmd, capture_output=True, encoding="utf-8", check=False)
    report = json.loads(result.stdout)
    if result.returncode != report["exit_code"] or report["tool_version"] != version:
        raise ValueError("Unexpected inventory result")
    origin = identify(report, json.loads(assets[LOCK]))
    print(json.dumps({"inventory": report, "origin": origin}, indent=2))
    return 0 if origin["status"] == "matched_fixture" else 2


if __name__ == "__main__":
    sys.exit(main())
