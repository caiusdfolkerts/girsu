"""One row per written occurrence, regardless of competing readings and entry links."""

import json
import re
from contextlib import closing
from pathlib import Path

from lexical.align import key
from lexical.build import ROOT, read_only
from lexical.fields import lines
from lexical.query import LAYERS, rows
from lexical.query import Index as Vocabulary

from . import build, context
from .resolve import search_key

ORACC = 'https://oracc.museum.upenn.edu/'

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
    'Emah[2]TN': ('nos. 715, 718–719, 724–726', 'Emah'),
    'Eninnu[1]TN': ('nos. 897–898', 'Eninnuanzubabbar'),
    'Ezikalama[1]TN': ('nos. 1245–1246', 'Ezikalamma'),
    'E₂.hur.sag[00]TN': ('nos. 473–474', None),
    'Karzida[1]TN': ('pp. 108–109, s.v. (é.)kar.zi.da', None),
    'Tiraš[1]TN': ('no. 1097', None),
}
NOTIZIA = 'https://doi.org/10.1086/703851'


def bibliography(result):
    # A tablet edition is relevant even when the reading is held back.
    # The appendix also includes a text without the house expression.
    catalogue = result['catalogue'] or {}
    publication = catalogue.get('primary_publication') or ''
    history = catalogue.get('publication_history')
    if publication.startswith('JCS 71, p. ') and history == 'Notizia, P. (2019) ' + publication:
        result['edition_reference'] = dict(scope='document', reference=history, url=NOTIZIA)
    elif result['source'] == 'P205975' and publication == 'PPAC 5 0578':
        result['edition_reference'] = dict(
            scope='comparison',
            reference='Notizia, JCS 71 (2019), p. 28, no. 6, note on obv. 4–5',
            url=NOTIZIA,
        )
    for reading in result['readings']:
        cited = TEMPLE_REFERENCES.get(reading['headword'])
        if cited and (reading['entry_id'] or '').startswith('qpn:'):
            location, term = cited
            comparison = {
                'reference': 'George, House Most High (1993), ' + location,
                'url': 'https://www.eisenbrauns.org/books/titles/978-0-931464-80-5.html',
            }
            if term:
                comparison.update(btto=ORACC + 'btto/cbd/qpn/onebigfile.html', headword=term)
            reading['compare_name'] = comparison


def sources(source, catalogue, project):
    links = {}
    if re.fullmatch('P[0-9]{6}', source):
        links['cdli'] = 'https://cdli.earth/' + source
    if project:
        links['oracc'] = ORACC + project + '/' + source
    bdtns = (catalogue or {}).get('bdtns_id', '')
    if re.fullmatch('[0-9]{6}', bdtns or ''):
        links['bdtns'] = 'https://bdtns.cesga.es/' + bdtns
    return links


def entry_test(text, args, layer):
    """Match dictionary forms and actual supported spellings in this view."""
    term = search_key(text)
    args.extend([term, key(text), text, term, layer])
    return """a.entry_id IN (
            SELECT entry_id FROM alias WHERE term=?
            UNION ALL SELECT entry_id FROM lex_form WHERE key=?
            UNION ALL SELECT entry_id FROM lex_entry WHERE cf=?
            UNION ALL SELECT p.entry_id FROM occurrence s
              JOIN reading sr ON sr.occurrence=s.id AND sr.part=0
              JOIN analysis p ON p.id=sr.analysis
              WHERE s.spelling=? AND s.status='supported' AND s.layer IN ('both',?))"""


def name_test(text, args, layer):
    """Allow inflected spellings of every word in an attested complete sequence."""
    term = search_key(text)
    if term == 'house of ur-dun':
        args.append('e ur.dun')
        return 'o.name_key=?'
    args.append(term)
    options = [
        'o.name_key=?',
        f"""o.id IN (
        SELECT r.occurrence FROM analysis a JOIN reading r ON r.analysis=a.id
        WHERE r.part=0 AND {entry_test(text, args, layer)})""",
    ]
    words = text.split()
    if len(words) > 1:
        tests = ["o.status='supported'", "o.method IN ('components','extra_house')", 'o.end-o.start=?']
        args.append(len(words))
        for i, word in enumerate(words, 1):
            args.append(i)
            tests.append(f"""EXISTS (SELECT 1 FROM reading r JOIN analysis a ON a.id=r.analysis
               WHERE r.occurrence=o.id AND r.part=? AND a.kind='word' AND {entry_test(word, args, layer)})""")
        options.append('(' + ' AND '.join(tests) + ')')
    return '(' + ' OR '.join(options) + ')'


