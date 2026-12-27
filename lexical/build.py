"""Reproducible, fail-closed and atomic builds of the derived SQLite database."""
from contextlib import closing, ExitStack
import gzip
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import urllib.request

from . import conventions, mtaac, snapshot
from .align import key
from .oracc import OraccArchive, PROJECT
from .store import compact, dictionary, store_document, HERE
from .variants import sign_index

ROOT = HERE.parent
ARCHIVES = {
    'epsd2-admin-ur3.zip': 'b220f3ee0707912d3c9c7dd5532b00a55248ba5f7b9c81ff5df121c53da69d92',
    'epsd2-admin-lagash2.zip': 'f4b3f06763b72ba6d3691c06d3e58be4d529adcce707eb7b8744c4b1966a87c4',
    'epsd2-admin-oakk.zip': '4d4eaf78ba1fa6d91af070c3931154bcfe9f5a2f2af21c392ef8a38d12e99c63',
    'epsd2.zip': '0fe44861550a63029cb44d7081e5412b153bd57ef51497455f053a641eb5e90a',
    'ogsl.zip': '46d8a29c11c351baa922c912c4472d6fb7ec7f79e76d4d473f29d58d4caf860f',
    'mtaac-gold.zip': 'c9ea007cdcc670d1501789d58d41ccb2f52d65b0b1df3da8796914b83d101e3e',
}
BASE_URL = 'https://oracc.museum.upenn.edu/json/'
PROJECTS = {
    'epsd2-admin-ur3.zip': PROJECT,
    'epsd2-admin-lagash2.zip': 'epsd2/admin/lagash2',
    'epsd2-admin-oakk.zip': 'epsd2/admin/oakk',
}
APPLICATION_ID = 0x4749524C  # GIRL (Girsu lexical index)


def resources(directory, *, download=False):
    for name, sha in ARCHIVES.items():
        path = directory / name
        if not path.exists() and download:
            directory.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=directory, delete=False) as tmp:
                try:
                    url = mtaac.URL if name == 'mtaac-gold.zip' else BASE_URL + name
                    with urllib.request.urlopen(url, timeout=120) as src:
                        while block := src.read(1024 * 1024):
                            tmp.write(block)
                    tmp.close()
                    if snapshot.checksum(Path(tmp.name)) != sha:
                        raise ValueError(f'Archive release has changed: {name}')
                    os.replace(tmp.name, path)
                finally:
                    Path(tmp.name).unlink(missing_ok=True)
        if snapshot.checksum(path) != sha:
            raise ValueError(f'Wrong archive: {name}')


def binding(root):
    modules = ['align.py', 'build.py', 'conventions.py', 'fields.py', 'mtaac.py', 'oracc.py', 'resolve.py', 'snapshot.py',
               'store.py', 'variants.py', 'schema.sql', 'indexes.sql']
    return {'inputs': snapshot.inputs(root), 'archives': ARCHIVES, 'project': PROJECT,
            'builder': {k: snapshot.checksum(HERE/k) for k in modules},
            'reader': snapshot.checksum(root/'girsu.py')}


def read_only(path):
    if path.suffix == '.gz':
        # A portable distribution can be opened without writing a second
        # copy to disk. SQLite takes its own copy of the decompressed bytes.
        if not hasattr(sqlite3.Connection, 'deserialize'):
            raise ValueError('This SQLite build requires an unpacked database')
        db = sqlite3.connect(':memory:')
        try:
            with gzip.open(path, 'rb') as f:
                db.deserialize(f.read())
            db.execute('PRAGMA query_only=ON')
        except BaseException:
            db.close()
            raise
    else:
        db = sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)
    db.execute('PRAGMA cache_size=-32768')
    return db


def require_index(db):
    if db.execute('PRAGMA application_id').fetchone()[0] != APPLICATION_ID:
        raise ValueError('Not a Girsu lexical index')


def check_binding(db, root):
    require_index(db)
    meta = {k: json.loads(v) for k, v in db.execute('SELECT name,value FROM metadata')}
    if meta.get('binding') != binding(root):
        raise ValueError('Stale lexical index. Run update with the matching release.')
    if meta.get('header') != header_digest(db):
        raise ValueError('Lexical schema, metadata or indexes changed. Run update.')
    return meta


def header_digest(db):
    """Bind schema, credits, archive provenance and table checksums at open."""
    schema = db.execute("""SELECT type,name,sql FROM sqlite_master
                           WHERE name NOT LIKE 'sqlite_%' ORDER BY type,name""")
    meta = db.execute("SELECT name,value FROM metadata WHERE name!='header' ORDER BY name")
    return hashlib.sha256(compact([list(schema), list(meta)]).encode()).hexdigest()


