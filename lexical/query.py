"""Read-only, field-grained search. All filters on a reading apply to the same analysis."""
import json
from pathlib import Path

from girsu import Graph, resolve_pointer

from . import snapshot
from .align import key, technical
from .build import ROOT, check_binding, read_only
from .fields import lines

LAYERS = {'default': 'current_target', 'canonical': 'canonical_target'}
ROUTES = {
    'context': ('context',),
    'dictionary': ('context', 'dictionary'),
    'candidates': ('context', 'dictionary', 'ambiguous', 'variant'),
    'all': ('context', 'dictionary', 'ambiguous', 'variant', 'conflict'),
}


def _reading(filters, passage):
    """Return a parameterized set of field IDs, with one route per evidence class."""
    criteria, args = [], []
    for name in ('pos', 'epos', 'norm', 'base', 'morph', 'lang', 'sense', 'node'):
        if name in filters:
            criteria.append(f'a.{name}=?')
            args.append(filters.pop(name))
    if 'lemma' in filters:
        # Citation forms retain case and subscripts in storage. Compare
        # only attested citation forms under ATF encoding conversion.
        criteria.append('a.cf IN (SELECT DISTINCT cf FROM lex_entry WHERE technical(cf)=?)')
        args.append(technical(filters.pop('lemma')))
    if 'meaning' in filters:
        term = filters.pop('meaning').casefold()
        if not term:
            raise ValueError('Expected a nonempty English term')
        criteria.append("""(a.sense_id IN (SELECT sense_id FROM lex_sense WHERE instr(fold(meaning),?))
                       OR a.entry_id IN (SELECT entry_id FROM lex_entry WHERE instr(fold(gw),?)))""")
        args.extend([term, term])
    if 'identifier' in filters:
        ident = filters.pop('identifier')
        # ORACC local IDs (even e.g. o0023086.0) can name different
        # forms in the project and the master glossary. Only OIDs are global.
        if ':' in ident:
            criteria.append('(a.entry_id=? OR a.sense_id=? OR a.form_id=?)')
            args.extend([ident]*3)
        elif ident.startswith('o') and ident[1:].isdigit():
            criteria.append("""(a.entry_id IN (SELECT entry_id FROM lex_entry WHERE oid=?)
                         OR a.sense_id IN (SELECT sense_id FROM lex_sense WHERE oid=?))""")
            args.extend([ident, ident])
        else:
            raise ValueError('Use an OID or a namespaced entry, sense or form ID')
    if 'analysis' in filters:
        criteria.append('a.kind=?')
        args.append(filters.pop('analysis'))
    if 'scope' in filters:
        if passage or filters['scope'] not in ('whole', 'part'):
            raise ValueError('scope applies to whole or part of an expression only')
        criteria.append('h.scope=?')
        args.append(filters.pop('scope'))
    if filters:
        raise TypeError('Unknown search filters: ' + ', '.join(filters))
    return criteria, args


def _passages(where):
    # A phrase is in the cited context only when *every* member is covered.
    return f"""
        WITH wanted AS (SELECT id,word FROM analysis a WHERE {where}),
        members AS (
            SELECT id,word,1 AS required FROM wanted WHERE word IS NOT NULL
            UNION ALL
            SELECT a.id,m.word,(SELECT count(*) FROM constituent WHERE compound=a.id)
            FROM wanted a JOIN constituent c ON c.compound=a.id JOIN analysis m ON m.id=c.member
        )
        SELECT p.target FROM members m JOIN word w ON w.id=m.word
        JOIN alignment l ON l.id=w.alignment JOIN passage p ON p.alignment=l.id
        WHERE l.match IN ('exact','segmented') AND (? OR NOT l.marked)
        GROUP BY m.id,p.target HAVING count(*)=max(m.required)
    """


