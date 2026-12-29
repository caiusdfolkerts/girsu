"""Read the public AST PDFs with Poppler, retaining an index of catalogue facts.

Edition headings are reconciled one for one with the document annotations.
A glossary reference is a page containing an annotation to this exact record.
Nothing follows the URLs embedded in a PDF.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
import re
import subprocess
import sys
import unicodedata

from ..common import compact, gaps_only, read, sha, write

BASE = 'https://mcdci.pages.uni-marburg.de/dnms-data/ast/'
PROJECT = 'https://dnms.org/ast.html'
RIGHTS = 'CC BY-NC 4.0'
EDITION_DATES = {'cdli': '2014-05-30', 'bdtns': '2015-04-08'}
SOURCE_DATES = {'cdli': '2011-08-05', 'bdtns': '2014-12'}
SOURCE_NAMES = {'cdli': 'Cuneiform Digital Library Initiative', 'bdtns': 'Database of Neo-Sumerian Texts'}


@dataclass(frozen=True)
class File:
    digest: str
    pages: int
    references: int


# Numbers refer to physical PDF pages, including the cover.
FILES = {
    'cdli': (
        File('6e2a3bcb01d29a2556ad15b4e5016ba0e5f42fb70a8b1bee1b79283bdeaf19be', 25661, 58801),
        File('2f4e668a9c5e17c66a957378b7428607e75a84f6de1e2c86f119c610b91a01b9', 7081, 164467),
        File('f32ab7f381f97470059a1ea6ba46f7fe1da2fe11cf18fc4cb5392d2b8724cc56', 8364, 196419),
        File('b15d8190b02988a4e6a0c3e2d77590bcfd5133f74551ee1de66602f2ba7d6244', 6055, 142152),
        File('2aa3bd8d22c570f9eb07a0421f34d7f5fb73c440f36583fd3f069bdc57de388e', 5406, 126477),
    ),
    'bdtns': (
        File('480114d3f9571f21ee01ecca2b5823cc332820e938d7526a5c3ec18fea0852d6', 27119, 62682),
        File('e4761358cbbab3275cea17d89d0ed0dab328e3df990a4787b9db9a17f21a693d', 8212, 185128),
        File('d426884bb2b99fd0760a26cdcf9e067a63511d1c9bb166df44fca4f208d854f0', 9702, 220136),
        File('4f29fa29b1b5201dc597d0f14000c3f58d97e323bbb9c31df6f9728feb710ea7', 7957, 180958),
        File('4062fb89961d9376b6ebd404516e91af2729d7abb0d60f960981349291be41ca', 10858, 244798),
    ),
}
PREFIXES = {'cdli': 'http://cdli.ucla.edu/', 'bdtns': 'http://bdtns.filol.csic.es/'}
IDENTIFIERS = {'cdli': re.compile(r'P[0-9]{6}'), 'bdtns': re.compile(r'[0-9]{6}')}
CDLI_HEADER = re.compile(r'^(.+?) *= *(P[0-9]{6})$')
BDTNS_HEADER = re.compile(r'^BDTNS No\.: *(\d{6})$')
CDLI_LINE = re.compile(r"^(?:[IVX]+ +)?(\d+[a-z'′]*|x) +\S+")
BDTNS_LINE = re.compile(r"^((?:[a-z]{1,3}\. *)*)(?:[ivxIVX]+ +)?(\d+[a-z'′]*|x) +\S+")
PID = re.compile(r'\bP[0-9]{6}\b')
QID = re.compile(r'\bQ[0-9]{6}\b')
PAYLOAD = re.compile(r'\b(?:removed|illegible|uninscribed|unreadable|unopened|unpublished|'
                     r'unavailable|missing|broken|unwritten|blank|lost|reconstruction|too damaged|destroyed)\b', re.I)


def filename(group, volume=0):
    stem = f'glossar{volume}' if volume else 'transliterationen'
    return stem + ('-2' if group == 'bdtns' else '') + '.pdf'


def url(group, volume=0, page=None):
    value = BASE + filename(group, volume)
    return value + (f'#page={page}' if page else '')


def poppler(*args):
    with subprocess.Popen(args, stdout=subprocess.PIPE) as proc:
        for line in proc.stdout:
            yield line.decode('utf-8')
        if proc.wait():
            raise ValueError(f'Poppler failed for {args}')


def annotations(group, volume, path):
    """Only links in the publisher's record namespace, without dereferencing."""
    spec = FILES[group][volume]
    prefix = PREFIXES[group]
    count = 0
    for line in poppler('pdfinfo', '-url', str(path)):
        if not line.strip() or line.startswith('Page '):
            continue
        p, kind, value = line.split(maxsplit=2)
        value = value.strip()
        page = int(p)
        if page == 1 or (page == 2 and volume == 0):  # licence and edition note
            continue
        if (group, volume, page, value) == ('cdli', 4, 5337, 'http://cdli.ucla.edu/inbun 2'):
            continue  # malformed source annotation, no P number
        ident = value.removeprefix(prefix)
        if (not value.startswith(prefix) or kind != 'Annotation' or
                not IDENTIFIERS[group].fullmatch(ident) or page > spec.pages):
            raise ValueError(f'Unexpected annotation in {path.name} on PDF page {page}')
        count += 1
        yield ident, page
    if count != spec.references:
        raise ValueError(f'Expected {spec.references} valid annotations in {path.name}, got {count}')


