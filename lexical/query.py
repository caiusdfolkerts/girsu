"""Read-only, field-grained search. All filters on a reading apply to the same analysis."""
from itertools import groupby
import json
from pathlib import Path

from girsu import Graph, resolve_pointer

from . import mtaac, snapshot
from .align import key, readable, technical
from .build import ROOT, check_binding, read_only
from .conventions import COMPLETIONS
from .fields import lines

LAYERS = {'default': 'current_target', 'canonical': 'canonical_target'}
ROUTES = {
    'context': ('context',),
    'dictionary': ('context', 'dictionary'),
    'candidates': ('context', 'dictionary', 'ambiguous', 'variant'),
    'all': ('context', 'dictionary', 'ambiguous', 'variant', 'conflict'),
}
# Narrow projections of existing evidence. None is added to default search.
COMPARISONS = ('saga', 'prefix', 'group')
SPECIAL = (*COMPARISONS, 'attested', 'aform', 'number')
SINGLE_ROUTES = (*ROUTES['all'], 'tag', *mtaac.COLLECTIONS.values(), *SPECIAL)

# Require an explicit ORACC aform linked to the exact dictionary spelling.
ALTERNATE_FORMS = """SELECT b.id FROM analysis b JOIN word w ON w.id=b.word
    JOIN alignment l ON l.id=w.alignment JOIN lex_form f ON f.form_id=b.form_id
    WHERE b.aform!='' AND f.form=b.aform AND l.match='conflict'
    AND l.stop=l.first+1 AND l.end=l.start+1
    AND technical(b.aform)=spelling_key(l.local_text)
    AND NOT EXISTS (SELECT 1 FROM analysis other
                    WHERE other.word=w.id AND other.id!=b.id)"""

# A field can cite several separated spans. Source plus the complete ordered
# sequence of code-point slices is the physical counting unit.
SPAN_SQL = """(SELECT group_concat(coord,';') FROM (
    SELECT printf('%d:%d:%d:%d',line,token,start,end) AS coord
    FROM piece WHERE target=t.id ORDER BY position))"""


def _oid(ident):
    if ':' in ident:
        return False
    if ident.startswith('o') and ident[1:].isdigit():
        return True
    raise ValueError('Use an OID or a namespaced entry, sense or form ID')


def _reading(filters, passage):
    """Return a parameterized set of field IDs, with one route per evidence class."""
    criteria, args = [], []
    if 'ref' in filters:
        # A written word can have more than one lemma node (a COF).
        ref = filters.pop('ref')
        criteria.append('a.word IN (SELECT id FROM word WHERE source=? AND ref=?)')
        args.extend([ref.partition('.')[0], ref])
    for name in ('segm', 'xpos'):
        if name in filters:
            criteria.append(f'a.id IN (SELECT analysis FROM mtaac WHERE {name}=?)')
            args.append(filters.pop(name))
    for name in ('pos', 'epos', 'norm', 'base', 'morph', 'cont', 'lang', 'sense', 'node', 'aform', 'exoprj'):
        if name in filters:
            if name in ('norm', 'morph', 'sense') and filters[name]:
                criteria.append(f"a.{name}!=''")
            criteria.append(f'a.{name}=?')
            args.append(filters.pop(name))
    if 'lemma' in filters:
        # Citation forms retain case and subscripts in storage. Compare
        # only attested citation forms under ATF encoding conversion.
        criteria.append('a.cf IN (SELECT DISTINCT cf FROM lex_entry WHERE technical(cf)=?)')
        args.append(technical(filters.pop('lemma')))
    if 'form' in filters:
        spelling = filters.pop('form')
        criteria.append('a.form_id IN (SELECT form_id FROM lex_form WHERE key=? AND technical(form)=?)')
        args.extend([key(spelling), technical(spelling)])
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
        if _oid(ident):
            criteria.append("""(a.entry_id IN (SELECT entry_id FROM lex_entry WHERE oid=?)
                         OR a.sense_id IN (SELECT sense_id FROM lex_sense WHERE oid=?))""")
            args.extend([ident, ident])
        else:
            criteria.append('(a.entry_id=? OR a.sense_id=? OR a.form_id=?)')
            args.extend([ident]*3)
    if 'analysis' in filters:
        # Without STAT4 SQLite can assume equally common kinds and scan
        # every hit to find a handful of compounds or supplemental rows.
        kind = filters.pop('analysis')
        rare = kind in ('psu', 'cof', 'mtaac')
        criteria.append('unlikely(a.kind=?)' if rare else 'a.kind=?')
        args.append(kind)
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


