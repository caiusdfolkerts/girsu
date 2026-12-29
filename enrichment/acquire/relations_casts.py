"""Edition-specific cast groups from CDLN 2015:10 and CDLJ 2008:2 n. 5.

Table 1 is a list of members of each group. Firth distinguishes an original
from casts in some groups only. A group member is not necessarily a cast.
The transcribed identifiers below suffice for offline reproduction. Optional
checks against cached article HTML validate the table and note anchors.
"""
from __future__ import annotations

import gzip
from hashlib import sha256
from html.parser import HTMLParser
import re

from .cdli import artifact
from ..common import compact

FIRTH = 'https://cdli.earth/articles/cdln/2015-10'
HILGERT = 'https://cdli.earth/articles/cdlj/2008-2'
FIRTH_TITLE = 'A note on groups of forged copies of Ur III tablets from Girsu'
HILGERT_TITLE = 'Cuneiform Texts in the Collection of St. Martin Archabbey Beuron'
CHECKSUMS = {
    'cdln-2015-10': 'bd8c834c439ae94b7d809564ffc63bf4a1f92fd75dc89f9f7f0cea3c9d29ac0c',
    'cdlj-2008-2': 'f8935363da11ca6e13349a4e78db1772dc67f04a510db38025e1219c6de9b8e1',
}

# Raw table labels including reference marks. Empty accession fields in the
# printed table remain absent. Keep source order within each group.
TABLE = {
    'P127598': (
        ('BM 088882', '1901-02-09, 0599'), ('BM 093364', '1901-02-09, 0981'),
        ('BM 093490', '1901-02-09, 1107'), ('BM 093494', '1901-02-09, 1111'),
        ('BM 093508', '1901-02-09, 1125'), ('BM 100380', '1905-05-15, 0340'),
        ('Cugnin 20', ''), ('Cugnin 21', ''), ('Cugnin 54', ''), ('SE 004', '')),
    'P374121': (
        ('BM 093297', '1901-02-09, 0914'), ('BM 093368', '1901-02-09, 0985'),
        ('BM 093400', '1901-02-09, 1017'), ('BM 093433', '1901-02-09, 1050'),
        ('BM 093461', '1901-02-09, 1078'), ('BM 093481', '1901-02-09, 1098')),
    'P374322': (
        ('BM 093369', '1901-02-09, 0986'), ('BM 093402', '1901-02-09, 1019'),
        ('BM 093403', '1901-02-09, 1020'), ('BM 093479', '1901-02-09, 1096'),
        ('BM 093484', '1901-02-09, 1101'), ('BM 093488', '1901-02-09, 1105'),
        ('BM 093496', '1901-02-09, 1113'), ('BM 093498', '1901-02-09, 1115'),
        ('A 00930', ''), ('JRL 0030', ''), ('Cugnin 22', ''),
        ('UM 29-15-952', ''), ('UM 29-15-955', '')),
    'P374133': (
        ('BM 088860', '1901-02-09, 0577'), ('BM 088909', '1901-02-09, 0626'),
        ('BM 088928', '1901-02-09, 0645'), ('BM 093424', '1901-02-09, 1041'),
        ('BM 093437', '1901-02-09, 1054'), ('BM 093487', '1901-02-09, 1104'),
        ('BM 093500', '1901-02-09, 1117')),
    'P374120': (
        ('BM 093287', '1901-02-09, 0904'), ('UM 29-15-958', ''), ('UM 29-15-962', '')),
    'P127601': (('Cugnin 24', ''), ('Cugnin 26', '')),
    'P121373': (
        ('BM 088678', '1901-02-09, 0395'), ('BM 088742', '1901-02-09, 0459'),
        ('UM 29-15-951', ''), ('UM 29-15-953', ''), ('UM 29-15-959', ''),
        ('Cugnin 18', ''), ('Cugnin 19', ''), ('Erm 04119', ''), ('WML 34.42(v)', '')),
    'P127604': (
        ('Cugnin 42 (copy)', ''), ('Cugnin 43 (copy)', ''), ('Cugnin 44 (copy)', ''),
        ('Cugnin 45 (copy)', ''), ('EBKT cast P382215(vi)', '')),
    'P121375': (('UM 29-15-954 (NATN 677)', ''), ('NATN 682(vii)', '')),
}
NOTES = {'P127598': 'i', 'P374322': 'ii', 'P127601': 'iii', 'P121373': 'iv'}
ROLES = {
    'Cugnin 20': ('copy', 'i'), 'Cugnin 21': ('original', 'i'), 'Cugnin 54': ('copy', 'i'),
    'Cugnin 24': ('copy', 'iii'), 'Cugnin 26': ('original', 'iii'),
    'UM 29-15-953': ('possible_original', 'iv'),
}


