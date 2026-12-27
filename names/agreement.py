"""Common Ur III entries for two readings of one sign, with a second full spelling.

The local transcription, the aligned edition and the lexical conflict all
survive. A sign equation alone cannot license an entry or a sense.
"""

import json

from lexical.align import technical
from lexical.oracc import PROJECT
from lexical.query import rows

from .resolve import CLASSES, contradictory, incomplete, search_key

# Reviewed local and external values and the sign ID in the vocabulary index.
CHANGES = {
    ('inanna', 'inana', 'MUŠ₃'),
    ('us2', 'usz', 'UŠ'),
    ('gir16', 'giri16', '|GIR₃×GAN₂@t|'),
    ('nigin6', 'nina', '|AB×HA|'),
}

SUBJECTS = """
    SELECT o.id,o.source,o.category,o.raw,o.spelling,o.end-o.start size,
           h.analysis,v.signs,x.local_form
    FROM occurrence o JOIN lex.target t ON t.id=o.target
    JOIN lex.document d ON d.source=o.source JOIN lex.hit h ON h.target=t.id
    JOIN lex.analysis a ON a.id=h.analysis JOIN lex.variant v ON v.analysis=a.id
    JOIN lex.attestation x ON x.analysis=a.id AND x.sense=a.sense_id AND x.external_form=a.form_id
    JOIN reading r ON r.occurrence=o.id AND r.analysis=a.id
    WHERE o.method IN ('variant','edition') AND o.status='conflict'
      AND o.layer='both' AND NOT o.marked AND NOT t.marked AND t.location='exact'
      AND t.search_form!='' AND (o.end=o.start+2 OR (o.end=o.start+1 AND t.search_form=o.raw))
      AND h.route='variant' AND NOT h.marked AND h.first=o.end-o.start-1 AND h.stop=h.first+1
      AND v.basis='form' AND v.convention IS NULL AND json_extract(d.oracc,'$.project')=?
      AND NOT EXISTS (SELECT 1 FROM caution c WHERE c.source=o.source AND c.owner=t.owner)
      AND NOT EXISTS (SELECT 1 FROM bibliography b WHERE b.occurrence=o.id AND b.alignment='different')
    ORDER BY o.id"""

PEERS = """
    SELECT DISTINCT o.id,CASE WHEN o.method='base_phrase' THEN 'phrase' ELSE o.method END,o.normalized
    FROM lex.analysis a JOIN reading r ON r.analysis=a.id
    JOIN occurrence o ON o.id=r.occurrence JOIN lex.document d ON d.source=o.source
    WHERE a.form_id=:local_form AND o.source!=:source AND o.target IS NOT NULL
      AND o.layer='both' AND o.status='supported' AND NOT o.marked
      AND o.method IN ('exact','phrase','base_phrase','components') AND json_extract(d.oracc,'$.project')=:project
      AND (o.category=:category OR (o.category IN ('institution','place') AND :size=2))
      AND NOT EXISTS (SELECT 1 FROM lex.target t JOIN caution c ON c.source=t.source AND c.owner=t.owner
                      WHERE t.id=o.target)
    ORDER BY o.id"""


def shared(db, a, b, norm):
    """Check both complete forms against *all* Ur III senses and the QPN norms."""
    if a['entry_id'] != b['entry_id'] or a['sense_id'] != b['sense_id'] or a['form_id'] == b['form_id']:
        return False
    ids = set()
    for word in (a, b):
        forms = db.execute(
            """
            SELECT f.form_id, f.source_id, s.sense_id FROM lex.lex_form f JOIN lex.lex_entry e USING(entry_id)
            LEFT JOIN lex.lex_sense_form s USING(form_id)
            WHERE f.key=? AND e.namespace IN ('qpn','sux')""",
            (technical(word['form']),),
        ).fetchall()
        if len(forms) != 1 or forms[0][0] != word['form_id'] or forms[0][2] != a['sense_id']:
            return False
        ids.add(forms[0][1])
    entry = db.execute(
        "SELECT raw_json FROM lex.lex_entry WHERE entry_id=? AND namespace='qpn'", (a['entry_id'],)
    ).fetchone()
    if not entry or len(ids) != 2:
        return False
    raw = json.loads(entry[0])

    def indexed(item):
        return {f['ref'] for f in item.get('forms', ()) if int(f.get('icount') or 0) > 0}

    return [s['id'] for s in raw['senses'] if ids <= indexed(s)] == [
        a['sense_id'].partition(':')[2]
    ] and all([n['n'] for n in raw.get('norms', ()) if fid in indexed(n)] == [norm] for fid in ids)


