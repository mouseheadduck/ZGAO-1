"""Compare a new run with v0.1, allowing timing and environment changes only."""
import argparse
import csv
from pathlib import Path
from zipfile import ZipFile

from src.benchmark import ROOT, sha
from src.report import audit, report_text, require, summary_csv


def comparable_rows(path):
    with path.open(encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            row.pop("plan_ms")
            row["trace_path"] = Path(row["trace_path"]).name
            yield row


def verified(run):
    manifest, summary, pairs, traces = audit(run)
    require((run / "summary.csv").read_bytes() == summary_csv(summary).encode(),
            f"{run.name}: summary disagrees with raw rows")
    require((run / "report.md").read_bytes() == report_text(manifest, pairs, traces).encode(),
            f"{run.name}: report disagrees with verified data")
    variable = {"started_utc", "finished_utc", "raw_sha256", "os", "cpu", "logical_cpus",
                "python", "implementation"}
    fixed = {k: v for k, v in manifest.items() if k not in variable}
    files = {p.name: sha(p) for p in (run / "traces").glob("*.json")}
    require(len(files) == len(traces) == 180, f"{run.name}: expected 180 traces")
    return fixed, files


def compare(reference, reproduction):
    require(reference.resolve() != reproduction.resolve(), "provide two different runs")
    main, first = verified(reference)
    other, second = verified(reproduction)
    require(main == other, "input, source, ordering or protocol changed")
    require(first == second, "trace bytes differ")
    for filename, count in (("raw.csv", 540), ("summary.csv", 180)):
        a, b = (list(comparable_rows(run / filename)) for run in (reference, reproduction))
        require(len(a) == len(b) == count and a == b, f"{filename}: non-timing mismatch")
        print(f"PASS {filename}: {count} rows, all non-timing fields equal")

    archive = ROOT / "releases" / "ZGAO-1-core-v0.1-m6.zip"
    expected = archive.with_suffix(".zip.sha256").read_text(encoding="ascii").split()[0]
    require(sha(archive) == expected, "M6 archive checksum mismatch")
    with ZipFile(archive) as core:
        require(core.testzip() is None, "M6 archive integrity")
        for name in core.namelist():
            if name.startswith(("src/", "checks/", "artifacts/", "tests/")) or name == "TARGET.md":
                require(core.read(name) == (ROOT / name).read_bytes(), f"M6 drift: {name}")
    for case in ("N-2-X-0", "N-4-X-0"):
        for method in "AB":
            filename = f"{case}_{method}.json"
            require(sha(ROOT / "artifacts" / filename) == first[filename],
                    f"{filename}: demo differs from experiment")
    print("PASS 180/180 byte-identical traces, fixed sources, inputs and protocol")
    print("PASS both summaries and reports match independently checked data")
    print("PASS M6 archive, frozen code, 9 original artifacts and 4 demo/batch matches")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("reproduction", type=Path)
    args = parser.parse_args()
    compare(args.reference, args.reproduction)
