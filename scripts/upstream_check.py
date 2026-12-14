"""Compare reviewed local materials against the exact upstream releases."""
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
import tarfile
from urllib.request import Request, urlopen

from license_audit import ROOT, LOCK, digest, snapshot


def download(pair):
    name, url = pair
    with urlopen(Request(url, headers={"User-Agent": "PDFTextGuard-audit"}), timeout=90) as response:
        limit = 48 * 1024 * 1024
        data = response.read(limit + 1)
        if len(data) > limit:
            raise ValueError(f"Oversized upstream download: {name}")
        return name, data


def verify_upstreams(assets, upstream):
    lock = json.loads(assets[LOCK])
    active = lock["liberation"]
    legacy = lock["legacyLiberation"]
    quote = lock["quote"]
    expected = {
        "ttfArchive": active["binaryArchiveSha256"],
        "historicalFont": legacy["fontSha256"],
        "historicalSource": digest(assets[legacy["sourceArchive"]]),
        "historicalLicense": digest(assets[legacy["combinedLicense"]]),
        "wenkaiFont": quote["font"]["sha256"],
        "wenkaiLicense": digest(assets[quote["licenseFile"]]),
    }
    for name, fingerprint in expected.items():
        if digest(upstream[name]) != fingerprint:
            raise ValueError(f"Upstream hash mismatch: {name}")
    with tarfile.open(fileobj=BytesIO(upstream["ttfArchive"]), mode="r:gz") as archive:
        for member, name in (
            ("LiberationSans-Regular.ttf", active["font"]),
            ("LICENSE", active["licenseFile"]),
            ("AUTHORS", "verification/assets/AUTHORS_LIBERATION"),
        ):
            source = archive.extractfile("liberation-fonts-ttf-2.1.5/" + member)
            if source is None or source.read() != assets[name]:
                raise ValueError(f"Distributed bytes differ from upstream: {member}")
    return expected


def main():
    assets, audit = snapshot(ROOT)
    urls = {
        "ttfArchive": "https://github.com/liberationfonts/liberation-fonts/files/7261482/liberation-fonts-ttf-2.1.5.tar.gz",
        "historicalFont": "https://raw.githubusercontent.com/mozilla/pdf.js/4315a4be3168373e6c674fbf6723a20c50994f80/external/standard_fonts/LiberationSans-Regular.ttf",
        "historicalSource": "https://archive.debian.org/debian/pool/main/f/fonts-liberation/fonts-liberation_1.07.4.orig.tar.gz",
        "historicalLicense": "https://raw.githubusercontent.com/mozilla/pdf.js/4315a4be3168373e6c674fbf6723a20c50994f80/external/standard_fonts/LICENSE_LIBERATION",
        "wenkaiFont": "https://github.com/lxgw/LxgwWenKai/releases/download/v1.510/LXGWWenKai-Regular.ttf",
        "wenkaiLicense": "https://raw.githubusercontent.com/lxgw/LxgwWenKai/v1.510/OFL.txt",
    }
    with ThreadPoolExecutor(max_workers=3) as pool:
        sources = dict(pool.map(download, urls.items()))
    verified = verify_upstreams(assets, sources)
    print(json.dumps({"lockSha256": audit["lockSha256"], "verified": verified, "urls": urls}, indent=2))


if __name__ == "__main__":
    main()
