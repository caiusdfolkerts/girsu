"""Follow explicit, source-local Girsu references from written mentions."""

from collections import defaultdict
from typing import NamedTuple

from girsu import resolve_pointer, walk
from lexical.fields import lines
from lexical.query import LAYERS, rows
from lexical.snapshot import documents


class Link(NamedTuple):
    owner: str  # mention ID
    entry: str  # entry ID
    kind: str
    role: str | None  # applicability role, relation type, or null
    pointer: str  # applicability link, group member or relation
    reference: str  # exact field holding the mention ID


def _endpoints(relation):
    for key in ('subject_id', 'object_id'):
        if relation.get(key):
            yield key, relation[key]
    for i, member in enumerate(relation.get('members') or ()):
        yield f'members/{i}', member


def links(record):
    """Emit mention-to-entry paths, never through an identity or group closure."""
    mentions = {m['id'] for m in record['mentions']}
    entries = {e['id'] for e in record['entries']}
    purposes = {p['id']: (i, p) for i, p in enumerate(record['document']['purposes'])}
    for i, entry in enumerate(record['entries']):
        eid = entry['id']
        base = f'/entries/{i}'
        for key, kind in (('participants', 'participant'), ('places', 'place')):
            for j, link in enumerate(entry.get(key) or ()):
                if link['ref'] in mentions:
                    path = f'{base}/{key}/{j}'
                    yield Link(link['ref'], eid, kind, link['role'], path, path + '/ref')
        for j, member in enumerate(entry.get('group_members') or ()):
            if member in mentions:
                path = f'{base}/group_members/{j}'
                yield Link(member, eid, 'group_member', None, path, path)
        for j, measure in enumerate(entry.get('measurements') or ()):
            population = (measure.get('adopted') or {}).get('population_ref')
            if population in mentions:
                path = f'{base}/measurements/{j}'
                yield Link(
                    population, eid, 'rate_population', None, path, path + '/adopted/population_ref'
                )
        for j, link in enumerate(entry.get('purposes') or ()):
            if link['ref'] in purposes:
                k, purpose = purposes[link['ref']]
                for n, member in enumerate(purpose.get('entity_refs') or ()):
                    if member in mentions:
                        yield Link(
                            member,
                            eid,
                            'purpose_entity',
                            link['role'],
                            f'{base}/purposes/{j}',
                            f'/document/purposes/{k}/entity_refs/{n}',
                        )

    for i, rel in enumerate(record['relations']):
        path = f'/relations/{i}'
        endpoints = list(_endpoints(rel))
        for key, owner in endpoints:
            if owner not in mentions:
                continue
            for kind, ids in (
                ('relation_scope', rel.get('scope_refs') or ()),
                ('relation_endpoint', (ref for _, ref in endpoints)),
            ):
                for eid in ids:
                    if eid in entries:
                        yield Link(owner, eid, kind, rel['type'], path, f'{path}/{key}')


def rows_for(doc, extract=links):
    """Share identical paths across views, independently of mention spellings."""
    canonical = dict.fromkeys(extract(doc.canonical))
    for link in extract(doc.default):
        layer = 'both' if link in canonical else 'default'
        canonical.pop(link, None)
        yield doc.source, layer, *link
    for link in canonical:
        yield doc.source, 'canonical', *link


def _cautions(record):
    for note in record['qualifications']:
        if note['support'] not in ('ambiguous', 'unresolved'):
            continue
        for target in note.get('targets') or ():
            owner = target.get('record_id')
            if owner:
                yield (
                    owner,
                    target.get('field') or '',
                    note['id'],
                    note['support'],
                    note.get('reasoning_ref'),
                )


def cautions(record):
    owners = {m['id'] for m in record['mentions']}
    yield from (note for note in _cautions(record) if note[0] in owners)


def _path_fields(record, link):
    """Fields used by this one path, including the particular entry endpoint."""
    yield link.reference
    if link.kind in ('participant', 'place', 'purpose_entity'):
        yield link.pointer + '/role'
        if link.kind == 'purpose_entity':
            yield link.pointer + '/ref'
    elif link.kind in ('relation_scope', 'relation_endpoint'):
        yield link.pointer + '/type'
        rel = resolve_pointer(record, link.pointer)
        refs = _endpoints(rel)
        if link.kind == 'relation_scope':
            refs = ((f'scope_refs/{i}', ref) for i, ref in enumerate(rel['scope_refs']))
        for key, ref in refs:
            if ref == link.entry:
                yield f'{link.pointer}/{key}'


