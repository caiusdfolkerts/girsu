"""Dictionary links and source-qualified word references, independent of status."""

import json
from collections import defaultdict
from io import BufferedReader
from zipfile import ZipFile

from lexical.build import ARCHIVES
from lexical.oracc import PROJECT
from lexical.snapshot import checksum

from .resolve import CATEGORY

MARKS = {'queried': '?', 'gdl_remarked': '!', 'gdl_collated': '*'}


def signs(data):
    """Include determinatives, qualified forms and corrections nested in sign groups."""
    if isinstance(data, list):
        for item in data:
            yield from signs(item)
    elif isinstance(data, dict):
        yield data
        for item in data.values():
            if isinstance(item, (list, dict)):
                yield from signs(item)


def sign_flags(lemma):
    fragment = lemma.get('frag', '')
    form = lemma['f']
    for sign in signs(form.get('gdl', [])):
        for flag, mark in MARKS.items():
            if sign.get(flag) == '1' and mark not in fragment:
                yield lemma['ref'], lemma['id'], form['form'], sign.get('id', ''), flag


def marked(lemma):
    """Check the signs as well as a printed fragment in an auxiliary edition."""
    return any(
        s.get('break') or any(s.get(k) == '1' for k in MARKS) for s in signs(lemma['f'].get('gdl', []))
    )


def flags(db, records):
    """Match the supplemental sign data to the same project, word and analysis."""
    identifiers = dict(db.execute('SELECT text_id,source FROM source_text'))
    db.executemany(
        """
        INSERT INTO sign_flag
        SELECT a.id, :sign, :flag FROM lex.document d JOIN lex.word w ON w.source=d.source
        JOIN lex.analysis a ON a.word=w.id
        WHERE d.source=:source AND json_extract(d.oracc,'$.project')=:project
          AND w.ref=:ref AND w.form=:form AND a.node=:node AND a.kind='word'""",
        (dict(r, source=identifiers.get(r['ref'].partition('.')[0])) for r in records),
    )


def mark(db):
    """Apply the same conservative treatment to hidden and visible editorial signs."""
    db.execute("""
        UPDATE occurrence SET marked=1,
            reported=CASE WHEN status='supported' AND target IS NOT NULL THEN normalized ELSE reported END,
            name_key=CASE WHEN target IS NOT NULL THEN name_key END,
            status=CASE WHEN status='supported' THEN 'candidate' ELSE status END, normalized=NULL
        WHERE id IN (SELECT r.occurrence FROM sign_flag g JOIN reading r ON r.analysis=g.analysis)""")


def forms(db, namespace):
    """Keep distinct headwords for a spelling, including forms without attestations."""
    tags = defaultdict(set)
    spellings = defaultdict(set)
    for pos, raw in db.execute('SELECT pos,raw_json FROM lex_entry WHERE namespace=?', (namespace,)):
        if pos not in CATEGORY and pos != 'TN':
            continue
        entry = json.loads(raw)
        for form in entry['forms']:
            headword, spelling = entry['headword'], form['n']
            spellings[spelling].add(headword)
            # Thousands of unattested master forms share one empty instance list.
            if int(form['icount']):
                tags[form['xis']].add((headword, spelling))
    return tags, spellings


def instances(stream, tags, sources):
    """Read only the trailing, line-oriented instance lists in the pinned JSON."""
    for line in stream:
        if line.startswith(b'  "instances": {'):
            break
    else:
        raise ValueError('Missing glossary instance index')
    prefix = f'      "{PROJECT}:'.encode()
    refs = defaultdict(set)
    active = None
    for line in stream:
        if line.startswith(b'    "'):
            active = tags.get(line.split(b'"')[1].decode())
        elif active and line.startswith(prefix):
            ref = line[len(prefix) :].split(b'"')[0].decode()
            if ref.partition('.')[0] in sources:
                refs[ref].update(active)
        elif line.startswith(b'  }'):
            return refs
    raise ValueError('Truncated glossary instance index')


