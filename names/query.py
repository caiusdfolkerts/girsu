"""One row per written occurrence, regardless of competing readings and entry links."""

import json
import re
from contextlib import closing
from pathlib import Path

from lexical.align import key, technical
from lexical.build import ROOT, read_only
from lexical.build import verify as verify_vocabulary
from lexical.fields import lines
from lexical.query import COMPARISONS, LAYERS, _selection, rows
from lexical.query import Index as Vocabulary

from . import authorities, build, concordance, context
from .references import GEORGE, NOTIZIA, TEMPLE_REFERENCES
from .resolve import search_key

ORACC = 'https://oracc.museum.upenn.edu/'
BDTNS = 'https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS='
LEXICAL_COMPARISONS = (*COMPARISONS, 'attested', 'aform', 'variant')
BOUNDARY = """o.category='person' AND o.status='supported' AND o.method='exact'
              AND t.search_form!='' AND substr(o.raw,1,length(t.search_form)+1)=t.search_form||'-'
              AND EXISTS (SELECT 1 FROM reading r JOIN analysis a ON a.id=r.analysis
                          WHERE r.occurrence=o.id AND r.part=0 AND a.pos='PN'
                            AND a.morph='~' AND a.norm=a.cf AND technical(a.base)=technical(o.raw))"""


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
        if reading['field_route'] == 'temple_parallel':
            reading['compare_name'] = {
                'reference': 'ETCSRI, Šulgi 10 (Q000964), composite line 7',
                'url': ORACC + 'etcsri/Q000964',
            }
        cited = TEMPLE_REFERENCES.get(reading['headword'])
        if cited and (reading['entry_id'] or '').startswith(('qpn:', 'epsd2:')):
            location, term = cited
            comparison = {
                'reference': 'George, House Most High (1993), ' + location,
                'url': GEORGE,
            }
            if term:
                comparison.update(btto=ORACC + 'btto/cbd/qpn/onebigfile.html', headword=term)
            if 'compare_name' in reading:
                reading['compare_name']['also'] = comparison
            else:
                reading['compare_name'] = comparison


def reference_scope(code):
    """Distinguish a citation of a name or tablet from a reading at this passage."""
    family = code.partition(':')[0]
    if family in ('rla', 'george'):
        return 'headword'
    if (
        family in ('nisaba', 'retired', 'witness', 'itt2', 'cbt2', 'li', 'borrelli', 'greco-garden')
        or code == 'patterson:1222'
    ):
        return 'document'
    if family == 'notizia22' or code == 'gabbay:table':
        return 'table'
    if family == 'zanetti':
        return 'dossier'
    if family == 'year':
        return 'formula'
    return 'passage'


def editorial_marks(row):
    """Report visible ATF marks without stripping them from either edition."""
    symbols = {
        'damage': '#⸢⸣⸤⸥',
        'restoration': '[]',
        'uncertain': '?',
        'remarked': '!',
        'collation': '*',
        'angle_brackets': '<>',
    }
    text = row['raw'] + ' '.join(r['frag'] or '' for r in row['readings'])
    for r in row['readings']:
        for flag in r.get('sign_flags', []):
            text += {'queried': '?', 'gdl_remarked': '!', 'gdl_collated': '*'}[flag['flag']]
    return [label for label, marks in symbols.items() if any(c in text for c in marks)] or ['context']


def sources(source, catalogue, project, text_id=None):
    links = {}
    if re.fullmatch('P[0-9]{6}', source):
        links['cdli'] = 'https://cdli.earth/' + source
    if project:
        links['oracc'] = ORACC + project + '/' + (text_id or source)
    bdtns = (catalogue or {}).get('bdtns_id', '')
    if re.fullmatch('[0-9]{6}', bdtns or ''):
        links['bdtns'] = BDTNS + bdtns
    return links


