"""Publication concordances keyed by checked headwords or exact occurrences."""

import csv
import gzip
import hashlib
import json
from pathlib import Path

from lexical.oracc import PROJECT
from lexical.store import compact

from . import geography, royal, seal_links, sources, years

HERE = Path(__file__).parent

# Selected catalogue references and, where checked, BTTo search terms.
# The same name can occur in several entries. No building is assigned.
TEMPLE_REFERENCES = {
    'Bagara[1]TN': ('no. 96', None),
    'Dublamah[1]TN': ('nos. 203–205', None),
    'E-igara[1]TN': ('nos. 499–500', None),
    'Eanak[1]TN': ('nos. 75–79', 'Eanna'),
    'Ebabbar[1]TN': ('nos. 97–100', 'Ebabbar'),
    'Ebabbara[1]TN': ('nos. 97–100', 'Ebabbar'),
    'Ebagara[1]TN': ('no. 96', None),
    'Ehuš[1]TN': ('no. 491', None),
    'Eigišugalam[1]TN': ('no. 524 (Nippur, compare the name)', None),
    'Emah[2]TN': ('nos. 715, 718–719, 724–726', 'Emah'),
    'Emunusgilsak[1]TN': ('pp. 128–129, s.v. é.munus.gil.sa', None),
    'Eŋidruk[1]TN': ('nos. 393–394', None),
    'Eninnu[1]TN': ('nos. 897–898', 'Eninnuanzubabbar'),
    'Eninnu-anzubabbar[1]TN': ('nos. 897–898', 'Eninnuanzubabbar'),
    'Ešeššešeŋarak[1]TN': ('no. 1047', None),
    'Ezikalama[1]TN': ('nos. 1245–1246', 'Ezikalamma'),
    'E₂.hur.sag[00]TN': ('nos. 473–474', None),
    'Karzida[1]TN': ('pp. 108–109, s.v. (é.)kar.zi.da', None),
    'Tiraš[1]TN': ('no. 1097', None),
    'Tummal[1]TN': ('no. 1113 (compare the name)', None),
    'Šu.ga.lam.ma[00]TN': ('cf. no. 1056', None),
}
NOTIZIA = 'https://doi.org/10.1086/703851'
GEORGE = 'https://www.eisenbrauns.org/books/titles/978-0-931464-80-5.html'
ZANETTI = 'E. Zanetti, Idraulica sumerica (2023)', 'https://doi.org/10.13133/9788893772914'
PATTERSON = 'D. W. Patterson (2018)', 'https://repository.upenn.edu/handle/20.500.14332/30166'


def records(name):
    reader = gzip.open if name.endswith('.gz') else open
    with reader(HERE / name, 'rt', encoding='utf-8', newline='') as stream:
        yield from csv.DictReader(stream, delimiter='\t')


def appendix(db):
    """Match museum, edition, local writing and ordered word IDs. No status votes."""
    for row in records('notizia.tsv'):
        refs = row['refs'].split()
        sid = refs[0].partition('.')[0]
        document = db.execute('SELECT catalogue FROM lex.document WHERE source=?', (sid,)).fetchone()
        if not document:
            continue
        cat = json.loads(document[0] or '{}')
        if (row['museum'], row['publication']) != (cat.get('museum_no'), cat.get('primary_publication')):
            continue
        category = 'person' if row['number'] == '8' else 'institution'
        for (oid,) in db.execute(
            """
            SELECT id FROM occurrence WHERE source=? AND category=? AND raw=? AND line IS NOT NULL
            ORDER BY id""",
            (sid, category, row['raw']),
        ):
            actual = db.execute(
                """
                SELECT w.ref FROM reading r JOIN lex.analysis a ON r.analysis=a.id
                JOIN lex.word w ON w.id=a.word WHERE r.occurrence=? ORDER BY w.position""",
                (oid,),
            )
            if [ref for (ref,) in actual] == refs:
                citation = 'P. Notizia (2019), ' + row['publication'] + ', ' + row['museum']
                yield oid, 'notizia:' + row['number'], citation, NOTIZIA