def lines(group, path):
    page = 1
    for raw in poppler('pdftotext', '-layout', str(path), '-'):
        if raw.startswith('\f'):
            page += 1
            continue  # running head, or end of file
        if page < 3:
            continue
        value = unicodedata.normalize('NFC', ' '.join(raw.split()))
        if value:
            yield page, value
    if page != FILES[group][0].pages + 1:
        raise ValueError(f'Recheck page breaks in {path}')


def headings(group, stream):
    """Buffer one line for the BDTNS siglum immediately before its number."""
    current, body, previous = None, [], None
    for page, value in stream:
        m = (CDLI_HEADER if group == 'cdli' else BDTNS_HEADER).fullmatch(value)
        if m:
            if group == 'cdli':
                label, ident = m.groups()
            else:
                if not previous or previous[0] != page:
                    raise ValueError(f'Missing siglum at BDTNS {m[1]}')
                label, ident = previous[1], m[1]
                previous = None
            if current:
                if previous:
                    body.append(previous)
                yield current, body
            current = dict(id=ident, page=page, name=label)
            body, previous = [], None
        else:
            if previous:
                body.append(previous)
            previous = (page, value)
    if current:
        if previous:
            body.append(previous)
        yield current, body


def citation_list(body):
    """Recognize the marked bibliography before a BDTNS text.

    The separating glyph in this font is extracted by Poppler as "k".
    Capture continuations at explicit wraps only, keeping page references.
    An unmarked transcription line never starts a new citation list.
    """
    idx = set()
    parts = []
    for i, (page, value) in enumerate(body):
        if value.startswith(('Date:', 'Provenance:')):
            continue
        if not parts:
            if not value.startswith('k '):
                break
        else:
            if re.match(r'^(?:[a-z]{1,3}\.|x) ', value):
                break
            prev = parts[-1]
            if not (value.startswith('k ') or ' k ' in value or prev.endswith(
                    (' k', ' =', ',', ' no.', ' n.', ' p.', ' pp.', ' pl.', ' CDLI', ' BM'))
                    or prev.count('(') > prev.count(')')):
                break
        # In a small number of records Poppler emits an unnumbered
        # reading on the same row as the final bibliography marker.
        parts.append(value.partition(' x ')[0])
        idx.add(i)
    if not parts:
        return [], set()
    raw = ' '.join(parts)[2:]
    return [s.strip() for s in raw.split(' k ') if s.strip()], idx


# Public edition entries in which the final bibliographic label wraps
# without a marker. Require both the ID and the exact boundary. In other
# records a numeric line can already be the beginning of a tablet reading.
CONTINUATIONS = {
    '018375': ('Studies', 'Sigrist 130'),
    '022692': ('Care of', 'the Elderly, p. 33'),
    '034930': ('Manual', 'Labor, p. 632, T. 3.C.3.1.2.1c'),
    '045751': ('NABU', '1998:060'),
    '041777': ('Kultische', 'Kalender T6'),
    '000150': ('Manual Labor, p. 511, T.', '3.B.1.4d'),
    '047568': ('Priests and', 'Officials 070 no. 5'),
    '059350': ('Dispute', 'Resolution, p. 133'),
    '001911': ('Ley más', 'antigua 160 no 48'),
    '002007': ('CDOG', '4, p. 141'),
    '002759': ('From the 21st', 'Century BC, p. 272'),
    '017674': ('Dispute', 'Resolution, p. 51'),
    '002990': ('BagM 28 143 n. 272;', '158 n. 363'),
    '035282': ('Manual Labor, p. 629, T.', '3.C.3.1.2.1b'),
    '062967': ('BM IV, p. 23 BM 012411', '(unpubl.)'),
    '001481': ('From the 21st', 'Century BC, p. 411 T19'),
    '001523': ('AuOr 31', '165'),
    '001524': ('AuOr 31', '162'),
    '000856': ('From', 'the 21st Century BC, p. 354'),
    '000350': ('Manual Labor, p. 627, T.', '3.C.3.1.2.1a'),
    '000491': ('Manual Labor, p. 669, T.', '3.C.3.3.1a'),
    '000501': ('Manual Labor, p. 618, T.', '3.C.3.1.1.2a'),
    '000509': ('Manual Labor, p. 557, T.', '3.B.4.2b'),
    '000596': ('OrAnt 07 176', '17'),
}


