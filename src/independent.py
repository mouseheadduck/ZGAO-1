"""Method A. Every route starts at tick zero, even if the team conflicts."""
from pathlib import Path

from .astar import astar
from .cases import Grid, HORIZON, Missions, Plan, get_case


def plan(free: Grid, missions: Missions, H: int) -> Plan:
    paths = []
    for i, (start, goal) in enumerate(missions):
        path = astar(free, start, goal)
        if path is None:
            return Plan(tuple(paths), i, "unreachable")
        if len(path) - 1 > H:
            return Plan(tuple(paths), i, "shortest path exceeds horizon")
        paths.append(path)
    return Plan(tuple(paths))


if __name__ == "__main__":
    from .trace import make_trace, write_trace

    cells, tasks = get_case("C1")
    trace = make_trace("C1", "A", cells, tasks, HORIZON, plan(cells, tasks, HORIZON))
    write_trace(Path("artifacts/cross_A.json"), trace)
    print("C1 A", trace["status"], trace["conflicts"], "D/W/T",
          trace["D"], trace["W"], trace["T"], "-> artifacts/cross_A.json")
