"""Install a published demonstration ZIP after checking its SHA-256."""

import argparse
import hashlib
from pathlib import Path, PurePosixPath
import re
import sys
from urllib.request import urlopen
from zipfile import ZipFile


VERSION = r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}"


def manifest_version(manifest):
    version = re.search(rf'^version = "({VERSION})"\r?$', manifest, re.M)
    if version is None:
        raise ValueError("Expected a stable module version in moon.mod")
    return version[1]


def fetch(tag, destination):
    if not re.fullmatch(rf"v{VERSION}", tag):
        raise ValueError("Expected a stable vMAJOR.MINOR.PATCH release tag")
    prefix = f"PDFTextGuard-{tag}"
    filename = f"{prefix}.zip"
    url = f"https://github.com/WeiR-h/pdftextguard/releases/download/{tag}"
    destination.mkdir(parents=True, exist_ok=False)
    archive = destination / filename
    with urlopen(f"{url}/SHA256SUMS", timeout=30) as response:
        rows = [line.split() for line in response.read(4096).decode("ascii").splitlines()]
    (expected,) = [row[0] for row in rows if len(row) == 2 and row[1] == filename]
    with urlopen(f"{url}/{filename}", timeout=90) as response:
        data = response.read(16 * 1024 * 1024 + 1)
    if len(data) > 16 * 1024 * 1024 or hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("Published ZIP does not match SHA256SUMS")
    archive.write_bytes(data)
    with ZipFile(archive) as package:
        if sum(info.file_size for info in package.infolist()) > 64 * 1024 * 1024:
            raise ValueError("Expanded release ZIP exceeds the size limit")
        members = package.namelist()
        for name in members:
            path = PurePosixPath(name)
            if (not path.parts or path.parts[0] != prefix or ".." in path.parts
                    or "\\" in name or ":" in name):
                raise ValueError("Unexpected ZIP path")
        version = manifest_version(package.read(f"{prefix}/moon.mod").decode("utf-8"))
        if tag != f"v{version}":
            raise ValueError("Packaged module version does not match the release tag")
        # Use the checked-out version's reviewed lock for its own distribution.
        root = Path(__file__).resolve().parents[1]
        lock = root / "verification/assets/license-lock.json"
        if lock.is_file() and manifest_version((root / "moon.mod").read_text(encoding="utf-8")) == version:
            sys.path.insert(0, str(root / "scripts"))
            from license_audit import audit_archive
            audit = audit_archive(archive, lock.read_bytes(), prefix + "/")
            print(f"PASS: {audit['lockedFiles']} locked distribution files, {audit['pdfFixtures']} PDF fixtures.")
        package.extractall(destination)
    print(expected + "  " + filename)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("tag")
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    fetch(args.tag, args.destination)