def fingerprints(db):
    """Portable logical checksums in declared primary-key order."""
    tables = [t for t, in db.execute("""SELECT name FROM sqlite_master WHERE type='table'
              AND name!='metadata' AND name NOT LIKE 'sqlite_%' ORDER BY name""")]
    result = {}
    for table in tables:
        # A WITHOUT ROWID table can use a covering secondary index even
        # with NOT INDEXED. Order explicitly, including every composite key.
        columns = db.execute("""SELECT cid+1 FROM pragma_table_info(?)
                                WHERE pk>0 ORDER BY pk""", (table,))
        order = ','.join(str(i) for i, in columns)
        if not order:
            raise ValueError(f'No primary key for {table}')
        name = table.replace('"', '""')
        cursor = db.execute(f'SELECT * FROM "{name}" ORDER BY {order}')
        h, count = hashlib.sha256(), 0
        while batch := cursor.fetchmany(512):
            h.update(json.dumps(batch, separators=(',', ':')).encode('ascii'))
            count += len(batch)
        result[table] = {'rows': count, 'sha256': h.hexdigest()}
    return result


def check_tables(db):
    if db.execute('PRAGMA quick_check').fetchone() != ('ok',):
        raise ValueError('SQLite integrity check failed')
    fk = db.execute('PRAGMA foreign_key_check').fetchone()
    if fk:
        raise ValueError(f'Dangling reference: {fk}')
    for label, sql in {
        'invalid spelling comparison': '''SELECT 1 FROM comparison c
            JOIN analysis a ON a.id=c.analysis JOIN word w ON a.word=w.id
            LEFT JOIN alignment l ON l.id=w.alignment
            WHERE l.id IS NULL OR l.match!='conflict' OR a.cf='' ''',
        'unsupported supplement': '''SELECT 1 FROM completion c JOIN target t ON t.id=c.target
            WHERE t.location NOT IN ('exact','localized') OR t.resolution='context' ''',
        'cross-source hit': '''SELECT 1 FROM hit h JOIN analysis a ON a.id=h.analysis
            JOIN target t ON t.id=h.target WHERE a.source!=t.source''',
        'unsupported hit': '''SELECT 1 FROM hit h JOIN target t ON t.id=h.target
            LEFT JOIN piece p ON p.target=t.id AND p.position=h.stop-1
            WHERE t.location NOT IN ('exact','localized') OR first<0 OR stop<=first
            OR p.target IS NULL''',
        'bad contextual link': '''SELECT 1 FROM hit h JOIN analysis a ON a.id=h.analysis
            LEFT JOIN word w ON a.word=w.id LEFT JOIN alignment l ON l.id=w.alignment
            WHERE h.route='context' AND (a.source IS NULL OR (a.kind='word'
            AND (l.id IS NULL OR l.match NOT IN ('exact','segmented') OR a.cf=''
            OR l.source!=a.source OR w.source!=a.source
            OR l.end-l.start!=(SELECT count(*) FROM piece p WHERE p.target=h.target
                AND p.position>=h.first AND p.position<h.stop AND p.alignment=l.id))))''',
        'bad POS-only link': '''SELECT 1 FROM hit h JOIN analysis a ON a.id=h.analysis
            JOIN word w ON a.word=w.id LEFT JOIN alignment l ON l.id=w.alignment
            WHERE h.route='tag' AND (a.cf!='' OR a.pos='' OR l.id IS NULL
            OR l.match NOT IN ('exact','segmented'))''',
        'unsupported MTAAC link': '''SELECT 1 FROM hit h JOIN mtaac m ON h.analysis=m.analysis
            WHERE h.route NOT IN ('mtaac_manual','mtaac_projected') OR m.match IS NULL
            OR m.match NOT IN ('exact','segmented') OR m.end-m.start!=h.stop-h.first
            OR m.segm IN ('', '_', '_[_]', '?')''',
        'duplicate occurrence': '''SELECT 1 FROM alignment
            GROUP BY source,line,start HAVING count(*)>1''',
        'wrong form': '''SELECT 1 FROM analysis a JOIN lex_form f USING(form_id)
            WHERE f.entry_id!=a.entry_id''',
        'wrong sense': '''SELECT 1 FROM analysis a JOIN lex_sense s USING(sense_id)
            WHERE s.entry_id!=a.entry_id''',
        'form outside sense': '''SELECT 1 FROM analysis a
            WHERE a.form_id IS NOT NULL AND a.sense_id IS NOT NULL
            AND NOT EXISTS (SELECT 1 FROM lex_sense_form f
                WHERE f.form_id=a.form_id AND f.sense_id=a.sense_id)''',
        'incomplete compound': '''SELECT 1 FROM hit h JOIN constituent c ON c.compound=h.analysis
            JOIN analysis m ON m.id=c.member JOIN word w ON w.id=m.word
            LEFT JOIN alignment l ON l.id=w.alignment
            WHERE h.route='context' AND (l.id IS NULL OR l.match NOT IN ('exact','segmented')
            OR l.end-l.start!=(SELECT count(*) FROM piece p WHERE p.target=h.target
                AND p.position>=h.first AND p.position<h.stop AND p.alignment=l.id))''',
    }.items():
        if db.execute(sql+' LIMIT 1').fetchone():
            raise ValueError(label)