def path_cautions(record):
    """Retain explicit qualifications on a path or a containing field."""
    notes = defaultdict(list)
    for note in _cautions(record):
        notes[note[0]].append(note)
    if not notes:
        return
    for link in links(record):
        found = set()
        for leaf in _path_fields(record, link):
            # A qualification can target link4 /role or the whole entry's
            # /participants. Preserve the actual target in either case.
            parent = leaf
            while parent:
                parent = parent.rpartition('/')[0]
                obj = resolve_pointer(record, parent)
                if isinstance(obj, dict):
                    for note in notes.get(obj.get('id'), ()):
                        target = parent + note[1]
                        if leaf == target or leaf.startswith(target + '/'):
                            found.add(note)
        for note in sorted(found):
            yield link.pointer, link.reference, link.entry, link.kind, *note


def qualify(db, row, paths):
    """Attach the record's own qualifications without changing the path."""
    for path in paths:
        notes = list(
            rows(
                db,
                """
            SELECT record_id,field,id,support,reasoning_ref FROM path_caution
            WHERE source=? AND pointer=? AND reference=? AND entry=? AND kind=? AND layer IN ('both',?)
            ORDER BY id,record_id,field""",
                (
                    row['source'],
                    path['pointer'],
                    path['reference'],
                    path['entry'],
                    path['kind'],
                    row['view'],
                ),
            )
        )
        if notes:
            path['qualifications'] = notes
        yield path


def place_spans(record):
    """The place role can cite a longer expression than the linked mention."""
    evidence = {e['id']: e['spans'] for e in record['document']['evidence']}
    mentions = {m['id'] for m in record['mentions']}
    for i, entry in enumerate(record['entries']):
        for j, link in enumerate(entry.get('places') or ()):
            if link['ref'] not in mentions:
                continue
            refs = link.get('evidence') or ()
            if len(refs) != 1 or len(evidence[refs[0]]) != 1:
                continue
            span = evidence[refs[0]][0]
            if 'character_start' in span or 'token_start' not in span:
                continue
            yield (
                link['ref'],
                f'/entries/{i}/places/{j}',
                refs[0],
                span['line'],
                span['token_start'],
                span['token_end'],
            )


def write(db, root):
    for doc in documents(root):
        db.executemany('INSERT INTO accounting VALUES(?,?,?,?,?,?,?,?)', rows_for(doc))
        db.executemany('INSERT INTO caution VALUES(?,?,?,?,?,?,?)', rows_for(doc, cautions))
        db.executemany(
            'INSERT INTO path_caution VALUES(?,?,?,?,?,?,?,?,?,?,?)', rows_for(doc, path_cautions)
        )
        db.executemany('INSERT INTO place_span VALUES(?,?,?,?,?,?,?,?)', rows_for(doc, place_spans))


def other_fields(db, analysis, layer):
    """Whole accounting terms coincident with an external word, not just its context."""
    return rows(
        db,
        """
        SELECT t.pointer,t.owner,t.kind,t.code
        FROM hit h JOIN target t ON t.id=h.target JOIN analysis a ON a.id=h.analysis
        WHERE h.analysis=? AND h.scope='whole' AND h.route='context'
          AND (?='both' OR t.layer IN ('both',?))
          AND (t.kind IN ('item','action','unit','native_component','native_standard','month_name')
               OR t.kind LIKE 'attribute.%'
               OR (t.kind='relation_value' AND t.code IN ('title','person_status'))
               OR (t.kind='purpose' AND a.pos IN ('PN','AN','FN','GN','QN','SN','WN'))
               OR (a.pos='PN' AND t.kind IN ('participant','relation_value') AND t.code='unclassified'))
        ORDER BY t.pointer""",
        (analysis, layer, layer),
    )


