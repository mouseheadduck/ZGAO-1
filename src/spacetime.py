"""Space-time A* with unit moves, waiting and persistent goal occupancy."""
from heapq import heappop, heappush
from itertools import count

from .astar import manhattan
from .cases import Cell, DIRECTIONS, Grid, Route

State = tuple[Cell, int]
ACTIONS = DIRECTIONS + ((0, 0),)


class ReservationTable:
    """Times on directed edges refer to departure. H is inclusive."""

    def __init__(self, H: int):
        if type(H) is not int or H < 0:
            raise ValueError("invalid horizon")
        self.H = H
        self.vertices: set[State] = set()
        self.edges: set[tuple[Cell, Cell, int]] = set()

    def can_step(self, u: Cell, v: Cell, t: int) -> bool:
        return (0 <= t < self.H and (v, t + 1) not in self.vertices
                and (v, u, t) not in self.edges)

    def can_park(self, cell: Cell, arrival: int) -> bool:
        return (0 <= arrival <= self.H and
                all((cell, t) not in self.vertices for t in range(arrival, self.H + 1)))

    def reserve(self, route: Route) -> None:
        """Append an accepted route. Only real movements occupy directed edges."""
        if not route or len(route) > self.H + 1:
            raise ValueError("empty or late route")
        for t, cell in enumerate(route):
            self.vertices.add((cell, t))
            if t and route[t - 1] != cell:
                self.edges.add((route[t - 1], cell, t - 1))
        for t in range(len(route), self.H + 1):
            self.vertices.add((route[-1], t))


def spacetime_astar(free: Grid, start: Cell, goal: Cell,
                    table: ReservationTable) -> Route | None:
    """Find an earliest admissible first arrival under the current reservations."""
    if start not in free or goal not in free or (start, 0) in table.vertices:
        return None
    if start == goal:
        return (start,) if table.can_park(start, 0) else None

    h = manhattan(start, goal)
    if h > table.H:
        return None
    order = count()
    first = (start, 0)
    queue = [(h, h, next(order), first)]
    parent: dict[State, State | None] = {first: None}

    while queue:
        _, _, _, state = heappop(queue)
        cell, t = state
        if cell == goal:
            path = []
            while state is not None:
                path.append(state[0])
                state = parent[state]
            return tuple(reversed(path))

        x, y = cell
        for dx, dy in ACTIONS:
            nxt = (x + dx, y + dy)
            child = (nxt, t + 1)
            # Every route to this exact state costs t+1. Keep its first parent.
            if nxt not in free or child in parent:
                continue
            h = manhattan(nxt, goal)
            if t + 1 + h > table.H or not table.can_step(cell, nxt, t):
                continue
            # Entering a target is final. A future visit must block entry now.
            if nxt == goal and not table.can_park(goal, t + 1):
                continue
            parent[child] = state
            heappush(queue, (t + 1 + h, h, next(order), child))
    return None
