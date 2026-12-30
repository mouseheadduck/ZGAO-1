import json
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from src.cases import HORIZON, get_case
from src.demo import demo
from src.prioritized import plan
from src.trace import assess, make_trace
from src.validate import validate


def run_b(case_id):
    free, missions = get_case(case_id)
    result = plan(free, missions, HORIZON)
    return result, assess(free, missions, HORIZON, result)


class PrioritizedTests(unittest.TestCase):
    def test_c1_agent_one_yields(self):
        result, check = run_b("C1")
        self.assertEqual((check.status, check.D, check.W, check.T), ("ok", 8, 1, 5))
        self.assertEqual(check.arrivals, (4, 5))
        self.assertEqual(result.paths[0], ((0, 2), (1, 2), (2, 2), (3, 2), (4, 2)))
        self.assertEqual(sum(u == v for u, v in zip(result.paths[1], result.paths[1][1:])), 1)

    def test_c2_swap_is_impossible(self):
        result, check = run_b("C2")
        self.assertEqual((check.status, result.failed_id), ("no_plan", 1))
        self.assertEqual(result.paths, (((0, 0), (1, 0)),))
        self.assertIn("H=144", result.reason)
        self.assertIsNone(check.vertex)
        self.assertIsNone(check.swap)

    def test_c3_target_is_free_until_horizon_on_arrival(self):
        result, check = run_b("C3")
        self.assertEqual((check.status, check.W, check.arrivals), ("ok", 2, (4, 3)))
        self.assertEqual(result.paths[1], ((2, 1), (2, 1), (2, 1), (2, 0)))

    def test_c4_no_interference(self):
        _, check = run_b("C4")
        self.assertEqual((check.status, check.D, check.W, check.T), ("ok", 4, 0, 2))
        self.assertEqual((check.vertex, check.swap), (0, 0))

    def test_c5_feasible_but_fixed_order_blocks_second_agent(self):
        left, center, right, pocket = (0, 0), (1, 0), (2, 0), (1, 1)
        free, missions = get_case("C5")
        result, check = run_b("C5")
        self.assertEqual((check.status, result.failed_id), ("no_plan", 1))
        self.assertEqual(result.paths, ((left, center, right),))
        self.assertEqual((check.conflicts, check.D, check.W, check.T), (None,) * 4)
        manual = ((left, center, pocket, center, right), (right, right, center, left))
        self.assertEqual(validate(free, missions, manual, HORIZON).status, "ok")
        data = make_trace("C5", "B", free, missions, HORIZON, result)
        self.assertEqual(data["failed_id"], 1)
        self.assertEqual(data["reason"], result.reason)

    def test_first_id_fails_without_automatic_extension(self):
        free, missions = get_case("C4")
        result = plan(free, missions, 1)
        self.assertEqual((result.failed_id, result.paths), (0, ()))
        self.assertIn("H=1", result.reason)

    def test_narrow_demos_round_trip_and_determinism(self):
        for name in ("N-2-X-0", "N-4-X-0"):
            with self.subTest(case=name), TemporaryDirectory() as tmp:
                free, missions = get_case(name)
                with redirect_stdout(StringIO()):
                    demo(name, ["A", "B"], Path(tmp))
                for method, status in (("A", "conflict"), ("B", "ok")):
                    saved = Path(tmp) / f"{name}_{method}.json"
                    data = json.loads(saved.read_text(encoding="utf-8"))
                    self.assertEqual(data["status"], status)
                    self.assertEqual(frozenset(map(tuple, data["free"])), free)
                    self.assertEqual(data["missions"], json.loads(json.dumps(missions)))
                    self.assertEqual((data["width"], data["height"], data["H"]), (17, 13, 144))
                    check = validate(free, missions, data["paths"], HORIZON)
                    self.assertEqual(check.status, status)
                    self.assertEqual(len(data["conflicts"]), check.vertex + check.swap)
                    self.assertEqual((data["D"], data["W"], data["T"]),
                                     (check.D, check.W, check.T))
                    if method == "B":
                        self.assertEqual((check.vertex, check.swap), (0, 0))
                        repeated = plan(free, missions, HORIZON)
                        self.assertEqual(data["paths"], json.loads(json.dumps(repeated.paths)))
