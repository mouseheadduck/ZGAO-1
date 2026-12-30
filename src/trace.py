"""Evaluate planner outputs outside the timer and store lossless JSON traces."""
import json
from dataclasses import asdict
from pathlib import Path

from .cases import Grid, Missions, Plan
from .validate import Evaluation, input_error, validate


def assess(free: Grid, missions: Missions, H: int, result: Plan) -> Evaluation:
    """A correctly reported incomplete prefix has no team metrics."""
    if result.failed_id is None and result.reason is None:
        return validate(free, missions, result.paths, H)
    problem = input_error(free, missions, H)
    if problem:
        return Evaluation("invalid", problem)
    i = result.failed_id
    if (type(i) is not int or i != len(result.paths) or i >= len(missions)
            or not result.reason):
        return Evaluation("invalid", "inconsistent failure metadata")
    if i:
        prefix = validate(free, missions[:i], result.paths, H)
        if prefix.status == "invalid":
            return Evaluation("invalid", f"bad prefix: {prefix.reason}")
    return Evaluation("no_plan", result.reason)


def make_trace(case_id: str, method: str, free: Grid, missions: Missions,
               H: int, result: Plan, *, error: str | None = None) -> dict:
    review = Evaluation("error", error) if error else assess(free, missions, H, result)
    return {
        "case_id": case_id, "method": method, "H": H,
        "width": max(x for x, _ in free) + 1, "height": max(y for _, y in free) + 1,
        "free": sorted(free, key=lambda c: (c[1], c[0])),
        "missions": missions, "paths": result.paths,
        "status": review.status, "failed_id": result.failed_id, "reason": review.reason,
        "arrivals": review.arrivals, "D": review.D, "W": review.W, "T": review.T,
        "vertex": review.vertex, "swap": review.swap,
        "conflicts": (None if review.conflicts is None else
                      [asdict(c) for c in review.conflicts]),
    }


def write_trace(path: Path, trace: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # One field per line keeps grid coordinates together for visual inspection.
    fields = [json.dumps(key) + ": " + json.dumps(value, ensure_ascii=False, allow_nan=False)
              for key, value in trace.items()]
    path.write_text("{\n  " + ",\n  ".join(fields) + "\n}\n", encoding="utf-8", newline="\n")