def historical_notes(entry, aliases, bib_lines, body):
    """Verify specific continuation lines, and the two fragment labels in 000930."""
    ident = entry['id']
    if ident in CONTINUATIONS:
        prev, following = CONTINUATIONS[ident]
        i = max(bib_lines, default=-1)+1
        if not aliases or aliases[-1] != prev or i >= len(body) or body[i][1] != following:
            raise ValueError(f'Check wrapped final bibliography at {ident}')
        aliases[-1] += ' '+following
        bib_lines.add(i)
    if ident == '000930':
        names = [s for page, s in body if s.startswith('Fragment ')]
        if names != ['Fragment B', 'Fragment F'] or any(page != 7874 for page, line in body
                                                    if line.startswith(('Fragment ', 'Other fragments'))):
            raise ValueError('Check HLC 54 fragment labels at 000930')
        prose = ' '.join(s for _, s in body)
        if len(re.findall(r'Other fragments published in HLC 1 054 \(pl\. 024\) were joined '
                          r'to HLC 2 072 \(pl\. 081\): see BDTNS 000948', prose)) != 2:
            raise ValueError('Check the repeated HLC 54 join notice at 000930')
        entry['fragment_labels'] = names
        entry['join_notice'] = '000948'


def parse(group, record, body):
    """Separate numbered, unnumbered and seal readings from catalogue notices."""
    entry = dict(record)
    pattern = CDLI_LINE if group == 'cdli' else BDTNS_LINE
    markers, qids, names, kinds = set(), set(), [], set()
    in_seal, only_gaps, surfaces = False, True, set()
    aliases, bib_lines = citation_list(body) if group == 'bdtns' else ([], set())
    if group == 'bdtns':
        historical_notes(entry, aliases, bib_lines, body)
    end = entry['page']
    for i, (page, value) in enumerate(body):
        if value.startswith(('Provenience:', 'Provenance:', 'Date:')):
            tag, suffix = value.split(':', 1)
            key = 'date' if tag == 'Date' else 'provenience'
            if key in entry:
                raise ValueError(f'Duplicate {tag} on {entry["id"]}')
            entry[key] = suffix.strip()
            continue
        end = page
        if i not in bib_lines:
            if group == 'cdli':
                if re.fullmatch(r'seal [1-9]\d*', value):
                    in_seal = True
                elif re.fullmatch(r'(?:obv\.|rev\.|(?:left|right|upper|lower) edge|envelope|tablet)', value):
                    in_seal = False
            if m := pattern.match(value):
                surfaces.add(in_seal if group == 'cdli' else 's.' in m[1].split())
                if not gaps_only(value[m.end(m.lastindex):]):
                    only_gaps = False
                if group == 'bdtns' and 's.' in m[1].split():
                    kinds.add('s.')
                elif m.groups()[-1] == 'x':
                    kinds.add('x')
                else:
                    kinds.add('numbered')
            if 'Q' in value:
                qids.update(QID.findall(value))
            markers.update(m.casefold() for m in PAYLOAD.findall(value))
        if 'P' in value and PID.search(value):
            if group == 'cdli':
                names.append((page, value))
            elif 'CDLI' in value or i in bib_lines:
                names.extend((page, pid) for pid in PID.findall(value))
    if group == 'bdtns' and entry['name'].startswith('CDLI '):
        names.extend((entry['page'], pid) for pid in PID.findall(entry['name']))
    if group == 'cdli':
        if surfaces == {True}:
            entry['seal_lines_only'] = True
        # These headings in the checked PDF do not track the end of the legend.
        if (entry['id'], entry['page']) == ('P110868', 8379) and surfaces == {True, False}:
            entry['reading_note'] = 'The reverse continues the second legend before seal 3.'
        if entry['id'] in ('P128381', 'P128382') and entry['page'] == 18407 and surfaces == {False}:
            entry['reading_note'] = 'The three lines marked obv. give a seal legend.'
    if only_gaps and surfaces == {True}:
        entry['seal_placeholders'] = True
    entry.update(compact(dict(end=end if end != record['page'] else None, flags=sorted(markers),
                              q=sorted(qids), references=names, aliases=aliases, readings=sorted(kinds))))
    return entry


def edition(group, path):
    urls = dict(annotations(group, 0, path))
    if len(urls) != FILES[group][0].references:
        raise ValueError(f'Repeated key in {path.name}')
    for record, body in headings(group, lines(group, path)):
        if urls.pop(record['id'], None) != record['page']:
            raise ValueError(f'Heading and link differ at {record["id"]}')
        yield parse(group, record, body)
    if urls:
        raise ValueError(f'Unmatched edition links in {path.name}')


