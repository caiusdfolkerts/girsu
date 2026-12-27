"""Compare related royal composites without transferring their readings to an exemplar."""

import re
from collections import defaultdict
from itertools import pairwise
from pathlib import Path
from typing import NamedTuple

from lexical.align import align, editorial, key, readable, technical
from lexical.build import ARCHIVES as LEXICAL_ARCHIVES
from lexical.fields import lines
from lexical.oracc import OraccArchive
from lexical.snapshot import checksum
from lexical.store import compact
from lexical.variants import correspondence, sign_index

from .authorities import marked
from .resolve import CATEGORY, incomplete

ARCHIVES = {
    'etcsri.zip': '66991601df193a5cb93bccf92e9051e86a98fbb668a9dd343477d14f0c9d54d6',
    'epsd2-royal.zip': 'f94bacbfecaed8741aa5cdd0239075d122976fdff2729ddac84303cfde6b997e',
}


class RoyalReading(NamedTuple):
    occurrence: int
    project: str
    composite: str
    ref: str
    cf: str
    gw: str
    pos: str
    epos: str
    form: str
    label: str
    norm: str
    base: str
    morph: str
    node: str
    line: int
    start: int
    end: int
    entry: str
    provenance: str | None


def _words(text, witness, lexicon):
    """Retain competing editions as separate readings of the same local word."""
    for link in align(witness, text):
        if (
            link.marked
            or link.match != 'exact'
            or link.stop != link.first + 1
            or link.end != link.start + 1
        ):
            continue
        line = text.lines[link.external]
        word = line.words[link.first]
        if len(word.analyses) != 1:
            continue
        a = word.analyses[0]
        if (a.pos not in CATEGORY and a.pos != 'TN') or incomplete(a.cf) or marked(a.raw):
            continue
        hits = lexicon.for_analysis(a)
        if len(hits) == 1 and hits[0].form_id:
            yield link, line.label, word, a, hits[0].entry_id


def concordance(db, royal, epsd):
    """Both catalogues must list the same single Q for the named RIME exemplar."""

    def index(catalogue, field):
        result = defaultdict(set)
        for q, record in catalogue.items():
            if record.get('id_composite') == q:
                for p in record.get(field, '').replace(';', ' ').split():
                    result[p].add(q)
        return result

    left = index(royal, 'cdli_id_numbers')
    right = index(epsd, 'sources')
    composites = {rec.get('cdli_composite_id') for rec in royal.values()}
    for p, witness in db.execute(
        "SELECT source,witness FROM document WHERE oracc IS NULL AND witness LIKE '&P______ = RIME %' ORDER BY source"
    ):
        if p in composites or len(left[p]) != 1 or left[p] != right[p]:
            continue
        (q,) = left[p]
        title = witness.partition('\n')[0].strip().removeprefix(f'&{p} = ')
        exemplar = re.fullmatch(r'(RIME 3/[12]\.\d+\.\d+\.\d+), ex\. (?:add)?\d+', title)
        composite = royal[q].get('primary_publication', '').removesuffix(' composite')
        # Some catalogues zero-pad the last component differently.
        if exemplar and re.sub(r'(?<=\.)0+(?=\d)', '', exemplar[1]) == re.sub(
            r'(?<=\.)0+(?=\d)', '', composite
        ):
            yield p, q, title, witness


def context(witness, text):
    """Require a whole clean line plus an adjacent one, unique in each text."""

    def signature(words):
        if words and not any(editorial(words)) and all(map(readable, words)):
            return tuple(map(technical, words))

    physical = list(lines(witness))
    local = [ln for ln in physical if ln.label and ln.tokens]
    left = [signature(ln.tokens) for ln in local]
    right = [
        None
        if any(marked(a.raw) for word in ln.words for a in word.analyses)
        else signature(tuple(w.frag or w.form for w in ln.words))
        for ln in text.lines
    ]
    pairs = list(pairwise(right))
    here = list(pairwise(left))
    for i, pair in enumerate(here):
        if (
            all(pair)
            and here.count(pair) == pairs.count(pair) == 1
            and all(
                ln.tokens == ('@reverse',) for ln in physical[local[i].number : local[i + 1].number - 1]
            )
        ):
            j = pairs.index(pair)
            yield local[i].number, j
            yield local[i + 1].number, j + 1


# The current CDLI records do not corroborate the composite assignment.
# They include two physical seals and one exemplar. See validation/README.md.
WITHHOLD = {'P226946', 'P465346', 'P315451', 'P458399', 'P254348', 'P254349', 'P254350'}


def witnesses(db, royal, epsd):
    for q, record in sorted(royal.items()):
        sid = record.get('cdli_composite_id')
        if not sid or sid in WITHHOLD or q != record.get('id_composite'):
            continue
        doc = db.execute('SELECT witness FROM document WHERE source=?', (sid,)).fetchone()
        if doc:
            yield sid, q, None, doc[0]
    yield from concordance(db, royal, epsd)