def words(db, oid, size, variant=False):
    """Unique consecutive words in both editions, including any complete PSU."""
    group = list(
        rows(
            db,
            """
        SELECT a.id,a.entry_id,a.sense_id,a.form_id,a.base,a.morph,a.norm,a.cf,a.gw,a.pos,
               w.form,w.position,w.line_no,l.start-o.start offset,l.match,l.local_text,
               c.compound,c.position member
        FROM occurrence o JOIN reading r ON r.occurrence=o.id JOIN lex.analysis a ON a.id=r.analysis
        JOIN lex.word w ON w.id=a.word AND w.source=o.source JOIN lex.alignment l ON l.id=w.alignment
        LEFT JOIN lex.constituent c ON c.member=a.id
        WHERE o.id=? AND a.kind='word' AND a.pos=a.epos AND a.aform IS NULL
          AND a.entry_id IS NOT NULL AND a.form_id IS NOT NULL AND a.sense_id IS NOT NULL
          AND a.morph!='' AND a.base!='' AND a.norm!=''
          AND w.line_no=l.external AND w.position=l.first AND w.form=w.frag AND NOT l.marked
          AND r.part=CASE WHEN o.end=o.start+1 THEN 0 ELSE l.start-o.start+1 END
          AND l.line=o.line AND l.end=l.start+1 AND l.stop=l.first+1
          AND NOT EXISTS (SELECT 1 FROM lex.analysis x WHERE x.word=w.id AND x.id!=a.id)
          AND NOT EXISTS (SELECT 1 FROM sign_flag g WHERE g.analysis=a.id)
          AND NOT EXISTS (SELECT 1 FROM tag_comparison u WHERE u.analysis=a.id AND NOT u.agrees)
        ORDER BY r.part""",
            (oid,),
        )
    )
    if len(group) != size:
        return
    for i, w in enumerate(group):
        if (
            w['offset'] != i
            or w['line_no'] != group[0]['line_no']
            or w['position'] != group[0]['position'] + i
            or w['compound'] != group[0]['compound']
            or w['member'] not in (None, i)
            or incomplete(w['cf'])
            or contradictory(w)
        ):
            return
        if variant and i == size - 1:
            if w['match'] != 'conflict':
                return
        elif w['match'] != 'exact' or technical(w['form']) != technical(w['local_text']):
            return
    return group


def phrase(db, group):
    entries = list(
        rows(
            db,
            """
        SELECT a.id,a.cf,a.entry_id,a.form_id,a.sense_id,f.form FROM lex.analysis a
        JOIN lex.lex_form f ON f.form_id=a.form_id
        WHERE a.id=? AND a.kind='psu' AND a.pos IN ('AN','FN','SN') AND a.pos=a.epos
          AND (SELECT count(*) FROM lex.constituent c WHERE c.compound=a.id)=2""",
            (group[0]['compound'],),
        )
    )
    if len(entries) == 1 and entries[0]['form'] == ' '.join(w['form'] for w in group):
        return entries[0]


def signature(group):
    return [tuple(w[k] for k in ('entry_id', 'sense_id', 'base', 'norm', 'morph')) for w in group]


def matches(db):
    """Support the common citation form only after checking both complete expressions."""
    for o in rows(db, SUBJECTS, (PROJECT,)):
        signs = json.loads(o['signs'])
        if len(signs) != 1 or tuple(signs[0]) not in CHANGES:
            continue
        size = o['size']
        direct = words(db, o['id'], size, True)
        if (
            not direct
            or direct[-1]['id'] != o['analysis']
            or ' '.join(w['local_text'] for w in direct) != o['raw']
        ):
            continue
        a = direct[-1]
        whole = None
        if size == 1:
            if a['pos'] not in CLASSES.get(o['category'], ()) or a['compound']:
                continue
            method = 'exact'
            label = a['cf']
        elif o['category'] == 'place' and a['compound']:
            whole = phrase(db, direct)
            if not whole:
                continue
            method = 'phrase'
            label = whole['cf']
        elif (
            o['category'] in ('place', 'institution')
            and not a['compound']
            and a['pos'] == 'DN'
            and (direct[0]['cf'], direct[0]['gw'], direct[0]['pos'], direct[0]['form'])
            == ('e', 'house', 'N', 'e₂')
        ):
            method = 'components'
            label = 'e ' + a['cf']
        else:
            continue
        for example, peer_method, other in db.execute(PEERS, dict(o, project=PROJECT)):
            if (method, label) != (peer_method, other):
                continue
            peer = words(db, example, size)
            if (
                not peer
                or signature(direct) != signature(peer)
                or peer[-1]['form_id'] != o['local_form']
            ):
                continue
            # A clipped mention can attest a spelling only via the complete,
            # unmarked physical words, including any inflection.
            if ' '.join(w['local_text'] for w in peer) != o['raw']:
                continue
            if (peer[0]['compound'] is not None) != (whole is not None):
                continue
            if size == 2 and direct[0]['form_id'] != peer[0]['form_id']:
                continue
            if whole:
                b = phrase(db, peer)
                if not b or not shared(db, whole, b, a['norm']):
                    continue
            if shared(db, a, peer[-1], a['norm']):
                yield o, example, peer[-1]['id'], label, whole
                break


def attach(db):
    for o, example, witness, label, whole in list(matches(db)):
        oid = o['id']
        # Form proposals remain in the vocabulary. Keep them out of the
        # direct reading list, just as on exact matches.
        db.execute(
            """DELETE FROM reading WHERE occurrence=? AND EXISTS (
              SELECT 1 FROM lex.analysis a WHERE a.id=reading.analysis AND a.kind='form')""",
            (oid,),
        )
        if whole:
            db.execute('INSERT INTO reading VALUES(?,0,?)', (oid, whole['id']))
        db.execute(
            """UPDATE occurrence SET status='supported',method='attested_variant',
                      normalized=?,name_key=? WHERE id=?""",
            (label, search_key(label), oid),
        )
        db.execute('INSERT INTO form_witness VALUES(?,?,?,?)', (oid, o['analysis'], example, witness))
