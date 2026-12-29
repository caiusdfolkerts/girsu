"""Build, verify and query a local Girsu catalogue."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from . import Catalogue
from .common import ROOT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=Path("girsu-enrichment.sqlite3"))
    commands = parser.add_subparsers(dest="command", required=True)
    new = commands.add_parser("build", help="build offline from the supplied data")
    new.add_argument("--evidence", type=Path, default=ROOT / "evidence")
    new.add_argument("--replace", action="store_true", help="replace a previous enrichment database")
    new.add_argument("--verbose", action="store_true")
    entry = commands.add_parser("entry", help="read a catalogue entry by P number or unambiguous alias")
    entry.add_argument("term")
    entry.add_argument("--json", action="store_true", help="return the structured catalogue entry")
    export = commands.add_parser("export", help="regenerate the catalogue and work files")
    export.add_argument("directory", nargs="?", type=Path, default=ROOT/"data")
    get = commands.add_parser("get", help="display a tablet dossier")
    get.add_argument("source_id")
    get.add_argument("--works", action="store_true")
    find = commands.add_parser("find", help="find tablets by identifier or publication designation")
    find.add_argument("term")
    find.add_argument("--field", help="restrict to a scheme or field, e.g. bdtns or museum_no")
    find.add_argument("--accepted-only", action="store_true")
    works = commands.add_parser("works", help="resolve a work label, title, ISBN or DOI")
    works.add_argument("label")
    work = commands.add_parser("work", help="display work metadata and its cited tablets")
    work.add_argument("key")
    work.add_argument("--include-parts", action="store_true")
    work.add_argument("--include-candidates", action="store_true")
    work.add_argument("--include-context", action="store_true",
                      help="also include references to collections, inventory ranges and groups")
    work.add_argument("--metadata-only", action="store_true")
    work.add_argument("--tablets-only", action="store_true", help="list only the distinct P numbers")
    work.add_argument("--at", metavar="LOCATOR", help="restrict citations to a supplied reference, page or plate")
    media = commands.add_parser("resources", help="show links, credits and rights")
    media.add_argument("source_id")
    media.add_argument("--kind")
    relation = commands.add_parser("related", help="show reported outgoing and incoming links")
    relation.add_argument("target")
    review = commands.add_parser("review", help="inspect discrepancies and warnings")
    review.add_argument("source_id", nargs="?")
    review.add_argument("--kind")
    check = commands.add_parser("verify", help="test catalogue and evidence integrity offline")
    check.add_argument("--evidence", type=Path, default=ROOT / "evidence")
    check.add_argument("--repository", type=Path, help="also verify canonical Girsu input hashes")
    check.add_argument("--data", type=Path, help="compare the exported entries and work records as well")
    report = commands.add_parser("report", help="write the coverage and review files")
    report.add_argument("directory", type=Path)
    report.add_argument("--data", type=Path, help="read the matching catalogue export for faster reporting")
    args = parser.parse_args()
    if args.command == "build":
        from .build import build
        def log(name, n):
            print(name, n, file=sys.stderr, flush=True)
        try:
            n = build(args.db, args.evidence, log if args.verbose else None, replace=args.replace)
        except FileExistsError as exc:
            parser.error(str(exc))
        print(f"Built {args.db} with {n:,} Girsu records")
        return
    if not args.db.is_file():
        parser.error(f"Missing database {args.db}. Run build first or supply --db before the command.")
    with Catalogue(args.db) as c:
        try:
            if args.command == "entry":
                data = c.entry(c.resolve(args.term))
                if not args.json:
                    from .display import markdown
                    print(markdown(data, c.works), end="")
                    return
            elif args.command == "export":
                from .entry import export as export_catalogue
                data = export_catalogue(c, args.directory)
            elif args.command == "get":
                data = c.get(args.source_id, works=args.works)
            elif args.command == "find":
                data = c.find(args.term, field=args.field, include_candidates=not args.accepted_only)
            elif args.command == "works":
                data = c.find_work(args.label)
            elif args.command == "work":
                if args.metadata_only and (args.tablets_only or args.at is not None):
                    parser.error("--metadata-only does not take --at or --tablets-only.")
                key = c.resolve_work(args.key)
                options = dict(include_parts=args.include_parts, include_candidates=args.include_candidates,
                               include_context=args.include_context, reference=args.at)
                if args.tablets_only:
                    data = c.work_tablets(key, **options)
                else:
                    data = c.work(key, metadata_only=args.metadata_only, **options)
            elif args.command == "related":
                data = c.related(args.target)
            elif args.command == "resources":
                data = c.resources(args.source_id, args.kind)
            elif args.command == "review":
                data = c.review(args.source_id, args.kind)
            elif args.command == "verify":
                from .verify import verify
                data = verify(c, args.evidence, args.repository)
                if args.data:
                    from .audit import audit
                    data["export"] = audit(c, args.data)
            else:
                from .report import report
                data = report(c, args.directory, args.data)
        except KeyError as exc:
            parser.error(f"Unknown key {exc}")
        except ValueError as exc:
            if args.command in ("entry", "work"):
                parser.error(str(exc))
            raise
        print(json.dumps(data, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except BrokenPipeError:
        pass