def field_context(db, source, line, start, end, layer='default'):
    """Fields containing this entire aligned span, apart from mention anchors.

    An exact field selection and a code-only field's supporting citation are
    different evidence. Neither creates a new role for a constituent.
    """
    if layer not in LAYERS:
        raise ValueError('Unknown layer')
    if None in (line, start, end) or start >= end:
        return []
    return list(
        rows(
            db,
            f"""
        WITH span AS (
            SELECT id,start,end,local_text FROM alignment
            WHERE source=? AND line=? AND start>=? AND end<=?
        ), matches AS (
            SELECT p.target,'field' AS scope FROM span s JOIN piece p ON p.alignment=s.id
            WHERE p.start=0 AND p.spelling=s.local_text
            GROUP BY p.target HAVING count(DISTINCT p.token)=?
            UNION ALL
            SELECT p.target,'citation' FROM span s JOIN passage p ON p.alignment=s.id
            GROUP BY p.target HAVING sum(s.end-s.start)=?
        )
        SELECT t.pointer,t.owner,t.kind,t.code,m.scope
        FROM matches m JOIN {LAYERS[layer]} t ON t.id=m.target
        WHERE t.kind!='mention' AND (m.scope='field' OR t.location='code_only')
        ORDER BY m.scope='citation',t.pointer
    """,
            (source, line, start, end, end - start, end - start),
        )
    )


def _take(objects, ids):
    return {obj['id']: obj for obj in objects if obj['id'] in ids}


def _anchors(data):
    for _, obj in walk(data):
        if not isinstance(obj, dict):
            continue
        for key in ('evidence', 'designation', 'evidence_refs'):
            yield from obj.get(key) or ()
        if 'evidence_ref' in obj:
            yield obj['evidence_ref']
        units = obj.get('unit_evidence') or ()
        if isinstance(units, dict):
            for refs in units.values():
                yield from refs
        else:
            yield from units


def context(graph, source, owners, layer='default'):
    """Inspect one or more local mentions. Related mentions inherit no roles.

    Preserve whole entries and relations including their own local IDs, scopes,
    qualifications and nulls. Distinguish office scope from actual participation.
    """
    if layer not in ('default', 'canonical'):
        raise ValueError('Unknown layer')
    owners = {owners} if isinstance(owners, str) else set(owners)
    default, metadata = graph._default(source)
    canonical = graph.evidence_record(source)
    record = default if layer == 'default' else canonical
    doc = record['document']
    mentions = _take(record['mentions'], owners)
    if owners != mentions.keys():
        raise KeyError((source, sorted(owners - mentions.keys())))

    paths = [link for link in links(record) if link.owner in owners]
    entries = _take(record['entries'], {link.entry for link in paths})
    relations = {
        r['id']: r for r in record['relations'] if any(ref in owners for _, ref in _endpoints(r))
    }
    endpoints = {ref for r in relations.values() for _, ref in _endpoints(r)}
    scopes = {ref for r in relations.values() for ref in r.get('scope_refs') or ()}
    related = _take(record['mentions'], endpoints - owners)
    parts = {obj['part_id'] for objects in (mentions, related, entries) for obj in objects.values()}

    def linked(key):
        return {link['ref'] for e in entries.values() for link in e.get(key) or ()}

    purposes = {p['id'] for p in doc['purposes'] if owners.intersection(p.get('entity_refs') or ())}
    data = dict(
        mentions=mentions,
        related_mentions=related,
        relations=relations,
        scope_relations=_take(record['relations'], scopes - relations.keys()),
        entries=entries,
        parts=_take(doc['parts'], parts | endpoints),
        purposes=_take(doc['purposes'], purposes | linked('purposes')),
        dates=_take(doc['dates'], linked('dates')),
    )

    # Collect target IDs from the original structure so qualifications beneath
    # a held-null entry field remain visible. Never take its value as a default.
    ids = {key for objects in data.values() for key in objects}
    for entry in canonical['entries']:
        if entry['id'] in entries:
            ids.update(obj['id'] for _, obj in walk(entry) if isinstance(obj, dict) and 'id' in obj)
    quals = {
        q['id']: q for q in record['qualifications'] if any(t['record_id'] in ids for t in q['targets'])
    }
    data['qualifications'] = quals
    data['reasoning'] = _take(record['reasoning'], {q['reasoning_ref'] for q in quals.values()})
    data['evidence'] = _take(doc['evidence'], set(_anchors(data)))
    cited = {span['line'] for ev in data['evidence'].values() for span in ev['spans']}
    witness = graph._source_original(record).decode('utf-8')
    data['lines'] = {line.number: line.raw for line in lines(witness) if line.number in cited}
    data['branches'] = [
        b for b in metadata['branches'] if layer == 'default' and b['qualification_id'] in quals
    ]
    data['links'] = [link._asdict() for link in paths]
    return dict(
        data,
        source=source,
        layer=layer,
        version=metadata['version_hash'],
        original=metadata['original_hash'],
        default_hash=metadata['default_record_sha256'],
    )


