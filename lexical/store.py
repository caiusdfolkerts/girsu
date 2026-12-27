"""Populate the occurrence database. All numeric keys are private to one build."""
from collections import defaultdict
from dataclasses import astuple
import json
from pathlib import Path

from . import conventions, fields, mtaac, oracc
from .align import align, editorial, key, technical
from .resolve import Resolver, Reading, positions
from .variants import candidate

HERE = Path(__file__).parent


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'), sort_keys=True)


class Forms(dict):
    def __init__(self, data):
        super().__init__(data)
        self.longest = max((len(k.split()) for k in data), default=1)


def dictionary(db):
    """Use the Ur III and master glossaries for source-independent lookups.

    Other projects supply their own context links only. Adding a local
    homograph from another project must not change the Ur III fallback.
    """
    db.execute("""
        INSERT INTO analysis(kind,lang,cf,gw,pos,sense,epos,entry_id,sense_id,form_id)
        SELECT 'form',CASE e.namespace WHEN 'epsd2' THEN 'sux' ELSE e.namespace END,e.cf,e.gw,e.pos,s.meaning,s.pos,e.entry_id,s.sense_id,f.form_id
        FROM lex_form f JOIN lex_entry e USING(entry_id)
        LEFT JOIN lex_sense_form sf USING(form_id) LEFT JOIN lex_sense s USING(sense_id)
        WHERE e.namespace IN ('sux','qpn','epsd2')
        ORDER BY f.form_id, s.sense_id
    """)
    # The same entry and sense may occur in both glossaries. Count it once
    # per written form, preferring the period-specific reference.
    result = defaultdict(dict)
    for aid, spelling, entry, sense in db.execute("""
        SELECT a.id, f.key, coalesce(e.oid,e.entry_id), coalesce(s.oid,s.title,'')
        FROM analysis a JOIN lex_form f USING(form_id) JOIN lex_entry e ON e.entry_id=a.entry_id
        LEFT JOIN lex_sense s ON s.sense_id=a.sense_id
        WHERE a.kind='form' ORDER BY e.namespace='epsd2', a.id
    """):
        if spelling:
            result[spelling].setdefault((entry, sense), aid)
    return Forms({k: tuple(v.values()) for k, v in result.items()})


def shared_fields(doc, tokens):
    """Store equivalent fields only once. Never expose a held alternative by default."""
    canonical = {f.pointer: f for f in fields.extract(doc.canonical, tokens)}
    for f in fields.extract(doc.default, tokens):
        if canonical.get(f.pointer) == f:
            yield 'both', canonical.pop(f.pointer)
        else:
            yield 'default', f
    for f in canonical.values():
        yield 'canonical', f


def insert(db, table, *values):
    params = ','.join('?' for _ in values)
    return db.execute(f'INSERT INTO {table} VALUES ({params})', values).lastrowid


def definition(hits):
    # The pinned release has a single exact link for each lemmatized node.
    # Fail on future competing joins instead of picking an arbitrary entry.
    if len(hits) > 1:
        raise ValueError(f'Competing contextual dictionary links: {hits}')
    return astuple(hits[0]) if hits else (None, None, None)