def headwords(db):
    """Bibliographic comparisons scoped to the complete Ur III headword."""
    records = {
        f'{cf}[{gw}]{pos}': ('rla:' + row, citation, url)
        for ns, pos, cf, gw, row, citation, url in geography.references()
        if ns == 'qpn'
    }
    for headword, (where, _) in TEMPLE_REFERENCES.items():
        records[headword] = (
            'george:' + headword,
            'A. George, House Most High (1993), ' + where,
            GEORGE,
        )
    for oid, head in db.execute("""
        SELECT o.id, e.headword FROM occurrence o JOIN reading r ON r.occurrence=o.id
        JOIN lex.analysis a ON a.id=r.analysis JOIN lex.lex_entry e ON e.entry_id=a.entry_id
        WHERE o.status='supported' AND o.category IN ('place','institution') AND r.part=0
          AND e.namespace='qpn' ORDER BY o.id"""):
        if head in records:
            yield oid, *records[head]


def revisions(db):
    """A later web annotation can differ from the pinned export at the same word."""
    for row in records('revised.tsv'):
        sid = row['ref'].partition('.')[0]
        params = dict(row, project=PROJECT, sid=sid)
        for (oid,) in db.execute(
            """
            SELECT o.id FROM occurrence o JOIN reading r ON r.occurrence=o.id
            JOIN lex.analysis a ON a.id=r.analysis JOIN lex.word w ON w.id=a.word
            JOIN lex.alignment l ON w.alignment=l.id JOIN lex.document d ON d.source=o.source
            WHERE o.source=:sid AND json_extract(d.oracc,'$.project')=:project AND r.part=0
              AND w.ref=:ref AND w.form=:form AND a.cf=:export_cf AND a.gw=:export_gw
              AND a.pos=:export_pos AND a.epos=:export_epos AND o.line=:line
              AND o.start=:start AND o.end=:end AND NOT o.marked AND NOT l.marked
              AND l.match='exact' AND o.method IN ('exact','effective_pos','class')""",
            params,
        ):
            info = {k: row[k] for k in ('url', 'accessed', 'sha256')}
            info['kind'] = 'web'
            yield (
                oid,
                PROJECT,
                sid,
                row['ref'],
                row['web_cf'],
                row['web_gw'],
                row['web_pos'],
                row['web_epos'],
                row['form'],
                None,
                None,
                None,
                None,
                None,
                row['line'],
                row['start'],
                row['end'],
                None,
                compact(info),
            )


def contexts(db, writer):
    """Keep further cited passages searchable even without a local name field."""
    from .places import span_words
    from .resolve import Span, exact_sequence

    for row in records('zanetti-gaps.tsv'):
        sid = row['source']
        span = Span(*(int(row[key]) for key in ('line', 'start', 'end')))
        if db.execute(
            """SELECT 1 FROM occurrence WHERE source=:source AND category=:category
                 AND line=:line AND start=:start AND end=:end""",
            row,
        ).fetchone():
            continue
        words = span_words(writer.lex, sid, *span)
        if (
            not exact_sequence(span, words)
            or row['ref'] not in {w['ref'] for w in words}
            or ' '.join(w['local_text'] for w in words) != row['raw']
        ):
            continue
        readings = [(i, w['id']) for i, w in enumerate(words, 1)]
        writer.add(
            sid,
            row['category'],
            None,
            span,
            row['raw'],
            'published_context',
            'candidate',
            None,
            any(w['hit_marked'] for w in words),
            readings,
        )