def populate(db, root, data, expected, progress):
    db.executescript(f"""
        PRAGMA application_id={APPLICATION_ID};
        PRAGMA journal_mode=OFF;
        PRAGMA synchronous=OFF;
        PRAGMA cache_size=-160000;
    """ + (HERE/'schema.sql').read_text())
    signs, sign_meta = sign_index(data/'ogsl.zip')
    supplements = mtaac.load(data/'mtaac-gold.zip') if 'mtaac-gold.zip' in ARCHIVES else {}
    with ExitStack() as stack:
        corpora = []
        for name, project in PROJECTS.items():
            if name not in ARCHIVES:
                continue
            archive = stack.enter_context(OraccArchive(data/name, project))
            lexicon = archive.lexicon(key)
            if project == PROJECT:
                lexicon.load_master(data/'epsd2.zip', key)
            lexicon.write(db, initialize=not corpora)
            corpora.append((archive, lexicon))
        forms = dictionary(db)
        meta = {'binding': expected, 'ogsl': sign_meta,
                'catalogues': {ar.project: ar.catalogue_metadata for ar, _ in corpora}}
        if supplements:
            meta['mtaac'] = {'revision': mtaac.REVISION, 'source': mtaac.URL, 'license': 'CC0-1.0'}
        db.executemany('INSERT INTO metadata VALUES (?,?)', [(k, compact(v)) for k,v in meta.items()])
        for n, doc in enumerate(snapshot.documents(root), 1):
            # One edition per source. Never combine competing text nodes
            # or dictionary IDs. The Ur III edition has first priority.
            archive, lexicon = next((pair for pair in corpora if doc.source in pair[0].text_ids),
                                    corpora[0])
            store_document(db, doc, archive, lexicon, forms, signs, supplements.get(doc.source))
            if n % 1000 == 0:
                progress(f'{n} documents')
    progress('Building indexes')
    db.executescript((HERE/'indexes.sql').read_text())
    progress('Checking alternate spellings against sense inventories')
    db.executemany('INSERT INTO attestation VALUES (?,?,?,?)', conventions.attestations(db))
    db.execute('ANALYZE')
    progress('Fingerprinting logical rows')
    db.execute("INSERT INTO metadata VALUES ('tables',?)", (compact(fingerprints(db)),))
    db.execute("INSERT INTO metadata VALUES ('header',?)", (compact(header_digest(db)),))
    db.commit()


def verify(path, root=ROOT):
    with closing(read_only(path)) as db:
        meta = check_binding(db, root)
        snapshot.inputs(root, verify=True)
        if fingerprints(db) != meta.get('tables'):
            raise ValueError('Lexical rows changed. Rebuild the index.')
        check_tables(db)
        for sid, sha, text in db.execute('SELECT source, original, witness FROM document'):
            if hashlib.sha256(text.encode()).hexdigest() != sha:
                raise ValueError(f'Bad stored witness: {sid}')
        return {k: v['rows'] for k, v in meta['tables'].items()}


def build(path, data, *, root=ROOT, update=False, progress=lambda s: None):
    if path.suffix == '.gz':
        raise ValueError('Compressed releases are read-only. Choose an unpacked destination.')
    if path.is_symlink() or path.resolve().is_relative_to((root/'data').resolve()):
        raise ValueError('Choose a separate lexical database outside the source data')
    expected = binding(root)
    if path.exists():
        with closing(read_only(path)) as db:
            require_index(db)
        if update:
            try:
                return verify(path, root)
            except ValueError:
                progress('Stale or damaged derived rows. Rebuilding')
    resources(data)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        pending = Path(tmp.name)
    try:
        with closing(sqlite3.connect(pending)) as db:
            populate(db, root, data, expected, progress)
        progress('Checking bindings and integrity')
        with closing(read_only(pending)) as db:
            meta = check_binding(db, root)
            snapshot.inputs(root, verify=True)
            check_tables(db)
            counts = {k: v['rows'] for k, v in meta['tables'].items()}
        with pending.open('rb') as f:
            os.fsync(f.fileno())
        os.replace(pending, path)
        return counts
    finally:
        pending.unlink(missing_ok=True)