def import_text(db, text, lexicon, links, resolver, signs):
    """Keep the original annotation graph even where correspondence fails."""
    external = {(l.external, j): l for l in links for j in range(l.first, l.stop)}
    ids, aligned = {}, {}
    members = defaultdict(set)
    for i, line in enumerate(text.lines):
        for j, word in enumerate(line.words):
            link = external.get((i, j))
            wid = insert(db, 'word', None, text.text_id, word.ref, line.ref, line.label, i, j,
                         word.form, word.frag, links.get(link))
            for a in word.analyses:
                aid = insert(db, 'analysis', None, text.text_id, wid, 'word', a.id,
                             a.inst, a.sig, a.lang, a.cf, a.gw, a.pos, a.sense, a.epos,
                             a.norm0 or a.raw['f'].get('norm', ''), a.base, a.morph, a.cont,
                             *definition(lexicon.for_analysis(a)), a.raw['f'].get('aform'),
                             a.raw.get('ftype'), a.raw.get('exoprj'), a.raw.get('exolng'))
                ids[a.id] = aid
                if link and link.match != 'lost':
                    aligned[a.id] = link
                    members[link].add(a.id)
                    if not a.cf:
                        resolver.incomplete.add(link)
                        if not a.pos or link.match == 'conflict':
                            continue
                        resolver.tags.add(aid)
                    single = len(word.analyses) == 1 and link.stop == link.first + 1
                    resolver.add(Reading(aid, (link,), 'word' if single else 'member'))
                    if single and link.match == 'conflict':
                        local = [resolver.tokens[p] for p in positions(link)]
                        variant = candidate(signs, local, word.form, a.cf)
                        if variant:
                            basis, proof, convention = variant
                            insert(db, 'variant', aid, basis, compact(proof), convention)
                            resolver.variants.add(aid)

    rules = {}
    for link in links:
        words = text.lines[link.external].words[link.first:link.stop]
        if link.match == 'exact' and len(words[0].analyses) == 1:
            a = words[0].analyses[0]
            if a.cf:
                rules[ids[a.id]] = 'word'
            elif a.pos == 'n':
                rules[ids[a.id]] = 'number'
        elif link.match == 'segmented':
            # A different word division is admissible only when every
            # external word is lexical. Never split off a numeral by guess.
            if all(len(w.analyses) == 1 and w.analyses[0].cf for w in words):
                for w in words:
                    rules[ids[w.analyses[0].id]] = 'segmented'
        elif link.match == 'conflict':
            local = [resolver.tokens[p] for p in positions(link)]
            result = conventions.comparison(lexicon.project, local, words, signs)
            if result:
                rule, proof = result
                if rule == 'saga':
                    # The spelling alone can also occur with saŋ [choose].
                    oid = db.execute('''SELECT e.oid,s.oid FROM analysis a
                        JOIN lex_entry e ON e.entry_id=a.entry_id
                        JOIN lex_sense s ON s.sense_id=a.sense_id WHERE a.id=?''',
                        (ids[words[0].analyses[0].id],)).fetchone()
                    if oid != ('o0037178', 'o0011062'):
                        continue
                for word in words:
                    aid = ids[word.analyses[0].id]
                    insert(db, 'comparison', aid, rule, compact(proof))
                    if rule != 'group':
                        rules[aid] = rule

    for c in text.compounds:
        entry, sense, form = definition(lexicon.for_compound(c))
        # PSU title and links are authoritative. A COF has constituent readings
        # but no extra gloss of its own.
        cid = db.execute("""
            INSERT INTO analysis(source,kind,node,inst,sig,lang,cf,gw,pos,sense,epos,entry_id,sense_id,form_id)
            SELECT ?,?,?,?,?,substr(e.namespace,-3),e.cf,e.gw,e.pos,s.meaning,s.pos,?,?,?
            FROM (SELECT 1) LEFT JOIN lex_entry e ON e.entry_id=?
            LEFT JOIN lex_sense s ON s.sense_id=?
        """, (text.text_id, c.kind, c.id, c.title, c.sig, entry, sense, form, entry, sense)).lastrowid
        for position, member in enumerate(c.member_ids):
            insert(db, 'constituent', cid, position, ids[member])
        if c.member_ids and all(m in aligned for m in c.member_ids):
            group = tuple(dict.fromkeys(aligned[m] for m in c.member_ids))
            if all(link.match in ('exact', 'segmented') for link in group):
                complete = all(members[link].issubset(c.member_ids) for link in group)
                resolver.add(Reading(cid, group, c.kind if complete else 'member'))
    return rules


def store_document(db, doc, archive, lexicon, forms, signs, supplement=None):
    sid = doc.source
    text = archive.text(sid)
    catalogue = archive.catalogue.get(sid)
    insert(db, 'document', sid, doc.version, doc.original, doc.default_hash, doc.witness,
           compact(catalogue) if catalogue else None, compact(text.metadata) if text else None)
    tokens = fields.tokenize(doc.witness)
    marks, deleted = set(), set()
    for line in fields.lines(doc.witness):
        # A Girsu object may cite a directive, damage note or modern
        # calculation. Retain the pieces but never look them up as words.
        if line.raw.lstrip().startswith(('#', '$', '@', '&', '=', '>')):
            deleted.update((line.number, i) for i in range(len(line.tokens)))
            continue
        m, d = editorial(line.tokens)
        marks.update((line.number, i) for i in m)
        deleted.update((line.number, i) for i in d)
    links = {}
    if text:
        for link in align(doc.witness, text):
            phrase = ' '.join(tokens[p] for p in positions(link))
            links[link] = insert(db, 'alignment', None, sid, *astuple(link), phrase)
    resolver = Resolver(tokens, links, forms, marks, deleted)
    rules = import_text(db, text, lexicon, links, resolver, signs) if text else {}
    supplemental = mtaac.attach(db, doc, supplement) if supplement else None

    # Cited context is independently retrievable even for a controlled role
    # or predicate. It never becomes an analysis of that field.
    def passages(record):
        return {ev['id']: {(s['line'], i) for s in ev['spans'] if 'character_start' not in s
                           for i in range(s['token_start'], s['token_end'])}
                for ev in record['document']['evidence']}

    citations = {'canonical': passages(doc.canonical), 'default': passages(doc.default)}
    for layer, f in shared_fields(doc, tokens):
        status, marked, hits = resolver.resolve(f)
        if supplemental:
            hits.extend(mtaac.matches(supplemental, f, tokens))
        tid = insert(db, 'target', None, sid, layer, f.pointer, f.object_id, f.kind, f.code,
                     f.value, f.text, technical(f.text) if f.text else None,
                     key(f.text) if f.text else None, compact(f.refs), f.status, status, marked,
                     f.search_form, f.state, f.value_code)
        for i, (line, token, start, end) in enumerate(f.pieces):
            pos = line, token
            insert(db, 'piece', tid, i, line, token, start, end,
                   tokens[pos][start:end], links.get(resolver.links.get(pos)))
        for h in hits:
            insert(db, 'hit', tid, *astuple(h))
        if f.pieces and status != 'context':
            basis = conventions.completion(hits, rules, len(f.pieces))
            if basis:
                insert(db, 'completion', tid, basis)
        refs = citations['canonical' if layer == 'canonical' else 'default']
        evidence = set().union(*(refs[ref] for ref in f.refs))
        groups = {resolver.links[p] for p in evidence if p in resolver.links}
        for link in sorted(groups, key=links.get):
            if evidence.issuperset(positions(link)):
                insert(db, 'passage', tid, links[link])
