"""Build or verify the additive chronology, or print corpus counts."""

import argparse
import json
from pathlib import Path

from .build import DATABASE, build
from .query import Chronology
from .report import coverage
from .verify import verify


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["build", "verify", "report"])
    parser.add_argument("--db", type=Path, default=DATABASE)
    parser.add_argument("--current", action="store_true", help="verify a new corpus without the release pin")
    args = parser.parse_args()
    if args.current and args.command != "verify":
        parser.error("--current applies only to verify")
    if args.command == "build":
        build(args.db)
        print(args.db)
        return
    with Chronology(args.db) as index:
        result = verify(index, pinned=not args.current) if args.command == "verify" else coverage(index)
        print(json.dumps(result, indent=2, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
