"""Command-line interface for the record integrity checker."""

import argparse
from pathlib import Path
import sys

from .checker import check
from .gitio import Repo
from .manifest import write


def main(argv: list[str] | None = None) -> int:
    """Run the record integrity CLI."""
    parser = argparse.ArgumentParser(prog="se-scientific-record-kit")
    sub = parser.add_subparsers(dest="command", required=True)

    p_check = sub.add_parser(
        "check", help="verify scientific record integrity (read-only)"
    )
    p_check.add_argument(
        "--repo",
        type=Path,
        default=Path("."),
        help="repository to check (default: current)",
    )
    p_check.add_argument("--head", default="HEAD", help="state to check")
    p_check.add_argument("--base", default=None, help="trusted prior state of main")

    p_manifest = sub.add_parser(
        "manifest", help="generate SHA256SUMS for a record directory"
    )
    p_manifest.add_argument("directory", type=Path)

    args = parser.parse_args(argv)

    if args.command == "manifest":
        print(write(args.directory))
        return 0

    report = check(Repo(args.repo), head=args.head, base=args.base)
    for finding in report.warnings:
        print(f"WARNING {finding}")
    for finding in report.errors:
        print(f"ERROR {finding}", file=sys.stderr)
    print(
        "record integrity: "
        + ("OK" if report.ok else f"FAILED ({len(report.errors)} errors)")
    )
    return 0 if report.ok else 1
