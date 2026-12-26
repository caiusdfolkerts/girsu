"""Atomic sidecar generation. No change to source records or the vocabulary database."""

import hashlib
import json
import os
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

from lexical import build as lexical
from lexical.snapshot import checksum
from lexical.store import compact

from . import context, geography, resolve

HERE = Path(__file__).parent
APPLICATION_ID = 0x4749524E


def binding(meta):
    files = (
        'build.py',
        'context.py',
        'resolve.py',
        'institutions.py',
        'geography.py',
        'schema.sql',
        'indexes.sql',
    )
    return {
        'lexical': hashlib.sha256(compact(meta).encode()).hexdigest(),
        'builder': {f: checksum(HERE / f) for f in files},
    }


def metadata(db):
    if db.execute('PRAGMA application_id').fetchone()[0] != APPLICATION_ID:
        raise ValueError('Expected a Girsu names database')
    return {k: json.loads(v) for k, v in db.execute('SELECT name,value FROM metadata')}


def check(db, expected, *, full=False):
    meta = metadata(db)
    if meta.get('binding') != expected or meta.get('header') != lexical.header_digest(db):
        raise ValueError('Stale name index. Rebuild with the current vocabulary and code.')
    if full:
        if db.execute('PRAGMA quick_check').fetchone() != ('ok',):
            raise ValueError('Invalid name index')
        if (
            db.execute('PRAGMA foreign_key_check').fetchone()
            or lexical.fingerprints(db) != meta['tables']
        ):
            raise ValueError('Name rows changed. Rebuild the index.')
    return {k: v['rows'] for k, v in meta['tables'].items()}


def validate(db):
    tests = {
        'missing mention': """SELECT t.id FROM lex.target t LEFT JOIN occurrence o ON o.target=t.id
            WHERE t.kind='mention' AND t.code IN ('person','place','deity','institution')
            AND o.id IS NULL""",
        'bad anchor': """SELECT o.id FROM occurrence o JOIN anchor b ON b.occurrence=o.id
            LEFT JOIN lex.target t ON t.id=b.target WHERE t.id IS NULL OR t.kind!='mention'
            OR t.source!=o.source OR (b.scope='mention' AND
            (o.target IS NOT t.id OR o.layer!=t.layer OR o.category!=t.code OR o.raw IS NOT t.expression))""",
        'bad reading': """SELECT o.id FROM occurrence o JOIN reading r ON r.occurrence=o.id
            LEFT JOIN lex.analysis a ON a.id=r.analysis WHERE a.id IS NULL OR a.source!=o.source
            OR (o.status='supported' AND a.source IS NULL)""",
        'bad comparison': """SELECT c.analysis FROM comparison c
            LEFT JOIN lex.analysis a ON a.id=c.analysis LEFT JOIN lex.analysis b ON b.id=c.manual
            LEFT JOIN lex.mtaac m ON m.analysis=b.id
            WHERE a.source IS NULL OR a.source IS NOT b.source OR m.analysis IS NULL""",
        'unsupported span': """SELECT o.id FROM occurrence o WHERE status='supported'
            AND (marked OR line IS NULL OR end<=start OR NOT EXISTS
            (SELECT 1 FROM reading r WHERE r.occurrence=o.id))""",
        'missing accounting owner': """SELECT b.source FROM accounting b WHERE NOT EXISTS
            (SELECT 1 FROM lex.target t WHERE t.source=b.source AND t.owner=b.owner
             AND t.kind='mention' AND (b.layer='both' OR t.layer='both' OR t.layer=b.layer))""",
    }
    for reason, query in tests.items():
        bad = db.execute(query + ' LIMIT 1').fetchone()
        if bad:
            raise ValueError(f'{reason}: {bad}')


def compare_tags(db, lex):
    """Report exact manual counterparts. A different class blocks promotion."""
    tagged = lex.execute("""
        SELECT a.id,m.analysis,a.pos,m.xpos
        FROM mtaac m JOIN analysis b ON b.id=m.analysis
        JOIN alignment l ON l.source=b.source AND l.line=m.line AND l.start=m.start AND l.end=m.end
        JOIN word w ON w.alignment=l.id JOIN analysis a ON a.word=w.id
        WHERE instr(m.path,'/to_dict/') AND m.match='exact' AND l.match='exact'
          AND NOT l.marked AND NOT m.marked AND l.end=l.start+1
          AND m.segm NOT IN ('','_','_[_]','?') AND m.xpos NOT IN ('','_','?')
          AND a.pos NOT IN ('','u','X','?')
          AND NOT EXISTS (SELECT 1 FROM analysis alt WHERE alt.word=w.id AND alt.id!=a.id)
        ORDER BY a.id""")
    name_tags = set(resolve.CATEGORY) | {'TN'}
    for aid, manual, pos, xpos in tagged:
        tag = xpos.partition('.')[0]
        if pos in name_tags or tag in name_tags:
            db.execute('INSERT INTO comparison VALUES(?,?,?)', (aid, manual, pos == tag))
    # A member's word class does not determine the class of an ORACC
    # phrase. Sequences made from separate words rely on every member.
    db.execute("""
        UPDATE occurrence SET status='conflict',normalized=NULL,name_key=NULL
        WHERE id IN (SELECT r.occurrence FROM reading r JOIN comparison c ON c.analysis=r.analysis
            JOIN occurrence o ON o.id=r.occurrence
            WHERE NOT c.agrees AND (r.part=0 OR o.method IN ('components','extra_house')))""")