def glossary(group, volume, path):
    pages = defaultdict(list)
    for ident, page in annotations(group, volume, path):
        if not pages[ident] or pages[ident][-1] != page:
            pages[ident].append(page)
    for ident, refs in sorted(pages.items()):
        yield dict(id=ident, pages=refs)


def local(path):
    """macOS file-provider stubs exist but can block an offline replay."""
    return path.is_file() and not (sys.platform == "darwin" and path.stat().st_flags & 0x40000000)


def index(cache, group, volume, refresh=False):
    """Keep local intermediate indexes so an interrupted run can resume."""
    filename_pdf = filename(group, volume)
    path, spec = cache/filename_pdf, FILES[group][volume]
    if sha(path) != spec.digest:
        raise ValueError(f'Unexpected PDF version for {filename_pdf}')
    version = 'v1' if volume else ('v5' if group == 'bdtns' else 'v4')
    index_file = cache/(filename_pdf+'.'+version+'.jsonl.gz')
    checksum = cache/(index_file.name+'.sha256')
    if refresh or not local(checksum) or not local(index_file) or sha(index_file) != checksum.read_text().strip():
        records = glossary(group, volume, path) if volume else edition(group, path)
        n = write(index_file, records)
        temporary = checksum.with_suffix('.sha256.part')
        temporary.write_text(sha(index_file)+'\n')
        temporary.replace(checksum)
        print(f'{filename_pdf} {n:,} unique identifiers', flush=True)
    return index_file


REVIEWED = {
    'cdli': {'P102671': (17, 18), 'P333949': (17, 18), 'P110019': (6, 6), 'P110250': (22, 0)},
    'bdtns': {'038821': (17, 18), '001017': (6, 6), '001247': (19, 3)},
}


def page_run(path, start, end):
    """Keep the original PDF page numbers when extracting individual entries."""
    page = start
    for raw in poppler('pdftotext', '-layout', '-f', str(start), '-l', str(end), str(path), '-'):
        if raw.startswith('\f'):
            page += 1
            continue
        line = unicodedata.normalize('NFC', ' '.join(raw.split()))
        if line:
            yield page, line


def compare_entries(path, group, entries):
    """Check selected published numbering and one reported text parallel.

    Compare only the two preselected P labels in the Marburg CDLI volume.
    No search or assignment by shared words. The strings remain transient.
    """
    comparisons = {}
    for ident, (front, back) in REVIEWED[group].items():
        item = entries[ident]
        stream = page_run(path, item['page'], item.get('end', item['page']))
        [(head, body)] = [(h, b) for h, b in headings(group, stream) if h['id'] == ident]
        if head['name'] != item['name']:
            raise ValueError(f'Check individual heading at {ident}')
        numbers = []
        readings = []
        face = None
        for _, line in body:
            if group == 'bdtns':
                if m := re.fullmatch(r'([or])\. (\d+) (.+)', line):
                    numbers.append((m[1], int(m[2])))
            elif line in ('obv.', 'rev.'):
                face = line[0]
            elif m := re.fullmatch(r'(\d+) (.+)', line):
                n = int(m[1])
                # The last three labels on CDLI PDF p. 7888 are 20′, 21′, 22′.
                # The raised prime appears as a final zero in this text layer.
                if ident == 'P110250' and n in (200, 210, 220):
                    n //= 10
                numbers.append((face, n))
                readings.append(m[2])
            elif ident in ('P102671', 'P333949') and face:
                raise ValueError(f'Check continuation or other label at {ident}')
        if numbers != [('o', n+1) for n in range(front)]+[('r', n+1) for n in range(back)]:
            raise ValueError(f'Check line labels at {ident}: {numbers}')
        item['line_observation'] = compact(dict(
            numbered_lines=len(numbers), obverse=front if back else None, reverse=back or None,
            note='Continuous numbering, 1–19 and 20′–22′ after a break. No separate reverse label.'
                 if ident == 'P110250' else None))
        if ident in ('P102671', 'P333949'):
            comparisons[ident] = readings
    if group == 'cdli':
        pairs = zip(comparisons['P102671'], comparisons['P333949'], strict=True)
        if [n for n, (a, b) in enumerate(pairs, 1) if a != b] != [19]:
            raise ValueError('Recheck the two historical readings on reverse 2')
        for ident, other in [('P102671', 'P333949'), ('P333949', 'P102671')]:
            entries[ident]['parallel'] = other


def extract(cache, group, refresh=False):
    paths = [index(cache, group, v, refresh) for v in range(5)]
    entries = {item['id']:item for item in read(paths[0])}
    if len(entries) != FILES[group][0].references:
        raise ValueError('Missing edition identifiers')
    compare_entries(cache/filename(group), group, entries)
    for vol, path in enumerate(paths[1:], 1):
        for row in read(path):
            entries[row['id']].setdefault('glossary', {})[vol] = row['pages']
    return entries