def passages(db, table, author, url, category=None):
    """Match the cited passage only while its local reading and bounds persist."""
    for row in records(table):
        hits = db.execute(
            """
            SELECT id FROM occurrence WHERE source=:source AND line=:line AND category=:category
              AND start=:start AND end=:end AND raw=:raw AND layer != 'canonical'
              AND marked=coalesce(:flag,marked)
            ORDER BY id""",
            dict(
                row,
                category=category or row['category'],
                flag=int(row['marked']) if 'marked' in row else None,
            ),
        ).fetchall()
        if len(hits) != 1:
            continue
        oid = hits[0][0]
        if (
            'ref' in row
            and not db.execute(
                """
            SELECT 1 FROM reading r JOIN lex.analysis a ON r.analysis=a.id
            JOIN lex.word w ON w.id=a.word
            WHERE r.occurrence=? AND w.ref=? AND w.label IS coalesce(?,w.label)""",
                (oid, row['ref'], row.get('word_label')),
            ).fetchone()
        ):
            continue
        # A BDTNS comparison can refer to an unanalysed final word.
        # Check that endpoint separately from the directly aligned marker.
        if (
            'endpoint' in row
            and not db.execute(
                """SELECT 1 FROM occurrence o JOIN bdtns b ON b.source=o.source
               JOIN lex.piece p ON p.target=o.target JOIN lex.alignment l ON l.id=p.alignment
               JOIN lex.word w ON w.alignment=l.id
               WHERE o.id=:oid AND b.number=:number AND w.ref=:endpoint AND w.label=:word_label
               AND l.line=o.line AND l.start=o.end-1 AND l.end=o.end AND NOT o.marked AND NOT l.marked
               AND (w.ref=:ref OR (o.method='edition' AND l.match='conflict'
                                      AND technical(w.form)=technical(:reader_label)))""",
                dict(row, oid=oid, number=row['code'].split(':')[1]),
            ).fetchone()
        ):
            continue
        citation = author + ', ' + row['locator']
        code = row['code']
        detail = {'designation': row['scope']} if 'scope' in row else {}
        if 'ref' in row:
            detail['ref'] = row['ref']
        if 'endpoint' in row:
            detail['endpoint'] = row['endpoint']
        yield (
            oid,
            code,
            citation,
            url or row['url'],
            row.get('reader_label'),
            row.get('alignment'),
            compact(detail) if detail else None,
        )


def review(db):
    """Withhold only the cited reading, including its use in a wider phrase.

    The passage must already be anchored. Require the exact word and
    headword again, including its class. A PN inside a disputed field can
    stand independently unless the PN itself was also reviewed.
    """
    for row in records('publication-review.tsv'):
        hits = db.execute(
            """
            SELECT DISTINCT o.id,b.citation,b.url
            FROM bibliography b JOIN reading p ON p.occurrence=b.occurrence
            JOIN occurrence cited ON cited.id=b.occurrence
            JOIN lex.analysis a ON a.id=p.analysis JOIN lex.word w ON w.id=a.word
            JOIN reading r ON r.analysis=p.analysis JOIN occurrence o ON o.id=r.occurrence
            WHERE b.code=:code AND w.ref=:ref AND o.source=w.source AND o.layer!='canonical'
              AND cited.category=:cited
              AND o.category=:category AND a.kind='word' AND a.pos=a.epos
              AND a.cf || '[' || a.gw || ']' || a.pos=:headword ORDER BY o.id,b.citation""",
            row,
        ).fetchall()
        for oid, citation, url in hits:
            db.execute(
                """UPDATE occurrence SET status=?,method='publication',
                       normalized=NULL,name_key=NULL,reported=NULL
                   WHERE id=? AND status!='conflict' AND (status!='unresolved' OR ?='conflict')""",
                (row['action'], oid, row['action']),
            )
            # Keep directly attached labels scoped to the original passage.
            db.execute(
                """INSERT INTO bibliography(occurrence,code,citation,url) VALUES (?,?,?,?)
                   ON CONFLICT(occurrence,code) DO UPDATE SET citation=excluded.citation""",
                (oid, row['code'], citation + '. ' + row['note'], url),
            )


