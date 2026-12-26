"""Build and query the Girsu names sidecar. Search returns JSON Lines."""

import argparse
import json
import sqlite3
import sys
from pathlib import Path

from . import build
from .query import Index
from .report import report


def emit(value):
    print(json.dumps(value, ensure_ascii=False, sort_keys=True))


def main():
    parser = argparse.ArgumentParser(prog='python -m names', description=__doc__)
    parser.add_argument('--db', type=Path, default=Path('girsu-names.sqlite3'))
    parser.add_argument('--lexical', type=Path, default=Path('girsu-lexical.sqlite3'))
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('build')
    commands.add_parser('verify')
    commands.add_parser('variants').add_argument('authority')
    commands.add_parser('inspect').add_argument('id', type=int)
    commands.add_parser('report')
    search = commands.add_parser('search')
    for command in ('inspect', 'report', 'search'):
        commands.choices[command].add_argument(
            '--layer', choices=('default', 'canonical'), default='default'
        )
    search.add_argument(
        '--status',
        choices=('supported', 'candidate', 'conflict', 'unresolved', 'all'),
        default='supported',
    )
    search.add_argument('--origin', choices=('mention', 'text', 'all'), default='all')
    search.add_argument(
        '--category', choices=('person', 'place', 'deity', 'institution'), default=argparse.SUPPRESS
    )
    search.add_argument(
        '--normalized',
        default=argparse.SUPPRESS,
        help='exact supported label, without expanding variants',
    )
    for name in (
        'name',
        'component',
        'component-pos',
        'spelling',
        'raw',
        'search-form',
        'pos',
        'authority',
        'source',
        'owner',
        'pointer',
        'method',
        'entry',
        'role',
        'kind',
        'gazetteer',
    ):
        search.add_argument('--' + name, default=argparse.SUPPRESS)
    search.add_argument(
        '--via',
        choices=('mention', 'equal', 'inside', 'contains'),
        help='follow an accounting link through this relation to the cited mention',
    )
    search.add_argument('--line', type=int, default=argparse.SUPPRESS)
    group = search.add_mutually_exclusive_group()
    group.add_argument('--limit', type=int)
    group.add_argument('--count', action='store_true')
    args = vars(parser.parse_args())
    db, lexical, command = (args.pop(k) for k in ('db', 'lexical', 'command'))
    if command == 'build':
        emit(build.build(db, lexical, progress=lambda s: print(s, file=sys.stderr)))
        return
    with Index(db, lexical, verify=command == 'verify') as index:
        if command == 'verify':
            emit(index.counts)
        elif command == 'report':
            emit(report(index.db, **args))
        elif command == 'inspect':
            emit(index.inspect(args['id'], layer=args['layer']))
        elif command == 'variants':
            for row in index.variants(**args):
                emit(row)
        elif args.pop('count'):
            args.pop('limit')
            emit({'occurrences': index.count(**args)})
        else:
            for row in index.search(**args):
                emit(row)


if __name__ == '__main__':
    try:
        main()
    except (OSError, sqlite3.Error, ValueError, KeyError) as exc:
        sys.exit(f'names: {exc}')