def parallels(db, resources):
    """ETCSRI links a composite to a P number. An exemplar needs its own check."""
    folder = Path(resources)
    for name, digest in {**ARCHIVES, 'ogsl.zip': LEXICAL_ARCHIVES['ogsl.zip']}.items():
        if checksum(folder / name) != digest:
            raise ValueError(f'Royal archive mismatch for {name}')
    signs, _ = sign_index(folder / 'ogsl.zip')
    with (
        OraccArchive(folder / 'etcsri.zip', 'etcsri') as royal,
        OraccArchive(folder / 'epsd2-royal.zip', 'epsd2/royal') as epsd,
    ):
        docs = list(witnesses(db, royal.catalogue, epsd.catalogue))
        for archive in (royal, epsd):
            lexicon = archive.lexicon(key)
            yield from temple_parallel(db, docs, archive, lexicon, signs)
            for sid, q, title, witness in docs:
                if q not in archive.text_ids:
                    continue
                text = archive.text(q)
                anchors = set(context(witness, text)) if title else None
                for link, label, word, a, entry in _words(text, witness, lexicon):
                    if title and ((link.line, link.external) not in anchors or link.start != link.first):
                        continue
                    mentions = db.execute(
                        """
                        SELECT o.id,o.raw,t.owner FROM occurrence o JOIN target t ON t.id=o.target
                        WHERE o.source=? AND o.line=? AND o.start=? AND o.end=?
                          AND t.kind='mention' AND t.search_form IS NOT NULL AND NOT t.marked
                          AND NOT o.marked AND (? IS NULL OR (o.category=? AND o.layer='both'
                            AND o.status='candidate' AND t.location='exact' AND NOT EXISTS
                            (SELECT 1 FROM caution z WHERE z.source=o.source AND z.owner=t.owner)))
                        ORDER BY o.id""",
                        (
                            sid,
                            link.line,
                            link.start,
                            link.end,
                            title,
                            CATEGORY.get(a.pos, 'institution'),
                        ),
                    )
                    for oid, raw, owner in mentions:
                        if not raw or technical(raw) != technical(word.form):
                            continue
                        provenance = None
                        if title:
                            provenance = compact(
                                dict(
                                    kind='exemplar',
                                    source=sid,
                                    owner=owner,
                                    publication=title,
                                    composite=royal.catalogue[q].get('cdli_composite_id'),
                                )
                            )
                        yield RoyalReading(
                            oid,
                            archive.project,
                            q,
                            word.ref,
                            a.cf,
                            a.gw,
                            a.pos,
                            a.epos,
                            word.form,
                            label,
                            a.norm0 or a.raw['f'].get('norm', ''),
                            a.base,
                            a.morph,
                            a.id,
                            link.line,
                            link.start,
                            link.end,
                            entry,
                            provenance,
                        )


def temple_parallel(db, docs, archive, lexicon, signs):
    """Compare the complete seventh line and its following verb. Keep this a candidate."""
    q = 'Q000964'
    text = archive.text(q)
    if not text or len(text.lines) != 8:
        return
    line, next_line = text.lines[6:]
    if line.label != '7' or next_line.label != '8' or len(line.words) != 1:
        return
    if [w.form for w in next_line.words] != ['mu-na-du₃'] or any(
        marked(a.raw) for w in next_line.words for a in w.analyses
    ):
        return
    word = line.words[0]
    if len(word.analyses) != 1 or word.form != 'e₂-šeš-šeš-ŋar-ra-ka-ni':
        return
    a = word.analyses[0]
    hits = lexicon.for_analysis(a)
    if a.pos != 'TN' or a.epos != a.pos or marked(a.raw) or len(hits) != 1 or not hits[0].form_id:
        return
    for sid, composite, title, witness in docs:
        if composite != q or ((sid == 'P432175') != (title is None)):
            continue
        physical = list(lines(witness))
        local = [ln for ln in physical if ln.label]
        if [ln.label for ln in local] != list('12345678') or local[-1].tokens != ('mu-na-du3',):
            continue
        first, last = local[-2:]
        if not all(ln.raw.startswith('#tr.') for ln in physical[first.number : last.number - 1]):
            continue
        if correspondence(signs, '-'.join(first.tokens), word.form) != (('gar', 'jar', 'GAR'),):
            continue
        mentions = db.execute(
            """
            SELECT o.id,t.owner FROM occurrence o JOIN target t ON t.id=o.target
            WHERE o.source=? AND o.method='temple_parallel' AND o.status='candidate' AND o.layer='both'
              AND o.line=? AND o.start=0 AND o.end=2 AND o.raw=? AND NOT o.marked
              AND t.location='exact' AND t.kind='mention' AND t.search_form IS NOT NULL AND NOT t.marked
              AND NOT EXISTS (SELECT 1 FROM caution z WHERE z.source=o.source AND z.owner=t.owner)
              AND EXISTS (SELECT 1 FROM reading r JOIN analysis v ON r.analysis=v.id
                          WHERE r.occurrence=o.id AND r.part=0 AND v.pos='TN' AND v.cf=?)""",
            (sid, first.number, ' '.join(first.tokens), a.cf),
        )
        for oid, owner in mentions:
            note = compact(
                dict(
                    kind='temple_parallel',
                    source=sid,
                    owner=owner,
                    composite='P432175',
                    publication=title or witness.partition('\n')[0].partition('=')[2].strip(),
                    witness='exemplar' if title else 'composite',
                    reconstruction=any(ln.raw.strip() == '# reconstruction' for ln in physical),
                    signs=[['gar', 'ŋar', 'GAR']],
                    local_words=list(first.tokens),
                )
            )
            yield RoyalReading(
                oid,
                archive.project,
                q,
                word.ref,
                a.cf,
                a.gw,
                a.pos,
                a.epos,
                word.form,
                line.label,
                a.norm0 or a.raw['f'].get('norm', ''),
                a.base,
                a.morph,
                a.id,
                first.number,
                0,
                2,
                hits[0].entry_id,
                note,
            )