def discrepancies(db):
    """A publication number in a witness conflicts with its catalogue assignment."""
    for row in records('witness.tsv'):
        for (oid,) in db.execute(
            """
            SELECT o.id FROM occurrence o JOIN lex.document d ON d.source=o.source
            WHERE o.source=:source AND d.original=:original AND json_extract(d.catalogue,'$.museum_no')=:museum
            ORDER BY o.id""",
            row,
        ):
            db.execute(
                """
                UPDATE occurrence SET status='conflict', normalized=NULL, name_key=NULL,reported=NULL
                WHERE id=? AND (status='supported' OR reported IS NOT NULL)""",
                (oid,),
            )
            yield oid, 'witness:' + row['source'], row['citation'], row['url']


def nisaba(db):
    """Cite the published concordance on the document, including withheld links."""
    for row in records('nisaba.tsv'):
        doc = db.execute(
            "SELECT witness, json_extract(oracc,'$.textid') FROM lex.document WHERE source=?",
            (row['source'],),
        ).fetchone()
        if not doc:
            continue
        lines = doc[0].splitlines()
        if not lines:
            continue
        header = lines[0]
        code, sep, title = header.partition('=')
        if not sep or code.strip() != '&' + row['source'] or title.strip() != sources.title(row):
            continue
        edition = f'Földi and Molina, CDLB 2023:3, p. {row["page"]}, {title.strip()}, {row["museum"]}'
        edition += f'. ePSD2 {row["text_id"]}'
        if reason := sources.EXCEPTIONS.get(row['number']):
            edition += '. ' + reason
            if row['number'] == '585':
                edition += (
                    '. The article links no. 585 to P362380 and P362379 to no. 584. '
                    'CDLI lists P517759 retired under P362379 and P517760 under P362380'
                )
        elif doc[1] != row['text_id']:
            edition += '. Bibliographic comparison only'
        if row['number'] == '779':
            edition += (
                '. CDLI lists P517955 retired. That archive record is no. 780, Ex 204. '
                'The publication and museum number here agree with P517954'
            )
        url = 'https://cdli.earth/articles/cdlb/2023-3.pdf#page=' + row['page']
        for (oid,) in db.execute(
            'SELECT id FROM occurrence WHERE source=? ORDER BY id', (row['source'],)
        ):
            yield oid, 'nisaba:' + row['number'], edition, url
            if row['cdli']:
                yield (
                    oid,
                    'retired:' + row['text_id'],
                    'CDLI, retired number ' + row['text_id'],
                    row['cdli'],
                )
        if (
            row['source'] in ('P361840', 'P361882')
            and len(lines) > 5
            and lines[5].strip() == '2. sze ur5-ra engar dumu gu4-gur'
        ):
            for (oid,) in db.execute(
                """
                SELECT id FROM occurrence WHERE source=? AND line=6 AND start=4 AND end=5
                  AND category='person' AND raw='gu4-gur'""",
                (row['source'],),
            ).fetchall():
                db.execute(
                    """UPDATE occurrence SET status='conflict',method='publication',
                    normalized=NULL,name_key=NULL,reported=NULL WHERE id=?""",
                    (oid,),
                )
                yield (
                    oid,
                    'boundary:' + row['source'],
                    'CDLI, obv. 2 (27 Dec 2026), dumu-gu4-gur as one word. Girsu and the ePSD2 archive divide dumu gu4-gur',
                    row['cdli'],
                )


def word_refs(db, oid):
    refs = db.execute(
        """SELECT DISTINCT w.ref,w.line_no,w.position FROM reading r JOIN lex.analysis a ON r.analysis=a.id
           JOIN lex.word w ON w.id=a.word WHERE r.occurrence=? ORDER BY w.line_no,w.position""",
        (oid,),
    )
    return [ref for ref, *_ in refs]


def comparison(oid, row):
    citation = row['citation'] + ('. ' + row['note'] if row['note'] else '')
    detail = {
        k: row[k] for k in ('assessment', 'comparison', 'line_sha256', 'translation_sha256') if k in row
    }
    if 'selected_lines' in row:
        detail['selected_lines'] = [int(n) for n in row['selected_lines'].split()]
        detail['line_sha256'] = json.loads(row['line_sha256'])
    return oid, row['code'], citation, row['url'], row['reader_label'] or None, None, compact(detail)


