"""Demonstration command line.

    python -m railconfirm.demo build [--out ../data/demo] [--if-stale]

Exit codes: 0 success, 1 refused, 2 usage error.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from railconfirm.config import REPO_ROOT
from railconfirm.demo.build import DemoBuild, build_demo, is_current
from railconfirm.demo.world import DEMO_SEED
from railconfirm.domain.exceptions import RailConfirmError

DEFAULT_OUTPUT = REPO_ROOT / "data" / "demo"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m railconfirm.demo",
        description="Build the labelled synthetic demonstration (ADR-0053).",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build", help="generate rows, fit, evaluate, write artifacts")
    build.add_argument("--out", type=Path, default=DEFAULT_OUTPUT, help="output directory")
    build.add_argument("--seed", type=int, default=DEMO_SEED)
    build.add_argument(
        "--if-stale",
        action="store_true",
        help="do nothing when the output was already built by this code and seed",
    )
    return parser


def describe(build: DemoBuild) -> str:
    lines = [
        f"Built the synthetic demonstration in {build.directory}",
        f"  rows generated : {build.rows} (all marked is_synthetic)",
        f"  estimator      : {build.estimator} (comparison verdict: {build.comparison_outcome})",
    ]
    for version, card in build.scorecards.items():
        lines.append(
            f"  {version:<19}: event Brier {card.event_brier} against base rate "
            f"{card.event_baseline_brier} on generated rows"
        )
    lines += [
        f"  model card     : {build.model_card_path}",
        "These figures describe invented data. They are not railway accuracy.",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.if_stale and is_current(args.out, seed=args.seed):
        print(f"The synthetic demonstration in {args.out} is up to date.")
        return 0
    try:
        print(describe(build_demo(args.out, seed=args.seed)))
    except RailConfirmError as exc:
        print(f"Refused: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
