"""Run the locked v0.1 paired experiment once, in a fresh directory."""
import argparse
import csv
import hashlib
import json
import os
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter_ns

from .cases import HORIZON, Plan, cases
from .demo import METHODS
from .trace import make_trace, write_trace

ROOT = Path(__file__).resolve().parents[1]
VERSION = "v0.1"
PREFLIGHT_SHA = "8c2eb61c4841e0e2b00a2ee5c417abba531a77ab668afc13737d2e61e80c4402"
FROZEN_FILES = (
    "checks/__init__.py", "checks/preflight.py", "src/__init__.py", "src/cases.py",
    "src/astar.py", "src/independent.py", "src/spacetime.py", "src/prioritized.py",
    "src/validate.py", "src/trace.py", "src/demo.py", "src/benchmark.py",
)
FIELDS = ("case_id", "map", "n", "mode", "row_set", "method", "repeat", "status",
          "failed_id", "reason", "vertex", "swap", "D", "W", "T", "plan_ms",
          "trace_path", "trace_sha256", "position")
RESULT_FIELDS = ("status", "failed_id", "reason", "vertex", "swap", "D", "W", "T")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source_hashes():
    return {name: sha(ROOT / name) for name in FROZEN_FILES}


def input_hash(fixtures):
    frozen = [(name, sorted(free), missions) for name, free, missions in fixtures]
    data = json.dumps(frozen, separators=(",", ":")).encode("ascii")
    return hashlib.sha256(data).hexdigest()


def cpu_model():
    if sys.platform == "win32":
        import winreg

        key = r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key) as handle:
                return winreg.QueryValueEx(handle, "ProcessorNameString")[0].strip()
        except OSError:
            pass
    return platform.processor() or platform.machine()


def utc():
    return datetime.now(timezone.utc).isoformat()


def save_manifest(out, data):
    (out / "manifest.json").write_text(json.dumps(data, ensure_ascii=False, indent=2)
                                       + "\n", encoding="utf-8", newline="\n")


def order(case_index, repeat):
    # Three rounds per input. Both the first method per input and the
    # first method in consecutive rounds alternate across the entire run.
    return "AB" if (case_index + repeat - 1) % 2 == 0 else "BA"


def run_once(method, name, free, missions):
    """Only plan() is timed. It allocates a fresh table on every B call."""
    planner = METHODS[method]
    error = None
    begin = perf_counter_ns()
    try:
        result = planner(free, missions, HORIZON)
    except Exception as exc:
        elapsed = perf_counter_ns() - begin
        result = Plan(())
        error = f"{type(exc).__name__}: {exc}"
    else:
        elapsed = perf_counter_ns() - begin

    if not isinstance(result, Plan):
        error = f"missing or unexpected plan: {result!r}"
        result = Plan(())
    try:
        trace = make_trace(name, method, free, missions, HORIZON, result, error=error)
    except Exception as exc:
        trace = make_trace(name, method, free, missions, HORIZON, result,
                           error=f"validation {type(exc).__name__}: {exc}")
    return trace, elapsed


def row(trace, rep, position, duration, path, digest):
    name, method = trace["case_id"], trace["method"]
    kind, n, mode, rows = name.split("-")
    return {
        "case_id": name, "map": kind, "n": n, "mode": mode, "row_set": rows,
        "method": method, "repeat": rep,
        **{k: "NA" if trace[k] is None else trace[k] for k in RESULT_FIELDS},
        "plan_ms": f"{duration / 1_000_000:.6f}", "trace_path": path.as_posix(),
        "trace_sha256": digest, "position": position,
    }