def catalogue(db, table):
    """A British Museum summary is attached to a document and a recorded role.

    Where a mention has separate pieces, check every physical address. Never
    assume a summary is an edition of each piece or a new role assignment.
    """
    for row in records(table):
        if not row['reader_label']:
            continue
        hits = db.execute(
            """
            SELECT o.id,o.line,o.start,o.end,o.raw,o.target,d.witness
            FROM occurrence o JOIN lex.target t ON t.id=o.target JOIN lex.document d ON d.source=o.source
            WHERE o.source=:source AND o.category=:category AND t.owner=:owner
              AND o.layer!='canonical' AND d.original=:original AND json_extract(d.catalogue,'$.museum_no')=:museum
              AND EXISTS (SELECT 1 FROM accounting a WHERE a.source=o.source AND a.owner=t.owner
                           AND a.role=:role AND a.layer!='canonical')""",
            row,
        ).fetchall()
        if len(hits) != 1:
            continue
        oid, line, start, end, raw, target, witness = hits[0]
        if 'pieces' in row:
            pieces = db.execute(
                """SELECT line,token,start,end,spelling FROM lex.piece
                        WHERE target=? ORDER BY position""",
                (target,),
            )
            expected = json.loads(row['line_sha256'])
            if line is not None or [list(p) for p in pieces] != json.loads(row['pieces']):
                continue
        else:
            if (line, start, end, raw) != (
                int(row['line']),
                int(row['start']),
                int(row['end']),
                row['raw'],
            ):
                continue
            expected = {line: row['line_sha256']}
        lines = witness.splitlines()
        if any(
            hashlib.sha256(lines[int(n) - 1].encode()).hexdigest() != sha for n, sha in expected.items()
        ):
            continue
        if word_refs(db, oid) == row['refs'].split():
            yield comparison(oid, row)


def translations(db, table='translations.tsv'):
    """Attach comparisons only to the same written and translated lines."""
    for row in records(table):
        hits = db.execute(
            """
            SELECT o.id, d.witness FROM occurrence o JOIN lex.document d ON d.source=o.source
            LEFT JOIN lex.target t ON t.id=o.target
            WHERE o.source=:source AND o.line=:line AND o.start=:start AND o.end=:end
              AND o.raw=:raw AND o.category=:category AND o.layer!='canonical'
              AND t.owner IS nullif(:owner,'')""",
            row,
        ).fetchall()
        if len(hits) != 1:
            continue
        oid, witness = hits[0]
        n = int(row['line'])
        hashes = [
            hashlib.sha256(line.encode()).hexdigest() for line in witness.splitlines()[n - 1 : n + 1]
        ]
        if hashes != [row['line_sha256'], row['translation_sha256']]:
            continue
        if word_refs(db, oid) != row['refs'].split():
            continue
        # A conflicting rendering, a non-name sense and a tentative qualifier
        # all need to be searchable without imposing a preferred translation.
        kind = row['assessment']
        if kind in ('conflict', 'different', 'candidate'):
            status = 'candidate' if kind == 'candidate' else 'conflict'
            db.execute(
                """
                UPDATE occurrence SET status=?,method='translation',normalized=NULL,name_key=NULL,reported=NULL
                WHERE id=? AND status IN ('supported','candidate')""",
                (status, oid),
            )
        yield comparison(oid, row)


