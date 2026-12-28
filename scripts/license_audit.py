"""Verify the reviewed asset inventory in the source and actual release archives."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import tarfile
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
LOCK = "verification/assets/license-lock.json"
PREFIXES = ("verification/assets/", "verification/fixtures/")
FONT_SUFFIXES = {".ttf", ".otf", ".ttc", ".woff", ".woff2", ".otc", ".pfa", ".pfb"}
IGNORED = {".git", ".work", ".mooncakes", "_build", "node_modules", "__pycache__", "dist"}


def digest(data):
    return sha256(data).hexdigest()


def source_names(root):
    names = []
    for directory, folders, files in os.walk(root):
        folders[:] = [folder for folder in folders if folder not in IGNORED]
        names.extend((Path(directory) / name).relative_to(root).as_posix() for name in files)
    return names


def verify_contents(names, read, expected_lock=None):
    names = set(names)
    if not names:
        raise ValueError("Empty distribution. Package from a clean source directory outside ignored paths.")
    if LOCK not in names:
        raise ValueError(f"Missing license inventory: {LOCK}")
    lock_bytes = read(LOCK)
    if expected_lock is not None and lock_bytes != expected_lock:
        raise ValueError("Archive license lock differs from the reviewed source.")
    lock = json.loads(lock_bytes)
    if lock["schemaVersion"] != 1:
        raise ValueError("Unsupported license lock schema.")
    expected = lock["files"]
    relevant = {
        name for name in names
        if name.startswith(PREFIXES) or PurePosixPath(name).suffix.lower() in FONT_SUFFIXES | {".pdf"}
    }
    extras = relevant - expected.keys() - {LOCK}
    if extras:
        raise ValueError("Unreviewed asset(s): " + ", ".join(sorted(extras)))
    missing = expected.keys() - names
    if missing:
        raise ValueError("Missing locked asset(s): " + ", ".join(sorted(missing)))
    checked = {LOCK: lock_bytes}
    for name, value in sorted(expected.items()):
        content = read(name)
        if digest(content) != value:
            raise ValueError(f"Locked asset hash mismatch: {name}")
        checked[name] = content

    liberation = lock["liberation"]
    quote = lock["quote"]
    legacy = lock["legacyLiberation"]
    modern_hash = expected[liberation["font"]]
    if liberation["license"] != "OFL-1.1" or modern_hash == legacy["fontSha256"]:
        raise ValueError("The active Liberation font must be the reviewed OFL release.")
    if any(value == legacy["fontSha256"] for value in expected.values()):
        raise ValueError("The historical 1.07.4 standalone font must not be redistributed.")
    if b"SIL OPEN FONT LICENSE" not in checked[liberation["licenseFile"]]:
        raise ValueError("Missing Liberation Sans 2.x OFL text.")

    pdfs = {name for name in relevant if name.endswith(".pdf")}
    groups = [
        {"verification/fixtures/" + name for name in group["fixtures"]}
        for group in (liberation, quote)
    ]
    if groups[0] & groups[1] or groups[0] | groups[1] != pdfs:
        raise ValueError("Every distributed PDF must have exactly one reviewed font source.")
    for manifest in ("generator.json", "pdfbox.json"):
        if json.loads(checked["verification/fixtures/" + manifest])["fontSha256"] != modern_hash:
            raise ValueError(f"{manifest} refers to a different Liberation font.")
    quote_font = json.loads(checked["verification/fixtures/quote.json"])["font"]
    if quote_font != quote["font"] or digest(checked[quote["licenseFile"]]) != quote_font["licenseSha256"]:
        raise ValueError("The quote font or its upstream license differs from its provenance.")

    programs = lock["embeddedPrograms"]
    excluded = {"quote-encrypted.pdf", "encrypted.pdf", "pdfbox-hybrid-control.pdf",
                "qpdf-xref-columns-control.pdf"}
    if set(programs) != {PurePosixPath(name).name for name in pdfs} - excluded:
        raise ValueError("Embedded font index does not cover the reviewed PDF set.")
    if any(len(h) != 64 or any(c not in "0123456789abcdef" for c in h) for h in programs.values()):
        raise ValueError("Invalid decoded font fingerprint.")
    combined = checked[legacy["combinedLicense"]]
    gpl = checked[legacy["gplText"]]
    exception = checked[legacy["exceptionText"]]
    if gpl.strip() not in combined or exception.strip() not in combined:
        raise ValueError("Historical combined license must preserve both original notices.")
    with tarfile.open(fileobj=BytesIO(checked[legacy["sourceArchive"]]), mode="r:gz") as source:
        base = "liberation-fonts-1.07.4/"
        if any(PurePosixPath(member.name).suffix.lower() in FONT_SUFFIXES for member in source.getmembers()):
            raise ValueError("Historical correction archive contains a compiled font.")
        if (source.extractfile(base + "COPYING").read() != gpl or
                source.extractfile(base + "License.txt").read() != exception or
                not source.getmember(base + "src/LiberationSans-Regular.sfd").isfile()):
            raise ValueError("Historical source and license material do not match.")
    report = {
        "lockSha256": digest(lock_bytes),
        "lockedFiles": len(expected),
        "pdfFixtures": len(pdfs),
        "liberationFixtures": len(groups[0]),
        "quoteFixtures": len(groups[1]),
        "fontSha256": modern_hash,
        "fontLicenseSha256": expected[liberation["licenseFile"]],
        "legacySourceSha256": expected[legacy["sourceArchive"]],
    }
    return checked, report


def snapshot(root):
    return verify_contents(source_names(root), lambda name: (root / name).read_bytes())


def audit_archive(path, reviewed_lock, prefix=""):
    with ZipFile(path) as archive:
        names = {}
        canonical = set()
        expected = json.loads(reviewed_lock)["files"]
        for entry in archive.infolist():
            if entry.is_dir():
                continue
            name = entry.filename
            relative = name[len(prefix):]
            parts = PurePosixPath(relative).parts
            if (not name.startswith(prefix) or not parts or PurePosixPath(relative).is_absolute()
                    or ".." in parts or "\\" in relative or ":" in relative or relative in names):
                raise ValueError(f"Unexpected archive member: {name}")
            key = relative.casefold()
            if key in canonical or relative != PurePosixPath(relative).as_posix():
                raise ValueError(f"Ambiguous archive member: {name}")
            canonical.add(key)
            if relative not in expected:
                with archive.open(entry) as stream:
                    header = stream.read(5)
                if header[:4] in {b"\x00\x01\x00\x00", b"OTTO", b"ttcf", b"wOFF", b"wOF2", b"true"} or header == b"%PDF-":
                    raise ValueError(f"Unreviewed font or PDF signature: {name}")
            names[relative] = entry
        _, report = verify_contents(names, lambda name: archive.read(names[name]), reviewed_lock)
    return report


def check_metadata(root, cli, lock_bytes):
    lock = json.loads(lock_bytes)
    current = lock["liberation"]
    font = root / current["font"]
    if digest(font.read_bytes()) != lock["files"][current["font"]]:
        raise ValueError("Font changed before metadata inspection.")
    result = subprocess.run(["node", cli, "font-info", font], check=True, capture_output=True, encoding="utf-8")
    report = json.loads(result.stdout)
    if report["outcome"] != "available" or report["exit_code"] != 0:
        raise ValueError("MoonBit could not inspect the reviewed font.")
    for name_id, expected in ((1, current["family"]), (5, current["nameVersion"]),
                              (13, current["licenseDescription"]), (14, current["licenseUrl"])):
        values = {row["value"] for row in report["records"] if row["name_id"] == name_id}
        if values != {expected}:
            raise ValueError(f"Actual TrueType name record {name_id} differs from the license lock.")
    return {
        "fontVersion": current["nameVersion"],
        "family": current["family"],
        "licenseDescription": current["licenseDescription"],
        "licenseUrl": current["licenseUrl"],
        "decodedRecords": len(report["records"]),
        "skippedRecords": report["skipped_records"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--prefix", default="", help="portable archive directory prefix, including slash")
    parser.add_argument("--metadata", type=Path, help="inspect the source font with this compiled CLI")
    args = parser.parse_args()
    if args.archive:
        result = audit_archive(args.archive, (args.root / LOCK).read_bytes(), args.prefix)
    else:
        assets, result = snapshot(args.root)
        if args.metadata:
            result["fontMetadata"] = check_metadata(args.root, args.metadata, assets[LOCK])
    print(json.dumps(result, ensure_ascii=False, indent=2))