def attestations(db, resources, namespace):
    archive, member = {
        'epsd2': ('epsd2.zip', 'epsd2/gloss-sux.json'),
        'qpn': ('epsd2-admin-ur3.zip', f'{PROJECT}/gloss-qpn.json'),
    }[namespace]
    path = resources / archive
    binding = json.loads(db.execute("SELECT value FROM metadata WHERE name='binding'").fetchone()[0])
    if not checksum(path) == binding['archives'][archive] == ARCHIVES[archive]:
        raise ValueError(f'Glossary release mismatch for {archive}')
    sources = {
        text
        for (text,) in db.execute(
            "SELECT json_extract(oracc,'$.textid') FROM document WHERE json_extract(oracc,'$.project')=?",
            (PROJECT,),
        )
    }
    tags, spellings = forms(db, namespace)
    with ZipFile(path) as package, BufferedReader(package.open(member), 1 << 20) as stream:
        return instances(stream, tags, sources), spellings


def connect(db, lex, resources):
    """Keep the original project entry and identify the basis of each master link."""
    # Do not carry a headword alone across projects, even if it is unique.
    shared = lex.execute("""
        SELECT e.entry_id, min(m.entry_id), min(f.form)
        FROM lex_entry e JOIN lex_entry m ON m.headword=e.headword
        JOIN lex_form f ON f.entry_id=e.entry_id JOIN lex_form g ON g.entry_id=m.entry_id
             AND f.form=g.form
        WHERE e.namespace='qpn' AND m.namespace='epsd2' AND m.oid IS NOT NULL
          AND e.pos IN ('PN','RN','AN','FN','GN','QN','SN','WN','DN','TN')
        GROUP BY e.entry_id HAVING count(DISTINCT m.entry_id)=1 ORDER BY e.entry_id""")
    db.executemany('INSERT INTO master_link VALUES(?,?,?)', shared)
    if resources is None:
        return
    by_ref, _ = attestations(lex, resources, 'epsd2')
    rows = db.execute(
        """
        SELECT a.id, w.ref, e.headword, q.form, f.form_id
        FROM master_link m JOIN lex.lex_entry e ON e.entry_id=m.entry_id
        JOIN lex.analysis a ON a.entry_id=m.entry_id JOIN lex.word w ON w.id=a.word
        JOIN lex.lex_form q ON q.form_id=a.form_id AND q.entry_id=m.entry_id
        JOIN lex.lex_form f ON f.entry_id=m.peer AND f.form=q.form
        JOIN lex.document d ON d.source=a.source
        WHERE json_extract(d.oracc,'$.project')=? AND a.kind='word'
        ORDER BY a.id""",
        (PROJECT,),
    )
    db.executemany(
        'INSERT INTO master_word VALUES(?,?)',
        ((aid, fid) for aid, ref, head, form, fid in rows if by_ref.get(ref) == {(head, form)}),
    )


def dictionary_forms(db, raw):
    """Exact published co-spellings and their recorded norms. No lemma transfer."""
    from lexical.align import technical

    if not raw:
        return
    writing = technical(raw)
    for eid, head, oid, fid, form, local_id, data in db.execute(
        """
        SELECT e.entry_id, e.headword, e.oid, f.form_id, f.form, f.source_id, e.raw_json
        FROM lex_form f JOIN lex_entry e USING(entry_id)
        WHERE f.key=? AND technical(f.form)=?
          AND e.namespace IN ('epsd2','qpn') AND e.pos IN ('PN','RN','AN','FN','GN','QN','SN','WN','DN','TN')
        ORDER BY e.entry_id,f.form_id""",
        (writing, writing),
    ):
        entry = json.loads(data)
        norms = [
            n['n']
            for n in entry.get('norms', [])
            if any(f.get('ref') == local_id for f in n.get('forms', []))
        ]
        yield dict(entry_id=eid, headword=head, oid=oid, form_id=fid, form=form, norms=norms)