def parallel_labels(db):
    """Compare dotted PN readings without assigning a spelling across tablets.

    Both words must be independently supported. Require identical local
    and ORACC writings, entry, sense, form and morphological analysis.
    """
    for table in ('translations.tsv', 'published-readings.tsv'):
        examples = (
            row
            for row in records(table)
            if row['category'] == 'person' and row['reader_label'] and row['assessment'] == 'alternate'
        )
        db.executemany(
            """INSERT INTO parallel
               SELECT o.id,s.id,b.code
               FROM bibliography b JOIN occurrence s ON s.id=b.occurrence
               JOIN reading p ON p.occurrence=s.id AND p.part=0
               JOIN lex.analysis a ON a.id=p.analysis JOIN lex.word w ON w.id=a.word
               JOIN occurrence o ON o.spelling=s.spelling AND o.raw=s.raw AND o.source!=s.source
               JOIN reading q ON q.occurrence=o.id AND q.part=0
               JOIN lex.analysis z ON z.id=q.analysis JOIN lex.word v ON v.id=z.word
               WHERE b.code=:code AND b.reader_label=:reader_label
                 AND s.category='person' AND s.status='supported' AND s.method='exact'
                 AND s.target IS NOT NULL AND s.layer='both' AND NOT s.marked
                 AND o.category='person' AND o.status='supported' AND o.method='exact'
                 AND o.target IS NOT NULL AND NOT o.marked
                 AND a.pos='PN' AND z.pos='PN' AND instr(a.cf,'.')
                 AND a.entry_id=z.entry_id AND a.sense_id=z.sense_id AND a.form_id=z.form_id
                 AND w.form=v.form AND a.base=z.base AND a.norm=z.norm AND a.morph=z.morph
                 AND a.base!='' AND a.norm!='' AND a.morph!=''""",
            examples,
        )


def sections(db, rows):
    for row in rows:
        params = dict(row, project=PROJECT)
        hits = list(
            db.execute(
                """
            SELECT DISTINCT o.id FROM occurrence o
            JOIN lex.document d ON d.source=o.source JOIN lex.target t ON t.id=o.target
            JOIN reading r ON r.occurrence=o.id AND r.part=0
            JOIN lex.analysis f ON f.id=r.analysis AND f.kind='form'
            JOIN lex.word w ON w.source=o.source AND w.ref=:ref
            JOIN lex.analysis a ON a.word=w.id AND a.entry_id=f.entry_id
            WHERE o.source=:source AND d.original=:original AND t.owner=:owner
              AND json_extract(d.oracc,'$.project')=:project AND o.category=:category
              AND o.line=:line AND o.start=:start AND o.end=:end AND o.raw=:raw
              AND o.method=:method AND o.status='candidate' AND NOT o.marked
              AND w.alignment IS NULL AND w.form=:form AND w.frag=:frag AND w.label=:label
              AND w.line_no=:line_no AND w.position=:position AND a.node=:node
              AND a.entry_id=:entry_id AND a.cf=:cf AND a.gw=:gw AND a.pos=:pos AND a.epos=:epos
              AND a.norm=:norm AND a.base=:base AND a.morph=:morph
              AND NOT EXISTS (SELECT 1 FROM lex.alignment l
                              WHERE l.source=o.source AND l.line=o.line)""",
                params,
            )
        )
        if len(hits) == 1:
            fields = (
                'source',
                'ref',
                'cf',
                'gw',
                'pos',
                'epos',
                'form',
                'label',
                'norm',
                'base',
                'morph',
                'node',
                'line',
                'start',
                'end',
                'entry_id',
            )
            info = {k: row[k] for k in ('route', 'local_section', 'external_section', 'document_sha256')}
            info['kind'] = 'section'
            yield hits[0][0], PROJECT, *(row[k] for k in fields), compact(info)