def run_case(index, fixture, out, writer, issues):
    name, free, missions = fixture
    warmed = {}
    for method in order(index, 1):
        warmed[method], _ = run_once(method, name, free, missions)

    reference = {}
    for rep in (1, 2, 3):
        for position, method in enumerate(order(index, rep), 1):
            trace, elapsed = run_once(method, name, free, missions)
            relative = Path("traces") / f"{name}_{method}.json"
            if rep == 1:
                reference[method] = trace
                write_trace(out / relative, trace)
                if trace != warmed[method]:
                    write_trace(out / "diagnostics" / f"{name}_{method}_warmup.json",
                                warmed[method])
                    issues.append(f"{name} {method} warm-up mismatch")
            elif trace != reference[method]:
                # Never replace an earlier observation when determinism fails.
                relative = relative.with_name(f"{name}_{method}_r{rep}.json")
                write_trace(out / relative, trace)
                issues.append(f"{name} {method} repeat {rep} changed trace")
            if trace["status"] in ("invalid", "error") or (
                    method == "B" and trace["status"] == "conflict"):
                issues.append(f"{name} {method} repeat {rep} {trace['status']}")
            writer.writerow(row(trace, rep, position, elapsed, relative, sha(out / relative)))


def benchmark(out: Path):
    if not __debug__:
        raise RuntimeError("run without -O")
    out.mkdir(parents=True, exist_ok=False)
    code = source_hashes()
    if code["checks/preflight.py"] != PREFLIGHT_SHA:
        raise RuntimeError("fixed preflight file changed")
    preflight = subprocess.run([sys.executable, "checks/preflight.py"], cwd=ROOT,
                               capture_output=True, text=True, check=True)
    fixtures = list(cases())
    if (len(fixtures), len(set(f[0] for f in fixtures)),
            sum(len(f[2]) for f in fixtures), HORIZON) != (90, 90, 360, 144):
        raise RuntimeError("unexpected fixed inputs")
    manifest = {
        "version": VERSION, "core_version": "v0.1-m6", "state": "running",
        "started_utc": utc(), "python": platform.python_version(),
        "implementation": platform.python_implementation(),
        "os": f"{platform.system()} {platform.version()} {platform.machine()}",
        "cpu": cpu_model(), "logical_cpus": os.cpu_count(),
        "source_sha256": code, "input_sha256": input_hash(fixtures),
        "H": HORIZON, "repeat": 3, "warmups_per_case_method": 1,
        "warmup_order": "same as first measured round of that case, excluded",
        "order": "cases() order. AB on even zero-based global rounds, BA on odd.",
        "priority": "ascending mission ID, fixed",
        "clock": "perf_counter_ns, converted to milliseconds",
        "timing": "single process, plan() only, including fresh reservations. "
                  "Excludes preflight, validation, I/O and rendering.",
        "preflight": preflight.stdout.splitlines(),
        "case_ids": [f[0] for f in fixtures], "issues": [],
    }
    save_manifest(out, manifest)
    with (out / "raw.csv").open("x", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, FIELDS, lineterminator="\n")
        writer.writeheader()
        for index, fixture in enumerate(fixtures):
            run_case(index, fixture, out, writer, manifest["issues"])
            file.flush()

    if code != source_hashes() or input_hash(list(cases())) != manifest["input_sha256"]:
        manifest["issues"].append("source or input changed during the run")
    with (out / "raw.csv").open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    totals = (len({r["case_id"] for r in rows}),
              len({(r["case_id"], r["method"]) for r in rows}), len(rows))
    if totals != (90, 180, 540):
        manifest["issues"].append(f"unexpected counts {totals}")
    manifest.update(finished_utc=utc(), pairs=totals[0], unique_records=totals[1],
                    timed_rows=totals[2], raw_sha256=sha(out / "raw.csv"),
                    state="review_required" if manifest["issues"] else "complete")
    save_manifest(out, manifest)
    print(f"{out.as_posix()} | {totals[0]} pairs | {totals[1]} unique (case,method) "
          f"| {totals[2]} timed rows | {manifest['state']}")
    if manifest["issues"]:
        raise RuntimeError("see manifest.json and saved traces. Use a new output directory.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeat", type=int, required=True, choices=[3])
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        benchmark(args.out)
    except FileExistsError:
        parser.error("output exists. Choose a fresh directory to preserve prior runs.")
