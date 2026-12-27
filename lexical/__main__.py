"""Command line for fetch, build, update, verify, search and evidence inspection."""
import argparse
import json
from pathlib import Path
import sqlite3
import sys

from . import build
from .conventions import COMPLETIONS
from .query import Index, LAYERS, ROUTES, SINGLE_ROUTES
from .report import inventory, report


def emit(value):
    print(json.dumps(value, ensure_ascii=False, sort_keys=True))


def arguments():
    parser = argparse.ArgumentParser(prog='python -m lexical', description=__doc__)
    parser.add_argument('--db', type=Path, default=Path('girsu-lexical.sqlite3'))
    commands = parser.add_subparsers(dest='command', required=True)
    for command in ('fetch', 'build', 'update'):
        p = commands.add_parser(command)
        p.add_argument('--resources', type=Path, default=Path('resources'))
    commands.add_parser('verify')
    commands.add_parser('report')
    p = commands.add_parser('inventory')
    kinds = p.add_mutually_exclusive_group()
    kinds.add_argument('--kind', default='item')
    kinds.add_argument('--all-kinds', dest='kind', action='store_const', const=None)
    p.add_argument('--layer', choices=LAYERS, default='default')
    p = commands.add_parser('forms')
    p.add_argument('spelling')
    p.add_argument('--marked', action='store_true')
    p = commands.add_parser('entry')
    p.add_argument('identifier')
    p = commands.add_parser('inspect')
    p.add_argument('source')
    p.add_argument('pointer')
    p.add_argument('--layer', choices=LAYERS, default='default')
    p = commands.add_parser('search')
    for name in ('source','pointer','owner','kind','code','value','expression','technical','key',
                 'resolution','location','lemma','meaning','identifier','sense','pos','epos',
                 'norm','base','morph','cont','lang','node','ref','form','aform','exoprj',
                 'search_form','value_code','state','segm','xpos'):
        p.add_argument('--'+name.replace('_','-'), default=argparse.SUPPRESS)
    p.add_argument('--completion', choices=('administrative', *COMPLETIONS),
                   help='require coverage of the full field, unmarked unless --marked')
    p.add_argument('--analysis', choices=('word','psu','cof','form','mtaac'), default=argparse.SUPPRESS)
    p.add_argument('--scope', choices=('whole','part'), default=argparse.SUPPRESS)
    p.add_argument('--layer', choices=LAYERS, default='default')
    evidence = p.add_mutually_exclusive_group()
    evidence.add_argument('--level', choices=ROUTES, help='include this and stronger evidence classes')
    evidence.add_argument('--route', choices=SINGLE_ROUTES, help='require exactly this evidence class')
    p.add_argument('--marked', action='store_true', help='include damaged or qualified spellings')
    p.add_argument('--passage', action='store_true', help='search cited context, not designations')
    p.add_argument('--also-lemma', action='append', default=[])
    out = p.add_mutually_exclusive_group()
    out.add_argument('--count', choices=('field','object','accounting','source','span'))
    out.add_argument('--accounting', action='store_true', help='group matching fields by enclosing object')
    p.add_argument('--limit', type=int)
    return vars(parser.parse_args())


def main():
    args = arguments()
    command, path = args.pop('command'), args.pop('db')
    if command == 'fetch':
        build.resources(args['resources'], download=True)
        emit(build.ARCHIVES)
    elif command in ('build','update'):
        emit(build.build(path, args['resources'], update=command == 'update',
                         progress=lambda s: print(s, file=sys.stderr, flush=True)))
    elif command == 'verify':
        emit(build.verify(path))
    else:
        with Index(path) as index:
            if command == 'report':
                emit(report(index.db))
            elif command == 'inventory':
                for result in inventory(index.db, **args):
                    emit(result)
            elif command == 'forms':
                for result in index.forms(**args):
                    emit(result)
            elif command == 'entry':
                for result in index.entry(**args):
                    emit(result)
            elif command == 'inspect':
                emit(index.inspect(**args))
            else:
                count, limit = args.pop('count'), args.pop('limit')
                search = index.accounting if args.pop('accounting') else index.search
                args['also'] = [{'lemma': v} for v in args.pop('also_lemma')]
                if count:
                    if limit is not None:
                        raise ValueError('--limit cannot be combined with --count')
                    emit({count: index.count(by=count, **args)})
                else:
                    for result in search(limit=limit, **args):
                        emit(result)


if __name__ == '__main__':
    try:
        main()
    except (OSError, sqlite3.Error, ValueError, KeyError) as exc:
        sys.exit(f'lexical: {exc}')
