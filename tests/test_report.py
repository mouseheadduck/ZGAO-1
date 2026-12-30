import csv
import io
import json
import unittest
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

from src.cases import get_case
from src.report import (audit, b_costs, mid, pair_counts, ratio, recheck,
                        summary_csv)


class ReportTests(unittest.TestCase):
    def test_denominators_and_paired_failures(self):
        def state(name):
            return {"status": name}
        ok, bad, missing = map(state, ("ok", "conflict", "no_plan"))
        self.assertEqual(pair_counts([(ok, ok), (ok, missing), (bad, ok), (bad, missing)]),
                         (1, 1, 1, 1))
        self.assertEqual(ratio(0, 0), "NA")
        self.assertEqual(mid([]), "NA")
        self.assertEqual(b_costs([(ok, missing)]), (0, "NA", "NA", "NA"))

    def test_reject_forged_success_counter_and_partial_path(self):
        name = "N-4-X-0"
        free, missions = get_case(name)
        for method, key, value in (("A", "status", "ok"), ("B", "D", 0),
                                   ("B", "paths", []), ("B", "vertex", 1)):
            with self.subTest(method=method, field=key):
                data = json.loads(Path(f"artifacts/{name}_{method}.json").read_text("utf-8"))
                data[key] = value
                with self.assertRaises(ValueError):
                    recheck(data, name, method, free, missions)

    def test_c5_prefix_has_no_team_cost(self):
        data = json.loads(Path("artifacts/C5_B.json").read_text("utf-8"))
        checked = recheck(data, "C5", "B", *get_case("C5"))
        self.assertIsNone(checked["T"])
        self.assertEqual(checked["failed_id"], 1)

    def test_raw_integrity_and_medians(self):
        base = Path("runs/v01")
        m, summary, pairs, _ = audit(base)
        self.assertEqual(len(summary), 180)
        self.assertEqual(sum(pair_counts(pairs)), 90)
        with (base / "raw.csv").open(encoding="utf-8", newline="") as stream:
            raw = list(csv.DictReader(stream))
        rows = list(csv.DictReader(io.StringIO(summary_csv(summary))))
        self.assertEqual(len({(r["case_id"], r["method"]) for r in rows}), 180)
        for r in rows:
            times = [float(q["plan_ms"]) for q in raw
                     if (q["case_id"], q["method"]) == (r["case_id"], r["method"])]
            self.assertEqual(len(times), 3)
            self.assertEqual(float(r["plan_ms"]), median(times))
        with TemporaryDirectory() as folder:
            tmp = Path(folder)
            (tmp / "manifest.json").write_text(json.dumps(m), encoding="utf-8")
            (tmp / "raw.csv").write_bytes((base / "raw.csv").read_bytes()[:-1])
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                audit(tmp)
