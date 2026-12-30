import unittest

from src.astar import astar
from src.cases import HORIZON, cases, get_case
from src.spacetime import ACTIONS, ReservationTable, spacetime_astar
from src.validate import validate


L, C, R, P = (0, 0), (1, 0), (2, 0), (1, 1)
CELLS = frozenset({L, C, R, P})


class ReservationTests(unittest.TestCase):
    def test_reserves_all_ticks_but_only_actual_edges(self):
        table = ReservationTable(5)
        table.reserve((L, L, C, R))
        self.assertEqual(table.vertices, {(L, 0), (L, 1), (C, 2), (R, 3), (R, 4), (R, 5)})
        self.assertEqual(table.edges, {(L, C, 1), (C, R, 2)})
        self.assertFalse(table.can_park(R, 5))
        self.assertFalse(table.can_step(L, C, 5))
        with self.assertRaises(ValueError):
            table.reserve((R,) * 7)

    def test_destination_occupied_and_waiting(self):
        table = ReservationTable(3)
        table.reserve((L, C, R))
        self.assertFalse(table.can_step(P, C, 0))
        self.assertFalse(table.can_step(C, C, 0))
        self.assertTrue(table.can_step(P, P, 0))
        self.assertEqual(spacetime_astar(CELLS, P, C, table), (P, P, C))

    def test_reverse_edge_even_when_destination_is_free(self):
        table = ReservationTable(3)
        table.reserve((L, C))
        self.assertNotIn((L, 1), table.vertices)
        self.assertFalse(table.can_step(C, L, 0))
        self.assertIsNone(spacetime_astar(frozenset({L, C}), C, L, table))

    def test_occupied_start_and_start_already_goal(self):
        table = ReservationTable(4)
        table.reserve((L, C, R))
        self.assertIsNone(spacetime_astar(CELLS, L, P, table))
        self.assertIsNone(spacetime_astar(CELLS, C, C, table))
        self.assertEqual(spacetime_astar(CELLS, P, P, table), (P,))
        self.assertEqual(spacetime_astar(CELLS, L, L, ReservationTable(0)), (L,))

    def test_legal_following(self):
        table = ReservationTable(2)
        table.reserve((C, R))
        self.assertEqual(spacetime_astar(CELLS, L, C, table), (L, C))

    def test_revisit_after_actually_leaving(self):
        table = ReservationTable(3)
        table.reserve((R, C, P))
        before = table.vertices.copy(), table.edges.copy()
        result = spacetime_astar(CELLS, C, R, table)
        self.assertEqual(result, (C, L, C, R))
        self.assertEqual((table.vertices, table.edges), before)
        self.assertEqual(validate(CELLS, ((R, P), (C, R)), ((R, C, P), result), 3).status,
                         "ok")

    def test_c3_future_crossing_forces_first_arrival_at_three(self):
        free, missions = get_case("C3")
        high = (L, C, R, (3, 0), (4, 0))
        table = ReservationTable(HORIZON)
        table.reserve(high)
        self.assertNotIn((R, 1), table.vertices)
        self.assertFalse(table.can_park(R, 1))
        self.assertTrue(table.can_park(R, 3))
        low = spacetime_astar(free, *missions[1], table)
        self.assertEqual(low, ((2, 1), (2, 1), (2, 1), R))
        self.assertEqual(validate(free, missions, (high, low), HORIZON).status, "ok")

    def test_future_visit_on_last_tick_is_included(self):
        table = ReservationTable(4)
        table.reserve((L, L, L, L, C))
        self.assertFalse(table.can_park(C, 1))
        self.assertIsNone(spacetime_astar(CELLS, P, C, table))

    def test_deadline_exactly_144_and_145(self):
        # Isolated timing fixture. The reserved L-C-R crosses C at tick 143.
        table = ReservationTable(HORIZON)
        high = (L,) * 143 + (C, R)
        table.reserve(high)
        low = spacetime_astar(CELLS, P, C, table)
        self.assertEqual(low, (P,) * 144 + (C,))
        self.assertEqual(validate(CELLS, ((L, R), (P, C)), (high, low), HORIZON).status,
                         "ok")
        line = frozenset((x, 0) for x in range(146))
        empty = ReservationTable(HORIZON)
        self.assertEqual(len(spacetime_astar(line, L, (144, 0), empty)), 145)
        self.assertIsNone(spacetime_astar(line, L, (145, 0), empty))
        self.assertIsNone(spacetime_astar(frozenset({L, R}), L, R, empty))

    def test_no_reservations_matches_all_360_m3_distances(self):
        self.assertEqual(ACTIONS, ((1, 0), (0, 1), (-1, 0), (0, -1), (0, 0)))
        count = 0
        for name, free, missions in cases():
            for i, (start, goal) in enumerate(missions):
                with self.subTest(case=name, agent=i):
                    reference = astar(free, start, goal)
                    route = spacetime_astar(free, start, goal, ReservationTable(HORIZON))
                    self.assertEqual(len(route), len(reference))
                    review = validate(free, ((start, goal),), (route,), HORIZON)
                    self.assertEqual((review.status, review.W), ("ok", 0))
                    count += 1
        self.assertEqual(count, 360)
        print(f"Empty reservation table: {count}/360 arrival times match M3")