def selection(
    *,
    layer='default',
    status='supported',
    origin='all',
    name=None,
    normalized=None,
    component=None,
    component_pos=None,
    pos=None,
    authority=None,
    entry=None,
    role=None,
    kind=None,
    via=None,
    spelling=None,
    gazetteer=None,
    **filters,
):
    if layer not in LAYERS or origin not in ('all', 'mention', 'text'):
        raise ValueError('Unknown view or origin')
    if status not in ('all', 'supported', 'conflict', 'candidate', 'unresolved'):
        raise ValueError('Unknown status')
    where = ["o.layer IN ('both',?)"]
    args = [layer]
    if origin != 'all':
        where.append('o.target IS ' + ('NULL' if origin == 'text' else 'NOT NULL'))
    if status != 'all':
        filters['status'] = status
    if spelling is not None:
        filters['spelling'] = search_key(spelling)
    if normalized is not None:
        # Use the keyed index, then require literal equality with the display label.
        where.append('o.name_key=? AND o.normalized=?')
        args.extend([search_key(normalized), normalized])
    for k, v in filters.items():
        if k not in (
            'source',
            'method',
            'category',
            'status',
            'spelling',
            'raw',
            'search_form',
            'id',
            'line',
            'marked',
            'owner',
            'pointer',
        ):
            raise TypeError(f'Unknown filter: {k}')
        where.append(('t.' if k in ('owner', 'pointer', 'search_form') else 'o.') + k + '=?')
        args.append(v)

    # A query by spelling expands to *all* corresponding authority entries.
    # This never disambiguates a spelling in the underlying source.
    if name is not None:
        if not (search_key(name) or '').strip():
            raise ValueError('Expected a nonempty name')
        if pos is None and authority is None:
            where.append(name_test(name, args, layer))
    if pos is not None or authority is not None:
        tests = ['r.part=0']
        if name is not None:
            tests.append(entry_test(name, args, layer))
        for field, value in (('a.pos', pos), ('a.entry_id', authority)):
            if value is not None:
                tests.append(field + '=?')
                args.append(value)
        where.append(
            'o.id IN (SELECT r.occurrence FROM reading r JOIN analysis a ON a.id=r.analysis WHERE '
            + ' AND '.join(tests)
            + ')'
        )
    if component is not None or component_pos is not None:
        tests = ['r.part>0']
        if component is not None:
            tests.append(f'({entry_test(component, args, layer)} OR a.cf=? OR a.entry_id=?)')
            args += [component, component]
        if component_pos is not None:
            tests.append('a.pos=?')
            args.append(component_pos)
        where.append(
            'o.id IN (SELECT r.occurrence FROM reading r JOIN analysis a ON a.id=r.analysis WHERE '
            + ' AND '.join(tests)
            + ')'
        )
    if gazetteer is not None:
        where.append("""o.category='place' AND o.status='supported' AND o.id IN (
            SELECT r.occurrence FROM gazetteer g JOIN analysis a ON a.entry_id=g.entry_id
            JOIN reading r ON r.analysis=a.id WHERE r.part=0
            AND (?=json_extract(g.links,'$.pleiades') OR ?='cigs:'||json_extract(g.links,'$.cigs')
            OR ?='geonames:'||json_extract(g.links,'$.oracc_geonames')))""")
        args += [gazetteer] * 3
    # Default to the designated mention. A caller can explicitly follow
    # a different mention through a specified span relationship.
    if via not in (None, 'mention', 'equal', 'inside', 'contains'):
        raise ValueError('Unknown accounting path')
    if any(v is not None for v in (entry, role, kind, via)):
        tests = ['b.source=o.source', "b.layer IN ('both',?)"]
        args.append(layer)
        if via is None or via == 'mention':
            tests.append('b.owner=t.owner')
        else:
            tests.append("""b.owner IN (SELECT m.owner FROM anchor d JOIN target m ON m.id=d.target
                WHERE d.occurrence=o.id AND d.scope=? AND m.layer IN ('both',?))""")
            args += [via, layer]
        for k, v in (('entry', entry), ('role', role), ('kind', kind)):
            if v is not None:
                tests.append('b.' + k + '=?')
                args.append(v)
        where.append('EXISTS (SELECT 1 FROM accounting b WHERE ' + ' AND '.join(tests) + ')')
    tables = ' FROM occurrence o LEFT JOIN target t ON t.id=o.target'
    return tables, ' AND '.join(where), args