def _selection(*, layer='default', level=None, route=None, marked=False,
               passage=False, completion=None, also=(), **filters):
    """Compile one semi-join per required reading, preserving matching evidence classes."""
    restrict = level is not None or route is not None
    if layer not in LAYERS or (level is not None and level not in ROUTES):
        raise ValueError('Unknown layer or evidence level')
    if route is not None and (level is not None or route not in SINGLE_ROUTES):
        raise ValueError('Choose an evidence level or a single route')
    routes = (route,) if route else ROUTES[level or 'context']
    if also and set(routes).intersection(('ambiguous', 'variant', 'conflict', *SPECIAL)):
        raise ValueError('Competing analyses cannot establish co-occurrence')
    if passage and routes != ROUTES['context']:
        raise ValueError('Passage searches use aligned contextual annotations only')

    terms, args = [], []
    for name in ('source', 'pointer', 'owner', 'kind', 'code', 'value', 'expression',
                 'technical', 'key', 'resolution', 'location', 'search_form', 'state', 'value_code'):
        if name in filters:
            value = filters.pop(name)
            if value is None:
                terms.append(f't.{name} IS NULL')
                continue
            if name == 'technical':
                value = technical(value)
            if name == 'key':
                value = key(value)
            # Equality permits the partial indexes on non-null expression keys.
            terms.append(f't.{name}=?')
            args.append(value)

    if completion is not None:
        if completion == 'administrative':
            terms.append("(t.resolution='context' OR t.id IN (SELECT target FROM completion WHERE basis IN ('number','segmented_number')))")
        elif completion in COMPLETIONS:
            terms.append('t.id IN (SELECT target FROM completion WHERE basis=?)')
            args.append(completion)
        else:
            raise ValueError('Unknown completion class')
        if not marked:
            terms.append('t.marked=0')

    table = LAYERS[layer] + ' t'
    via, join_args = [], []
    groups = []
    if filters or ((passage or restrict) and not also):
        groups.append(filters)
    for i, group in enumerate([*groups, *also]):
        if set(group).intersection(('segm', 'xpos')) and route not in mtaac.COLLECTIONS.values():
            raise ValueError('Choose mtaac_manual or mtaac_projected for MTAAC columns')
        criteria, params = _reading(dict(group), passage)
        if passage:
            if criteria:
                terms.append(f"t.id IN ({_passages(' AND '.join(criteria))})")
            else:
                terms.append("""EXISTS (SELECT 1 FROM passage p JOIN alignment l ON l.id=p.alignment
                    WHERE p.target=t.id AND l.match IN ('exact','segmented') AND (? OR NOT l.marked))""")
            args.extend([*params, marked])
            via.append("'passage'")
            continue

        # No analysis join is needed for an evidence or scope filter alone.
        table_hit = 'hit h'
        if route == 'number' or set(group) - {'scope'}:
            table_hit += ' JOIN analysis a ON a.id=h.analysis'
        if route in COMPARISONS:
            criteria.append('h.analysis IN (SELECT analysis FROM comparison WHERE rule=?)')
            params.append(route)
        elif route == 'attested':
            criteria.append('h.analysis IN (SELECT analysis FROM attestation)')
        elif route == 'aform':
            criteria.append(f'h.analysis IN ({ALTERNATE_FORMS})')
        elif route == 'number':
            criteria.append("h.route='tag' AND a.pos='n'")
        else:
            criteria.append('h.route IN (' + ','.join('?' for _ in routes) + ')')
            params.extend(routes)
        if not marked:
            criteria.append('h.marked=0')
        where = ' FROM ' + table_hit + ' WHERE ' + ' AND '.join(criteria)
        if len(routes) > 1:
            # One row per field, even when several senses and components match.
            table += (f' JOIN (SELECT h.target,group_concat(DISTINCT h.route) AS routes'
                      f'{where} GROUP BY h.target) m{i} ON m{i}.target=t.id')
            join_args.extend(params)
            via.append(f'm{i}.routes')
        else:
            if table_hit == 'hit h' and route not in SPECIAL:
                terms.append(f'EXISTS (SELECT 1{where} AND h.target=t.id)')
            else:
                terms.append(f't.id IN (SELECT h.target{where})')
            args.extend(params)
            via.append(f"'{routes[0]}'")
    return table, ' AND '.join(terms) or '1', join_args + args, via