class Article(HTMLParser):
    def __init__(self):
        super().__init__()
        self.lines, self.words, self.cells = [], [], None
        self.cell = None

    def handle_starttag(self, tag, attrs):
        if tag == 'tr':
            self.cells = []
        if tag in ('td','th'):
            self.cell = []

    def handle_data(self, data):
        self.words.append(data)
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag == 'table':
            self.lines.append([])
        if tag in ('td','th') and self.cells is not None:
            self.cells.append(' '.join(''.join(self.cell or []).split()))
            self.cell = None
        if tag == 'tr' and self.cells:
            self.lines.append(self.cells)
            self.cells = None


def verify_articles(cache):
    for name, digest in CHECKSUMS.items():
        raw = gzip.decompress((cache / (name+'.gz')).read_bytes())
        if sha256(raw).hexdigest() != digest:
            raise ValueError(f'Updated article HTML for {name} requires review')
        parser = Article()
        parser.feed(raw.decode())
        parser.close()
        text = ' '.join(''.join(parser.words).split())
        expected = FIRTH_TITLE if name == 'cdln-2015-10' else HILGERT_TITLE
        if not text.startswith(expected + ' - Cuneiform Digital Library Initiative'):
            raise ValueError(f'Check article title for {name}')
        if name == 'cdln-2015-10':
            rows = {}
            pid = None
            for line in parser.lines:
                if not line and pid:
                    break
                if len(line) != 3:
                    continue
                head, label, reg = line
                if head.startswith('P'):
                    pid = head[:7]
                    if pid in rows or head != pid+('('+NOTES[pid]+')' if pid in NOTES else ''):
                        raise ValueError(f'Unexpected group or note at {head}')
                    rows[pid] = []
                if pid and label:
                    rows[pid].append((label, reg))
            if {k:tuple(v) for k,v in rows.items()} != TABLE:
                raise ValueError('Transcription differs from CDLN 2015:10 Table 1')
            if not all(s in text for s in ('BM 88972', 'UM 29-15-984', 'P121380', 'MVN 1, 164')):
                raise ValueError('Check Firth notes ii, v and vii')
        elif 'identical to or a clay cast of RA 10, 65, 42-45' not in text or b'href="/P127604"' not in raw:
            raise ValueError('Check Hilgert note 5')


def common(url, pub_id, title, author, year, locator):
    return dict(key=pub_id, title=title, authors=author, year=year, url=url, type='study',
                reference=locator, status='asserted')


def member(label, accession, ordinal):
    """Report roles only when the table or a specific note supplies them."""
    target = re.sub(r'\((v|vi|vii)\)$| \((copy|NATN 677)\)$', '', label)
    scheme, role, note = 'inventory', None, None
    status, url = 'asserted', None
    if target in ROLES:
        role, note = ROLES[target]
    if '(copy)' in label:
        role = 'copy'
    if '(v)' in label:
        note = 'v'
    if '(vi)' in label:
        # Firth cites this number. Hilgert gives no such P number and
        # explicitly leaves open whether the Beuron tablet is a cast.
        scheme, target = 'cdli', 'P382215'
        role, note, status = 'cast', 'vi', 'unresolved'
        url = artifact(target)
    if '(vii)' in label:
        scheme, note = 'edition', 'vii'
    return compact(dict(
        kind='cast_group_member', target_scheme=scheme, target=target, status=status,
        identity_merge=False, url=url, ordinal=ordinal, accession_no=accession,
        evidence=label, role=role, role_status='candidate' if role == 'possible_original' else None,
        role_attribution='Legrain via Firth' if note in ('i', 'iii') else None,
        reference='Table 1'+(', n. '+note if note else '')))


