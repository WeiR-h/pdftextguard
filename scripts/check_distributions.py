"""Verify two actual distribution ZIPs against the reviewed checkout."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import re
from zipfile import ZipFile

from license_audit import ROOT, LOCK, audit_archive, snapshot


def inspect_release(github, mooncakes):
    assets, audit = snapshot(ROOT)
    version = re.search(r'^version = "([^"]+)"', (ROOT / "moon.mod").read_text(), re.M)[1]
    prefix = f"PDFTextGuard-v{version}/"
    proof = json.loads((ROOT / "verification/acceptance-results.json").read_bytes())
    if proof["toolVersion"] != version or proof["licenseAudit"] != audit:
        raise ValueError("Receipt disagrees with local module or license inventory")
    critical = {"moon.mod", "moon.pkg", "README.md", "THIRD_PARTY.md", "CHANGELOG.md",
                "scripts/mooncakes-lock.json", "scripts/license_audit.py", "scripts/font_origin.py",
                "verification/acceptance-results.json", "verification/cli-results.json",
                "verification/reference-results.json", "verification/batch-benchmark-results.json",
                "verification/benchmark-results.json"}
    critical.update(p.relative_to(ROOT).as_posix() for pattern in ("*.mbt", "*.mbti", "cmd/pdftextguard/*.mbt")
                    for p in ROOT.glob(pattern))
    from package_release import check_invoices, check_matrix
    check_invoices(proof["invoiceEvidence"])
    check_matrix(proof["inventoryMatrix"], version)
    critical.update(proof["batchSourceSha256"])
    for name, expected in proof["batchSourceSha256"].items():
        if sha256((ROOT / name).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Source differs from its acceptance record: {name}")
    hashes = {}
    # The portable ZIP adds only the runtime and its checksum to the module.
    shared = None
    runtime = {f"dist/pdftextguard-v{version}.cjs", "dist/SHA256SUMS"}
    for path, base, kind in [(github, prefix, "release"), (mooncakes, "", "mooncakes")]:
        if audit_archive(path, assets[LOCK], base) != audit:
            raise ValueError(f"Asset inventory mismatch in {kind}")
        with ZipFile(path) as package:
            if package.testzip() is not None:
                raise ValueError(f"Corrupt ZIP: {kind}")
            files = {n[len(base):] for n in package.namelist() if not n.endswith("/")}
            sources = files - runtime if base else files
            if not critical <= sources:
                raise ValueError(f"{kind} missing release files: {sorted(critical - sources)}")
            if shared is not None and shared != sources:
                raise ValueError(f"Distributions have different source inventories: {sorted(shared ^ sources)}")
            shared = sources
            for name in sorted(sources):
                if package.read(base + name) != (ROOT / name).read_bytes():
                    raise ValueError(f"{kind} differs from source: {name}")
            if base:
                if not runtime <= files:
                    raise ValueError("Missing portable CLI or checksum")
                executable = package.read(base + f"dist/pdftextguard-v{version}.cjs")
                if package.read(base + "dist/SHA256SUMS").decode("ascii").split() != [
                    proof["artifactSha256"], f"pdftextguard-v{version}.cjs"
                ]:
                    raise ValueError("Portable CLI checksum file disagrees with the release receipt")
                if sha256(executable).hexdigest() != proof["artifactSha256"]:
                    raise ValueError("Published CLI differs from the tested binary")
        hashes[kind] = sha256(path.read_bytes()).hexdigest()
    return {"version": version, "artifacts": hashes, "commonSourceFiles": len(shared),
            "licenses": audit, "cliSha256": proof["artifactSha256"]}


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("github_zip", type=Path)
    parser.add_argument("mooncakes_zip", type=Path)
    options = parser.parse_args()
    print(json.dumps(inspect_release(options.github_zip, options.mooncakes_zip), indent=2))
