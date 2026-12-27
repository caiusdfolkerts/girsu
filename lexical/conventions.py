"""Additional evidence on existing alignments. Never change a reading or its route."""
from collections import defaultdict

from .align import key, technical
from .oracc import PROJECT
from .variants import correspondence

COMPLETIONS = ('number', 'segmented_number', 'number_only', 'saga', 'prefix', 'combined')


def comparison(project, local, words, signs):
    """Compare the complete written group, independently of its translation."""
    if not words or any(len(w.analyses) != 1 or not w.analyses[0].cf for w in words):
        return None
    left = [key(v) for v in local]
    right = [key(w.form) for w in words]
    proof = correspondence(signs, '-'.join(left), '-'.join(right))
    if len(words) > 1:
        return ('group', proof) if proof else None

    w = words[0]
    a = w.analyses[0]
    if project == PROJECT and a.lang == 'sux' and w.frag == w.form:
        if (left == ['saga'] and right == ['sag10'] and a.cf == 'sag'
                and a.pos == 'V/i' and proof):
            return 'saga', proof
        # The written prefix must also be a semantic pre-determinative in
        # this very CDL node. Postposed qualifications do not qualify.
        gdl = a.raw['f'].get('gdl', [])
        if len(left) > 1 and a.pos == 'N' and gdl and left[0].isalnum():
            det = gdl[0]
            seq = det.get('seq', [])
            if (det.get('det') == 'semantic' and det.get('pos') == 'pre'
                    and len(seq) == 1 and key(seq[0].get('v', '')) == left[0]
                    and right[0] == '{' + left[0] + '}' + '-'.join(left[1:])):
                return 'prefix', det
    if len(left) > 1 and proof:
        return 'group', proof
    return None


def completion(hits, rules, size):
    """Partition supplementary whole fields by the evidence needed for them.

    Only direct hits for complete groups enter. A PSU's endpoint range
    can include intervening words and cannot certify component coverage.
    """
    used = set()
    covered = set()
    for hit in hits:
        rule = rules.get(hit.analysis)
        if rule:
            used.add(rule)
            covered.update(range(hit.first, hit.stop))
    if len(covered) != size or not used:
        return None
    if used == {'number'}:
        return 'number_only'
    if used - {'word'} == {'number', 'segmented'}:
        return 'segmented_number'
    used.difference_update(('word', 'segmented'))
    if len(used) > 1:
        return 'combined'
    return next(iter(used), None)


def attestations(db):
    """Find both spellings in one published sense, preserving homographs.

    Project IDs are local. Cross to the master only on two populated OIDs
    and check both forms there too. These are candidates, even when unique.
    """
    forms = defaultdict(lambda: defaultdict(list))
    master = defaultdict(list)
    for sid, fid, form in db.execute("""SELECT sense_id,form_id,form
            FROM lex_sense_form JOIN lex_form USING(form_id) ORDER BY sense_id,form_id"""):
        forms[sid][technical(form)].append(fid)
    for entry, sense, sid in db.execute("""SELECT e.oid,s.oid,s.sense_id FROM lex_sense s
            JOIN lex_entry e USING(entry_id) WHERE e.namespace='epsd2'
            AND e.oid!='' AND s.oid!='' ORDER BY s.sense_id"""):
        master[entry, sense].append(sid)
    rows = db.execute("""SELECT a.id,l.local_text,w.form,a.sense_id,a.form_id,e.oid,s.oid
        FROM alignment l JOIN word w ON w.alignment=l.id JOIN analysis a ON a.word=w.id
        JOIN lex_sense s ON s.sense_id=a.sense_id JOIN lex_entry e ON e.entry_id=s.entry_id
        WHERE l.match='conflict' AND l.stop=l.first+1 AND a.form_id IS NOT NULL
        AND NOT EXISTS (SELECT 1 FROM analysis b WHERE b.word=w.id AND b.id!=a.id)
        ORDER BY a.id""")
    for aid, local, other, sid, fid, entry, sense in rows:
        lhs = '-'.join(key(local).split())
        rhs = technical(other)
        if not lhs or lhs == rhs:
            continue
        for shared in (sid, *master.get((entry, sense), ())):
            for left in forms[shared].get(lhs, ()):
                for right in forms[shared].get(rhs, ()):
                    if shared != sid or right == fid:
                        yield aid, shared, left, right
