"""Preserve MTAAC CoNLL as a separate, opt-in line of evidence.

SEGM and XPOSTAG have their own conventions. They are never substituted
for ePSD2 lemmata, contextual senses or analyses of an accounting concept.
"""
from collections import defaultdict
from pathlib import PurePosixPath
from zipfile import ZipFile

from .align import align
from .oracc import Line, Text, Word
from .resolve import Match, positions

REVISION = '66e0643efd230401210e27db353ebb6d7228b1bb'
URL = f'https://api.github.com/repos/cdli-gh/mtaac_gold_corpus/zipball/{REVISION}'
COLLECTIONS = {'to_dict': 'mtaac_manual', 'external': 'mtaac_projected'}
EMPTY_SEGMENTATIONS = ('', '_', '_[_]', '?')


def load(path):
    texts = {}
    with ZipFile(path) as archive:
        for name in archive.namelist():
            p = PurePosixPath(name)
            if p.suffix != '.conll' or p.parent.name not in COLLECTIONS:
                continue
            if p.stem in texts:
                raise ValueError(f'Duplicate MTAAC source {p.stem}')
            texts[p.stem] = (p, archive.read(name).decode('utf-8'))
    return texts


def edition(source, content):
    """Preserve file order and all columns, even on irregular six- or nine-column rows."""
    header, groups, records = [], {}, {}
    for raw in content.splitlines():
        if raw.startswith('#'):
            header.append(raw)
        elif raw.strip():
            ref, form, segm, xpos, *_ = raw.split('\t')
            if ref in records:
                raise ValueError(f'Duplicate MTAAC word {source} {ref}')
            records[ref] = (raw, form, segm, xpos)
            groups.setdefault(ref.rsplit('.', 1)[0], []).append(Word(ref, form, form, ()))
    if not header or header[0].strip() != '#new_text=' + source:
        raise ValueError(f'Unexpected MTAAC source {source}')
    lines = []
    for label, words in groups.items():
        surface, *rest = label.split('.')
        surface = {'eo': 'env o', 'er': 'env r', 's1': 'seal 1'}.get(surface, surface)
        lines.append(Line(label, ' '.join([surface, *rest]), rest[-1], tuple(words)))
    return Text(source, {}, tuple(lines), ()), '\n'.join(header), records


def attach(db, doc, file):
    """Store the source annotation stream and index only supported groups."""
    path, content = file
    text, header, records = edition(doc.source, content)
    links = {(l.external, j): l for l in align(doc.witness, text)
             for j in range(l.first, l.stop)}
    location = defaultdict(list)
    for i, line in enumerate(text.lines):
        for j, word in enumerate(line.words):
            raw, form, segm, xpos = records[word.ref]
            aid = db.execute("INSERT INTO analysis(source,kind,node) VALUES (?,'mtaac',?)",
                             (doc.source, word.ref)).lastrowid
            link = links.get((i, j))
            coords = (link.basis,link.match,link.line,link.start,link.end,link.marked) if link else (None,)*6
            db.execute("INSERT INTO mtaac VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       (aid, str(path), header, raw, form, segm, xpos, *coords))
            if link and link.match in ('exact','segmented') and segm not in EMPTY_SEGMENTATIONS:
                location[link.line,link.start].append((link, aid, COLLECTIONS[path.parent.name]))
    return location


def matches(location, field, tokens):
    """As with CDL, an accounting selection must cover the entire word group."""
    for i, (line, token, _, _) in enumerate(field.pieces):
        for link, aid, route in location.get((line,token), ()):
            stop = i + link.end - link.start
            whole = (i == 0 and stop == len(field.pieces) and link.stop == link.first + 1)
            expected = tuple((n,j,0,len(tokens[n,j])) for n,j in positions(link))
            if field.pieces[i:stop] == expected:
                yield Match(aid, route, 'whole' if whole else 'part', i, stop, link.marked)
