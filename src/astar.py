"""Single-agent four-neighbour A* with a fixed, reproducible tie break."""
from heapq import heappop, heappush
from itertools import count

from .cases import Cell, DIRECTIONS, Grid, Route


def manhattan(a: Cell, b: Cell) -> int:
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def astar(free: Grid, start: Cell, goal: Cell) -> Route | None:
    if start not in free or goal not in free:
        return None

    order = count()
    initial = manhattan(start, goal)
    queue = [(initial, initial, next(order), start)]
    best = {start: 0}
    parent = {}
    while queue:
        f, h, _, cell = heappop(queue)
        g = f - h
        if best[cell] != g:
            continue  # A better entry superseded this one.
        if cell == goal:
            path = [cell]
            while cell != start:
                cell = parent[cell]
                path.append(cell)
            return tuple(reversed(path))

        x, y = cell
        for dx, dy in DIRECTIONS:
            nxt = (x + dx, y + dy)
            cost = g + 1
            if nxt not in free or (nxt in best and cost >= best[nxt]):
                continue
            parent[nxt] = cell
            best[nxt] = cost
            h = manhattan(nxt, goal)
            heappush(queue, (cost + h, h, next(order), nxt))
    return None
