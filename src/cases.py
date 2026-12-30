"""Immutable problem fixtures and the interface shared by both planners.

A cell is (x, y) with the origin in the top left. A route starts at t=0 and
ends at first arrival. A failed plan contains only the completed ID prefix.
"""
from dataclasses import dataclass
from types import MappingProxyType
from typing import Protocol

from checks.preflight import HORIZON, cases

Cell = tuple[int, int]
Grid = frozenset[Cell]
Mission = tuple[Cell, Cell]
Missions = tuple[Mission, ...]
Route = tuple[Cell, ...]
Routes = tuple[Route, ...]

# Deterministic expansion order. The space-time search appends a wait.
DIRECTIONS = ((1, 0), (0, 1), (-1, 0), (0, -1))


@dataclass(frozen=True)
class Plan:
    paths: Routes
    failed_id: int | None = None
    reason: str | None = None


class Planner(Protocol):
    def __call__(self, free: Grid, missions: Missions, H: int) -> Plan:
        ...


# Keep hand examples outside the 90 benchmark cases, in the specified ID order.
MICRO = MappingProxyType({
    "C1": (
        frozenset((x, y) for x in range(5) for y in range(5) if x == 2 or y == 2),
        (((0, 2), (4, 2)), ((2, 0), (2, 4))),
    ),
    "C2": (
        frozenset({(0, 0), (1, 0)}),
        (((0, 0), (1, 0)), ((1, 0), (0, 0))),
    ),
    "C3": (
        frozenset({(x, 0) for x in range(5)} | {(2, 1)}),
        (((0, 0), (4, 0)), ((2, 1), (2, 0))),
    ),
    "C4": (
        frozenset((x, y) for x in range(3) for y in range(2)),
        (((0, 0), (2, 0)), ((0, 1), (2, 1))),
    ),
    "C5": (
        frozenset({(0, 0), (1, 0), (2, 0), (1, 1)}),
        (((0, 0), (2, 0)), ((2, 0), (0, 0))),
    ),
})


def get_case(case_id: str) -> tuple[Grid, Missions]:
    if case_id in MICRO:
        return MICRO[case_id]
    for name, free, missions in cases():
        if name == case_id:
            return free, missions
    raise ValueError(f"unknown case: {case_id}")
