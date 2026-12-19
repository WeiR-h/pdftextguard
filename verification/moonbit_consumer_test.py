"""Compile the standalone example and compare real PDF reports through the library."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import tomllib
from urllib.request import urlopen
from zipfile import ZipFile

from fetch_release import manifest_version


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from license_audit import LOCK, audit_archive
EXAMPLE = ROOT / "examples" / "moonbit-consumer"
FIXTURES = ROOT / "verification" / "fixtures"
ORIGINAL = "pdfkit-0.18.0-300.pdf"
QUOTE = "quote-classic.pdf"
CASES = (
    (ORIGINAL, "subset-reordered.pdf", 0, "pass"),
    (ORIGINAL, "pdfkit-0.17.2-300.pdf", 1, "regression"),
    (ORIGINAL, "qpdf-wrong-unicode.pdf", 1, "regression"),
    (ORIGINAL, "encrypted.pdf", 2, "inconclusive"),
    (QUOTE, "quote-compressed.pdf", 0, "pass"),
    (QUOTE, "quote-wrong-unicode.pdf", 1, "regression"),
    (QUOTE, "quote-encrypted.pdf", 2, "inconclusive"),
)


def build_example(moon, work, consumer, registry, installed=None):
    tool_home = moon.parent.parent
    env = dict(os.environ, MOON_HOME=str(tool_home))
    target = work / "build"
    command = [moon, "build", "--target", "js", "--release", "--target-dir", target]
    if os.name == "nt":
        # Limit concurrent compiler processes when building a fresh dependency tree.
        command.extend(["--jobs", "2"])
    if registry:
        env.pop("MOON_WORK", None)
        env["MOON_HOME"] = str(work / "registry-home")
        env["MOON_REGISTRY_API"] = "1"
        shutil.copytree(tool_home / "lib", work / "registry-home" / "lib")
    else:
        pinned = ROOT / ".work" / "moon.work"
        members = tomllib.loads(pinned.read_text(encoding="utf-8"))["members"]
        paths = [(pinned.parent / path).resolve() for path in members]
        if installed is not None:
            paths = [installed if path == ROOT else path for path in paths]
            assert ROOT not in paths and installed in paths
        workspace = work / "moon.work"
        workspace.write_text(
            "members = " + json.dumps([path.as_posix() for path in [*paths, consumer]]) + "\n",
            encoding="utf-8",
        )
        env["MOON_WORK"] = str(workspace)
        command.append("--frozen")
    subprocess.run([*command, "."], cwd=consumer, env=env, check=True)
    # A registry build puts the executable at a different level than a workspace build.
    artifacts = list((target / "js/release/build").rglob("pdftextguard-consumer.js"))
    if len(artifacts) != 1:
        raise ValueError(f"Expected one MoonBit consumer executable, found {len(artifacts)}")
    return artifacts[0]


def run_report(command, expected_code):
    result = subprocess.run(command, capture_output=True, encoding="utf-8", timeout=60)
    if result.returncode != expected_code:
        raise ValueError(f"Expected exit {expected_code}, got {result.returncode}: {result.stderr}")
    return json.loads(result.stdout)


def verify_invoices(work, example, cli):
    from invoice_demo import generate
    files = generate(work)
    base = files["baseline"]
    tests = [("same", 0), ("changed", 1), ("unmarked", 2), ("same", 0)]
    series = run_report(["node", example, "--series", base, *(files[n] for n, _ in tests)], 2)
    assert len(series) == len(tests) and series[0] == series[-1]
    pairs = []
    for i, (name, code) in enumerate(tests):
        candidate = files[name]
        direct = run_report(["node", example, base, candidate], code)
        assert direct == series[i] == run_report(["node", cli, "check", base, candidate, "--json"], code)
        pairs.append({"id": f"invoice-{i}", "baseline": str(base), "candidate": str(candidate)})
    manifest = work / "invoices.json"
    manifest.write_text(json.dumps({"schema_version": 1, "pairs": pairs}), encoding="utf8")
    output = work / "outputs.txt"
    # The same adapter used by the composite Action, with local runner outputs.
    env = dict(os.environ, PDFTEXTGUARD_BUNDLE=str(ROOT), PDFTEXTGUARD_PAIRS=str(manifest),
               PDFTEXTGUARD_MARKDOWN="true", PDFTEXTGUARD_BASELINE="", PDFTEXTGUARD_CANDIDATE="",
               GITHUB_OUTPUT=str(output), GITHUB_STEP_SUMMARY=str(work / "summary.md"),
               RUNNER_TEMP=str(work))
    subprocess.run(["node", ROOT / "verification/action_gate.cjs"], env=env, check=True)
    fields = dict(line.split("=", 1) for line in output.read_text(encoding="utf8").splitlines())
    assert fields["exit-code"] == "2" and fields["outcome"] == "inconclusive"
    summary = Path(fields["report-path"])
    rows = json.loads(summary.read_bytes())["pairs"]
    assert len(rows) == len(series)
    for i, row in enumerate(rows):
        assert row["exit_code"] == tests[i][1]
        assert json.loads((summary.parent / row["report_path"]).read_bytes()) == series[i]
    assert "actual_text_changed" in Path(fields["markdown-path"]).read_text(encoding="utf8")
    return [{"invoice": name, "exit_code": code, "outcome": report["outcome"],
             "checked": ["library", "prepared", "cli", "action_batch"]}
            for (name, code), report in zip(tests, series)]


def verify(moon, registry, package=None, invoices=False):
    version = manifest_version((ROOT / "moon.mod").read_text(encoding="utf-8"))
    cli = ROOT / "dist" / f"pdftextguard-v{version}.cjs"
    work_root = ROOT / ".work"
    work_root.mkdir(exist_ok=True)
    cases = []
    with TemporaryDirectory(dir=work_root, prefix="moonbit-consumer-") as directory:
        work = Path(directory)
        consumer = work / "export check 工程"
        consumer.mkdir()
        for name in ("moon.mod", "moon.pkg", "main.mbt"):
            shutil.copyfile(EXAMPLE / name, consumer / name)
        installed = None
        if registry:
            registry_archive = work / "registry-source.zip"
            with urlopen(f"https://download.mooncakes.io/user/WeiR-h/pdftextguard/{version}.zip", timeout=90) as response:
                data = response.read(16 * 1024 * 1024 + 1)
            if len(data) > 16 * 1024 * 1024:
                raise ValueError("Mooncakes source archive exceeds the verification size limit.")
            registry_archive.write_bytes(data)
            audit = audit_archive(registry_archive, (ROOT / LOCK).read_bytes())
            print(f"PASS: Mooncakes source archive, {audit['lockedFiles']} locked files and {audit['pdfFixtures']} PDFs.", flush=True)
        if package is not None:
            audit_archive(package, (ROOT / LOCK).read_bytes())
            installed = work / "packaged-module"
            with ZipFile(package) as archive:
                bundled = archive.read("moon.mod").decode("utf-8")
                if manifest_version(bundled) != version or 'name = "WeiR-h/pdftextguard"' not in bundled.splitlines():
                    raise ValueError("Expected the matching PDFTextGuard module archive")
                archive.extractall(installed)
        example = build_example(moon, work, consumer, registry, installed)
        for baseline, name, code, outcome in CASES:
            paths = [FIXTURES / baseline, FIXTURES / name]
            report = run_report(["node", example, *paths], code)
            assert (report["tool_version"], report["exit_code"], report["outcome"]) == (version, code, outcome)
            assert report == run_report(["node", cli, "check", *paths, "--json"], code), name
            cases.append({"baseline": baseline, "candidate": name, "exit_code": code, "outcome": outcome})
            print(f"MoonBit library {name}: {code} {outcome}", flush=True)
        font = ROOT / "verification/assets/LiberationSans-Regular.ttf"
        report = run_report(["node", example, "--font-info", font], 0)
        assert (report["tool_version"], report["exit_code"], report["outcome"]) == (version, 0, "available")
        assert report == run_report(["node", cli, "font-info", font], 0)
        cases.append({"font": font.name, "exit_code": 0, "outcome": "available"})
        print(f"MoonBit library {font.name}: 0 available", flush=True)
        for name, code in [(QUOTE, 0), ("quote-encrypted.pdf", 2)]:
            inventory = run_report(["node", example, "--pdf-fonts", FIXTURES / name], code)
            assert inventory == run_report(["node", cli, "pdf-fonts", FIXTURES / name], code)
            cases.append({"inventory": name, "exit_code": code, "outcome": inventory["outcome"]})
        candidates = [("quote-compressed.pdf", 0), ("quote-wrong-unicode.pdf", 1),
                      ("quote-encrypted.pdf", 2), ("quote-compressed.pdf", 0)]
        reports = run_report(["node", example, "--series", FIXTURES / QUOTE,
                              *(FIXTURES / name for name, _ in candidates)], 2)
        assert len(reports) == len(candidates)
        for report, (name, code) in zip(reports, candidates):
            assert report == run_report(["node", cli, "check", FIXTURES / QUOTE,
                                         FIXTURES / name, "--json"], code)
            cases.append({"preparedBaseline": QUOTE, "candidate": name,
                          "exit_code": code, "outcome": report["outcome"]})
        assert reports[0] == reports[-1]
        if invoices:
            cases.extend(verify_invoices(work, example, cli))
        print(f"PASS: {len(cases)} library reports, including a reused baseline and inventories.", flush=True)
    return cases


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--moon", required=True, type=Path, help="exact path to the installed moon executable")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--registry", action="store_true", help="resolve from Mooncakes in a fresh registry home")
    source.add_argument("--package", type=Path, help="consume a local ZIP produced by moon package")
    parser.add_argument("--output", type=Path, help="write the library check results to this file")
    parser.add_argument("--invoices", action="store_true", help="also test PDFKit invoices and Action outputs")
    options = parser.parse_args()
    # The hosted consumer job already installs the project's Python requirements.
    result = verify(options.moon.resolve(), options.registry, options.package,
                    options.invoices or os.environ.get("GITHUB_ACTIONS") == "true")
    if options.package:
        result = {"package": options.package.name, "sha256": sha256(options.package.read_bytes()).hexdigest(),
                  "cases": result}
    if options.output:
        options.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
