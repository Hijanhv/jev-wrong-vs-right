"""Score the wrong way and the right way against the real Jev API.

export TYPESAFE_API_KEY=...
python run.py                 # everything
python run.py dates counting  # only these
"""

import argparse
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from typesafe_sdk import TypeSafeClient

from experiments import EXPERIMENTS, Experiment

MODEL = "jev-1.16.0"  # Pinned, because an alias like jev-latest can change under you.


def score(client: TypeSafeClient, experiment: Experiment, pool: ThreadPoolExecutor) -> dict:
    result = {"cases": len(experiment.cases), "lesson": experiment.lesson, "misses": {}}
    for way in ("wrong", "right"):
        ask = getattr(experiment, way)
        waiting = [pool.submit(ask, client, state) for state, _ in experiment.cases]
        answers = [answer.result() for answer in waiting]
        misses = [
            {"input": state, "expected": expected, "got": got}
            for (state, expected), got in zip(experiment.cases, answers, strict=True)
            if got != expected
        ]
        result[way] = len(experiment.cases) - len(misses)
        result["misses"][way] = misses
    return result


def main() -> int:
    names = [experiment.name for experiment in EXPERIMENTS]
    parser = argparse.ArgumentParser(description="Score wrong and right ways to use Jev.")
    parser.add_argument("only", nargs="*", metavar="NAME", help=f"any of: {', '.join(names)}")
    parser.add_argument("--model", default=MODEL)
    args = parser.parse_args()
    if unknown := set(args.only) - set(names):
        parser.error(f"unknown experiment: {', '.join(sorted(unknown))}")
    if not os.environ.get("TYPESAFE_API_KEY", "").strip():
        print("Set TYPESAFE_API_KEY first. Get one at https://console.typesafe.ai", file=sys.stderr)
        return 1

    chosen = [e for e in EXPERIMENTS if not args.only or e.name in args.only]
    results = {}
    with TypeSafeClient(model=args.model) as client, ThreadPoolExecutor(4) as pool:
        print(f"{'':<20}{'wrong way':>10}{'right way':>11}")
        for experiment in chosen:
            row = results[experiment.name] = score(client, experiment, pool)
            total = row["cases"]
            print(f"{experiment.name:<20}{row['wrong']:>7}/{total}{row['right']:>8}/{total}")

    if not args.only:  # A partial run should not replace a full one.
        path = Path("results") / f"{args.model}.json"
        path.parent.mkdir(exist_ok=True)
        report = {"model": args.model, "date": date.today().isoformat(), "results": results}
        path.write_text(json.dumps(report, indent=2) + "\n")
        print(f"\nsaved to {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
