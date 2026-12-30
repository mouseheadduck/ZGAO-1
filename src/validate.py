"""Independent trajectory validation. No planner state or reservation queries."""
from dataclasses import dataclass
from itertools import combinations

from .cases import Cell, Grid, Missions, Routes


@dataclass(frozen=True)
class Conflict:
    kind: str
    t: int
    agents: tuple[int, int]
    cell: Cell | None = None
    # Directed movement of the lower ID, at the departure tick.
    edge: tuple[Cell, Cell] | None = None


@dataclass(frozen=True)
class Evaluation:
    status: str
    reason: str | None = None
    conflicts: tuple[Conflict, ...] | None = None
    arrivals: tuple[int, ...] | None = None
    D: int | None = None
    W: int | None = None
    T: int | None = None

    @property
    def first(self) -> Conflict | None:
        return self.conflicts[0] if self.conflicts else None

    @property
    def vertex(self) -> int | None:
        if self.conflicts is not None:
            return sum(c.kind == "vertex" for c in self.conflicts)
        return None

    @property
    def swap(self) -> int | None:
        if self.conflicts is not None:
            return sum(c.kind == "swap" for c in self.conflicts)
        return None


def _integer_pair(value) -> bool:
    return (isinstance(value, (tuple, list)) and len(value) == 2
            and all(type(axis) is int for axis in value))


def input_error(free: Grid, missions: Missions, H: int) -> str | None:
    """Input faults are distinct from route faults and planning failures."""
    if type(H) is not int or H < 0:
        return "input:horizon"
    if not missions:
        return "input:empty_missions"
    starts, goals = set(), set()
    for i, mission in enumerate(missions):
        if not isinstance(mission, (list, tuple)) or len(mission) != 2:
            return f"input:bad_mission id={i}"
        for name, cell, seen in zip(("start", "goal"), mission, (starts, goals)):
            if not _integer_pair(cell) or min(cell) < 0 or tuple(cell) not in free:
                return f"input:blocked_{name} id={i}"
            if tuple(cell) in seen:
                return f"input:duplicate_{name} id={i}"
            seen.add(tuple(cell))
    return None


def _conflicts(paths: Routes, end: int) -> tuple[Conflict, ...]:
    """Park after first arrival. Distinct goals preclude later conflicts."""
    padded = [p + (p[-1],) * (end + 1 - len(p)) for p in paths]
    events = []
    for t in range(end + 1):
        for i, j in combinations(range(len(padded)), 2):
            p, q = padded[i], padded[j]
            if p[t] == q[t]:
                events.append(Conflict("vertex", t, (i, j), cell=p[t]))
            elif t < end and p[t] == q[t + 1] and q[t] == p[t + 1]:
                events.append(Conflict("swap", t, (i, j), edge=(p[t], q[t])))
    return tuple(events)


def validate(free: Grid, missions: Missions, paths: Routes, H: int) -> Evaluation:
    """Check the whole output before counting any pairwise conflicts."""
    reason = input_error(free, missions, H)
    if reason:
        return Evaluation("invalid", reason)
    if not isinstance(paths, (tuple, list)) or len(paths) != len(missions):
        return Evaluation("invalid", "path_count")

    normalized = []
    distance = waits = 0
    for i, ((start, goal), path) in enumerate(zip(missions, paths)):
        if not isinstance(path, (tuple, list)) or not path:
            return Evaluation("invalid", f"empty_path id={i}")
        if len(path) - 1 > H:
            return Evaluation("invalid", f"deadline id={i} t={len(path) - 1}")
        points = []
        for t, raw in enumerate(path):
            if not _integer_pair(raw):
                return Evaluation("invalid", f"bad_cell id={i} t={t} cell={raw!r}")
            cell = tuple(raw)
            if min(cell) < 0 or cell not in free:
                return Evaluation("invalid", f"outside_free id={i} t={t} cell={cell}")
            if t == 0 and cell != tuple(start):
                return Evaluation("invalid", f"wrong_start id={i}")
            if cell == tuple(goal) and t < len(path) - 1:
                return Evaluation("invalid", f"after_goal id={i} t={t}")
            if t:
                x, y = points[-1]
                step = abs(x - cell[0]) + abs(y - cell[1])
                if step > 1:
                    return Evaluation("invalid", f"illegal_step id={i} t={t}")
                distance += step
                waits += int(step == 0)
            points.append(cell)
        if points[-1] != tuple(goal):
            return Evaluation("invalid", f"wrong_goal id={i}")
        normalized.append(tuple(points))

    arrivals = tuple(len(p) - 1 for p in normalized)
    if distance + waits != sum(arrivals):
        raise RuntimeError("arrival accounting mismatch")
    end = max(arrivals)
    events = _conflicts(tuple(normalized), end)
    return Evaluation("conflict" if events else "ok", conflicts=events,
                      arrivals=arrivals, D=distance, W=waits, T=end)
