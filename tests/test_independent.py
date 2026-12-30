import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from src.cases import HORIZON, Plan, get_case
from src.independent import plan
from src.trace import assess, make_trace, write_trace
from src.validate import validate


def run_a(name, H=HORIZON):
    free, tasks = get_case(name)
    result = plan(free, tasks, H)
    return make_trace(name, "A", free, tasks, H, result)


class IndependentTests(unittest.TestCase):
    def test_c1_save_complete_conflicting_paths(self):
        trace = run_a("C1")
        self.assertEqual(trace["status"], "conflict")
        self.assertEqual((trace["vertex"], trace["swap"]), (1, 0))
        self.assertEqual(trace["arrivals"], (4, 4))
        self.assertEqual([trace[k] for k in ("D", "W", "T")], [8, 0, 4])
        self.assertEqual(trace["conflicts"], [
            dict(kind="vertex", t=2, agents=(0, 1), cell=(2, 2), edge=None)])
        with TemporaryDirectory() as temp:
            dst = Path(temp) / "cross_A.json"
            write_trace(dst, trace)
            saved = json.loads(dst.read_text(encoding="utf-8"))
            free, tasks = get_case("C1")
            self.assertEqual(validate(free, tasks, saved["paths"], saved["H"]).vertex, 1)
            self.assertEqual([p[-1] for p in saved["paths"]], [[4, 2], [2, 4]])

    def test_c2_one_swap_no_vertex(self):
        trace = run_a("C2")
        self.assertEqual((trace["status"], trace["vertex"], trace["swap"]),
                         ("conflict", 0, 1))
        self.assertEqual(trace["conflicts"][0]["t"], 0)
        self.assertEqual(trace["conflicts"][0]["edge"], ((0, 0), (1, 0)))

    def test_c3_no_disappearing_at_goal(self):
        trace = run_a("C3")
        self.assertEqual(trace["arrivals"], (4, 1))
        self.assertEqual(trace["paths"][1], ((2, 1), (2, 0)))
        self.assertEqual(trace["conflicts"], [
            dict(kind="vertex", t=2, agents=(0, 1), cell=(2, 0), edge=None)])
        self.assertEqual((trace["W"], trace["D"]), (0, 5))

    def test_c4_and_c5(self):
        trace = run_a("C4")
        self.assertEqual([trace[k] for k in ("status", "D", "W", "T")], ["ok", 4, 0, 2])
        self.assertEqual(run_a("C5")["vertex"], 1)

    def test_no_plan_preserves_prefix_without_team_metrics(self):
        free = frozenset({(0, 0), (1, 0), (3, 0), (5, 0)})
        tasks = (((0, 0), (1, 0)), ((3, 0), (5, 0)))
        result = plan(free, tasks, HORIZON)
        self.assertEqual(result, Plan((((0, 0), (1, 0)),), 1, "unreachable"))
        review = assess(free, tasks, HORIZON, result)
        self.assertEqual((review.status, review.D, review.vertex, review.swap),
                         ("no_plan", None, None, None))
        self.assertEqual(run_a("C1", H=3)["failed_id"], 0)

    def test_misreported_failure_or_incomplete_success_is_invalid(self):
        free, tasks = get_case("C2")
        for bad in (Plan(()), Plan((), 1, "no path"), Plan((), 0, None),
                    Plan((((0, 0),),), 1, "no path")):
            self.assertEqual(assess(free, tasks, HORIZON, bad).status, "invalid")
        self.assertEqual(assess(free, tasks * 2, HORIZON, Plan((), 0, "no path")).status,
                         "invalid")