def check_context(db):
    """Keep words with contrary or incomplete local context open."""
    # A mention can cite several lines, even the body and the seal.
    # Link complete tokens to that mention without inventing a span
    # between them or transferring its role to a particular line.
    db.execute("""
        INSERT INTO anchor
        SELECT DISTINCT s.id,m.target,'piece' FROM occurrence m
        JOIN lex.piece p ON p.target=m.target JOIN lex.alignment l ON l.id=p.alignment
        JOIN occurrence s ON s.source=m.source AND s.line=p.line AND s.start=p.token
        WHERE m.line IS NULL AND (s.layer=m.layer OR 'both' IN (s.layer,m.layer))
          AND s.end=p.token+1 AND p.start=0 AND p.end=length(s.raw)
          AND s.raw=p.spelling AND l.local_text=s.raw AND l.match='exact'
          AND EXISTS (SELECT 1 FROM lex.piece q WHERE q.target=m.target AND q.position!=p.position)""")

    # A person-kind participant can be recorded only by an office. Require
    # the complete title at the same word and the same cited evidence.
    db.execute("""
        UPDATE occurrence SET status='conflict',method='title',normalized=NULL,name_key=NULL,reported=NULL
        WHERE (status='supported' OR reported IS NOT NULL) AND category='person'
          AND target IN (
            SELECT person.id FROM lex.target title JOIN lex.hit h ON h.target=title.id
            JOIN reading r ON r.analysis=h.analysis AND r.part=0
            JOIN occurrence o ON o.id=r.occurrence JOIN lex.target person ON person.id=o.target
            WHERE title.kind='relation_value' AND title.code='title'
              AND h.route='context' AND h.scope='whole' AND person.expression=title.expression
              AND title.layer IN ('both',person.layer) AND person.refs=title.refs
              AND json_array_length(title.refs)>0)""")

    # Journeys to Nigin after ur-i7 (a person) and modifiers of the
    # same name receive a watercourse tag in QPN. Preserve both scopes.
    # Compare gu2 i7 in P202745, explicitly a canal bank.
    db.execute("""
        UPDATE occurrence SET status=CASE WHEN target IS NULL THEN 'candidate' ELSE 'conflict' END,
            method='local_scope',normalized=NULL,name_key=NULL
        WHERE status='supported' AND id IN (
            SELECT o.id FROM occurrence o JOIN reading r ON r.occurrence=o.id AND r.part=0
            JOIN lex.analysis a ON a.id=r.analysis JOIN lex.word w ON w.id=a.word
            JOIN lex.alignment l ON l.source=o.source AND l.line=o.line
                 AND l.start=o.start-1 AND l.end=o.start
            JOIN lex.word v ON v.alignment=l.id JOIN lex.analysis person ON person.word=v.id
            JOIN lex.hit h ON h.analysis=a.id JOIN lex.target t ON t.id=h.target
            WHERE o.raw='nigin6{ki}-sze3-du' AND a.cf='Nigin₆.še₃.du' AND a.pos='WN'
              AND l.match='exact' AND v.line_no=w.line_no AND v.position+1=w.position
              AND person.cf='Uri' AND person.pos='PN' AND person.epos='PN' AND l.local_text='ur-i7'
              AND h.route='context' AND h.scope='whole' AND t.layer IN ('both',o.layer)
              AND ((o.target IS NULL AND t.kind='relation_value' AND t.code='unclassified') OR
                   (o.target=t.id AND t.search_form='nigin6{ki}' AND EXISTS (
                      SELECT 1 FROM accounting b WHERE b.source=t.source AND b.owner=t.owner
                        AND b.role='destination' AND b.layer IN ('both',o.layer)))))""")

    def withhold(method, query):
        db.execute(
            f"""
            UPDATE occurrence SET status='candidate',method=?,normalized=NULL,name_key=NULL
            WHERE target IS NULL AND status='supported' AND id IN (
                SELECT o.id FROM occurrence o JOIN reading r ON r.occurrence=o.id AND r.part=0
                JOIN lex.analysis a ON a.id=r.analysis {query}
            )""",
            (method,),
        )

    # Unowned [00]PN words can repeat a household or place expression.
    # Compare the same Ur III entry, never a folded spelling. If both
    # Girsu views supply a contrary class and no personal mention, retain
    # the PN as a candidate. This never assigns the competing class.
    # Compare e₂ sukkal and e₂ gu-za-la₂ in Notizia 2022, table 9.
    withhold(
        'class_parallel',
        """
        WHERE o.method='exact' AND o.category='person' AND a.pos='PN' AND a.gw='00'
          AND a.entry_id IN (
            SELECT b.entry_id FROM occurrence c JOIN reading t ON t.occurrence=c.id AND t.part=0
            JOIN lex.analysis b ON b.id=t.analysis
            WHERE c.target IS NOT NULL AND b.kind='word' AND b.pos='PN' AND b.gw='00'
            GROUP BY b.entry_id
            HAVING max(c.category='person')=0 AND max(c.layer='both' AND c.method='class'
                AND c.status='conflict' AND c.category IN ('institution','place'))=1)""",
    )

    # A relationship or an assessment may be cited by evidence alone.
    # Restrict the caution to the reviewed expressions. Named people
    # on the very same line retain their own direct annotations.
    withhold(
        'local_term',
        """
        JOIN lex.word w ON w.id=a.word JOIN lex.passage p ON p.alignment=w.alignment
        JOIN lex.target t ON t.id=p.target
        WHERE o.target IS NULL AND o.method='exact' AND a.pos='PN'
          AND t.layer IN ('both',o.layer)
          AND ((o.raw='in-sa6' AND t.kind='action' AND t.code='assessment')
            OR (o.raw='la2-i3' AND t.kind='action' AND t.code IN ('reference','status','return'))
            OR (o.raw IN ('gi-me','en-nu','en-nu-me','amar-ku5') AND t.kind='mention' AND t.code='collective')
            OR (o.raw='ki-sar' AND t.kind='purpose' AND t.code='ritual_or_festival')
            OR (o.raw IN ('szesz-a-ni','szesz-a-na-sze3','szesz-me','ama-na','ab-ba-ni-ir','ab-ba-ni-ke4')
                AND ((t.kind='relation' AND t.code IN ('sibling_of','child_of'))
                    OR (t.kind='relation_value' AND t.code='unclassified'))))""",
    )

    # The span index covers one physical line. A containing Girsu field can
    # also occupy several lines, or delimit only part of its last token.
    contextual = """
        JOIN lex.hit h ON h.analysis=a.id JOIN lex.target t ON t.id=h.target
        WHERE o.target IS NULL AND h.route='context' AND h.scope='part'
          AND (o.layer='both' OR t.layer IN ('both',o.layer)) """
    withhold(
        'embedded',
        contextual
        + """
        AND t.kind='mention' AND t.code IN ('place','person')
        AND t.id NOT IN (
            -- When the mention repeats the same PN on separate lines, keep
            -- each exact word. The multi-line owner has no whole reading.
            SELECT b.target FROM anchor b JOIN occurrence s ON s.id=b.occurrence
            JOIN lex.target m ON m.id=b.target JOIN reading r ON r.occurrence=s.id AND r.part=0
            JOIN lex.analysis v ON v.id=r.analysis
            WHERE b.scope='piece' AND m.code='person' AND m.resolution='context' AND NOT m.marked
              AND s.category=m.code AND s.status='supported' AND s.method='exact'
              AND s.layer='both' AND m.layer='both' AND v.pos='PN' AND v.sense_id IS NOT NULL
              AND NOT EXISTS (SELECT 1 FROM caution c WHERE c.source=m.source AND c.owner=m.owner)
            GROUP BY b.target
            HAVING count(*)=(SELECT count(*) FROM lex.piece q WHERE q.target=b.target)
              AND count(DISTINCT s.line)=count(*) AND count(*)>1 AND max(s.raw=m.search_form)
              AND count(DISTINCT v.entry_id)=1 AND count(DISTINCT v.sense_id)=1)""",
    )
    withhold(
        'field_part',
        contextual
        + """
        AND ((a.pos='PN' AND (t.kind IN ('month_name','action','unit') OR t.kind LIKE 'attribute.%'
            OR (t.kind='relation_value' AND t.code IN ('person_status','title'))
            OR (t.kind='mention' AND t.code='unnamed_role_holder')
            OR (t.kind='item' AND t.code IS NOT 'personnel')))
          OR (a.pos='SN' AND a.cf='Ba.šim' AND (t.kind='item' OR t.kind LIKE 'attribute.%')))""",
    )
    # Same published citation in a place class plus a local place marker.
    # This leaves names like LuʾEridugak intact.
    withhold(
        'place_form',
        """
        WHERE o.target IS NULL AND a.pos='PN' AND instr(o.raw,'{ki}')
          AND a.cf IN (SELECT cf FROM lex.lex_entry WHERE namespace='qpn'
                       AND pos IN ('AN','SN','WN','GN','QN','FN'))""",
    )
    # ORACC sometimes tags a quantity's unit as a PN. The unit is already
    # registered in the Girsu vocabulary. No unit assignment is made here.
    withhold(
        'unit_context',
        """
        JOIN lex.alignment l ON l.source=o.source AND l.line=o.line AND l.end=o.start
        JOIN lex.word w ON w.alignment=l.id JOIN lex.analysis prev ON prev.word=w.id
        WHERE o.target IS NULL AND a.pos='PN' AND a.base IN ('ma-na','gu₂')
          AND (prev.pos='n' OR l.local_text='ma-na')
          AND EXISTS (SELECT 1 FROM lex.target t WHERE t.kind='unit' AND t.key=technical(a.base))""",
    )
    # A place can occupy only the start of the corresponding word. Compare
    # the actual local piece and preserve contrary evidence from both sides.
    withhold(
        'place_prefix',
        """
        JOIN lex.word w ON w.id=a.word
        JOIN lex.piece p ON p.alignment=w.alignment
        JOIN lex.target t ON t.id=p.target
        WHERE o.target IS NULL AND o.category='person' AND a.pos='PN'
          AND o.method='exact' AND o.start+1=o.end
          AND t.kind='mention' AND t.code='place' AND t.location='exact'
          AND (o.layer='both' OR t.layer IN ('both',o.layer))
          AND p.line=o.line AND p.token=o.start AND p.start=0
          AND p.end>0 AND substr(o.raw,1,p.end+1)=p.spelling||'-'""",
    )
    # A geographical classifier can precede a personal name used as a component.
    # Require adjacent, independently bounded tokens in both witnesses. Avoid ki,
    # GAN2-gu4 and e2, which routinely introduce other sorts of context.
    withhold(
        'place_marker',
        """
        JOIN lex.word w ON w.id=a.word
        JOIN lex.alignment l ON l.source=o.source AND l.line=o.line
             AND l.start=o.start-1 AND l.end=o.start
        JOIN lex.word v ON v.alignment=l.id
        JOIN lex.analysis prev ON prev.word=v.id
        WHERE o.target IS NULL AND o.category='person' AND a.pos='PN'
          AND o.method='exact' AND o.start+1=o.end
          AND l.match='exact' AND l.stop=l.first+1
          AND v.line_no=w.line_no AND v.position+1=w.position
          AND prev.kind='word' AND prev.pos='N' AND prev.epos='N'
          AND (prev.cf,prev.gw) IN (
             ('id','river'),('ašag','field'),('eduru','village'),('kiri','orchard'),
             ('dud','mound'),('eg','levee'),('kunzida','weir'),('anzagar','tower'))
          AND NOT EXISTS (SELECT 1 FROM lex.analysis b WHERE b.word=v.id AND b.id!=prev.id)
          AND NOT EXISTS (SELECT 1 FROM lex.constituent c WHERE c.member=prev.id)
      AND (prev.cf NOT IN ('kiri','eduru','kunzida','anzagar')
           OR EXISTS (
             SELECT 1 FROM lex.piece p JOIN lex.target t ON t.id=p.target
             WHERE p.alignment=w.alignment AND p.line=o.line AND p.token=o.start
               AND t.kind='mention' AND t.location='exact'
               AND (o.layer='both' OR t.layer IN ('both',o.layer))
               AND ((t.code IN ('place','institution') AND EXISTS (
                   SELECT 1 FROM lex.piece x
                   WHERE x.target=p.target AND x.alignment=l.id))
                 OR (t.code='person' AND p.start=0 AND p.end>0
                    AND substr(o.raw,1,p.end+1)=p.spelling||'-'))))""",
    )
