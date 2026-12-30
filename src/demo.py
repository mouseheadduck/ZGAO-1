"""Save raw, independently checked traces for one named input."""
import argparse
from pathlib import Path

from . import independent, prioritized
from .cases import HORIZON, Planner, get_case
from .trace import make_trace, write_trace

METHODS: dict[str, Planner] = {"A": independent.plan, "B": prioritized.plan}


def demo(case_id: str, methods: list[str], directory: Path) -> list[dict]:
    free, missions = get_case(case_id)
    records = []
    for method in methods:
        result = METHODS[method](free, missions, HORIZON)
        data = make_trace(case_id, method, free, missions, HORIZON, result)
        path = directory / f"{case_id}_{method}.json"
        write_trace(path, data)
        records.append(data)
        print(f"{case_id} {method} {data['status']} | "
              f"arrivals={data['arrivals']} D/W/T={data['D']}/{data['W']}/{data['T']} "
              f"vertex={data['vertex']} swap={data['swap']} | {path.as_posix()}")
        if data["conflicts"]:
            print("  first:", data["conflicts"][0])
        if data["reason"]:
            print(f"  failed_id={result.failed_id} prefix={len(result.paths)} "
                  f"reason={data['reason']}")
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", required=True)
    parser.add_argument("--methods", nargs="+", choices=tuple(METHODS), default=["A", "B"])
    args = parser.parse_args()
    try:
        records = demo(args.case, args.methods, Path("artifacts"))
    except ValueError as exc:
        parser.error(str(exc))
    if any(r["status"] in ("invalid", "error") or
           (r["method"] == "B" and r["status"] == "conflict") for r in records):
        raise SystemExit("invalid output saved for diagnosis")


if __name__ == "__main__":
    main()
