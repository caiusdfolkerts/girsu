"""Build, verify and query the Girsu chronology without network access."""

import argparse
from itertools import islice
import json
from pathlib import Path
import sqlite3

from .build import DATABASE, build
from .catalogues import DOWNLOADS, MATCHES
from .query import VIA, Chronology
from .report import coverage
from .verify import verify


def parser():
    cli = argparse.ArgumentParser(description=__doc__)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--db", type=Path, default=DATABASE)
    commands = cli.add_subparsers(dest="command", required=True)
    for name in ("build", "report"):
        commands.add_parser(name, parents=[common])
    audit = commands.add_parser("verify", parents=[common])
    audit.add_argument("--current", action="store_true", help="check a new corpus without the release pin")
    inspect = commands.add_parser("inspect", parents=[common])
    inspect.add_argument("source_id")
    inspect.add_argument("pointer", help="JSON pointer returned by a date or entry query")
    inspect.add_argument("--version-hash", help="require the source version from a saved handle")
    search = commands.add_parser("query", parents=[common], help="one JSON result per line")
    search.add_argument("result", choices=("dates", "entries", "sources", "attributed"))
    search.add_argument("--limit", type=int)
    filters = search.add_argument_group("filters combined on the same reading")
    filters.add_argument("--via", choices=tuple(VIA), help="follow a linked interval or relative date")
    for key in ("source-id", "ruler", "start", "end", "calendar", "month-name", "standard-month",
                "year-formula", "standard-formula", "year-rule", "year-basis", "year-status", "month-status",
                "kind", "role", "precision", "certainty", "date-id", "entry-id", "relation",
                "evidence-formula", "evidence-kind", "start-ref", "end-ref", "base-ref", "via-id"):
        filters.add_argument("--" + key)
    for key in ("year", "month", "day", "year-number", "month-number", "evidence-day"):
        filters.add_argument("--" + key, type=int)
    filters.add_argument("--intercalary", action=argparse.BooleanOptionalAction)
    external = search.add_argument_group("catalogue filters for attributed")
    for key in ("external-id", "provenience", "date", "raw", "original-id", "link-ref"):
        external.add_argument("--" + key)
    external.add_argument("--authority", choices=tuple(DOWNLOADS))
    external.add_argument("--match-by", choices=MATCHES)
    external.add_argument("--scope", choices=("origin", "alternative", "referenced", "start",
                                             "end", "period", "equivalence"))
    return cli


def run(args):
    command, path = args.pop("command"), args.pop("db")
    if command == "build":
        build(path)
        print(path)
        return
    if not path.is_file():
        raise ValueError(f"No index at {path}. Run python3 -m chronology build first.")
    with Chronology(path) as index:
        if command == "query":
            method = getattr(index, args.pop("result"))
            limit = args.pop("limit")
            if limit is not None and limit < 0:
                raise ValueError("limit must be nonnegative")
            filters = {k: v for k, v in args.items() if v is not None}
            for item in islice(method(**filters), limit):
                print(json.dumps(item, ensure_ascii=False))
            return
        if command == "verify":
            result = verify(index, pinned=not args["current"])
        elif command == "inspect":
            result = index.inspect(**args)
        else:
            result = coverage(index)
        print(json.dumps(result, indent=2, ensure_ascii=False, sort_keys=True))


def main():
    cli = parser()
    try:
        run(vars(cli.parse_args()))
    except (ValueError, TypeError, KeyError, IndexError, OSError, sqlite3.Error) as error:
        cli.error(str(error))


if __name__ == "__main__":
    main()
