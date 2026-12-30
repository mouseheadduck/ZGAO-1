"""Frozen ZGAO-1 v0.1 fixtures. Run with ordinary Python 3.10+.

This checks the input design. The serial witness is deliberately slow and
must never be substituted for the planner or used to repair its output.
"""
from collections import deque
from itertools import combinations, product

ROWS = (
    (5, 7, 2, 10, 4, 8),
    (6, 3, 9, 11, 5, 1),
    (1, 10, 8, 4, 6, 2),
    (9, 3, 11, 7, 2, 5),
    (4, 8, 7, 6, 1, 10),
)
HORIZON = 144


def rect(left, right, top, bottom):
    return frozenset(product(range(left, right + 1), range(top, bottom + 1)))


def cases():
    """Yield case ID, walkable cells, and ordered (start, goal) pairs."""
    grid = rect(0, 16, 0, 12)
    sparse = rect(4, 5, 2, 4) | rect(11, 12, 8, 10)
    dense = (sparse | rect(4, 5, 8, 10) | rect(11, 12, 2, 4)
             | rect(7, 9, 1, 5) | rect(7, 9, 7, 11))
    narrow = dense | rect(7, 9, 0, 0) | rect(7, 9, 12, 12)
    for kind, walls in [('S', sparse), ('D', dense), ('N', narrow)]:
        for count, mode, r in product((2, 4, 6), 'FX', range(5)):
            missions = []
            for i, y in enumerate(ROWS[r][:count]):
                x = 15 if mode == 'X' and i % 2 else 1
                missions.append(((x, y), (16 - x, y)))
            yield f'{kind}-{count}-{mode}-{r}', grid - walls, tuple(missions)


def bfs(free, start, goal):
    queue, seen = deque([(start, 0)]), {start}
    while queue:
        (x, y), cost = queue.popleft()
        if (x, y) == goal:
            return cost
        for cell in ((x, y+1), (x, y-1), (x-1, y), (x+1, y)):
            if cell in free and cell not in seen:
                seen.add(cell)
                queue.append((cell, cost+1))
    raise ValueError(f'Unreachable: {start} -> {goal}')


def serial_witness(missions):
    """Move one agent at a time using the two side lanes and middle street."""
    paths, elapsed = [], 0
    for start, goal in missions:
        x, y = start
        lane = 2 if x == 1 else 14
        path = [start] * (elapsed + 1)
        for a, b in [(lane, y), (lane, 6), (16-lane, 6), (16-lane, y), goal]:
            assert x == a or y == b
            while (x, y) != (a, b):
                x += (x < a) - (x > a)
                y += (y < b) - (y > b)
                path.append((x, y))
        elapsed = len(path) - 1
        paths.append(path)
    return paths


def check_witness(free, missions, paths):
    assert len(paths) == len(missions)
    end = max(map(len, paths)) - 1
    assert end <= HORIZON
    padded = []
    for (start, goal), path in zip(missions, paths):
        assert path[0] == start and path[-1] == goal and goal not in path[:-1]
        assert set(path) <= free
        for (x, y), (u, v) in zip(path, path[1:]):
            assert abs(x-u) + abs(y-v) <= 1
        padded.append(path + [goal] * (end + 1 - len(path)))
    for p, q in combinations(padded, 2):
        assert all(a != b for a, b in zip(p, q))
        assert all((p[t], p[t+1]) != (q[t+1], q[t]) for t in range(end))
    return end


def main():
    if not __debug__:
        raise RuntimeError('Run without -O so assertions are enabled.')
    ids, peak, total = set(), 0, 0
    sums = {key: [0, 0, 0] for key in 'SDN'}
    for name, free, missions in cases():
        kind, count, mode, _ = name.split('-')
        assert name not in ids and len(missions) == int(count)
        ids.add(name)
        assert len(free) == {'S': 209, 'D': 167, 'N': 161}[kind]
        points = {p for pair in missions for p in pair}
        assert len(points) == 2 * len(missions) and points <= free
        lengths = [bfs(free, a, b) for a, b in missions]
        total += len(lengths)
        if mode == 'F':
            sums[kind][int(count)//2-1] += sum(lengths)
        end = check_witness(free, missions, serial_witness(missions))
        peak = max(peak, end)
    assert sums == {'S': [158, 310, 460], 'D': [176, 346, 514], 'N': [188, 382, 578]}
    assert (len(ids), total, peak) == (90, 360, 118)
    print('INPUT PASS | 90 cases | 360 routes reachable | 90 serial witnesses')
    print('Max serial makespan: 118 ticks | horizon: 144')
    print('BFS totals by map for F (2/4/6):', sums)
    print('No planner benchmark has been run by this script.')


if __name__ == '__main__':
    main()