class Index:
    """Use the verified vocabulary connection and its Girsu Graph."""

    def __init__(self, path, lexical, *, root=ROOT, verify=False):
        self.vocabulary = Vocabulary(lexical, root=root)
        self.db = self.vocabulary.db
        self.graph = self.vocabulary.graph
        self.metadata = self.vocabulary.metadata
        try:
            self.path = Path(path)
            with closing(read_only(self.path)) as db:
                self.counts = build.check(db, build.binding(self.metadata), full=verify)
                if verify:
                    db.execute(
                        'ATTACH DATABASE ? AS lex', (Path(lexical).resolve().as_uri() + '?mode=ro',)
                    )
                    build.validate(db)
            self.db.execute('ATTACH DATABASE ? AS names', (self.path.resolve().as_uri() + '?mode=ro',))
        except BaseException:
            self.db.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.db.close()

    def count(self, **filters):
        tables, where, args = selection(**filters)
        return self.db.execute('SELECT count(*)' + tables + ' WHERE ' + where, args).fetchone()[0]

    def search(self, *, limit=None, **filters):
        tables, where, args = selection(**filters)
        columns = """SELECT o.id,o.source,o.category,o.layer,t.pointer,t.owner,o.line,o.start,o.end,
                   o.raw,o.normalized,o.method,o.status,o.marked,t.search_form,
                   d.version,d.original,d.default_hash,json_extract(d.oracc,'$.project') project"""
        query = columns + tables + ' JOIN document d ON d.source=o.source WHERE ' + where
        query += ' ORDER BY o.id'
        if limit is not None:
            if not isinstance(limit, int) or limit < 0:
                raise ValueError('Expected a nonnegative limit')
            query += ' LIMIT ?'
            args.append(limit)
        for row in rows(self.db, query, args):
            row['view'] = filters.get('layer', 'default')
            row['readings'] = list(self.readings(row))
            if row['method'] == 'other_field':
                row['other_fields'] = [
                    field
                    for reading in row['readings']
                    if not reading['part']
                    for field in context.other_fields(self.db, reading['id'], row['view'])
                ]
            row['accounting'] = list(self.paths(row)) if row['owner'] else []
            row['related_paths'] = list(self.related_paths(row))
            yield row

    def paths(self, row):
        yield from rows(
            self.db,
            """
            SELECT entry,kind,role,pointer,reference FROM accounting
            WHERE source=? AND owner=? AND layer IN ('both',?)
            ORDER BY pointer,reference,entry,kind
            """,
            (row['source'], row['owner'], row['view']),
        )

    def related_paths(self, row):
        """These links belong to separate mentions with overlapping bounds."""
        yield from rows(
            self.db,
            """
            SELECT b.scope,t.owner,t.pointer AS mention,t.code,t.expression,
                   k.entry,k.kind,k.role,k.pointer,k.reference
            FROM anchor b JOIN target t ON t.id=b.target
            JOIN accounting k ON k.source=t.source AND k.owner=t.owner
            WHERE b.occurrence=? AND b.scope!='mention'
              AND t.layer IN ('both',?) AND k.layer IN ('both',?)
            ORDER BY b.target,k.pointer,k.reference,k.entry,k.kind
            """,
            (row['id'], row['view'], row['view']),
        )

    def readings(self, occurrence):
        for r in rows(
            self.db,
            """
            SELECT r.part,a.id,a.kind,a.cf,a.gw,a.pos,a.epos,a.entry_id,a.sense_id,a.form_id,
                   e.headword,a.norm,a.ftype,a.node,w.ref,w.label,w.form,w.frag,f.form glossary_form,
                   l.basis,l.match,l.marked,h.route AS field_route,
                   g.links,c.agrees,m.segm,m.xpos,m.written,b.node manual_node
            FROM reading r JOIN occurrence o ON o.id=r.occurrence JOIN analysis a ON a.id=r.analysis
            LEFT JOIN hit h ON h.target=o.target AND h.analysis=a.id
                AND (CASE WHEN h.scope='whole' THEN 0 ELSE h.first+1 END)=r.part
            LEFT JOIN lex_entry e ON e.entry_id=a.entry_id LEFT JOIN word w ON w.id=a.word
            LEFT JOIN lex_form f ON f.form_id=a.form_id LEFT JOIN alignment l ON l.id=w.alignment
            LEFT JOIN gazetteer g ON g.entry_id=a.entry_id
            LEFT JOIN comparison c ON c.analysis=a.id LEFT JOIN mtaac m ON m.analysis=c.manual
            LEFT JOIN analysis b ON b.id=c.manual
            WHERE r.occurrence=? ORDER BY r.part,r.analysis""",
            (occurrence['id'],),
        ):
            manual = {k: r.pop(k) for k in ('agrees', 'segm', 'xpos', 'written', 'manual_node')}
            if manual['agrees'] is not None:
                r['mtaac_manual'] = manual
            links = r.pop('links')
            if (
                links
                and not r['part']
                and occurrence['status'] == 'supported'
                and occurrence['category'] == 'place'
            ):
                r['gazetteer'] = json.loads(links)
            if r['ref']:
                r['url'] = ORACC + occurrence['project'] + '/' + occurrence['source'] + '#' + r['ref']
            yield r

    def variants(self, authority):
        """Published forms of exactly one project-scoped entry, including unattested forms here."""
        yield from rows(
            self.db,
            """SELECT e.entry_id,e.headword,f.form_id,f.form
            FROM lex_entry e JOIN lex_form f USING(entry_id)
            WHERE e.entry_id=? ORDER BY f.form_id""",
            (authority,),
        )

    def inspect(self, ident, *, layer='default'):
        result = next(self.search(id=ident, layer=layer, status='all'), None)
        if not result:
            raise KeyError((ident, layer))
        source = result['source']
        doc = next(rows(self.db, 'SELECT * FROM document WHERE source=?', (source,)))
        result['catalogue'] = json.loads(doc['catalogue'] or 'null')
        result['oracc'] = json.loads(doc['oracc'] or 'null')
        result['links'] = sources(source, result['catalogue'], result['project'])
        bibliography(result)
        result['archives'] = self.metadata['binding']['archives']
        result['witness'] = {
            ln.number: ln.raw
            for ln in lines(doc['witness'])
            if result['line'] is None or abs(ln.number - result['line']) <= 1
        }
        for r in result['readings']:
            r['details'] = next(rows(self.db, 'SELECT * FROM analysis WHERE id=?', (r['id'],)))
            r['members'] = list(
                rows(
                    self.db,
                    """SELECT a.*,w.ref,w.label,w.form FROM constituent c
                JOIN analysis a ON a.id=c.member JOIN word w ON w.id=a.word
                WHERE c.compound=? ORDER BY c.position""",
                    (r['id'],),
                )
            )
            r['variants'] = list(self.variants(r['entry_id']))
        result['anchors'] = list(
            rows(
                self.db,
                f"""SELECT b.scope,t.owner,t.pointer,t.code,t.expression
            FROM anchor b JOIN {LAYERS[layer]} t ON t.id=b.target WHERE b.occurrence=?
            ORDER BY b.target""",
                (ident,),
            )
        )
        result['fields'] = context.field_context(
            self.db, source, result['line'], result['start'], result['end'], layer
        )
        result['context'] = context.context(
            self.graph, source, [a['owner'] for a in result['anchors']], layer
        )
        if result['pointer']:
            result['lexical'] = self.vocabulary.inspect(source, result['pointer'], layer=layer)
        return result
