import csv
import io
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from src.benchmark import FIELDS, METHODS, benchmark, order, run_case, run_once, sha
from src.cases import Plan, get_case


class BenchmarkTests(unittest.TestCase):
    def test_counterbalance(self):
        schedule = [order(i, rep) for i in range(90) for rep in (1, 2, 3)]
        self.assertEqual(schedule, ["AB", "BA"] * 135)

    def test_existing_directory_preserved(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "raw.csv"
            path.write_bytes(b"old data")
            with self.assertRaises(FileExistsError):
                benchmark(Path(folder))
            self.assertEqual(path.read_bytes(), b"old data")

    def test_record_no_plan_without_zeroing_metrics(self):
        trace, duration = run_once("B", "C5", *get_case("C5"))
        self.assertEqual((trace["status"], trace["failed_id"]), ("no_plan", 1))
        self.assertEqual(len(trace["paths"]), 1)
        self.assertTrue(trace["reason"])
        self.assertTrue(all(trace[f] is None for f in ("D", "W", "T", "vertex", "swap")))
        self.assertGreater(duration, 0)

    def test_warmup_excluded_and_failed_attempts_never_resampled(self):
        # Inject controlled failures only into a temporary recorder, never a batch.
        name = "N-2-X-0"
        example = (name, *get_case(name))
        method_a = Mock(wraps=METHODS["A"])
        method_b = Mock(side_effect=RuntimeError("test exception"))
        issues = []
        stream = io.StringIO()
        writer = csv.DictWriter(stream, FIELDS)
        writer.writeheader()
        with TemporaryDirectory() as folder, patch.dict(METHODS, A=method_a, B=method_b):
            out = Path(folder)
            run_case(0, example, out, writer, issues)
            self.assertEqual((method_a.call_count, method_b.call_count), (4, 4))
            rows = list(csv.DictReader(io.StringIO(stream.getvalue())))
            self.assertEqual("".join(row["method"] for row in rows), "ABBAAB")
            self.assertEqual(len(issues), 3)
            for row in rows:
                self.assertEqual(row["trace_sha256"], sha(out / row["trace_path"]))
                self.assertGreaterEqual(float(row["plan_ms"]), 0)
                if row["method"] == "B":
                    self.assertEqual(row["status"], "error")
                    self.assertIn("test exception", row["reason"])
                    self.assertTrue(all(row[k] == "NA" for k in ("vertex", "swap", "D", "W", "T")))

    def test_different_repeat_saved_separately(self):
        name = "N-2-X-0"
        example = (name, *get_case(name))
        prefix = Plan((), 0, "injected failure")
        different = Mock(side_effect=[prefix, prefix, None, prefix])
        writer = csv.DictWriter(io.StringIO(), FIELDS)
        issues = []
        with TemporaryDirectory() as folder, patch.dict(METHODS, B=different):
            out = Path(folder)
            run_case(0, example, out, writer, issues)
            saved = out / "traces"
            first = json.loads((saved / f"{name}_B.json").read_text(encoding="utf-8"))
            other = json.loads((saved / f"{name}_B_r2.json").read_text(encoding="utf-8"))
            self.assertEqual((first["status"], other["status"]), ("no_plan", "error"))
            self.assertTrue(any("changed trace" in issue for issue in issues))