def _context(pointer):
    parts = pointer.split('/')
    return '/'.join(parts[:4] if parts[1] == 'document' else parts[:3])


def _record(graph, doc, layer):
    source = doc['source']
    default, envelope = graph._default(source)
    if envelope['version_hash'] != doc['version'] or envelope['default_record_sha256'] != doc['default_hash']:
        raise ValueError('Record binding changed')
    record = default if layer == 'default' else graph.evidence_record(source)
    if record['document']['source_version']['sha256'] != doc['original']:
        raise ValueError('Witness binding changed')
    return record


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
            self.db.create_function('spelling_key', 1, key)
            self.db.create_function('fold', 1, lambda s: (s or '').casefold())
            self.db.create_function('accounting_pointer', 1, _context)
        except BaseException:
            self.db.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.db.close()

    def search(self, *, limit=None, **filters):
        """One result per source and field pointer, regardless of competing analyses."""
        table, where, args, via = _selection(**filters)
        evidence = ''.join(f', {v} AS via{i}' for i, v in enumerate(via))
        query = f"""SELECT t.*, (SELECT basis FROM completion WHERE target=t.id) AS completion,
                    d.version, d.original, d.default_hash{evidence}
                    FROM {table} JOIN document d ON t.source=d.source
                    WHERE {where} ORDER BY t.id"""
        if limit is not None:
            if not isinstance(limit, int) or limit < 0:
                raise ValueError('limit must be a nonnegative integer')
            query += ' LIMIT ?'
            args.append(limit)
        for row in rows(self.db, query, args):
            row['view'] = filters.get('layer', 'default')
            row['refs'] = json.loads(row['refs'])
            row['matched_by'] = [sorted(row.pop(f'via{i}').split(',')) for i in range(len(via))]
            yield row

    def count(self, *, by='field', **filters):
        """Count fields, owners, enclosing records, sources or physical selections."""
        table, where, args, _ = _selection(**filters)
        sql = f' FROM {table} WHERE {where}'
        if by == 'field':
            query = 'SELECT count(*)' + sql
        elif by in ('object', 'source', 'accounting'):
            grouping = {'object': 't.source,t.owner', 'source': 't.source',
                        'accounting': 't.source,accounting_pointer(t.pointer)'}[by]
            query = f'SELECT count(*) FROM (SELECT DISTINCT {grouping}' + sql + ')'
        elif by == 'span':
            query = (f"SELECT count(*) FROM (SELECT DISTINCT t.source, {SPAN_SQL} AS coords"
                     + sql + " AND t.location IN ('exact','localized'))")
        else:
            raise ValueError('Unknown counting unit')
        return self.db.execute(query, args).fetchone()[0]

    def accounting(self, *, limit=None, **filters):
        """Return each enclosing entry, relation, mention, date or purpose once.

        A limit applies to enclosing objects. Keep all their matching fields
        together, including canonical-only fields at the end of a source.
        """
        if limit is not None and (not isinstance(limit, int) or limit < 0):
            raise ValueError('limit must be a nonnegative integer')
        check_binding(self.db, self.graph.root)
        graph = Graph(self.graph.root)
        layer = filters.get('layer', 'default')
        for source, fields in groupby(self.search(**filters), key=lambda r: r['source']):
            if limit == 0:
                return
            groups = {}
            for field in fields:
                groups.setdefault(_context(field['pointer']), []).append(field)
            binding = next(iter(groups.values()))[0]
            record = _record(graph, binding, layer)
            for pointer, matches in groups.items():
                if limit == 0:
                    return
                yield dict(source=source, layer=layer, pointer=pointer, matches=matches,
                           accounting=resolve_pointer(record, pointer))
                if limit is not None:
                    limit -= 1

    def forms(self, spelling, *, marked=False):
        """Independent form lookup, including homographs in the full dictionary.

        A match need not occur in any Girsu source. Leave disambiguators
        visible and report them as a separate kind of candidate.
        """
        if not all(map(readable, spelling.split())):
            return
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

    def entry(self, identifier):
        """Return full source entries and credits, with glossary-local IDs intact."""
        if _oid(identifier):
            condition = 'e.oid=? OR e.entry_id IN (SELECT entry_id FROM lex_sense WHERE oid=?)'
            args = (identifier, identifier)
        else:
            condition = """e.entry_id=? OR e.entry_id IN (SELECT entry_id FROM lex_sense WHERE sense_id=?)
                        OR e.entry_id IN (SELECT entry_id FROM lex_form WHERE form_id=?)"""
            args = (identifier,) * 3
        for eid, header, entry in self.db.execute(f"""
                SELECT e.entry_id,g.metadata_json,e.raw_json FROM lex_entry e
                JOIN lex_glossary g USING(namespace) WHERE {condition} ORDER BY e.entry_id""", args):
            yield dict(entry_id=eid, glossary=json.loads(header), entry=json.loads(entry))

    def inspect(self, source, pointer, *, layer='default'):
        """Return the accounting context and every lexical alternative with evidence."""
        target = next(self.search(source=source, pointer=pointer, layer=layer), None)
        if not target:
            raise KeyError((source, pointer))
        doc = next(rows(self.db, 'SELECT * FROM document WHERE source=?', (source,)))
        check_binding(self.db, self.graph.root)
        graph = Graph(self.graph.root)
        record = _record(graph, doc, layer)
        evidence = {e['id']: e['spans'] for e in record['document']['evidence']}
        anchors = {ref: evidence[ref] for ref in target['refs']}
        cited = {s['line'] for spans in anchors.values() for s in spans}
        passage = {l.number: l.raw for l in lines(doc['witness']) if l.number in cited}
        context = _context(pointer)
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
            SELECT a.*,max(l.marked) AS marked,min(l.match IN ('exact','segmented')) AS aligned
            FROM passage p JOIN word w ON w.alignment=p.alignment JOIN alignment l ON l.id=p.alignment
            JOIN analysis m ON m.word=w.id JOIN constituent c ON c.member=m.id
            JOIN analysis a ON a.id=c.compound
            WHERE p.target=? GROUP BY a.id
            HAVING count(*)=(SELECT count(*) FROM constituent WHERE compound=a.id) ORDER BY a.id
        """, args))
        readings = list(rows(self.db, """SELECT h.route,h.scope,h.first,h.stop,h.marked,a.*,
            e.oid,e.headword,s.oid AS sense_oid,f.form,v.basis AS variant_basis,v.signs,v.convention,
            w.ref,w.label,w.form AS written,w.frag
            FROM hit h JOIN analysis a ON h.analysis=a.id LEFT JOIN lex_entry e ON e.entry_id=a.entry_id
            LEFT JOIN lex_sense s ON s.sense_id=a.sense_id LEFT JOIN lex_form f ON f.form_id=a.form_id
            LEFT JOIN variant v ON v.analysis=a.id LEFT JOIN word w ON a.word=w.id WHERE h.target=? ORDER BY h.first,h.stop,a.id""", args))
        for analysis in readings + context_compounds:
            if analysis['kind'] == 'mtaac':
                analysis['mtaac'] = next(rows(self.db, 'SELECT * FROM mtaac WHERE analysis=?',
                                              (analysis['id'],)))
            if analysis.get('route') in ('variant', 'conflict') and analysis['kind'] == 'word':
                aid = (analysis['id'],)
                comparison = self.db.execute('SELECT rule,proof FROM comparison WHERE analysis=?', aid).fetchone()
                if comparison:
                    analysis['comparison'] = dict(rule=comparison[0], proof=json.loads(comparison[1]))
                analysis['attestations'] = list(rows(self.db, '''
                    SELECT b.*,l.form AS local_spelling,r.form AS external_spelling,
                           e.oid AS entry_oid,s.oid AS sense_oid
                    FROM attestation b JOIN lex_form l ON l.form_id=b.local_form
                    JOIN lex_form r ON r.form_id=b.external_form
                    JOIN lex_sense s ON s.sense_id=b.sense JOIN lex_entry e ON e.entry_id=s.entry_id
                    WHERE b.analysis=? ORDER BY b.sense,b.local_form,b.external_form''', aid))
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
        if any(a['kind'] == 'mtaac' for a in readings):
            result['mtaac'] = self.metadata['mtaac']
        if layer == 'default':
            result['research'] = graph.research_value(source, pointer)
            try:
                result['neighbours'] = graph.neighbours(source, target['owner'])
            except KeyError:
                # Not every owner (notably a written measurement term) is a graph node.
                result['neighbours'] = None
        return result
