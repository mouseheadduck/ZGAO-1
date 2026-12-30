"""Expected positions and totals are hand-written, with no search calls."""
import unittest

from src.cases import HORIZON, get_case
from src.validate import Conflict, validate


L, C, R, P = (0, 0), (1, 0), (2, 0), (1, 1)
ROW = (L, C, R, (3, 0), (4, 0))
BRANCH = (2, 1)


def check(case_id, *paths, H=HORIZON):
    return validate(*get_case(case_id), paths, H)


class ManualTests(unittest.TestCase):
    def test_c1_one_vertex_and_one_wait_repair(self):
        east = ((0, 2), (1, 2), (2, 2), (3, 2), (4, 2))
        south = ((2, 0), (2, 1), (2, 2), (2, 3), (2, 4))
        a = check("C1", east, south)
        self.assertEqual((a.status, a.D, a.W, a.T), ("conflict", 8, 0, 4))
        self.assertEqual(a.conflicts, (Conflict("vertex", 2, (0, 1), cell=(2, 2)),))
        self.assertEqual((a.first, a.vertex, a.swap), (a.conflicts[0], 1, 0))
        b = check("C1", east, (south[0],) + south)
        self.assertEqual((b.status, b.D, b.W, b.T), ("ok", 8, 1, 5))
        self.assertIsNone(b.first)

    def test_c2_swap_departure_tick(self):
        a = check("C2", (L, C), (C, L))
        self.assertEqual((a.status, a.vertex, a.swap), ("conflict", 0, 1))
        self.assertEqual(a.first, Conflict("swap", 0, (0, 1), edge=(L, C)))

    def test_c3_parked_agent_and_no_padding_charge(self):
        a = check("C3", ROW, (BRANCH, R))
        self.assertEqual(a.arrivals, (4, 1))
        self.assertEqual(a.conflicts, (Conflict("vertex", 2, (0, 1), cell=R),))
        self.assertEqual((a.D, a.W, a.T), (5, 0, 4))
        b = check("C3", ROW, (BRANCH, BRANCH, BRANCH, R))
        self.assertEqual((b.status, b.D, b.W, b.T), ("ok", 5, 2, 4))
        self.assertEqual(b.arrivals, (4, 3))

    def test_c4_separate_lanes(self):
        result = check("C4", (L, C, R), ((0, 1), P, (2, 1)))
        self.assertEqual((result.status, result.D, result.W, result.T), ("ok", 4, 0, 2))
        self.assertEqual(result.conflicts, ())

    def test_c5_hand_solution(self):
        result = check("C5", (L, C, P, C, R), (R, R, C, L))
        # L-C-P-C-R has four moves. R-R-C-L has one wait and two moves.
        self.assertEqual((result.status, result.D, result.W, result.T), ("ok", 4 + 2, 1, 4))
        self.assertEqual(result.arrivals, (4, 3))
        self.assertEqual(result.D + result.W, sum(result.arrivals))

    def test_three_agents_same_cell_two_ticks_not_swaps(self):
        routes = ((L, C, C, R), (R, C, C, L), (P, C, C, (1, -1)))
        # Shift all y coordinates by one to keep the vertical street in bounds.
        paths = tuple(tuple((x, y + 1) for x, y in p) for p in routes)
        missions = tuple((p[0], p[-1]) for p in paths)
        free = frozenset(cell for path in paths for cell in path)
        result = validate(free, missions, paths, 3)
        self.assertEqual((result.vertex, result.swap), (6, 0))
        self.assertEqual(result.conflicts, tuple(
            Conflict("vertex", t, pair, cell=P)
            for t in (1, 2) for pair in ((0, 1), (0, 2), (1, 2))))

    def test_following_is_legal(self):
        result = validate(frozenset(ROW), ((C, R), (L, C)), ((C, R), (L, C)), 1)
        self.assertEqual((result.status, result.vertex, result.swap), ("ok", 0, 0))

    def test_singleton_and_deadline(self):
        result = validate(frozenset({L}), ((L, L),), ((L,),), 0)
        self.assertEqual((result.status, result.D, result.W, result.T), ("ok", 0, 0, 0))
        self.assertEqual(check("C3", ROW, (BRANCH, R), H=4).status, "conflict")
        self.assertEqual(check("C3", ROW, (BRANCH, R), H=3).status, "invalid")


class InvalidTests(unittest.TestCase):
    def assert_invalid(self, result, why):
        self.assertEqual(result.status, "invalid")
        self.assertIn(why, result.reason)
        self.assertIsNone(result.conflicts)
        self.assertEqual((result.D, result.W, result.T, result.vertex, result.swap),
                         (None, None, None, None, None))

    def test_path_faults_precede_any_conflict(self):
        for path, why in (
            ((), "empty_path"), ((C, R), "wrong_start"), ((L, C), "wrong_goal"),
            ((L, (-1, 0), L, C, R), "outside_free"),
            ((L, (0, 1), P, C, R), "outside_free"),
            ((L, R), "illegal_step"), ((L, P, C, R), "illegal_step"),
            ((L, C, R, C, R), "after_goal"), ((L, C, R, R), "after_goal"),
            ((L, (True, 0), R), "bad_cell"), ((L, (1.0, 0), R), "bad_cell"),
            ((L, (1,), R), "bad_cell"), (None, "empty_path"),
        ):
            with self.subTest(path=path):
                self.assert_invalid(check("C5", path, (R, C, L)), why)

    def test_missing_or_extra_agent(self):
        self.assert_invalid(check("C2", (L, C)), "path_count")
        self.assert_invalid(check("C2", (L, C), (C, L), (L, C)), "path_count")

    def test_input_faults_are_separate(self):
        for missions, why in (
            (((L, C), (L, R)), "duplicate_start"),
            (((L, C), (R, C)), "duplicate_goal"),
            (((P, R),), "blocked_start"), (((R, P),), "blocked_goal"),
            ((), "empty_missions"),
        ):
            with self.subTest(missions=missions):
                result = validate(frozenset(ROW), missions, (), 4)
                self.assert_invalid(result, "input:")
                self.assertIn(why, result.reason)

    def test_zero_horizon_and_bad_horizon(self):
        self.assert_invalid(check("C2", (L, C), (C, L), H=0), "deadline")
        self.assert_invalid(check("C2", (L, C), (C, L), H=-1), "input:horizon")