def _selection(*, layer='default', level=None, marked=False, passage=False,
               also=(), **filters):
    restrict = level is not None
    level = 'context' if level is None else level
    if layer not in LAYERS or level not in ROUTES:
        raise ValueError('Unknown layer or evidence level')
    if also and level in ('all','candidates'):
        raise ValueError('Competing analyses cannot establish co-occurrence')
    if passage and level != 'context':
        raise ValueError('Passage searches use aligned contextual annotations only')
    terms, args = [], []
    for name in ('source','pointer','owner','kind','code','value','expression',
                 'technical','key','resolution','location'):
        if name in filters:
            value = filters.pop(name)
            if name == 'technical':
                value = technical(value)
            if name == 'key':
                value = key(value)
            terms.append(f't.{name} IS ?')
            args.append(value)
    if filters or passage or restrict or also:
        groups = (filters, *also) if filters or not also else also
        for group in groups:
            criteria, params = _reading(dict(group), passage)
            if passage:
                query = _passages(' AND '.join(criteria) or '1')
                params.append(marked)
            else:
                criteria.append('h.route IN (' + ','.join('?' for _ in ROUTES[level]) + ')')
                params.extend(ROUTES[level])
                if not marked:
                    criteria.append('h.marked=0')
                query = ('SELECT h.target FROM analysis a JOIN hit h ON h.analysis=a.id WHERE '
                         + ' AND '.join(criteria))
            terms.append(f't.id IN ({query})')
            args.extend(params)
    return LAYERS[layer], ' AND '.join(terms) or '1', args


def rows(db, sql, args=()):
    cursor = db.execute(sql, args)
    names = [c[0] for c in cursor.description]
    return (dict(zip(names, row)) for row in cursor)