def firth(cat):
    for pid, members in sorted(TABLE.items()):
        if pid not in cat.by_id:
            continue
        inventory = cat.lookup(pid, 'museum_no')
        components = {re.sub(r' \(casts?\)$', '', x.strip()) for x in inventory.split('&')}
        parts = [member(label, accession, i) for i, (label, accession) in enumerate(members, 1)]
        issues = []
        locator = 'Table 1, '+pid
        pub = common(FIRTH, 'cdln:2015:10', FIRTH_TITLE, 'Richard Firth', '2015', locator)
        pub['designation'] = 'CDLN 2015/010'
        title_field = next((f for f in cat.by_id[pid] if f.publication_id == 1653404
                            and f.name == 'publications.publication.title'), None)
        if title_field and title_field.value != FIRTH_TITLE:
            issues.append(dict(kind='cdln_title_disagreement',
                detail='The CDLI publication record for this issue gives a different title from the article.',
                key='cdli:1653404', article_title=FIRTH_TITLE, **title_field.cite()))
        if pid == 'P121373':
            issues.append(dict(kind='cast_group_list_difference',
                detail='BM 088807 appears in the current inventory, outside the nine entries in this table.'))
            parts.append(dict(kind='former_designation', target_scheme='edition', target='Schollmeyer 217',
                              reference='Table 1, n. v', designation='MVN 1, 164', evidence='WML 34.42',
                              identity_merge=False, status='asserted'))
        elif pid == 'P374322':
            issues.append(dict(kind='cast_group_list_difference',
                detail='The table names Cugnin 22. The current museum field ends with an ampersand.'))
            parts.append(dict(kind='possible_cast_group_member', target='P413845', target_scheme='cdli',
                              url=artifact('P413845'), reference='Table 1, n. ii', identity_merge=False,
                              evidence='BM 88972', accession_no='1901-02-09, 0689', designation='PPAC 5, 1398',
                              status='candidate', qualification='Reported numeral 6 differs from 8.'))
        elif pid == 'P127604':
            issues.append(dict(kind='historical_cast_number',
                detail='Firth cites P382215. The current group lists EBKT x and Hilgert leaves the identification open.'))
        elif pid == 'P121375':
            issues.append(dict(kind='disputed_cast_inventory',
                detail='Owen and Gerardi associate NATN 682 with UM 29-15-984. Firth reports a different tablet at this number.'))
            parts.append(dict(kind='disputed_inventory_reference', target='P121380', target_scheme='cdli',
                              evidence='UM 29-15-984', reference='Table 1, n. vii', url=artifact('P121380'),
                              identity_merge=False, status='unresolved', designation='NATN 682'))
        # A check of all straightforward literal bindings. Special references
        # and documented numbering differences are preserved separately.
        for item in parts[:len(members)]:
            if item['target_scheme'] != 'inventory' or item['target'] == 'Cugnin 22':
                continue
            raw = item['target']
            expected = re.sub(r'^Cugnin (\d\d)$', r'Cugnin 0\1', raw)
            if raw == 'A 00930':
                expected = 'OIM A00930'
            if expected not in components:
                raise ValueError(f'Changed identifier in {pid}: {expected}')
            item['cdli_inventory_component'] = expected
        yield compact(dict(
            source='relations_firth', source_id=pid, url=FIRTH, publications=[pub],
            basis='P number in Table 1 and matching named inventory components', status='asserted',
            details=dict(reference=locator, scope='historical', source_catalogue='May 2015',
                         accessed='2026-12-26', table_entries=len(members), rights='CC BY 4.0, text and table'),
            relations=parts, issues=issues))


def studies(cat, cache=None):
    if cache:
        verify_articles(cache)
    yield 'relations_firth', firth(cat)
    if 'P127604' not in cat.by_id:
        return
    ref = 'n. 5, RA 10, 65, 42-45'
    pub = common(HILGERT, 'cdli:155492', HILGERT_TITLE, 'Markus Hilgert', '2008', ref)
    pub['designation'] = 'CDLJ 2008/002'
    row = dict(source='relations_hilgert', source_id='P127604', url=HILGERT+'#fnn5',
               status='asserted', basis='Edition numbers and explicit P link in note 5',
               publications=[pub], details=dict(reference=ref, accessed='2026-12-26',
                                               rights='CC BY 4.0, article text'),
               relations=[dict(kind='possible_cast', target_scheme='collection_reference',
                               target='St. Martin Archabbey Beuron, tablet in note 5',
                               status='candidate', identity_merge=False, reference=ref,
                               evidence='RA 10, 65, 42-45', alternatives=['same_tablet', 'clay_cast'])])
    yield 'relations_hilgert', [row]
