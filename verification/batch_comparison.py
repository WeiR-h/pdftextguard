"""Compare the released v0.2.0 and candidate CLI under one batch adapter."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from time import perf_counter

from fetch_release import manifest_version

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "verification/fixtures"
BASE = "pdfkit-0.18.0-300"
UNIQUE = [
    "subset-reordered", "wrong-unicode", "encrypted", "qpdf-normal", "qpdf-wrong-unicode",
    "literal-tj", "recursive-form", "pdfbox-classic", "pdfbox-compressed", "pdfbox-wrong-unicode",
    "nested-form", "nested-form-wrong", "explicit-cid-to-gid", "draws-reordered", "overprint",
    "shifted", "rotated", "missing-tounicode", "pdfkit-0.17.2-300", "nested-form-page-resources",
]
REPEATED = ["quote-compressed", "quote-wrong-unicode", "quote-encrypted"]


def measure(folder, version, manifest):
    runner = folder / version
    (runner / "verification").mkdir(parents=True)
    (runner / "dist").mkdir()
    for filename in ["suite.cjs", "gate.cjs"]:
        shutil.copyfile(ROOT / "verification" / filename, runner / "verification" / filename)
    (runner / "moon.mod").write_text(f'version = "{version}"\n', encoding="ascii")
    binary = f"dist/pdftextguard-v{version}.cjs"
    shutil.copyfile(ROOT / binary, runner / binary)
    out = runner / "reports"
    start = perf_counter()
    result = subprocess.run(["node", runner / "verification/suite.cjs", manifest, out, "--markdown",
                             "--reuse-identical"], capture_output=True, timeout=180)
    elapsed = round((perf_counter() - start) * 1000, 2)
    summary = json.loads((out / "summary.json").read_bytes())
    assert result.returncode == summary["exit_code"] == 2 and summary["tool_version"] == version
    assert len(summary["pairs"]) == 20
    reports = []
    for row in summary["pairs"]:
        report = json.loads((out / row["report_path"]).read_bytes())
        assert report.pop("tool_version") == version and (out / row["markdown_path"]).stat().st_size
        for issue in report["diagnostics"]:
            for site in ("baseline", "candidate"):
                if issue.get(site):
                    assert issue[site].pop("actual_text", None) is None
        reports.append(report)
    return reports, {"version": version, "elapsed_ms": elapsed, "counts": summary["counts"],
                     "binarySha256": sha256((runner / binary).read_bytes()).hexdigest()}


def compare():
    current = manifest_version((ROOT / "moon.mod").read_text(encoding="utf8"))
    sets = {}
    for name, base, names in [("repeated", "quote-classic", REPEATED), ("distinct", BASE, UNIQUE)]:
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            pairs = [{"id": str(i), "baseline": str(SAMPLE / (base + ".pdf")),
                      "candidate": str(SAMPLE / (names[i % len(names)] + ".pdf"))} for i in range(20)]
            assert len({sha256(Path(row["candidate"]).read_bytes()).digest() for row in pairs}) == len(names)
            manifest = folder / "pairs.json"
            manifest.write_text(json.dumps({"schema_version": 1, "pairs": pairs}), encoding="utf8")
            original, old = measure(folder, "0.2.0", manifest)
            candidate, new = measure(folder, current, manifest)
            if original != candidate:
                raise ValueError(f"Unexpected change in {name} batch reports")
            sets[name] = {"pairs": 20, "distinctCandidates": len(names), "measurements": [old, new]}
    return sets


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
