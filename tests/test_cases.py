import unittest
from itertools import product

from src.cases import DIRECTIONS, HORIZON, MICRO, Plan, cases, get_case


class CaseTests(unittest.TestCase):
    def test_frozen_inputs(self):
        expected = {f"{m}-{n}-{d}-{r}" for m, n, d, r in
                    product("SDN", (2, 4, 6), "FX", range(5))}
        seen, total = set(), 0
        for name, free, missions in cases():
            self.assertNotIn(name, seen)
            seen.add(name)
            kind, n, mode, _ = name.split("-")
            self.assertIsInstance(free, frozenset)
            self.assertIsInstance(missions, tuple)
            self.assertEqual(len(missions), int(n))
            self.assertEqual(len(free), {"S": 209, "D": 167, "N": 161}[kind])
            self.assertTrue(all(0 <= x < 17 and 0 <= y < 13 for x, y in free))
            for i, (a, b) in enumerate(missions):
                self.assertTrue(a in free and b in free)
                self.assertEqual(a[1], b[1])
                direction = (15, 1) if mode == "X" and i % 2 else (1, 15)
                self.assertEqual((a[0], b[0]), direction)
                total += 1
        self.assertEqual(seen, expected)
        self.assertEqual((len(seen), total, HORIZON), (90, 360, 144))

    def test_orientation_and_order(self):
        self.assertEqual(DIRECTIONS, ((1, 0), (0, 1), (-1, 0), (0, -1)))
        free, missions = get_case("N-4-X-0")
        self.assertEqual(missions, (((1, 5), (15, 5)), ((15, 7), (1, 7)),
                                    ((1, 2), (15, 2)), ((15, 10), (1, 10))))
        self.assertEqual([(8, y) for y in range(13) if (8, y) in free], [(8, 6)])

    def test_micro_fixtures_and_prefix(self):
        self.assertEqual(list(MICRO), ["C1", "C2", "C3", "C4", "C5"])
        for name, count in zip(MICRO, (9, 2, 6, 6, 4)):
            free, missions = get_case(name)
            self.assertEqual((len(free), len(missions)), (count, 2))
            self.assertTrue(all(a in free and b in free for a, b in missions))
        with self.assertRaises(ValueError):
            get_case("N-4-X-5")
        result = Plan((((0, 0), (1, 0)),), 1, "no route")
        self.assertEqual((len(result.paths), result.failed_id, result.reason),
                         (1, 1, "no route"))
