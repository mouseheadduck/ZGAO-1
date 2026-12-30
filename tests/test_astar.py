import unittest
from collections import deque

from src.astar import astar
from src.cases import HORIZON, cases
from src.validate import validate


def bfs_distance(free, start, goal):
    """Independent oracle. No search helpers, preflight answers or fixed paths."""
    frontier = deque([start])
    depth = {start: 0}
    while frontier:
        x, y = frontier.popleft()
        d = depth[x, y]
        if (x, y) == goal:
            return d
        for cell in ((x - 1, y), (x, y - 1), (x, y + 1), (x + 1, y)):
            if cell not in depth and cell in free:
                depth[cell] = d + 1
                frontier.append(cell)
    return None


class AStarTests(unittest.TestCase):
    def test_identity(self):
        self.assertEqual(astar(frozenset({(2, 3)}), (2, 3), (2, 3)), ((2, 3),))

    def test_isolation_and_blocked_endpoint(self):
        free = frozenset({(0, 0), (2, 0), (1, 1)})
        self.assertIsNone(astar(free, (0, 0), (2, 0)))
        self.assertIsNone(astar(free, (0, 0), (1, 0)))
        self.assertIsNone(astar(free, (1, 0), (1, 0)))

    def test_right_before_down_and_down_before_up(self):
        free = frozenset((x, y) for x in range(3) for y in range(3))
        for _ in range(5):
            self.assertEqual(astar(free, (0, 0), (2, 2)),
                             ((0, 0), (1, 0), (2, 0), (2, 1), (2, 2)))
            self.assertEqual(astar(free - {(1, 1)}, (0, 1), (2, 1)),
                             ((0, 1), (0, 2), (1, 2), (2, 2), (2, 1)))

    def test_360_distances_and_trajectories(self):
        sums = {mode: {kind: [0, 0, 0] for kind in "SDN"} for mode in "FX"}
        checked = 0
        for name, free, missions in cases():
            kind, n, mode, _ = name.split("-")
            for i, (start, goal) in enumerate(missions):
                with self.subTest(case=name, agent=i):
                    reference = bfs_distance(free, start, goal)
                    route = astar(free, start, goal)
                    self.assertIsNotNone(route)
                    self.assertEqual(len(route) - 1, reference)
                    report = validate(free, ((start, goal),), (route,), HORIZON)
                    self.assertEqual((report.status, report.D, report.W, report.T),
                                     ("ok", reference, 0, reference))
                    sums[mode][kind][int(n) // 2 - 1] += report.D
                    checked += 1
        self.assertEqual(checked, 360)
        expected = {"S": [158, 310, 460], "D": [176, 346, 514], "N": [188, 382, 578]}
        self.assertEqual(sums["F"], expected)
        self.assertEqual(sums["X"], expected)
        print(f"Independent BFS and trajectory checks: {checked}/360. Totals: {sums}")
