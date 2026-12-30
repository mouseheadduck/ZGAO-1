"""Method B. Input order is final. No repair, resampling or reprioritization."""
from .cases import Grid, Missions, Plan
from .spacetime import ReservationTable, spacetime_astar


def plan(free: Grid, missions: Missions, H: int) -> Plan:
    table = ReservationTable(H)
    paths = []
    for i, (start, goal) in enumerate(missions):
        path = spacetime_astar(free, start, goal, table)
        if path is None:
            reason = f"no route under fixed reservations by H={H}"
            return Plan(tuple(paths), i, reason)
        table.reserve(path)
        paths.append(path)
    return Plan(tuple(paths))