def populate(db, lex, root, progress):
    from . import institutions

    db.executescript(
        f'PRAGMA application_id={APPLICATION_ID}; PRAGMA journal_mode=OFF;'
        'PRAGMA synchronous=OFF;' + (HERE / 'schema.sql').read_text()
    )
    lex.row_factory = sqlite3.Row
    lex.execute('PRAGMA cache_size=-128000')
    progress('Reading mention anchors')
    writer = resolve.Writer(db, lex)
    progress('Resolving personal, geographical and divine names')
    seen = resolve.mentions(lex, writer)
    progress('Checking additional word and phrase annotations')
    resolve.supplement(lex, writer, seen)
    progress('Reading institutional expressions')
    institutions.write(lex, writer, root)
    del writer, seen
    compare_tags(db, lex)
    for entry, cf, form in lex.execute("""
            SELECT e.entry_id,e.cf,f.form FROM lex_entry e LEFT JOIN lex_form f USING(entry_id)
            WHERE e.namespace='qpn' OR e.pos IN ('PN','RN','AN','FN','GN','QN','SN','WN','DN','TN')
            ORDER BY e.entry_id,f.form_id"""):
        for via, text in (('citation', cf), ('form', form)):
            if text:
                db.execute(
                    'INSERT OR IGNORE INTO alias VALUES(?,?,?)', (resolve.search_key(text), entry, via)
                )
    for entry, pos, cf, gw in lex.execute(
        "SELECT entry_id,pos,cf,gw FROM lex_entry WHERE namespace='qpn' ORDER BY entry_id"
    ):
        links = geography.lookup(pos, cf, gw)
        if links:
            db.execute(
                "INSERT INTO alias VALUES(?,?,'label')", (resolve.search_key(links['label']), entry)
            )
            db.execute('INSERT INTO gazetteer VALUES(?,?)', (entry, compact(links)))
    progress('Tracing accounting references')
    db.executemany('INSERT INTO accounting VALUES(?,?,?,?,?,?,?,?)', context.iter_links(root))
    db.executescript((HERE / 'indexes.sql').read_text())
    db.execute('ANALYZE')


def build(path, vocab, *, root=lexical.ROOT, progress=lambda s: None):
    path, vocab = Path(path), Path(vocab)
    if '.gz' in (path.suffix, vocab.suffix):
        raise ValueError('Build with unpacked SQLite databases')
    if path.is_symlink() or path.resolve().is_relative_to((root / 'data').resolve()):
        raise ValueError('Choose a separate output outside the source data')
    if path.exists():
        with closing(lexical.read_only(path)) as old:
            metadata(old)  # Do not replace unrelated files.
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        pending = Path(tmp.name)
    try:
        with closing(lexical.read_only(vocab)) as lex, closing(sqlite3.connect(pending, uri=True)) as db:
            expected = binding(lexical.check_binding(lex, root))
            lexical.snapshot.inputs(root, verify=True)
            populate(db, lex, root, progress)
            progress('Checking references and fingerprinting results')
            db.execute('ATTACH DATABASE ? AS lex', (vocab.resolve().as_uri() + '?mode=ro',))
            validate(db)
            meta = {
                'binding': expected,
                'tables': lexical.fingerprints(db),
            }
            db.executemany(
                'INSERT INTO metadata VALUES(?,?)', ((k, compact(v)) for k, v in meta.items())
            )
            db.execute("INSERT INTO metadata VALUES('header',?)", (compact(lexical.header_digest(db)),))
            db.commit()
        with closing(lexical.read_only(pending)) as db, closing(lexical.read_only(vocab)) as lex:
            counts = check(db, binding(lexical.check_binding(lex, root)), full=True)
        with pending.open('rb') as f:
            os.fsync(f.fileno())
        os.replace(pending, path)
        return counts
    finally:
        pending.unlink(missing_ok=True)