class Index:
    """Open once per batch. A stale release is never silently joined to live records."""
    def __init__(self, path, *, root=ROOT):
        self.graph = Graph(root)
        self.db = read_only(Path(path))
        try:
            self.metadata = check_binding(self.db, self.graph.root)
            snapshot.inputs(self.graph.root, verify=True)
            self.db.create_function('technical', 1, lambda s: technical(s or ''))
            self.db.create_function('fold', 1, lambda s: (s or '').casefold())
        except BaseException:
            self.db.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.db.close()

    def search(self, *, limit=None, **filters):
        """One result per source and field pointer, regardless of competing analyses."""
        table, where, args = _selection(**filters)
        query = f"""SELECT t.*, d.version, d.original, d.default_hash
                    FROM {table} t JOIN document d ON t.source=d.source
                    WHERE {where} ORDER BY t.id"""
        if limit is not None:
            if not isinstance(limit, int) or limit < 0:
                raise ValueError('limit must be a nonnegative integer')
            query += ' LIMIT ?'
            args.append(limit)
        for row in rows(self.db, query, args):
            row['view'] = filters.get('layer', 'default')
            row['refs'] = json.loads(row['refs'])
            yield row

    def count(self, *, by='field', **filters):
        """Count fields, local objects, sources or distinct exact evidence selections."""
        table, where, args = _selection(**filters)
        sql = f' FROM {table} t WHERE {where}'
        if by == 'field':
            query = 'SELECT count(*)' + sql
        elif by in ('object', 'source'):
            grouping = 't.source,t.owner' if by == 'object' else 't.source'
            query = f'SELECT count(*) FROM (SELECT DISTINCT {grouping}' + sql + ')'
        elif by == 'span':
            query = """SELECT count(*) FROM (SELECT DISTINCT t.source, (
                SELECT group_concat(coord,';') FROM (
                    SELECT printf('%d:%d:%d:%d',line,token,start,end) AS coord
                    FROM piece WHERE target=t.id ORDER BY position
                )) AS coords""" + sql + " AND t.location IN ('exact','localized'))"
        else:
            raise ValueError('Unknown counting unit')
        return self.db.execute(query, args).fetchone()[0]

    def forms(self, spelling, *, marked=False):
        """Independent form lookup, including homographs in the full dictionary.

        A match need not occur in any Girsu source. Leave disambiguators
        visible and report them as a separate kind of candidate.
        """
        if not marked and technical(spelling) != key(spelling):
            return
        k = key(spelling)
        if not k:
            return
        for row in rows(self.db, """
            SELECT e.namespace,e.entry_id,e.oid,e.headword,f.form_id,f.form,
                   s.sense_id,s.oid AS sense_oid,s.meaning,s.pos
            FROM lex_form f JOIN lex_entry e ON e.entry_id=f.entry_id
            LEFT JOIN lex_sense_form sf ON sf.form_id=f.form_id
            LEFT JOIN lex_sense s ON s.sense_id=sf.sense_id
            WHERE f.key=? OR (f.key>=? AND f.key<?)
            ORDER BY e.namespace,e.entry_id,s.sense_id,f.form_id
        """, (k,k+chr(92),k+']')):
            row['disambiguated'] = key(row['form']) != k
            yield row

    def inspect(self, source, pointer, *, layer='default'):
        """Return the accounting context and every lexical alternative with evidence."""
        target = next(self.search(source=source, pointer=pointer, layer=layer), None)
        if not target:
            raise KeyError((source, pointer))
        doc = next(rows(self.db, 'SELECT * FROM document WHERE source=?', (source,)))
        check_binding(self.db, self.graph.root)
        graph = Graph(self.graph.root)
        default, envelope = graph._default(source)
        if envelope['version_hash'] != doc['version'] or envelope['default_record_sha256'] != doc['default_hash']:
            raise ValueError('Record binding changed')
        record = default if layer == 'default' else graph.evidence_record(source)
        if record['document']['source_version']['sha256'] != doc['original']:
            raise ValueError('Witness binding changed')
        evidence = {e['id']: e['spans'] for e in record['document']['evidence']}
        anchors = {ref: evidence[ref] for ref in target['refs']}
        cited = {s['line'] for spans in anchors.values() for s in spans}
        passage = {l.number: l.raw for l in lines(doc['witness']) if l.number in cited}
        top = pointer.split('/')
        context = '/'.join(top[:4] if top[1] == 'document' else top[:3])
        args = (target['id'],)
        pieces = list(rows(self.db, 'SELECT * FROM piece WHERE target=? ORDER BY position', args))
        links = list(rows(self.db, """SELECT l.*, w.ref, w.line_ref, w.label, w.form, w.frag,
            w.position, w.id AS word_id FROM passage p JOIN alignment l ON p.alignment=l.id
            JOIN word w ON w.alignment=l.id WHERE p.target=? ORDER BY l.line,l.start,w.position""", args))
        # These include annotations of cited neighbours. Keep them separate
        # from direct matches, including for fields which only have a code.
        context_words = list(rows(self.db, """
            SELECT a.*,w.ref,l.match,l.marked FROM passage p
            JOIN alignment l ON p.alignment=l.id JOIN word w ON w.alignment=l.id
            JOIN analysis a ON a.word=w.id WHERE p.target=? ORDER BY l.line,l.start,w.position,a.id
        """, args))
        context_compounds = list(rows(self.db, """
            SELECT a.* FROM passage p JOIN word w ON w.alignment=p.alignment
            JOIN analysis m ON m.word=w.id JOIN constituent c ON c.member=m.id
            JOIN analysis a ON a.id=c.compound
            WHERE p.target=? GROUP BY a.id
            HAVING count(*)=(SELECT count(*) FROM constituent WHERE compound=a.id) ORDER BY a.id
        """, args))
        readings = list(rows(self.db, """SELECT h.route,h.scope,h.first,h.stop,h.marked,a.*,
            e.oid,e.headword,s.oid AS sense_oid,f.form,v.basis AS variant_basis,v.signs,
            w.ref,w.label,w.form AS written,w.frag
            FROM hit h JOIN analysis a ON h.analysis=a.id LEFT JOIN lex_entry e ON e.entry_id=a.entry_id
            LEFT JOIN lex_sense s ON s.sense_id=a.sense_id LEFT JOIN lex_form f ON f.form_id=a.form_id
            LEFT JOIN variant v ON v.analysis=a.id LEFT JOIN word w ON a.word=w.id WHERE h.target=? ORDER BY h.first,h.stop,a.id""", args))
        for analysis in readings + context_compounds:
            if analysis.get('signs'):
                analysis['signs'] = json.loads(analysis['signs'])
            if analysis['kind'] in ('psu', 'cof'):
                analysis['members'] = list(rows(self.db, """SELECT a.node,w.ref,w.form FROM constituent c
                    JOIN analysis a ON a.id=c.member JOIN word w ON w.id=a.word
                    WHERE c.compound=? ORDER BY c.position""", (analysis['id'],)))
        result = dict(layer=layer, target=target, anchors=anchors, passage=passage, pieces=pieces,
                      alignments=links, readings=readings, context_pointer=context,
                      cited_words=context_words, cited_compounds=context_compounds,
                      accounting=resolve_pointer(record, context), catalogue=json.loads(doc['catalogue'] or 'null'),
                      oracc=json.loads(doc['oracc'] or 'null'), archives=self.metadata['binding']['archives'])
        if layer == 'default':
            result['research'] = graph.research_value(source, pointer)
            try:
                result['neighbours'] = graph.neighbours(source, target['owner'])
            except KeyError:
                # Not every owner (notably a written measurement term) is a graph node.
                result['neighbours'] = None
        return result
