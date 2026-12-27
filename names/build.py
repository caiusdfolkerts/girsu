"""Atomic sidecar generation. No change to source records or the vocabulary database."""

import hashlib
import json
import os
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

from lexical import build as lexical
from lexical.align import technical
from lexical.snapshot import checksum
from lexical.store import compact

from . import (
    agreement,
    authorities,
    bases,
    context,
    geography,
    references,
    resolve,
    royal,
    sources,
)

HERE = Path(__file__).parent
APPLICATION_ID = 0x4749524E


def binding(meta):
    if 'name_sources' in meta and meta['name_sources']['builder'] != sources.binding():
        raise ValueError('Stale edition links. Rebuild the derivative using python3 -m names.sources.')
    files = (
        'build.py',
        'agreement.py',
        'context.py',
        'resolve.py',
        'institutions.py',
        'places.py',
        'bases.py',
        'authorities.py',
        'royal.py',
        'references.py',
        'publication-review.tsv',
        'george.tsv',
        'borrelli.tsv',
        'li.tsv',
        'basket.tsv',
        'itt2.tsv',
        'zanetti.tsv',
        'zanetti-components.tsv',
        'zanetti-lines.tsv',
        'zanetti-gaps.tsv',
        'notizia.tsv',
        'greco.tsv',
        'greco-labels.tsv',
        'greco-gardens.tsv',
        'notizia22.tsv',
        'alivernini.tsv',
        'years.py',
        'years.tsv',
        'year-formulas.tsv',
        'witness.tsv',
        'gdl.tsv.gz',
        'revised.tsv',
        'sources.py',
        'nisaba.tsv',
        'translations.tsv',
        'published-readings.tsv',
        'sections.tsv',
        'bdtns.tsv',
        'bdtns-review.tsv',
        'bdtns-spellings.tsv',
        'notizia12.tsv',
        'gabbay.tsv',
        'brunke.tsv',
        'patterson.tsv',
        'stations.tsv',
        'schrakamp.tsv',
        'bm-catalogue.tsv',
        'bm-multipart.tsv',
        'seal_links.py',
        'seal_links.tsv',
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
        'incorrect edition': """SELECT d.source FROM lex.document d LEFT JOIN source_text e USING(source)
            WHERE e.text_id IS NOT json_extract(d.oracc,'$.textid')""",
        'missing mention': """SELECT t.id FROM lex.target t LEFT JOIN occurrence o ON o.target=t.id
            WHERE t.kind='mention' AND t.code IN ('person','place','deity','institution')
            AND o.id IS NULL""",
        'unanchored owner': """SELECT o.id FROM occurrence o WHERE o.target IS NOT NULL
            AND NOT EXISTS (SELECT 1 FROM anchor b WHERE b.occurrence=o.id
                            AND b.target=o.target AND b.scope='mention')""",
        'bad anchor': """SELECT o.id FROM occurrence o JOIN anchor b ON b.occurrence=o.id
            LEFT JOIN lex.target t ON t.id=b.target WHERE t.id IS NULL OR t.kind!='mention'
            OR t.source!=o.source OR (b.scope='mention' AND
            (o.target IS NOT t.id OR o.layer!=t.layer OR o.category!=t.code OR o.raw IS NOT t.expression))""",
        'bad reading': """SELECT o.id FROM occurrence o JOIN reading r ON r.occurrence=o.id
            LEFT JOIN lex.analysis a ON a.id=r.analysis WHERE a.id IS NULL OR a.source!=o.source
            OR ((o.status='supported' OR o.reported IS NOT NULL)
                AND (a.source IS NULL OR a.kind NOT IN ('word','psu') OR a.entry_id IS NULL
                     OR (r.part=0 AND (a.epos IS NOT a.pos OR a.cf IS NOT coalesce(o.normalized,o.reported)))))""",
        'missing level': """SELECT o.id FROM occurrence o
            WHERE (o.status='supported' OR o.reported IS NOT NULL) != (o.level IS NOT NULL)""",
        'unbound name': """SELECT o.id FROM occurrence o JOIN lex.target t ON t.id=o.target
            WHERE o.level IS NOT NULL AND (t.search_form IS NULL OR t.location IS NOT 'exact'
                OR (t.resolution='conflict' AND o.method!='attested_variant'))""",
        'unbound spelling comparison': """SELECT o.id FROM occurrence o LEFT JOIN form_witness f ON f.occurrence=o.id
            WHERE (o.method='attested_variant')!=(f.occurrence IS NOT NULL)""",
        'invalid spelling comparison': """SELECT o.id FROM form_witness f JOIN occurrence o ON o.id=f.occurrence
            JOIN occurrence e ON e.id=f.example
            LEFT JOIN lex.analysis a ON a.id=f.analysis LEFT JOIN lex.analysis b ON b.id=f.witness
            WHERE a.source IS NOT o.source OR b.source IS NOT e.source OR a.source=b.source
              OR o.status!='supported' OR e.status!='supported' OR o.normalized IS NOT e.normalized
              OR (e.method!='base_phrase' AND e.raw IS NOT o.raw)
              OR a.entry_id IS NOT b.entry_id OR a.sense_id IS NOT b.sense_id
              OR a.base IS NOT b.base OR a.norm IS NOT b.norm OR a.morph IS NOT b.morph
              OR NOT EXISTS (SELECT 1 FROM lex.attestation h WHERE h.analysis=a.id
                    AND h.local_form=b.form_id AND h.external_form=a.form_id AND h.sense=a.sense_id)
              OR NOT EXISTS (SELECT 1 FROM reading WHERE occurrence=o.id AND analysis=a.id)
              OR NOT EXISTS (SELECT 1 FROM reading WHERE occurrence=e.id AND analysis=b.id)""",
        'invalid scope': """SELECT o.id FROM occurrence o LEFT JOIN reading r ON r.occurrence=o.id
            LEFT JOIN lex.analysis a ON a.id=r.analysis WHERE o.level IS NOT NULL GROUP BY o.id
            HAVING count(r.analysis)=0 OR count(CASE WHEN r.part=0 THEN 1 END) != (o.level!='sequence')
              OR count(CASE WHEN r.part=0 AND a.pos='N' THEN 1 END) != (o.level='lexical')""",
        'incomplete sequence': """SELECT o.id FROM occurrence o LEFT JOIN sequence_word w ON w.occurrence=o.id
            WHERE o.level='sequence' GROUP BY o.id
            HAVING count(w.ordinal)<2 OR min(w.ordinal)!=1 OR max(w.ordinal)!=count(*)
                OR max(w.size)!=count(*) OR min(w.size)!=count(*)""",
        'invalid base witness': """SELECT b.analysis FROM base_witness b
            LEFT JOIN lex.analysis a ON a.id=b.analysis LEFT JOIN lex.analysis v ON v.id=b.witness
            WHERE a.source IS NULL OR v.source IS NULL OR a.source=v.source
               OR a.entry_id IS NOT v.entry_id OR a.base IS NOT v.base
               OR v.norm IS NOT v.cf OR v.morph IS NOT '~'
               OR EXISTS (SELECT 1 FROM sign_flag g WHERE g.analysis=v.id)""",
        'invalid master word': """SELECT w.analysis FROM master_word w LEFT JOIN lex.analysis a ON a.id=w.analysis
            LEFT JOIN master_link m ON m.entry_id=a.entry_id LEFT JOIN lex.lex_form f ON f.form_id=a.form_id
            LEFT JOIN lex.lex_form g ON g.form_id=w.form_id WHERE a.kind IS NOT 'word' OR m.peer IS NULL
            OR g.entry_id IS NOT m.peer OR f.form IS NOT g.form""",
        'editorial flag': """SELECT r.occurrence FROM sign_flag g JOIN reading r ON r.analysis=g.analysis
            JOIN occurrence o ON o.id=r.occurrence WHERE o.status='supported' OR NOT o.marked""",
        'unmarked conditional': """SELECT o.id FROM occurrence o WHERE reported IS NOT NULL
            AND NOT EXISTS (SELECT 1 FROM reading r JOIN lex.analysis a ON a.id=r.analysis
               JOIN lex.word w ON w.id=a.word JOIN lex.alignment l ON l.id=w.alignment
               LEFT JOIN sign_flag g ON g.analysis=r.analysis
               WHERE r.occurrence=o.id AND (l.marked OR g.flag IS NOT NULL))""",
        'bad comparison': """SELECT c.analysis FROM tag_comparison c
            LEFT JOIN lex.analysis a ON a.id=c.analysis LEFT JOIN lex.analysis b ON b.id=c.manual
            LEFT JOIN lex.mtaac m ON m.analysis=b.id
            WHERE a.source IS NULL OR a.source IS NOT b.source OR m.analysis IS NULL""",
        'unsupported span': """SELECT o.id FROM occurrence o WHERE status='supported'
            AND (marked OR line IS NULL OR end<=start OR NOT EXISTS
            (SELECT 1 FROM reading r WHERE r.occurrence=o.id))""",
        'missing accounting owner': """SELECT b.source FROM accounting b WHERE NOT EXISTS
            (SELECT 1 FROM lex.target t WHERE t.source=b.source AND t.owner=b.owner
             AND t.kind='mention' AND (b.layer='both' OR t.layer='both' OR t.layer=b.layer))""",
        'unbound path caution': """SELECT n.source FROM path_caution n WHERE NOT EXISTS
            (SELECT 1 FROM accounting a WHERE a.source=n.source AND a.pointer=n.pointer
             AND a.reference=n.reference AND a.entry=n.entry AND a.kind=n.kind
             AND (a.layer='both' OR n.layer='both' OR n.layer=a.layer))""",
        'unbound place citation': """SELECT s.source FROM place_span s WHERE s.start>=s.end OR NOT EXISTS
            (SELECT 1 FROM accounting a WHERE a.source=s.source AND a.pointer=s.pointer
             AND a.owner=s.owner AND a.kind='place'
             AND (a.layer='both' OR s.layer='both' OR s.layer=a.layer))""",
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
            db.execute('INSERT INTO tag_comparison VALUES(?,?,?)', (aid, manual, pos == tag))
    # A member's word class does not determine the class of an ORACC
    # phrase. Sequences made from separate words rely on every member.
    db.execute("""
        UPDATE occurrence SET status='conflict',normalized=NULL,name_key=NULL,reported=NULL
        WHERE id IN (SELECT r.occurrence FROM reading r JOIN tag_comparison c ON c.analysis=r.analysis
            JOIN occurrence o ON o.id=r.occurrence
            WHERE NOT c.agrees AND (r.part=0 OR o.method IN ('components','segmented_components','base_components','extra_house')))""")


def populate(db, lex, root, progress):
    from . import institutions, places

    db.executescript(
        f'PRAGMA application_id={APPLICATION_ID}; PRAGMA journal_mode=OFF;'
        'PRAGMA synchronous=OFF;' + (HERE / 'schema.sql').read_text()
    )
    db.execute("""INSERT INTO source_text
                SELECT source,json_extract(oracc,'$.textid') FROM lex.document WHERE oracc IS NOT NULL""")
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
    del seen
    for entry, cf, form in lex.execute("""
            SELECT e.entry_id,e.cf,f.form FROM lex_entry e LEFT JOIN lex_form f USING(entry_id)
            WHERE e.namespace='qpn' OR e.pos IN ('PN','RN','AN','FN','GN','QN','SN','WN','DN','TN')
            ORDER BY e.entry_id,f.form_id"""):
        for via, text in (('citation', cf), ('form', form)):
            if text:
                db.execute(
                    'INSERT OR IGNORE INTO alias VALUES(?,?,?)', (resolve.search_key(text), entry, via)
                )
    for entry, pos, cf, gw, namespace in lex.execute("""
            SELECT entry_id,pos,cf,gw,namespace FROM lex_entry
            WHERE namespace='qpn' OR namespace LIKE 'epsd2/admin/%/qpn' ORDER BY entry_id"""):
        links = geography.lookup(pos, cf, gw, namespace=namespace)
        if links:
            db.execute(
                "INSERT INTO alias VALUES(?,?,'label')", (resolve.search_key(links['label']), entry)
            )
            db.execute('INSERT INTO gazetteer VALUES(?,?)', (entry, compact(links)))
    progress('Tracing accounting references')
    context.write(db, root)
    db.executescript((HERE / 'indexes.sql').read_text())
    places.roles(db, writer)
    references.contexts(db, writer)
    compare_tags(db, lex)
    db.execute('ANALYZE main')


def build(path, vocab, *, resources=None, root=lexical.ROOT, progress=lambda s: None):
    path, vocab = Path(path), Path(vocab)
    if '.gz' in (path.suffix, vocab.suffix):
        raise ValueError('Build with unpacked SQLite databases')
    if path.is_symlink() or path.resolve().is_relative_to((root / 'data').resolve()):
        raise ValueError('Choose a separate output outside the source data')
    if path.exists():
        with closing(lexical.read_only(path)) as old:
            metadata(old)  # Do not replace unrelated files.
    progress('Verifying canonical witnesses and vocabulary rows')
    lexical.verify(vocab, root)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        pending = Path(tmp.name)
    try:
        with closing(lexical.read_only(vocab)) as lex, closing(sqlite3.connect(pending, uri=True)) as db:
            expected = binding(lexical.check_binding(lex, root))
            db.execute('ATTACH DATABASE ? AS lex', (vocab.resolve().as_uri() + '?mode=ro',))
            db.create_function('technical', 1, lambda s: technical(s or ''), deterministic=True)
            populate(db, lex, root, progress)
            progress('Checking references and fingerprinting results')
            # A local/external disagreement can affect only one part of a
            # phrase, including X words that have no dictionary analysis.
            db.execute("""
                UPDATE occurrence SET status='conflict', method='edition'
                WHERE status='unresolved' AND target IN
                (SELECT id FROM lex.target WHERE kind='mention' AND resolution='conflict')""")
            authorities.flags(db, references.records('gdl.tsv.gz'))
            bases.attach(db)
            bases.attach_groups(db)
            authorities.mark(db)
            context.check_context(db)
            progress('Matching ePSD2 master glossaries')
            authorities.connect(db, lex, resources)
            progress('Checking bibliography and secondary editions')
            references.write(db, resources)
            agreement.attach(db)
            # A shortened base belongs only to its own mention. The complete
            # inflected form and its ORACC analysis remain searchable too.
            db.execute("""
                INSERT INTO component_form
                SELECT technical(w.form),r.occurrence,a.id FROM reading r JOIN lex.analysis a ON a.id=r.analysis
                JOIN lex.word w ON w.id=a.word WHERE r.part>0
                UNION
                SELECT technical(p.spelling),o.id,a.id FROM occurrence o JOIN reading r ON r.occurrence=o.id
                JOIN lex.analysis a ON a.id=r.analysis JOIN lex.word w ON w.id=a.word
                JOIN lex.piece p ON p.target=o.target AND p.position=r.part-1 AND p.alignment=w.alignment
                WHERE o.method IN ('base_phrase','base_components') AND r.part>0""")
            # Some glossary forms have a disambiguator after a backslash.
            # Index the corresponding literal word for constituent queries.
            shared = db.execute("""
                SELECT DISTINCT w.form, a.entry_id FROM reading r JOIN occurrence o ON o.id=r.occurrence
                JOIN lex.analysis a ON a.id=r.analysis JOIN lex.word w ON w.id=a.word
                JOIN lex.lex_form f ON f.form_id=a.form_id
                WHERE r.part>0 AND o.layer='both' AND o.status='supported' AND w.form!=f.form
                ORDER BY 1,2""")
            db.executemany(
                "INSERT OR IGNORE INTO alias VALUES(?,?,'constituent')",
                ((resolve.search_key(form), eid) for form, eid in shared),
            )
            db.execute("""
                UPDATE occurrence AS o SET level=CASE
                  WHEN NOT EXISTS (SELECT 1 FROM reading WHERE occurrence=o.id AND part=0) THEN 'sequence'
                  WHEN EXISTS (SELECT 1 FROM reading r JOIN lex.analysis a ON a.id=r.analysis
                               WHERE r.occurrence=o.id AND r.part=0 AND a.pos='N') THEN 'lexical'
                  ELSE 'name' END
                WHERE o.status='supported' OR o.reported IS NOT NULL""")
            db.execute("""
                INSERT INTO sequence_word
                SELECT o.id, row_number() OVER (PARTITION BY o.id ORDER BY w.position),
                       count(*) OVER (PARTITION BY o.id), a.entry_id
                FROM occurrence o JOIN reading r ON r.occurrence=o.id
                JOIN lex.analysis a ON a.id=r.analysis JOIN lex.word w ON w.id=a.word
                WHERE o.level='sequence' AND a.kind='word' AND r.part>0
                ORDER BY o.id,w.position""")
            # Some ORACC phrases have a citation that differs from the members.
            # Expand mixed-form searches only when they agree word for word.
            db.execute("""
                INSERT INTO sequence_word
                SELECT id,ordinal,n,entry_id FROM (
                    SELECT o.id, c.position+1 ordinal, a.entry_id, o.normalized,
                           group_concat(a.cf,' ') OVER members AS label,
                           count(*) OVER members AS n, count(m.analysis) OVER members AS matched
                    FROM occurrence o JOIN reading h ON h.occurrence=o.id AND h.part=0
                    JOIN lex.constituent c ON c.compound=h.analysis
                    JOIN lex.analysis a ON a.id=c.member
                    LEFT JOIN reading m ON m.occurrence=o.id AND m.analysis=c.member
                        AND m.part>0 AND a.kind='word' AND a.epos=a.pos
                    WHERE o.status='supported'
                    WINDOW members AS (PARTITION BY o.id ORDER BY c.position
                                       ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING)
                ) WHERE n>=2 AND matched=n AND label=normalized;""")
            validate(db)
            meta = {
                'binding': expected,
                'master_instances': resources is not None,
                'royal_archives': royal.ARCHIVES if resources is not None else {},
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