def write(db, resources):
    db.execute("""INSERT INTO bdtns
        SELECT source,'oracc',number,number,0,NULL,NULL FROM (
            SELECT source,json_extract(catalogue,'$.bdtns_id') number FROM lex.document)
        WHERE length(number)=6 AND number NOT GLOB '*[^0-9]*'""")
    db.executemany(
        """INSERT INTO bdtns
        SELECT source,:authority,:number,:raw,:row,NULL,NULL FROM lex.document WHERE source=:source""",
        records('bdtns.tsv'),
    )
    db.executemany(
        """
        UPDATE bdtns SET assessment=:assessment, note=:note
        WHERE source=:source AND number=:number""",
        records('bdtns-review.tsv'),
    )
    cite = 'INSERT INTO bibliography VALUES(?,?,?,?,?,?,?)'
    reference = 'INSERT INTO bibliography(occurrence,code,citation,url) VALUES(?,?,?,?)'
    dated = years.year_names(db, records('years.tsv'), records('year-formulas.tsv'))
    db.executemany(reference, list(dated))
    db.executemany(reference, nisaba(db))
    for table in ('translations.tsv', 'published-readings.tsv', 'basket.tsv'):
        db.executemany(cite, list(translations(db, table)))
    for table in ('bm-catalogue.tsv', 'bm-multipart.tsv'):
        db.executemany(cite, catalogue(db, table))
    for values in (
        ('greco.tsv', 'A. Greco, CDLJ 2021:2', 'https://cdli.earth/articles/cdlj/2021-2', 'place'),
        (
            'greco-labels.tsv',
            'A. Greco, CDLJ 2021:2',
            'https://cdli.earth/articles/cdlj/2021-2',
            'person',
        ),
        (
            'greco-gardens.tsv',
            'A. Greco, Garden Administration, BPOA 12 (2015)',
            'https://www.academia.edu/37076759/Garden_Administration_in_the_Girsu_Province_during_the_Neo_Sumerian_Period',
        ),
        ('alivernini.tsv', 'S. Alivernini, CDLB 2017:1', 'https://cdli.earth/articles/cdlb/2017-1'),
        ('bdtns-spellings.tsv', 'Database of Neo-Sumerian Texts (BDTNS)', None),
        (
            'notizia12.tsv',
            'P. Notizia and A. di Ludovico, CDLB 2012:3',
            'https://cdli.earth/articles/cdlb/2012-3',
        ),
        ('notizia22.tsv', 'P. Notizia, ZA 112 (2022)', 'https://doi.org/10.1515/za-2022-0001'),
        ('george.tsv', 'A. George, House Most High (1993)', GEORGE),
        ('gabbay.tsv', 'U. Gabbay, OIS 9 (2013)', 'https://doi.org/10.83354/hkqd-7q96'),
        ('patterson.tsv', *PATTERSON),
        ('stations.tsv', *PATTERSON),
        ('schrakamp.tsv', 'I. Schrakamp, CDLN 2014:14', 'https://cdli.earth/articles/cdln/2014-14'),
        (
            'brunke.tsv',
            'H. Brunke, KASKAL 5 (2008)',
            'https://www.academia.edu/126509301/The_nakabtum_an_Administrative_Superstructure_for_the_Storage_and_Distribution_of_Agricultural_Products_KASKAL_5_2008_111_126_',
        ),
        ('borrelli.tsv', 'N. Borrelli, dNisaba za3-mi2 (2021)', 'https://hdl.handle.net/11574/211081'),
        (
            'li.tsv',
            'Z. Li, Support for Messengers (2021)',
            'https://edoc.ub.uni-muenchen.de/28429/1/Li_Zhi.pdf#page=48',
        ),
        (
            'itt2.tsv',
            'H. de Genouillac, ITT II/1 (1910)',
            'https://etana.org/sites/default/files/TOME2-final.pdf#page=20',
        ),
        ('zanetti.tsv', *ZANETTI),
        ('zanetti-components.tsv', *ZANETTI),
        ('zanetti-gaps.tsv', *ZANETTI),
        ('zanetti-lines.tsv', *ZANETTI),
    ):
        db.executemany(cite, list(passages(db, *values)))
    review(db)
    db.executemany(reference, list(discrepancies(db)))
    db.executemany(reference, headwords(db))
    db.executemany(reference, appendix(db))
    parallel_labels(db)
    insert = 'INSERT INTO edition VALUES(' + ','.join('?' * 19) + ')'
    db.executemany(insert, revisions(db))
    db.executemany(insert, sections(db, records('sections.tsv')))
    db.executemany(insert, seal_links.parallels(db))
    if resources is not None:
        db.executemany(insert, royal.parallels(db, resources))
