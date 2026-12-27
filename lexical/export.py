"""Portable, field-grained evidence for readers without the SQLite index."""
import argparse
from contextlib import ExitStack
import gzip
import json
from pathlib import Path

from .query import Index, rows


def occurrences(db):
    """Stream written fields in source order, retaining every competing reading."""
    fields = rows(db, """
        SELECT t.id,t.source,t.pointer,t.kind,t.code,t.value,t.expression,
               t.location,t.resolution,t.marked,c.basis AS completion
        FROM current_target t LEFT JOIN completion c ON c.target=t.id
        WHERE t.expression IS NOT NULL ORDER BY t.id""")
    for field in fields:
        tid = field.pop('id')
        field['pieces'] = list(db.execute("""
            SELECT line,token,start,end FROM piece WHERE target=? ORDER BY position""", (tid,)))
        hits = rows(db, """
            SELECT h.route,h.scope,h.first,h.stop,h.marked,a.kind,a.node,w.ref,w.form AS written,
                   a.cf,a.pos,a.sense,a.morph,a.entry_id,a.sense_id,a.form_id,
                   e.oid,s.oid AS sense_oid,v.basis AS variant,c.rule AS comparison,
                   m.segm,m.xpos
            FROM hit h JOIN analysis a ON a.id=h.analysis
            LEFT JOIN word w ON w.id=a.word
            LEFT JOIN lex_entry e ON e.entry_id=a.entry_id
            LEFT JOIN lex_sense s ON s.sense_id=a.sense_id
            LEFT JOIN variant v ON v.analysis=a.id
            LEFT JOIN comparison c ON c.analysis=a.id
            LEFT JOIN mtaac m ON m.analysis=a.id
            WHERE h.target=? ORDER BY h.first,h.stop,h.analysis""", (tid,))
        field['readings'] = [{k:v for k,v in hit.items() if v is not None and v!=''} for hit in hits]
        yield field


def export(db, directory):
    directory.mkdir(parents=True, exist_ok=True)
    with ExitStack() as stack:
        streams = {}
        for name in ('item', 'mention', 'relation', 'other'):
            output = stack.enter_context((directory / (name+'.jsonl.gz')).open('xb'))
            streams[name] = stack.enter_context(gzip.GzipFile(
                filename='', mode='wb', fileobj=output, compresslevel=6, mtime=0))
        for field in occurrences(db):
            kind = field['kind']
            if kind.startswith('relation_'):
                kind = 'relation'
            line = json.dumps(field, ensure_ascii=False, separators=(',', ':'))
            streams.get(kind, streams['other']).write((line+'\n').encode())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('database', type=Path)
    parser.add_argument('directory', type=Path)
    args = parser.parse_args()
    with Index(args.database) as index:
        export(index.db, args.directory)