def entry_test(text, args, layer, *, column='a.entry_id'):
    """Match dictionary forms and actual supported spellings in this view."""
    term = search_key(text)
    args.extend([term, key(text), text, term, layer])
    return f"""{column} IN (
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
        # Report competing readings of the same two-word expression when
        # the caller asks for open cases, including the Notizia comparisons.
        return """(o.category='institution' AND (o.name_key=? OR
                (o.end=o.start+2 AND o.status IN ('candidate','conflict') AND o.id IN
                 (SELECT n.occurrence FROM analysis a JOIN reading n ON n.analysis=a.id
                  JOIN reading h ON h.occurrence=n.occurrence JOIN analysis e ON e.id=h.analysis
                  WHERE n.part=2 AND a.cf='Ur.DUN' AND a.gw='00' AND a.pos='PN'
                    AND h.part=1 AND e.cf='e' AND e.gw='house' AND e.pos='N'))))"""
    args.extend([term, term])
    options = [
        'o.name_key=?',
        'o.spelling=?',
        f"""o.id IN (
        SELECT r.occurrence FROM analysis a JOIN reading r ON r.analysis=a.id
        WHERE r.part=0 AND {entry_test(text, args, layer)})""",
    ]
    if expansion := sequence_test(text, args, layer):
        options.append('o.id IN (' + expansion + ')')
    return '(' + ' OR '.join(options) + ')'


def sequence_test(text, args, layer):
    """Match a complete ordered sequence, including an agreeing phrase."""
    words = text.split()
    if len(words) > 1:
        tests = ['s.ordinal=1', 's.size=?']
        args.append(len(words))
        tests.append(entry_test(words[0], args, layer, column='s.entry_id'))
        for i, word in enumerate(words[1:], 2):
            args.append(i)
            tests.append(f"""s.occurrence IN (SELECT a.occurrence FROM sequence_word a
               WHERE a.ordinal=? AND {entry_test(word, args, layer)})""")
        # A known whole phrase takes precedence over a different whole phrase
        # whose members happen to share spellings (e.g. Inanna and Inanak).
        tests.append(f"""(EXISTS (SELECT 1 FROM occurrence x WHERE x.id=s.occurrence AND x.level='sequence')
             OR NOT EXISTS (SELECT 1 FROM lex_entry e WHERE {entry_test(text, args, layer, column='e.entry_id')}))""")
        return 'SELECT s.occurrence FROM sequence_word s WHERE ' + ' AND '.join(tests)


def edition_test(args, edition, scope, text, word, alternate, reference, component):
    """Keep project, text, word and alternate label on the same witness."""
    project_filter = edition is not None or scope is not None
    label = alternate if project_filter or reference is None else None
    options = []
    values = []
    tests = []
    if scope is not None:
        tests.append("coalesce(json_extract(provenance,'$.kind'),'composite')=?")
        values.append(scope)
    for field, value in (('project', edition), ('text_id', text), ('ref', word), ('cf', label)):
        if value is not None:
            tests.append(field + '=?')
            values.append(value)
    if tests and (project_filter or not (component and word)):
        options.append('o.id IN (SELECT occurrence FROM edition WHERE ' + ' AND '.join(tests) + ')')
        args.extend(values)
    if not project_filter:
        primary = []
        if label is not None:
            primary.append('o.id IN (SELECT occurrence FROM bibliography WHERE reader_label=?)')
            args.append(label)
        if text is not None or word is not None:
            # The publication and the local witness can use different P numbers.
            primary.append('o.source IN (SELECT source FROM source_text WHERE text_id=?)')
            args.append(text if text is not None else word.partition('.')[0])
        if word is not None and not component:
            primary.append("""(EXISTS (SELECT 1 FROM reading r JOIN analysis a ON a.id=r.analysis
                     JOIN word w ON w.id=a.word WHERE r.occurrence=o.id AND w.ref=?)
                  OR ((o.method IN ('edition','variant','attested_variant') OR o.line IS NULL) AND EXISTS (
                     SELECT 1 FROM word w JOIN alignment l ON l.id=w.alignment
                     JOIN piece p ON p.alignment=l.id JOIN analysis a ON a.word=w.id
                     WHERE w.source=o.source AND w.ref=? AND p.target=o.target AND l.match='conflict')))""")
            args.extend((word, word))
        if primary:
            options.append(' AND '.join(primary))
    return '(' + ' OR '.join(options) + ')' if options else None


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
    anchor=None,
    spelling=None,
    gazetteer=None,
    master=None,
    component_master=None,
    compare=None,
    comparison=None,
    lists=None,
    listed=None,
    list_source=None,
    reference=None,
    edition=None,
    edition_scope=None,
    text_id=None,
    bdtns=None,
    word=None,
    alternate=None,
    parallel_label=None,
    qualification=None,
    path_qualification=None,
    include_marked=False,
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
    if include_marked:
        if status != 'supported':
            raise ValueError('include_marked extends the default supported search only')
        where.append("(o.status='supported' OR o.reported IS NOT NULL)")
    elif status != 'all':
        filters['status'] = status
    if spelling is not None:
        filters['spelling'] = search_key(spelling)
    if bdtns is not None:
        if not re.fullmatch('[0-9]{6}', bdtns):
            raise ValueError('Expected a six-digit BDTNS number')
        where.append('o.source IN (SELECT source FROM bdtns WHERE number=?)')
        args.append(bdtns)
    if normalized is not None:
        # Use the keyed index, then require literal equality with the display label.
        where.append('o.name_key=? AND o.normalized=?')
        args.extend([search_key(normalized), normalized])
    for k, v in filters.items():
        if k not in (
            'source',
            'method',
            'level',
            'reported',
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
        if k == 'line':
            where.append("""(o.line=? OR (o.line IS NULL AND EXISTS (
                       SELECT 1 FROM piece p WHERE p.target=o.target AND p.line=?)))""")
            args.extend([v, v])
            continue
        where.append(('t.' if k in ('owner', 'pointer', 'search_form') else 'o.') + k + '=?')
        args.append(v)

    # A query by spelling expands to *all* corresponding authority entries.
    # This never disambiguates a spelling in the underlying source.
    if name is not None:
        if not (search_key(name) or '').strip():
            raise ValueError('Expected a nonempty name')
        if pos is None and authority is None and master is None:
            where.append(name_test(name, args, layer))
    if pos is not None or authority is not None or master is not None:
        tests = ['r.part=0']
        params = []
        if master is not None:
            tests.append('a.entry_id IN (SELECT entry_id FROM master_link WHERE peer=?)')
            params.append(master if master.startswith('epsd2:') else 'epsd2:' + master)
        for field, value in (('a.pos', pos), ('a.entry_id', authority)):
            if value is not None:
                tests.append(field + '=?')
                params.append(value)
        clause = ' AND '.join(tests)
        matches = 'SELECT r.occurrence FROM reading r JOIN analysis a ON a.id=r.analysis WHERE ' + clause
        args.extend(params)
        if name is not None:
            matches += ' AND ' + entry_test(name, args, layer)
            if expansion := sequence_test(name, args, layer):
                matches += f""" UNION ALL SELECT r.occurrence FROM reading r JOIN analysis a ON a.id=r.analysis
                   WHERE r.occurrence IN ({expansion}) AND {clause}"""
                args.extend(params)
            if include_marked or status != 'supported':
                # The local writing of an open case may differ from every
                # dictionary form. Match it here without adding a global alias.
                matches += f""" UNION ALL SELECT x.id FROM occurrence x CROSS JOIN reading r
                    CROSS JOIN analysis a WHERE x.spelling=? AND x.status!='supported'
                      AND r.occurrence=x.id AND a.id=r.analysis AND {clause}"""
                args.extend([search_key(name), *params])
        where.append('o.id IN (' + matches + ')')
    has_component = component is not None or component_pos is not None or component_master is not None
    if has_component:
        tests = ['r.part>0']
        if word is not None and edition is None and edition_scope is None:
            tests.append(
                'a.word IN (SELECT w.id FROM word w JOIN source_text d ON d.source=w.source WHERE d.text_id=? AND w.ref=?)'
            )
            args.extend((word.partition('.')[0], word))
        if component_master is not None:
            tests.append('a.entry_id IN (SELECT entry_id FROM master_link WHERE peer=?)')
            args.append(
                component_master
                if component_master.startswith('epsd2:')
                else 'epsd2:' + component_master
            )
        if component is not None:
            if not (search_key(component) or '').strip():
                raise ValueError('Expected a nonempty component')
            tests.append(f"""({entry_test(component, args, layer)} OR a.cf=? OR a.entry_id=?
                     OR (r.occurrence,a.id) IN (SELECT occurrence,analysis FROM component_form WHERE term=?))""")
            args += [component, component, technical(component)]
        if component_pos is not None:
            tests.append('a.pos=?')
            args.append(component_pos)
        where.append(
            'o.id IN (SELECT r.occurrence FROM reading r JOIN analysis a ON a.id=r.analysis WHERE '
            + ' AND '.join(tests)
            + ')'
        )
    if listed is not None or list_source is not None:
        if listed == '':
            raise ValueError('Expected a nonempty publication label')
        matches = list(concordance.lookup(lists, listed, list_source))
        where.append('NOT o.marked AND technical(o.raw) IN (SELECT value FROM json_each(?))')
        args.append(json.dumps(matches))
    if compare is not None:
        # A co-spelling is a comparison of literal writings. No propagation
        # along variant chains, across case, or through editorial marks.
        where.append("""o.id IN (
            SELECT x.id FROM lex_entry e JOIN lex_form f USING(entry_id)
            JOIN occurrence x ON x.spelling=fold(f.key)
            WHERE e.namespace IN ('epsd2','qpn')
              AND e.pos IN ('PN','RN','AN','FN','GN','QN','SN','WN','DN','TN')
              AND (e.cf=? OR e.headword=? OR e.entry_id=?)
              AND technical(x.raw)=f.key AND technical(f.form)=f.key)""")
        args += [compare] * 3
    if comparison == 'boundary':
        # A shorter local search key and an uninflected ORACC base.
        where.append(BOUNDARY)
    elif comparison is not None:
        # Reuse vocabulary's exact field selections. These filters expose
        # additional evidence without resolving the disagreement.
        if comparison not in LEXICAL_COMPARISONS:
            raise ValueError('Unknown lexical comparison')
        table, condition, parameters, _ = _selection(
            layer=layer, kind='mention', route=comparison, marked=True
        )
        where.append(f'o.target IN (SELECT t.id FROM {table} WHERE {condition})')
        args.extend(parameters)
    if parallel_label is not None:
        where.append("""o.id IN (
            SELECT p.occurrence FROM parallel p JOIN bibliography b
            ON b.occurrence=p.example AND b.code=p.code WHERE b.reader_label=?)""")
        args.append(parallel_label)
    if reference is not None:
        test = "(code=? OR substr(code,1,instr(code,':')-1)=?)"
        args += [reference, reference]
        if alternate is not None and edition is None and edition_scope is None:
            test += ' AND reader_label=?'
            args.append(alternate)
        where.append('o.id IN (SELECT occurrence FROM bibliography WHERE ' + test + ')')
    evidence = edition_test(
        args, edition, edition_scope, text_id, word, alternate, reference, has_component
    )
    if evidence:
        where.append(evidence)
    if qualification is not None:
        where.append("""EXISTS (SELECT 1 FROM caution q WHERE q.source=o.source AND q.owner=t.owner
                     AND q.layer IN ('both',?) AND q.support=?)""")
        args += [layer, qualification]
    if gazetteer is not None:
        where.append("""o.category='place' AND o.status='supported' AND o.id IN (
            SELECT r.occurrence FROM gazetteer g JOIN analysis a ON a.entry_id=g.entry_id
            JOIN reading r ON r.analysis=a.id WHERE r.part=0
            AND (?=json_extract(g.links,'$.pleiades') OR ?='cigs:'||json_extract(g.links,'$.cigs')
            OR ?='geonames:'||json_extract(g.links,'$.oracc_geonames')))""")
        args += [gazetteer] * 3
    # Default to the designated mention. A caller can explicitly follow
    # a different mention through a specified span relationship.
    if via not in (None, 'mention', 'equal', 'inside', 'contains', 'piece', 'evidence'):
        raise ValueError('Unknown accounting path')
    if anchor is not None:
        where.append("""EXISTS (SELECT 1 FROM anchor d JOIN target m ON m.id=d.target
                WHERE d.occurrence=o.id AND m.layer IN ('both',?) AND m.owner=?)""")
        args += [layer, anchor]
    if any(v is not None for v in (entry, role, kind, via, path_qualification)):
        tests = ['b.source=o.source', "b.layer IN ('both',?)"]
        args.append(layer)
        if via is None or via == 'mention':
            tests.append('b.owner=t.owner')
        elif via == 'evidence':
            tests.append("""EXISTS (SELECT 1 FROM place_span s JOIN target m
                ON m.source=s.source AND m.owner=s.owner JOIN anchor d ON d.target=m.id
                WHERE s.source=o.source AND s.owner=b.owner AND s.pointer=b.pointer
                  AND s.line=o.line AND s.start=o.start AND s.end=o.end
                  AND s.layer IN ('both',?) AND m.layer IN ('both',?) AND d.occurrence=o.id)""")
            args += [layer, layer]
        else:
            tests.append("""b.owner IN (SELECT m.owner FROM anchor d JOIN target m ON m.id=d.target
                WHERE d.occurrence=o.id AND d.scope=? AND m.layer IN ('both',?))""")
            args += [via, layer]
        if anchor is not None:
            tests.append('b.owner=?')
            args.append(anchor)
        if path_qualification is not None:
            tests.append("""EXISTS (SELECT 1 FROM path_caution q
                WHERE q.source=b.source AND q.pointer=b.pointer AND q.reference=b.reference
                  AND q.entry=b.entry AND q.kind=b.kind AND q.layer IN ('both',?) AND q.support=?)""")
            args += [layer, path_qualification]
        for k, v in (('entry', entry), ('role', role), ('kind', kind)):
            if v is not None:
                tests.append('b.' + k + '=?')
                args.append(v)
        where.append('EXISTS (SELECT 1 FROM accounting b WHERE ' + ' AND '.join(tests) + ')')
    tables = ' FROM occurrence o LEFT JOIN target t ON t.id=o.target'
    return tables, ' AND '.join(where), args


class Index:
    """Use the verified vocabulary connection and its Girsu Graph."""

    def __init__(self, path, lexical, *, root=ROOT, verify=False, lists=None):
        if verify:
            verify_vocabulary(Path(lexical), root)
        self.lists = concordance.load(lists) if lists is not None else None
        self.vocabulary = Vocabulary(lexical, root=root)
        self.db = self.vocabulary.db
        self.graph = self.vocabulary.graph
        self.metadata = self.vocabulary.metadata
        try:
            self.path = Path(path)
            with closing(read_only(self.path)) as db:
                self.counts = build.check(db, build.binding(self.metadata), full=verify)
                self.archives = (
                    self.metadata['binding']['archives'] | build.metadata(db)['royal_archives']
                )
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
        tables, where, args = selection(lists=self.lists, **filters)
        return self.db.execute('SELECT count(*)' + tables + ' WHERE ' + where, args).fetchone()[0]

    def search(self, *, limit=None, **filters):
        tables, where, args = selection(lists=self.lists, **filters)
        columns = """SELECT o.id,o.source,o.category,o.layer,t.pointer,t.owner,o.line,o.start,o.end,
                   o.raw,o.normalized,o.method,o.status,o.marked,o.reported,o.level,t.search_form,
                   d.version,d.original,d.default_hash,json_extract(d.oracc,'$.project') project,
                   json_extract(d.oracc,'$.textid') text_id"""
        query = columns + tables + ' JOIN document d ON d.source=o.source WHERE ' + where
        query += ' ORDER BY o.id'
        if limit is not None:
            if not isinstance(limit, int) or limit < 0:
                raise ValueError('Expected a nonnegative limit')
            query += ' LIMIT ?'
            args.append(limit)
        for row in rows(self.db, query, args):
            row['view'] = filters.get('layer', 'default')
            if row['method'] in ('base', 'attested_base', 'base_description'):
                # Token bounds describe the envelope. These are Python string offsets in it.
                row['characters'] = [0, len(row['raw'])]
            elif row['method'] in ('base_phrase', 'base_components') or row['line'] is None:
                row['pieces'] = list(
                    rows(
                        self.db,
                        """
                    SELECT p.line,p.token,p.start,p.end,p.spelling FROM occurrence o
                    JOIN piece p ON p.target=o.target WHERE o.id=? ORDER BY p.position""",
                        (row['id'],),
                    )
                )
            row['readings'] = list(self.readings(row))
            if row['reported']:
                row['editorial'] = editorial_marks(row)
            if self.lists is not None and not row['marked'] and row['raw']:
                comparisons = self.lists.get(technical(row['raw']))
                if comparisons:
                    row['list_comparisons'] = comparisons
            if filters.get('compare'):
                row['co_spellings'] = list(authorities.dictionary_forms(self.db, row['raw']))
            if row['owner'] and (
                row['method'] in ('edition', 'variant', 'attested_variant') or row['line'] is None
            ):
                differences = list(self.differences(row['id']))
                if differences:
                    row['differences'] = differences
            if row['method'] == 'attested_variant':
                row['form_witness'] = next(
                    rows(
                        self.db,
                        """
                    SELECT f.example,o.source,w.ref,w.form,w.label,b.entry_id,b.sense_id,b.form_id,
                           b.base,b.norm,b.morph,b.node,v.ref compared_ref
                    FROM form_witness f JOIN occurrence o ON o.id=f.example
                    JOIN analysis b ON b.id=f.witness JOIN word w ON w.id=b.word
                    JOIN analysis a ON a.id=f.analysis JOIN word v ON v.id=a.word
                    WHERE f.occurrence=?""",
                        (row['id'],),
                    )
                )
                row['dictionary_options'] = list(
                    rows(
                        self.db,
                        """
                    SELECT h.first,h.stop,a.entry_id,a.sense_id,a.form_id,e.headword,f.form FROM occurrence o
                    JOIN hit h ON h.target=o.target JOIN analysis a ON a.id=h.analysis
                    JOIN lex_entry e ON e.entry_id=a.entry_id JOIN lex_form f ON f.form_id=a.form_id
                    WHERE o.id=? AND a.kind='form' ORDER BY h.first,h.stop,a.id""",
                        (row['id'],),
                    )
                )
            if row['method'] in ('other_field', 'title'):
                row['other_fields'] = [
                    field
                    for reading in row['readings']
                    if not reading['part']
                    for field in context.other_fields(self.db, reading['id'], row['view'])
                ]
            elif row['method'] == 'local_term':
                row['other_fields'] = context.field_context(
                    self.db, row['source'], row['line'], row['start'], row['end'], row['view']
                )
            elif row['method'] in ('field_part', 'embedded', 'year_formula', 'local_scope'):
                row['other_fields'] = list(
                    rows(
                        self.db,
                        """
                    SELECT DISTINCT t.pointer,t.owner,t.kind,t.code,h.scope FROM reading r
                    JOIN hit h ON h.analysis=r.analysis JOIN target t ON t.id=h.target
                    WHERE r.occurrence=? AND r.part=0 AND h.route='context'
                      AND t.layer IN ('both',?) ORDER BY t.pointer,h.scope""",
                        (row['id'], row['view']),
                    )
                )
            references = list(
                rows(
                    self.db,
                    'SELECT code,citation,url,reader_label,alignment,detail FROM bibliography WHERE occurrence=? ORDER BY code',
                    (row['id'],),
                )
            )
            if references:
                for item in references:
                    item['scope'] = reference_scope(item['code'])
                    if detail := item.pop('detail'):
                        item.update(json.loads(detail))
                row['references'] = references
            if (
                row['category'] == 'person'
                and row['method'] == 'exact'
                and '.' in (row['normalized'] or '')
            ):
                parallels = list(self.translations(row['id']))
                if parallels:
                    row['translation_parallels'] = parallels
            identifiers = list(
                rows(
                    self.db,
                    """
                SELECT authority,number,raw,nullif(locator,0) catalogue_row,assessment,note
                FROM bdtns WHERE source=? ORDER BY authority,number,locator""",
                    (row['source'],),
                )
            )
            if identifiers:
                for item in identifiers:
                    item['url'] = BDTNS + item['number']
                    if not item['assessment']:
                        del item['assessment'], item['note']
                row['bdtns'] = identifiers
            editions = list(self.editions(row['id']))
            if editions:
                row['editions'] = editions
            if row['owner']:
                warnings = list(
                    rows(
                        self.db,
                        """
                    SELECT id,field,support,reasoning_ref FROM caution
                    WHERE source=? AND owner=? AND layer IN ('both',?) ORDER BY id,field""",
                        (row['source'], row['owner'], row['view']),
                    )
                )
                if warnings:
                    row['qualifications'] = warnings
            row['accounting'] = (
                list(context.qualify(self.db, row, self.paths(row))) if row['owner'] else []
            )
            row['related_paths'] = list(context.qualify(self.db, row, self.related_paths(row)))
            yield row

    def differences(self, ident):
        # A conflicting alignment group may cut a word in either edition.
        # Show both complete writings without treating them as field readings.
        yield from rows(
            self.db,
            """
            SELECT DISTINCT l.line,l.start,l.end,l.local_text,w.ref,w.form,w.frag,a.cf,a.gw,
                   a.pos,a.epos,a.entry_id,a.node,l.basis
            FROM occurrence o JOIN piece p ON p.target=o.target JOIN alignment l ON l.id=p.alignment
            JOIN word w ON w.alignment=l.id JOIN analysis a ON a.word=w.id
            WHERE o.id=? AND l.match='conflict'
            ORDER BY l.line,l.start,w.position,a.id""",
            (ident,),
        )

    def editions(self, ident):
        for e in rows(
            self.db, 'SELECT * FROM edition WHERE occurrence=? ORDER BY project,ref', (ident,)
        ):
            del e['occurrence']
            e['url'] = ORACC + e['project'] + '/' + e['text_id'] + '#' + e['ref']
            provenance = json.loads(e.pop('provenance') or '{}')
            e['scope'] = provenance.pop('kind', 'composite')
            if provenance:
                e[e['scope']] = provenance
            yield e

    def paths(self, row):
        yield from rows(
            self.db,
            """
            SELECT k.entry,k.kind,k.role,k.pointer,k.reference,s.evidence AS place_evidence
            FROM accounting k LEFT JOIN place_span s
                ON s.source=k.source AND s.owner=k.owner AND s.pointer=k.pointer
                AND s.line=? AND s.start=? AND s.end=? AND s.layer IN ('both',?)
            WHERE k.source=? AND k.owner=? AND k.layer IN ('both',?)
            ORDER BY k.pointer,k.reference,k.entry,k.kind
            """,
            (
                row['line'],
                row['start'],
                row['end'],
                row['view'],
                row['source'],
                row['owner'],
                row['view'],
            ),
        )

    def related_paths(self, row):
        """These links belong to separate mentions with overlapping bounds."""
        yield from rows(
            self.db,
            """
            SELECT b.scope,t.owner,t.pointer AS mention,t.code,t.expression,
                   k.entry,k.kind,k.role,k.pointer,k.reference,s.evidence AS place_evidence
            FROM anchor b JOIN target t ON t.id=b.target
            JOIN accounting k ON k.source=t.source AND k.owner=t.owner
            JOIN occurrence o ON o.id=b.occurrence
            LEFT JOIN place_span s ON s.source=k.source AND s.owner=k.owner AND s.pointer=k.pointer
                AND s.line=o.line AND s.start=o.start AND s.end=o.end AND s.layer IN ('both',?)
            WHERE b.occurrence=? AND b.scope!='mention'
              AND t.layer IN ('both',?) AND k.layer IN ('both',?)
            ORDER BY b.target,k.pointer,k.reference,k.entry,k.kind
            """,
            (row['view'], row['id'], row['view'], row['view']),
        )

    def readings(self, occurrence):
        for r in rows(
            self.db,
            """
            SELECT r.part,a.id,a.kind,a.cf,a.gw,a.pos,a.epos,a.entry_id,a.sense_id,a.form_id,
                   e.headword,a.norm,a.base,a.morph,a.cont,a.ftype,a.node,w.ref,w.label,w.form,w.frag,f.form glossary_form,
                   l.basis,l.match,l.marked,l.local_text,w.position AS word_position,
                   CASE WHEN o.method IN ('base','attested_base','base_description','base_components','base_phrase',
                                                          'temple_form','temple_parallel','attested_variant')
                        AND h.route IS NULL THEN o.method ELSE h.route END AS field_route,
                   g.links,c.agrees,m.segm,m.xpos,m.written,b.node manual_node,
                   p.peer,p.shared,x.form_id master_form,v.basis sign_basis,v.signs,v.convention
            FROM reading r JOIN occurrence o ON o.id=r.occurrence JOIN analysis a ON a.id=r.analysis
            LEFT JOIN hit h ON h.target=o.target AND h.analysis=a.id
                AND (CASE WHEN h.scope='whole' THEN 0 ELSE h.first+1 END)=r.part
            LEFT JOIN lex_entry e ON e.entry_id=a.entry_id LEFT JOIN word w ON w.id=a.word
            LEFT JOIN lex_form f ON f.form_id=a.form_id LEFT JOIN alignment l ON l.id=w.alignment
            LEFT JOIN gazetteer g ON g.entry_id=a.entry_id
            LEFT JOIN master_link p ON p.entry_id=a.entry_id LEFT JOIN master_word x ON x.analysis=a.id
            LEFT JOIN variant v ON v.analysis=a.id
            LEFT JOIN tag_comparison c ON c.analysis=a.id LEFT JOIN mtaac m ON m.analysis=c.manual
            LEFT JOIN analysis b ON b.id=c.manual
            WHERE r.occurrence=? ORDER BY r.part,r.analysis""",
            (occurrence['id'],),
        ):
            manual = {k: r.pop(k) for k in ('agrees', 'segm', 'xpos', 'written', 'manual_node')}
            if manual['agrees'] is not None:
                r['mtaac_manual'] = manual
            peer, shared, form = (r.pop(k) for k in ('peer', 'shared', 'master_form'))
            if peer:
                oid = peer.removeprefix('epsd2:')
                r['master'] = dict(
                    entry_id=peer,
                    shared_form=r['glossary_form'] if form else shared,
                    url=ORACC + 'epsd2/cbd/sux/' + oid + '.html',
                    basis='word' if form else 'dictionary',
                )
                if form:
                    r['master']['form_id'] = form
            basis, signs, convention = (r.pop(k) for k in ('sign_basis', 'signs', 'convention'))
            if basis:
                r['variant'] = dict(basis=basis, signs=json.loads(signs), convention=convention)
            links = r.pop('links')
            if (
                links
                and not r['part']
                and occurrence['status'] == 'supported'
                and occurrence['category'] == 'place'
            ):
                r['gazetteer'] = json.loads(links)
            if occurrence['method'] == 'attested_base' or (
                occurrence['method'] in ('base_phrase', 'base_components')
                and r['part'] == occurrence['end'] - occurrence['start']
                and r['kind'] == 'word'
                and technical(r['base']) != technical(occurrence['raw'].split()[-1])
            ):
                r['base_witness'] = next(
                    rows(
                        self.db,
                        """
                    SELECT w.ref, w.form, a.base, a.norm, a.morph, a.entry_id, a.form_id, a.node
                    FROM base_witness b JOIN analysis a ON a.id=b.witness JOIN word w ON w.id=a.word
                    WHERE b.analysis=?""",
                        (r['id'],),
                    )
                )
            if occurrence['marked']:
                flags = list(
                    rows(
                        self.db,
                        'SELECT sign,flag FROM sign_flag WHERE analysis=? ORDER BY sign,flag',
                        (r['id'],),
                    )
                )
                if flags:
                    r['sign_flags'] = flags
            if r['ref']:
                r['url'] = ORACC + occurrence['project'] + '/' + occurrence['text_id'] + '#' + r['ref']
            yield r

    def translations(self, ident):
        """Cited renderings on other tablets with exactly the same PN analysis."""
        yield from rows(
            self.db,
            """
            SELECT p.example,o.source,w.ref,b.code,b.reader_label,b.citation,b.url
            FROM parallel p JOIN bibliography b ON b.occurrence=p.example AND b.code=p.code
            JOIN occurrence o ON o.id=p.example JOIN reading r ON r.occurrence=p.example AND r.part=0
            JOIN analysis a ON a.id=r.analysis JOIN word w ON w.id=a.word
            WHERE p.occurrence=? ORDER BY o.source,w.ref,p.code""",
            (ident,),
        )

    def parallels(self, raw, source):
        """Other tablets with exactly this writing. Retain every indexed class."""
        if not raw or key(raw) != technical(raw):
            return
        text = technical(raw)
        yield from rows(
            self.db,
            """
            SELECT a.entry_id, e.headword, a.epos, a.norm, a.morph,
                   count(DISTINCT a.source) documents, count(DISTINCT w.id) occurrences, min(w.ref) example
            FROM lex_form f JOIN analysis a ON a.form_id=f.form_id
            JOIN lex_entry e ON e.entry_id=a.entry_id JOIN word w ON w.id=a.word
            JOIN alignment l ON l.id=w.alignment
            WHERE (f.key=? OR (f.key>=? AND f.key<?)) AND a.source!=? AND a.kind='word'
              AND l.match='exact' AND NOT l.marked AND technical(l.local_text)=? AND technical(w.form)=?
              AND NOT EXISTS (SELECT 1 FROM sign_flag g WHERE g.analysis=a.id)
            GROUP BY a.entry_id,a.epos,a.norm,a.morph ORDER BY documents DESC,example,a.entry_id""",
            (text, text + chr(92), text + ']', source, text, text),
        )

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
        result['links'] = sources(source, result['catalogue'], result['project'], result['text_id'])
        identifiers = result.get('bdtns', [])
        if len({r['number'] for r in identifiers}) > 1:
            result['links'].pop('bdtns', None)
        elif identifiers:
            result['links']['bdtns'] = identifiers[0]['url']
        bibliography(result)
        result['co_spellings'] = list(authorities.dictionary_forms(self.db, result['raw']))
        result['parallels'] = list(self.parallels(result['raw'], source))
        if self.count(id=ident, layer=layer, comparison='boundary'):
            shorter = result['search_form']
            result['boundary'] = {
                'search_form': shorter,
                'co_spellings': list(authorities.dictionary_forms(self.db, shorter)),
                'parallels': list(self.parallels(shorter, source)),
            }
        if result['owner']:
            # Span relationships point from the other expression to this mention.
            result['related_expressions'] = list(
                rows(
                    self.db,
                    """
                SELECT b.scope,x.id,x.category,x.raw,x.line,x.start,x.end,x.normalized,x.reported,
                       x.method,x.status,x.level,t.owner
                FROM occurrence o JOIN anchor b ON b.target=o.target
                JOIN occurrence x ON x.id=b.occurrence LEFT JOIN target t ON t.id=x.target
                WHERE o.id=? AND x.layer IN ('both',?) AND b.scope!='mention'
                ORDER BY x.id""",
                    (ident, layer),
                )
            )
        result['manual'] = list(
            rows(
                self.db,
                """
            SELECT h.scope,h.first,h.stop,h.marked,a.node,m.written,m.segm,m.xpos,m.match,m.path
            FROM occurrence o JOIN hit h ON o.target=h.target JOIN analysis a ON a.id=h.analysis
            JOIN mtaac m ON m.analysis=a.id
            WHERE o.id=? AND h.route='mtaac_manual' ORDER BY h.first,h.stop,a.id""",
                (ident,),
            )
        )
        result['archives'] = self.archives.copy()
        result['witness'] = {
            ln.number: ln.raw
            for ln in lines(doc['witness'])
            if result['line'] is None or abs(ln.number - result['line']) <= 1
        }
        for r in result['readings']:
            r['details'] = next(rows(self.db, 'SELECT * FROM analysis WHERE id=?', (r['id'],)))
            if r['kind'] == 'word':
                # The enclosing expression may fall outside the mention
                # and can explain why a lexical reading was withheld.
                r['enclosing_phrases'] = list(
                    rows(
                        self.db,
                        """
                  SELECT a.id,a.entry_id,a.sense_id,a.node,a.cf,a.gw,a.sense,a.pos,a.epos,c.position
                  FROM constituent c JOIN analysis a ON a.id=c.compound
                  WHERE c.member=? AND a.kind='psu' ORDER BY a.id""",
                        (r['id'],),
                    )
                )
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
