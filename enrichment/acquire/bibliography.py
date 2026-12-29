"""Reconcile reviewed publication identifiers with BDTNS B numbers."""
from __future__ import annotations

import argparse
from collections import defaultdict
import datetime
from email.utils import parsedate_to_datetime
import gzip
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import time
import urllib.parse

from enrichment.common import ROOT, compact, encode, read, write
from . import imprints
from .bibliography_collect import (
    BASE, YEAR, api_get, api_session, citations, crossref, extract, previous,
)

NABU = 'https://sepoa.fr/wp/wp-content/themes/storefront-child-nabu/scripts/nabu/nabu.txt'
NABU_INDEX = 'https://sepoa.fr/nabu/nabu-index/'
DATACITE = 'https://api.datacite.org/dois/'
MEDRA = 'https://data.medra.org/'
RICAS = 'https://ricas.ioc.u-tokyo.ac.jp/eng/asj/collect/category/{}.html'
# Bibliographic locators use the source's page numbers. Add an offset only for
# a printed page that differs from its PDF page.
INDEXES = {
    'wasit2020': ('https://eduj.uowasit.edu.iq/index.php/eduj/en/article/download/1237/992/2082',
                  513, 530, -512),
    'agv2015': ('https://journal.fi/store/article/viewFile/48556/16181', 24, 47, -21),
    'pratt1918': ('https://archive.org/details/assyriababylonia00newy', 3, 143, None),
    'stepien2006': ('https://www.wuw.pl/data/include/cms/bibliografia/ensi.pdf', 1, 32, 0),
    # The Sapienza offprint concatenates two non-contiguous sections. Cite
    # the printed page in the locator, without guessing a PDF offset.
    'pomponio2023': ('https://iris.uniroma1.it/retrieve/69fe04f8-698e-488b-b2c4-17cd1601c45b/'
                     'Verderame_Storia-degli-studi_2023.pdf', 395, 475, None),
}
WAETZOLDT = 'https://www.ori.uni-heidelberg.de/assyriologie/mitarbeiter/waetzoldt.html'
ELTE = 'https://hebraisztika.hu/site/searchresult?callnumber=29.'
BDTNS = 'https://bdtns.cesga.es/resultado_bibliografia_img.php?id_bdts='
SCOPES = ('work', 'host', 'set', 'part', 'journal')
SOURCE_FILE = ROOT / 'inputs/bibliography.jsonl.gz'
HANDLE_FILE = ROOT / 'inputs/bibliography_doi.json'
LINK_FILE = ROOT / 'inputs/bibliography_links.json'
HANDLE_API = 'https://doi.org/api/handles/'
DOI_PATTERN = re.compile(r'10\.\d{4,9}/[^\s]+')
PPN = re.compile(r'\d{8,9}[0-9X]')
LINKS = {
    'k10plus': 'https://opac.k10plus.de/DB=2.299/PPNSET?PPN=',
    'bnf': 'https://catalogue.bnf.fr/ark:/12148/',
    'cdli_article': 'https://cdli.earth/articles/',
    'openalex': 'https://openalex.org/',
    'doi': 'https://doi.org/',
    'oclc': 'https://search.worldcat.org/oclc/',
    'nnt': 'https://theses.fr/',
    'issn': 'https://portal.issn.org/resource/ISSN/',
}
# Keep only the selected public landing links. Exclude institutional proxy,
# commercial aggregator, thumbnail and table-of-contents links.
LANDING = {
    'archiv.ub.uni-heidelberg.de': 'repository',
    'bibpurl.oclc.org': 'digital_library',
    'brill.com': 'publisher_record',
    'cdli.earth': 'article_pdf',
    'commons.ptsem.edu': 'digital_library',
    'commons.library.stonybrook.edu': 'repository',
    'ci.nii.ac.jp': 'library_catalogue',
    'dergipark.org.tr': 'publisher_record',
    'dialnet.unirioja.es': 'bibliography',
    'digi.ub.uni-heidelberg.de': 'publication_scan',
    'digital.csic.es': 'repository',
    'directory.doabooks.org': 'bibliography',
    'discovery.ucl.ac.uk': 'repository',
    'edoc.mpg.de': 'repository',
    'edizionicafoscari.unive.it': 'publisher_record',
    'epub.ub.uni-muenchen.de': 'repository',
    'freidok.uni-freiburg.de': 'repository',
    'hdl.handle.net': 'repository',
    'id.nii.ac.jp': 'repository',
    'iiif.ub.uni-leipzig.de': 'iiif_manifest',
    'isac.uchicago.edu': 'publisher_record',
    'ixtheo.de': 'bibliography',
    'journal.fi': 'publisher_record',
    'journals.openedition.org': 'article_pdf',
    'library.oapen.org': 'repository',
    'mdz-nbn-resolving.de': 'digital_library',
    'nbn-resolving.de': 'repository',
    'nrs.harvard.edu': 'repository',
    'oi.uchicago.edu': 'book_pdf',
    'publikationen.badw.de': 'book_pdf',
    'relbib.de': 'bibliography',
    'repository.upenn.edu': 'repository',
    'researchportal.helsinki.fi': 'repository',
    'researchprofiles.ku.dk': 'repository',
    'sepoa.fr': 'issue_pdf',
    'shs.cairn.info': 'publisher_record',
    'theses.hal.science': 'repository',
    'urn.kb.se': 'repository',
    'www.degruyterbrill.com': 'publisher_record',
    'www.e-periodica.ch': 'digital_library',
    'www.inlibra.com': 'publisher_record',
    'www.jstor.org': 'publisher_record',
    'www.rg.mpg.de': 'publisher_record',
    'www.ub.edu': 'article_pdf',
    'www.zora.uzh.ch': 'repository',
    'zbmath.org': 'bibliography',
    'zenodo.org': 'repository',
}
CHAPTERS = ('book-chapter', 'book-section', 'book-part', 'reference-entry', 'proceedings-article')
DATACITE_IDS = ('10.5281/', '10.5282/', '10.5167/', '10.5169/', '10.11588/', '10.15496/',
                '10.25358/openscience-')
# Older Peeters DOIs with the same prefix can still be in Crossref.
MEDRA_IDS = {'10.1400/118344', '10.1400/277783', '10.1400/291710',
             '10.48235/1160', '10.48235/1171', '10.48235/1172',
             '10.2143/bior.70.5.3013234', '10.2143/bior.75.3.3285888'}
DOI_REGISTRIES = ('crossref', 'datacite', 'medra')
CDLI_ARTICLE = re.compile(r'(cdl[bjn])/(\d{4})-([1-9]\d*)')
CDLI_JOURNALS = dict(cdlb='Bulletin', cdlj='Journal', cdln='Notes')
RICAS_ID = re.compile(r'((?:w|all)_asia1_[12])/([1-9]\d*)')
# Local locators in a published bibliography. A first page disambiguates
# multiple articles by one author in the same year.
INDEX_ID = re.compile(r'(' + '|'.join(INDEXES) + r')/([1-9]\d{0,2})/([^\W\d_]+(?:-[^\W\d_]+)*)-(\d{4})[a-z]?(?:-(\d+))?')
AUTHOR_ID = re.compile(r'waetzoldt/(I|II|IV)/([1-9]\d?)')
LIBRARY_ID = re.compile(r'elte/(29\.[A-Za-z]+\.\d+\.)/(\d{4})')
REFERENCE_ID = re.compile(r'crossref/(10\.\d{4,9}/[^#\s]+)#([\w.-]+)')
MANUAL = ('publication_page', 'index_locator', 'author_locator', 'library_locator', 'reference_locator')

# These are positive ISBN fields in a catalogue record for a *set*. Only
# the expressly numbered parts in UNIMARC 010$b can identify a cited volume.
# A missing B number denotes an out-of-scope volume or a disputed ISBN.
VOLUME_ISBNS = {
    'cb36677951r': {'0943872251': 'B000623', '0943872324': 'B000674'},
    'cb41140075h': {'8400084276': 'B000966'},
    'cb422968687': {
        '9788400088620': 'B005756', '840008862X': 'B005756',
        '9788400088637': 'B005757', '8400088638': 'B005757',
    },
    'cb47325184q': {'9783935012560': None, '9789935012517': None, '9783935012584': 'B007484'},
}
OMISSIONS = {
    'invalid_isbn': 'A reported ISBN fails its syntax or checksum test.',
    'reused_isbn': 'The catalogue reuses this ISBN for different Nisaba volumes.',
    'unclear_isbn_scope': 'The record does not say which Pushkin Museum volume the ISBN identifies.',
    'shared_oclc': 'The catalogue reports one OCLC number for both parts of the Yale collection.',
}


def mod11(code):
    total = sum((len(code) - i) * (10 if c == 'X' else int(c)) for i, c in enumerate(code))
    return total % 11 == 0


def isbn(value):
    """Return a normalized, checksum-valid ISBN from a positive identifier field."""
    code = re.sub(r'[\s-]', '', value).upper()
    if re.fullmatch(r'\d{9}[0-9X]', code):
        return code if mod11(code) else None
    if re.fullmatch(r'97[89]\d{10}', code):
        total = sum((1, 3)[i % 2] * int(c) for i, c in enumerate(code))
        return code if total % 10 == 0 else None
    return None


def issn(value):
    code = re.sub(r'[\s-]', '', value).upper()
    if re.fullmatch(r'\d{7}[0-9X]', code) and mod11(code):
        return code[:4] + '-' + code[4:]
    return None


def normalize_isbns(record):
    retained = set()
    omitted = set(record.get('omissions', []))
    for raw in record.get('isbn', []):
        code = isbn(raw)
        if not code:
            omitted.add('invalid_isbn')
        elif code in ('888268010X', '9788882680107'):
            omitted.add('reused_isbn')
        elif record['id'] == 'cb450931617':
            omitted.add('unclear_isbn_scope')
        else:
            retained.add(code)
    record['isbn'] = sorted(retained)
    record['omissions'] = sorted(omitted)
    # Keep useful volume qualifiers. Drop prices and binding descriptions.
    labels = dict(record.get('isbn_qualifiers', {}))
    for statement in record.pop('isbn_statements', []):
        match = re.match(r'^([0-9X-]+) ((?:vol\.|part|Bd\.) \d+|éd\. complète|complete work)\b',
                         statement, re.I)
        if match and (code := isbn(match[1])) in retained:
            labels[code] = match[2]
    record['isbn_qualifiers'] = {code: label for code, label in labels.items() if code in retained}


def scoped_isbns(record, key, scope):
    """Partition identifiers of the set, its individual volumes and a chapter's host."""
    volumes = VOLUME_ISBNS.get(record['id'], {})
    labels = record.get('isbn_qualifiers', {})
    for value in record.get('isbn', []):
        if scope == 'set' and value in volumes:
            if not labels.get(value):
                raise ValueError(f'No volume label for {record["id"]} {value}')
            if key == volumes[value]:
                yield value, 'work'
        elif record.get('level') in (*CHAPTERS, 'a'):
            yield value, 'host'
        elif scope == 'set' and re.search(r'\d', labels.get(value, '')):
            raise ValueError(f'Unreviewed part ISBN for {record["id"]} {value}')
        else:
            yield value, scope


def landing_link(value):
    if not value:
        return False
    address = urllib.parse.urlsplit(value)
    return (address.hostname in LANDING and address.scheme in ('http', 'https')
            and not address.username and not address.password
            and '://' not in address.path
            and '/cover/' not in address.path and not address.path.lower().endswith('.jpg'))


def nabu(data):
    for entry in data:
        if not re.fullmatch(r'\d{4}/\d{3}', entry['nabu']):
            continue
        yield compact(dict(
            registry='nabu', id=entry['nabu'], year=entry['nabu'][:4],
            title=' '.join(entry['titre'].split()), names=[entry['auteur']],
            pages=entry['page'], container=['NABU'], links=[entry['url']]))


class CitationTags(HTMLParser):
    """Public citation metadata in the head of a CDLI article landing page."""

    def __init__(self):
        super().__init__()
        self.tags = defaultdict(list)

    def handle_starttag(self, tag, attrs):
        if tag != 'meta':
            return
        meta = dict(attrs)
        name, content = meta.get('name', ''), meta.get('content', '')
        if name.startswith('citation_') and content:
            self.tags[name[9:]].append(' '.join(content.split()))


class RicasRows(HTMLParser):
    """ASJ locator fields only. The table's Name column is misaligned."""

    def __init__(self, table):
        super().__init__()
        self.table = table
        self.row = []
        self.cell = None
        self.records = []

    def handle_starttag(self, tag, attrs):
        if tag == 'tr':
            self.row = []
        elif tag == 'td':
            self.cell = []

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag == 'td' and self.cell is not None:
            self.row.append(' '.join(''.join(self.cell).split()))
            self.cell = None
        if tag == 'tr' and len(self.row) == 7 and self.row[3] == 'Acta Sumerologica':
            row, _, title, journal, volume, year, pages = self.row
            self.records.append(dict(
                registry='ricas_locator', id=f'{self.table}/{row}', title=title,
                container=[journal], volume=volume, year=year, pages=pages))
            self.row = []


def ricas(table, body):
    parser = RicasRows(table)
    parser.feed(body.decode('cp932'))
    return parser.records


def cdli_article(identifier, body):
    section, year, number = CDLI_ARTICLE.fullmatch(identifier).groups()
    parser = CitationTags()
    parser.feed(body.split(b'</head>')[0].decode('utf-8'))
    fields = parser.tags
    title = 'Cuneiform Digital Library ' + CDLI_JOURNALS[section]
    # citation_publication_date sometimes has a default 1970 value.
    # Use the journal's explicit volume and article number only.
    if (fields['journal_title'] != [title] or fields['volume'] != [year]
            or fields['issue'] != [number] or len(fields['title']) != 1):
        raise ValueError(f'Unexpected CDLI article {identifier}')
    links = [u for u in fields['pdf_url'] if u == url('cdli_article', identifier) + '.pdf']
    return compact(dict(
        registry='cdli_article', id=identifier, title=fields['title'][0],
        year=year, issue=number, container=[title], issn=fields['issn'],
        names=fields['author'], links=links))


def import_cdli(cache, cdli_cache):
    """Read pages downloaded by the shared CDLI client. No network here."""
    for path in sorted(cdli_cache.glob('cdl?-*.json')):
        identifier = path.stem.replace('-', '/', 1)
        if not CDLI_ARTICLE.fullmatch(identifier):
            continue
        meta = json.loads(path.read_text(encoding='utf-8'))
        body = gzip.decompress(path.with_suffix('.gz').read_bytes())
        # Some journal URLs use a numeric article ID. The citation tags still
        # have to match the requested journal, year and issue independently.
        journal = identifier.split('/')[0]
        alias = re.fullmatch(re.escape(url('cdli_article', journal + '/')) + r'[1-9]\d*',
                             meta['url'])
        if (hashlib.sha256(body).hexdigest() != meta['sha256']
                or not (alias or meta['url'] == url('cdli_article', identifier))):
            raise ValueError(f'Wrong CDLI response for {identifier}')
        emit_block(cache, dict(
            url=meta['url'], fetched=parsedate_to_datetime(meta['date']).date().isoformat(),
            sha256=meta['sha256'], records=[cdli_article(identifier, body)]))


def datacite(data):
    attrs = data['attributes']
    # Keep repository landing records, including the updated Heidelberg
    # eprint paths. K10plus already supplies the individual digitized pages.
    address = attrs.get('url')
    links = ([address] if landing_link(address) and
             LANDING[urllib.parse.urlsplit(address).hostname] in ('repository', 'digital_library')
             else [])
    family = sorted(r['relatedIdentifier'] for r in attrs.get('relatedIdentifiers', [])
                    if r.get('relationType') == 'IsVersionOf' and r.get('relatedIdentifierType') == 'DOI')
    return compact(dict(
        registry='datacite', id=attrs['doi'], doi=[attrs['doi']],
        names=[a['name'] for a in attrs['creators']], title=attrs['titles'][0]['title'],
        year=str(attrs['publicationYear']), publisher=([attrs['publisher']]
            if attrs.get('publisher') and attrs['publisher'] != 'NN' else None),
        version_of=family, links=links))


def medra(item):
    """Public serial and article facts from mEDRA Citeproc JSON."""
    names = [a.get('literal') or ', '.join(a[k] for k in ('family', 'given') if a.get(k))
             for a in item.get('author', [])]
    title = item.get('title')
    if not title and item['type'] == 'entry' and item.get('issue'):
        title = item['container-title']
    return compact(dict(
        registry='medra', id=item['DOI'], doi=[item['DOI']], level=item['type'],
        title=title, names=names, year=str(item['issued']['date-parts'][0][0]),
        issue=item.get('issue'), pages=item.get('page'), container=[item['container-title']],
        publisher=[item['publisher']] if item.get('publisher') else None,
        issn=item.get('ISSN', '').split(',')))


def normalize(row):
    """Source fields retained in the distributed factual record."""
    record = dict(row)
    if record.get('registry') in ('gvk', 'k10plus'):
        # MARC non-sorting markers surround initial articles such as "The".
        for field, value in list(record.items()):
            if isinstance(value, str):
                record[field] = value.translate({0x98: None, 0x9c: None})
            elif isinstance(value, list):
                record[field] = [v.translate({0x98: None, 0x9c: None})
                                 if isinstance(v, str) else v for v in value]
    if record.get('registry') == 'gvk':
        record['registry'] = 'k10plus'
    if record.get('registry') == 'crossref':
        # The bibliographic search API can omit subtitles and print dates.
        # The accepted Crossref records are checked by DOI before release.
        record.pop('issn', None)
    if 'title' in record:
        record['title'] = ' '.join(record['title'].split())
    if record.get('year') and not YEAR.fullmatch(record['year']):
        record.pop('year')
    normalize_isbns(record)
    if record.get('issn'):
        record['issn'] = sorted(set(code for raw in record['issn'] if (code := issn(raw))))
    if record.get('oclc'):
        codes = set(record['oclc'])
        if '42690195' in codes:
            codes.remove('42690195')
            record['omissions'] = sorted(set(record['omissions']) | {'shared_oclc'})
        record['oclc'] = sorted(codes)
    if record.get('doi'):
        record['doi'] = sorted(set(s for s in record['doi'] if s and DOI_PATTERN.fullmatch(s)))
    if record.get('links'):
        record['links'] = sorted(set(s for s in record['links'] if landing_link(s)))
    return compact(record)


def expected_registry(value):
    if re.fullmatch(r'https://[\w.-]+/[^\s]+', value):
        return 'publication_page'
    if PPN.fullmatch(value):
        return 'k10plus'
    if re.fullmatch(r'W\d+', value):
        return 'openalex'
    if re.fullmatch(r'cb\d{8}[a-z0-9]', value):
        return 'bnf'
    if CDLI_ARTICLE.fullmatch(value):
        return 'cdli_article'
    if RICAS_ID.fullmatch(value):
        return 'ricas_locator'
    if INDEX_ID.fullmatch(value):
        return 'index_locator'
    if AUTHOR_ID.fullmatch(value):
        return 'author_locator'
    if LIBRARY_ID.fullmatch(value):
        return 'library_locator'
    if REFERENCE_ID.fullmatch(value):
        return 'reference_locator'
    if re.fullmatch(r'\d{4}/\d{3}', value):
        return 'nabu'
    if DOI_PATTERN.fullmatch(value):
        if value.casefold() in MEDRA_IDS:
            return 'medra'
        return 'datacite' if value.startswith(DATACITE_IDS) else 'crossref'
    raise ValueError(f'Unsupported publication identifier {value!r}')


def url(scheme, value):
    if scheme == 'publication_page':
        return value
    if scheme == 'nabu':
        return NABU_INDEX
    if scheme == 'ricas_locator':
        return RICAS.format(RICAS_ID.fullmatch(value)[1])
    if scheme == 'index_locator':
        name, page, *_ = INDEX_ID.fullmatch(value).groups()
        address, _, _, offset = INDEXES[name]
        if name == 'pratt1918':
            return address + '/page/' + page + '/mode/1up'
        return address if offset is None else address + '#page=' + str(int(page) + offset)
    if scheme == 'author_locator':
        return WAETZOLDT
    if scheme == 'library_locator':
        return ELTE
    if scheme == 'reference_locator':
        # This DOI identifies the publication that *contains* the bibliography.
        return BASE['crossref'] + '/' + urllib.parse.quote(REFERENCE_ID.fullmatch(value)[1], safe='/')
    if scheme in DOI_REGISTRIES:
        scheme = 'doi'
    if scheme in LINKS:
        return LINKS[scheme] + urllib.parse.quote(value, safe='/')
    return None


def fingerprint(key, citation, scope, records):
    """Bind the human review to the citation, scope and exact registry facts."""
    return hashlib.sha256(encode([key, citation, scope, records])).hexdigest()[:24]


def validate_record(item, ref, scope):
    if item.get('registry') != expected_registry(item['id']):
        raise ValueError(f'Wrong identifier namespace for {item["id"]}')
    if item['registry'] == 'k10plus' and not mod11(item['id']):
        raise ValueError(f'Bad PPN check digit for {item["id"]}')
    if item['registry'] in MANUAL and not (item.get('credit') and item.get('inspection')):
        raise ValueError(f'Missing observation details for {item["id"]}')
    if item['registry'] == 'index_locator':
        source, page, name, year, first = INDEX_ID.fullmatch(item['id']).groups()
        _, start, end, _ = INDEXES[source]
        # A series of notes may carry a collective date rather than a year
        # for each individual instalment. Use the start year in the locator.
        index_year = item.get('year') or item.get('series_dates', '')[:4]
        if (scope not in ('work', 'part') or not start <= int(page) <= end
                or year != index_year or page != item.get('index_page')
                or name not in ' '.join(item.get('names', []))
                or (first and first != item.get('pages', '').split('-')[0])):
            raise ValueError(f'Index locator mismatch {item["id"]}')
    if item['registry'] == 'author_locator':
        section, number = AUTHOR_ID.fullmatch(item['id']).groups()
        if (scope != 'work' or 'Waetzoldt' not in ref
                or item.get('entry') != section + '.' + number
                or (section == 'I') != (item.get('level') == 'monograph')
                or (section == 'IV') != ('review' in ref.casefold())):
            raise ValueError(f'Author bibliography mismatch {item["id"]}')
    if item['registry'] == 'library_locator':
        call_number, year = LIBRARY_ID.fullmatch(item['id']).groups()
        if (scope != 'work' or item.get('call_number') != call_number
                or item.get('year') != year or year not in ref):
            raise ValueError(f'Library locator mismatch {item["id"]}')
    if item['registry'] == 'reference_locator':
        source, position = REFERENCE_ID.fullmatch(item['id']).groups()
        if (scope != 'work' or item.get('citing_doi') != source
                or item.get('reference_key') != position or item.get('doi')):
            raise ValueError(f'Cited reference mismatch {item["id"]}')
    if not item.get('title'):
        raise ValueError(f'No title for {item["id"]}')
    if scope not in SCOPES:
        raise ValueError(f'Bad scope {scope}')
    if scope == 'journal' and item.get('level') != 's':
        raise ValueError(f'Non-serial source used as journal {item["id"]}')
    if item['registry'] == 'medra' and item.get('level') == 'entry' and scope != 'host':
        raise ValueError(f'Issue DOI must identify the host {item["id"]}')
    if item['registry'] == 'ricas_locator':
        pattern = r'Acta Sumerologica (\d+) \((\d{4})\) (\d+)[-–](\d+)'
        m = re.search(pattern, ref)
        if (scope != 'work' or not m or item.get('names') or item['volume'] != m[1]
                or item['pages'].split('-')[0] != m[3]):
            raise ValueError(f'RICAS locator mismatch {item["id"]}')
    if item['registry'] == 'cdli_article':
        section, year, number = CDLI_ARTICLE.fullmatch(item['id']).groups()
        locator = 'Cuneiform Digital Library ' + CDLI_JOURNALS[section]
        if scope != 'work' or not re.search(locator + ' ' + year + r':\s*' + number + r'\b', ref):
            raise ValueError(f'CDLI article locator mismatch {item["id"]}')
    if item.get('registry') == 'nabu':
        year, note = item['id'].split('/')
        # A citation can name two publications of the same note, as in
        # Grawehr, 2000:010, 030. A trailing page range is not a note number.
        numbers = re.search(
            r'(?:Nouvelles Assyriologiques Brèves et Utilitaires|NABU) '
            + year + r':\s*(\d{1,3}(?:\s*,\s*\d{1,3})*)(?=\s*(?:$|\.|,\s*pp?\.))', ref)
        if not numbers or int(note) not in map(int, numbers[1].split(',')):
            raise ValueError(f'NABU locator mismatch {item["id"]}')
    if item.get('registry') == 'datacite' and item['id'].startswith('10.5281/') and not re.search(
            re.escape(item['id']) + r'(?![0-9])', ref, flags=re.IGNORECASE):
        raise ValueError(f'Unsupported version DOI {item["id"]}')
    if item.get('level') in ('book-review', 'review') and 'review' not in ref.casefold():
        raise ValueError(f'Review linked to reviewed publication {item["id"]}')
    if any(isbn(v) != v for v in item.get('isbn', [])):
        raise ValueError(f'Bad ISBN in {item["id"]}')
    if any(issn(v) != v for v in item.get('issn', [])):
        raise ValueError(f'Bad ISSN in {item["id"]}')


def collect_records(cache):
    """Prefer a direct registry lookup over the same ID in a search result."""
    records = {}
    for registry in ('gvk', 'k10plus', 'openalex', 'crossref', 'nabu', 'datacite', 'bnf', 'direct'):
        for block in previous(cache, registry):
            for m in block['records']:
                if not m.get('id'):
                    continue
                key = m['id'].casefold()
                if registry == 'direct' or key not in records:
                    records[key] = (m, block['fetched'])
    return records


def source_blocks(cache, ledger, observations=()):
    """Keep factual fields of reviewed records only. Never copy a search result set."""
    wanted = {i.casefold() for _, _, group, _, _ in ledger for i in group.split()}
    blocks = {}
    seen = set()
    for data in previous(cache, 'direct'):
        selected = []
        for row in data['records']:
            key = row['id'].casefold()
            if key not in wanted:
                continue
            if key in seen:
                raise ValueError(f'Ambiguous source record {key}')
            seen.add(key)
            selected.append(normalize(row))
        if selected:
            blocks[data['url']] = compact(dict(
                url=data['url'], fetched=data['fetched'], sha256=data.get('sha256'),
                records=sorted(selected, key=lambda x: x['id'])))
    # Manually inspected records are portable even in a fresh acquisition
    # cache. An updated observation in the cache takes precedence.
    for data in observations:
        rows = [r for r in data['records'] if r['registry'] in MANUAL
                and r['id'].casefold() in wanted - seen]
        if rows:
            if data['url'] in blocks:
                raise ValueError(f'Review partial update to {data["url"]}')
            seen.update(r['id'].casefold() for r in rows)
            blocks[data['url']] = dict(data, records=rows)
    if wanted != seen:
        raise ValueError(f'Direct lookups required for {sorted(wanted - seen)}')
    return [blocks[k] for k in sorted(blocks)]


def direct_source_matches(address, row):
    """Confirm that the cited record was requested from the named provider."""
    registry, identifier = row['registry'], row['id']
    if registry == 'cdli_article':
        journal = identifier.split('/')[0]
        alias = re.escape(url(registry, journal + '/')) + r'[1-9]\d*'
        return address == url(registry, identifier) or bool(re.fullmatch(alias, address))
    expected, query = request_for(registry, [identifier])
    if not query:
        # A DOI in the response may use different letter case.
        if registry in DOI_REGISTRIES:
            return address.casefold() == expected.casefold()
        return address == expected
    if not address.startswith(expected + '?'):
        return False
    params = urllib.parse.parse_qs(urllib.parse.urlsplit(address).query)
    if registry == 'openalex':
        return any(f.startswith('openalex_id:') and identifier in f.split(':', 1)[1].split('|')
                   for f in params.get('filter', []))
    # Each SRU request may include more records than the reviewed selection.
    return any(query['query'] in q.split(' or ') for q in params.get('query', []))


def source_records(blocks):
    records = {}
    for block in blocks:
        datetime.date.fromisoformat(block['fetched'])
        if not block['url'].startswith('https://'):
            raise ValueError(f'Bad source URL {block["url"]}')
        for row in block['records']:
            key = row['id'].casefold()
            if key in records or row != normalize(row):
                raise ValueError(f'Duplicate or malformed registry record {key}')
            if row['registry'] not in MANUAL:
                if not re.fullmatch('[a-f0-9]{64}', block.get('sha256') or ''):
                    raise ValueError(f'Missing or malformed response digest for {key}')
                if not direct_source_matches(block['url'], row):
                    raise ValueError(f'Wrong registry URL for {key}')
            if row['registry'] == 'publication_page' and row['id'] != block['url']:
                raise ValueError(f'Wrong publication page for {key}')
            if row['registry'] == 'author_locator' and block['url'] != url(row['registry'], row['id']):
                raise ValueError(f'Wrong author bibliography for {key}')
            if row['registry'] == 'library_locator' and block['url'] != ELTE:
                raise ValueError(f'Wrong library catalogue for {key}')
            if row['registry'] == 'reference_locator':
                prefix = BASE['crossref'] + '?'
                args = urllib.parse.parse_qs(urllib.parse.urlsplit(block['url']).query)
                dois = {f for s in args.get('filter', []) for f in s.split(',')}
                if not block['url'].startswith(prefix) or 'doi:' + row['citing_doi'] not in dois:
                    raise ValueError(f'Wrong citing publication for {key}')
            if row['registry'] == 'index_locator' and block['url'] != row.get('index_url'):
                raise ValueError(f'Wrong index for {key}')
            records[key] = row, block['fetched']
    return records


def page_range(s):
    """Compare explicit page spans, including shortened ends such as 255–80."""
    m = re.fullmatch(r'(\d+)\s*[-–—]\s*(\d+)', s)
    if m:
        a, b = m.groups()
        if len(b) < len(a):
            b = a[:-len(b)] + b
        return a + '-' + b
    return None


def differences(citation, record):
    """Expose differences without rewriting the source citation."""
    source_year = record.get('year')
    if source_year and source_year not in citation and YEAR.search(citation):
        abbreviated = source_year[:2] + r'\d{2}[-–/]' + source_year[2:] + r'\b'
        if not re.search(abbreviated, citation):
            yield dict(kind='date_difference', via=record['ref'], source_year=source_year,
                       detail='The source year differs from the citation. See the review basis.')
    span = re.search(r'(?:\(\d{4}(?:[-–/]\d+)?\)|\bpp\.)\s*(\d+\s*[-–—]\s*\d+)\.?'
                     r'(?:\s*[,\+]\s*(?:[Pp]l|Tav)\.\s*[IVXLCDM]+[-–][IVXLCDM]+)?$', citation)
    parts = record.get('parts', [])
    pages = record.get('pages') or next((p[6:] for p in parts if p.startswith('pages:')), '')
    if span and page_range(pages) and page_range(span[1]) != page_range(pages):
        yield dict(kind='page_range_difference', via=record['ref'], source_pages=pages,
                   bdtns_pages=span[1], detail='The source and BDTNS give different page ranges.')
    bulletin = re.search(r'Bulletin on Sumerian Agriculture (\d+)\b', citation)
    if (bulletin and record.get('container') == ['BSAg'] and record.get('volume')
            and record['volume'] != bulletin[1]):
        yield dict(kind='volume_difference', via=record['ref'], source_volume=record['volume'],
                   bdtns_volume=bulletin[1], detail='The two records number this BSAg volume differently.')


def handle_observations(path):
    """Exceptional DOI resolver checks, including negative responses and an alias."""
    observations = {}
    for row in json.loads(path.read_text(encoding='utf-8')):
        doi = row['doi'].casefold()
        datetime.date.fromisoformat(row['fetched'])
        if (doi in observations or not DOI_PATTERN.fullmatch(doi)
                or row['url'] != HANDLE_API + urllib.parse.quote(doi, safe='/')
                or not re.fullmatch('[a-f0-9]{64}', row['sha256'])
                or (row['http_status'], row['response_code']) not in {(404, 100), (200, 1)}
                or ('alias_of' in row) + ('target' in row) != int(row['http_status'] == 200)):
            raise ValueError(f'Check DOI resolver observation for {doi}')
        observations[doi] = row
    return observations


def verify_dois(identifiers, sources, observations):
    """An alias is secondary. A handle target needs a matching reviewed record."""
    for entry in identifiers:
        if entry['scheme'] != 'doi' or entry['status'] == 'confirmed':
            continue
        value = entry['value']
        check = observations.get(value.casefold())
        detail = 'A source reports this DOI. This release lacks a matching direct DOI record.'
        if check:
            entry['handle_check'] = check
            if 'alias_of' in check:
                target = check['alias_of'].casefold()
                if not any(i['scheme'] == 'doi' and i['status'] == 'confirmed'
                           and i['scope'] == entry['scope'] and i['value'].casefold() == target
                           for i in identifiers):
                    raise ValueError(f'Unmatched DOI alias {value}')
                yield dict(kind='doi_alias', via=entry['via'], value=value, alias_of=target,
                           detail='The DOI resolver reports an alias for the confirmed identifier.')
                continue
            if 'target' in check:
                matched = [r for r in sources if r['scope'] == entry['scope'] and r.get('handle')
                           and check['target'] == 'https://publikationen.uni-tuebingen.de/xmlui/handle/'
                           + r['handle']]
                if len(matched) != 1:
                    raise ValueError(f'Unmatched repository handle for {value}')
                entry['via'] = sorted(set(entry['via']) | {matched[0]['ref']})
                entry['status'] = 'confirmed'
                continue
            detail = 'The DOI resolver returned HTTP 404 on the date in handle_check.'
        yield dict(kind='unconfirmed_doi', via=entry['via'], value=value, detail=detail)


def assemble(key, citation, matches, records, checks):
    identifiers = {}
    sources = []
    links = []
    issues = []
    if key == 'B001214' and citation.startswith('Hussain,'):
        issues.append(dict(
            kind='author_conflict',
            detail='BDTNS B001214 names A. Hussain. CDLI 1656406 credits Kent G. Hillard '
                   'for the same article. The BDTNS tablet references for pp. 310–311 '
                   'also name Hillard. RICAS supplies no reliable author evidence.',
            comparison='cdli:1656406', url='https://cdli.earth/publications/1656406',
            bdtns_tablets=['014133', '014217', '014238']))
    via = defaultdict(list)
    hosts = [records[i.casefold()][0] for sc, group, _, _ in matches
             if sc == 'host' for i in group.split()]
    host_dois = {v.casefold() for row in hosts for v in row.get('doi', [])}
    host_links = {v for row in hosts for v in row.get('links', [])}

    def attach(scheme, value, scope, source, status):
        unique = (scope, scheme, value.casefold())
        entry = identifiers.setdefault(unique, compact(dict(
            scheme=scheme, value=value, scope=scope, url=url(scheme, value), status=status)))
        if status == 'confirmed':
            entry['status'] = 'confirmed'
        if source not in via[unique]:
            via[unique].append(source)

    for scope, ids, basis, signature in matches:
        rows = [normalize(records[x.casefold()][0]) for x in ids.split()]
        if signature != fingerprint(key, citation, scope, rows):
            raise ValueError(f'Changed citation or registry facts for {key} {ids}. Review required.')
        for record in rows:
            validate_record(record, citation, scope)
            registry = record['registry']
            value = record['id']
            anchor = registry + ':' + value
            if any(anchor == existing['ref'] for existing in sources):
                raise ValueError(f'Repeated link {anchor} on {key}')
            record.update(scope=scope, basis=basis, ref=anchor,
                          fetched=records[value.casefold()][1], url=url(registry, value))
            sources.append(record)
            scheme = 'doi' if registry in DOI_REGISTRIES else registry
            attach(scheme, value, scope, anchor, 'confirmed')
            if scope == 'work':
                issues.extend(differences(citation, record))
                if (key == 'B006702' and citation.startswith('Bauer, T.')
                        and record.get('names') == ['J. Bauer']):
                    issues.append(dict(
                        kind='author_conflict', via=anchor,
                        detail='The OLZ 106/6 contents credit J. Bauer for the review '
                               'of Sigrist and Ozaki on p. 384. BDTNS names T. Bauer.'))
            if record.get('file_status') == 'incomplete':
                issues.append(dict(kind='incomplete_scan', via=anchor, detail=basis))
            if registry == 'ricas_locator':
                issues.append(dict(
                    kind='misaligned_author_column', via=anchor,
                    detail='Use RICAS for the ASJ title and locator only. Disregard its Name column.'))
            for kind in record.get('omissions', []):
                issues.append(dict(kind=kind, via=anchor, detail=OMISSIONS[kind]))
            if scope == 'work' and registry not in DOI_REGISTRIES:
                # Some analytical records repeat the DOI of the entire book.
                shared = [v for v in record.get('doi', []) if v.casefold() in host_dois]
                if shared:
                    record['host_doi'] = shared
                    remaining = [v for v in record.pop('doi') if v not in shared]
                    if remaining:
                        record['doi'] = remaining
                    for v in shared:
                        attach('doi', v, 'host', anchor, 'asserted')
            for field in ('doi', 'oclc', 'nnt', 'issn'):
                for v in record.get(field, []):
                    attach(field, v, 'journal' if field == 'issn' else scope, anchor, 'asserted')
            codes = list(scoped_isbns(record, key, scope))
            record.pop('isbn', None)
            qualifiers = record.pop('isbn_qualifiers', {})
            for v, sub_scope in codes:
                attach('isbn', v, sub_scope, anchor, 'asserted')
                field = 'isbn' if sub_scope == scope else sub_scope + '_isbn'
                record.setdefault(field, []).append(v)
                if v in qualifiers:
                    record.setdefault('isbn_qualifiers', {})[v] = qualifiers[v]
            for link in record.pop('links', []):
                kind = LANDING[urllib.parse.urlsplit(link).hostname]
                link_scope = 'host' if kind == 'issue_pdf' or link in host_links else scope
                links.append(dict(kind=kind, url=link, scope=link_scope, via=anchor, status='asserted'))

    for uid, identifier in identifiers.items():
        identifier['via'] = sorted(via[uid])
    source_refs = {s['ref'] for s in sources}
    if key == 'B006863':
        disputed = ['k10plus:1906005877', 'k10plus:1741234956',
                    'crossref:10.1093/oxfordhb/9780199557301.013.0001',
                    'publication_page:https://academic.oup.com/edited-volume/27992/chapter-abstract/211695413']
        if set(disputed) <= source_refs:
            issues.append(dict(
                kind='author_conflict', via=disputed,
                detail='The Oxford chapter heading and online records name John H. Taylor. '
                       'The contributor biography and print catalogue name Jonathan Taylor. '
                       'The chapter is identified by its title, book and DOI.'))
    if key == 'B007553':
        disputed = ['k10plus:1965047807', 'publication_page:https://www.ub.edu/ipoa/'
                    'wp-content/uploads/2021/12/20211AuOrCivilOct19F.pdf']
        if set(disputed) <= source_refs:
            issues.append(dict(
                kind='source_page_range_difference', via=disputed,
                detail='The printed article gives pp. 63–71. The issue contents and '
                       'K10plus give pp. 63–72. BDTNS gives the opening page only.'))
    if key == 'B007485':
        disputed = ['bnf:cb47325184q', 'k10plus:1851616683',
                    'publication_page:https://epub.ub.uni-muenchen.de/105075/',
                    'publication_page:https://epub.ub.uni-muenchen.de/105075/'
                    '1/Colonna_d%27Istria_Sumerisch_Band_2.pdf#page=3']
        if set(disputed) <= source_refs:
            issues.append(dict(
                kind='isbn_conflict', via=disputed,
                detail='The BnF gives 9789935012517 for volume 2. LMU gives 9783935012560, '
                       'assigned to volume 1 by the BnF. The volume 2 imprint confirms '
                       '9783935012577, as in the separate K10plus record.'))
    issues.extend(verify_dois(identifiers.values(), sources, checks))
    ids = sorted(identifiers.values(), key=lambda i: (
        SCOPES.index(i['scope']), i['status'] != 'confirmed', i['scheme'] != 'doi',
        i['scheme'], i['value']))
    primary = next(i for i in ids if i.get('url') and i['status'] == 'confirmed')
    full = sorted({i['value'] for i in ids if i['scope'] == 'work' and i['scheme'] == 'doi'
                   and i['status'] == 'confirmed'})
    return compact(dict(
        key='bdtns:' + key, source='bibliography', status='confirmed',
        basis='Reviewed BDTNS publication citation and scoped source records',
        citation=citation, url=primary['url'], scope=primary['scope'],
        doi=full[0] if len(full) == 1 else None,
        identifiers=ids, links=links, issues=issues,
        details=dict(bdtns_url=BDTNS + key, records=sources)))


def build(works, ledger, records, handle_file=HANDLE_FILE):
    grouped = defaultdict(list)
    checks = handle_observations(handle_file)
    statements = {s["ref"]: s for s in read(imprints.FILE)}
    observations = {r["url"]: r for r in json.loads(LINK_FILE.read_bytes())["observations"]}
    for key, scope, ids, basis, signature in ledger:
        if not re.fullmatch('B[0-9]{6}', key) or key not in works:
            raise ValueError(f'Unknown BDTNS work {key}')
        grouped[key].append((scope, ids, basis, signature))
    for key in sorted(grouped):
        work = assemble(key, works[key], grouped[key], records, checks)
        for link in work.get("links", ()):
            if check := observations.get(link["url"]):
                link["check"] = {k: v for k, v in check.items() if k != "url"}
                if check.get("http_status") in (404, 410):
                    work.setdefault("issues", []).append(dict(kind="publication_link_error",
                        via=[link["via"]], url=link["url"],
                        detail=f'HTTP {check["http_status"]} on {check["date"]}.'))
        for r in work["details"]["records"]:
            # Reuse an independently fetched MARC statement only for the
            # same library record and exactly the same transcribed imprint.
            statement = statements.get(r["ref"])
            if statement and statement["imprint"] == r.get("publisher"):
                r["imprint"] = dict(imprints.publication(statement),
                    **{k: statement[k] for k in ("fetched", "sha256", "fields")})
        yield work


def request_for(registry, ids):
    if registry == 'k10plus':
        params = dict(operation='searchRetrieve', version='1.1', recordSchema='marcxml',
                      maximumRecords=len(ids), query=' or '.join(f'pica.ppn="{i}"' for i in ids))
        return BASE[registry], params
    if registry == 'openalex':
        return BASE[registry], {
            'filter': 'openalex_id:' + '|'.join(ids), 'per_page': len(ids),
            'select': 'id,title,doi,type,authorships,biblio,publication_year,primary_location'}
    if registry == 'bnf':
        query = ' or '.join(f'(bib.persistentid any "ark:/12148/{i}")' for i in ids)
        return BASE[registry], dict(operation='searchRetrieve', version='1.2',
                                    maximumRecords=len(ids), query=query)
    if registry == 'crossref':
        return BASE[registry] + '/' + urllib.parse.quote(ids[0], safe='/'), {}
    if registry == 'datacite':
        return DATACITE + urllib.parse.quote(ids[0], safe='/'), {}
    if registry == 'medra':
        return MEDRA + urllib.parse.quote(ids[0], safe='/'), {}
    if registry == 'nabu':
        return NABU, {}
    if registry == 'ricas_locator':
        return url(registry, ids[0]), {}
    raise ValueError(registry)


def direct_records(registry, body, ids=None):
    if registry == 'ricas_locator':
        return ricas(RICAS_ID.fullmatch(ids[0])[1], body)
    if registry == 'nabu':
        return list(nabu(json.loads(body)))
    if registry == 'datacite':
        return [datacite(json.loads(body)['data'])]
    if registry == 'medra':
        return [medra(json.loads(body))]
    if registry == 'crossref':
        return [crossref(json.loads(body)['message'])]
    return extract(registry, body)[1]


def emit_block(cache, data):
    cache.mkdir(parents=True, exist_ok=True)
    target = cache / f'direct-{hashlib.sha256(data["url"].encode()).hexdigest()[:24]}.json.gz'
    partial = target.with_suffix('.tmp')
    partial.write_bytes(gzip.compress(encode(data), mtime=0))
    partial.replace(target)


def fetch_direct(cache, registry, ids):
    """Replay the reviewed links by ID, never by search result rank."""
    cache.mkdir(parents=True, exist_ok=True)
    done = {m['id'].casefold() for b in previous(cache, 'direct') for m in b['records']
            if m['registry'] == registry}
    queue = sorted(set(i for i in ids if expected_registry(i) == registry and i.casefold() not in done))
    if not queue:
        return
    size = {'k10plus': 25, 'bnf': 12, 'openalex': 40, 'nabu': len(queue)}.get(registry, 1)
    endpoint, _ = request_for(registry, queue[:size])
    session, interval = api_session(endpoint)
    if registry == 'medra':
        session.headers['Accept'] = 'application/vnd.citationstyles.csl+json'
    batches = [queue[start:start + size] for start in range(0, len(queue), size)]
    if registry == 'ricas_locator':
        by_url = defaultdict(list)
        for i in queue:
            by_url[url(registry, i)].append(i)
        batches = list(by_url.values())
    completed = 0
    for batch in batches:
        endpoint, params = request_for(registry, batch)
        time.sleep(max(6 if registry in ('bnf', 'ricas_locator', 'medra') else 4, interval))
        response = api_get(session, endpoint, params)
        if response.status_code in (401, 403, 429):
            wait = response.headers.get('Retry-After', 'not specified')
            raise RuntimeError(f'Stopped at {response.status_code}. Retry-After {wait}')
        response.raise_for_status()
        items = direct_records(registry, response.content, batch)
        seen = {m['id'].casefold() for m in items}
        missing = {x.casefold() for x in batch} - seen
        if missing:
            raise ValueError(f'{registry} did not return {sorted(missing)}')
        fetched = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
        data = dict(url=response.url, fetched=fetched, records=items,
                    sha256=hashlib.sha256(response.content).hexdigest())
        emit_block(cache, data)
        completed += len(batch)
        print(registry, completed, '/', len(queue), flush=True)
        if registry == 'openalex' and float(response.headers.get('X-RateLimit-Remaining', 0)) <= 200:
            break


def main():
    from .bibliography_review import REVIEW
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input', type=Path, default=ROOT / 'evidence/bdtns_works.jsonl.gz')
    p.add_argument('--bdtns-cache', type=Path, help='for works appearing only in illustration credits')
    p.add_argument('--cdli-cache', type=Path, help='read cached CDLI article landing pages')
    p.add_argument('--output', type=Path)
    p.add_argument('--unmatched', type=Path, help='write B numbers with no accepted external record')
    p.add_argument('--cache', type=Path, help='private cache for acquisition')
    p.add_argument('--sources', type=Path, default=SOURCE_FILE, help='portable factual registry inputs')
    p.add_argument('--export', action='store_true', help='write --sources from reviewed direct lookups')
    p.add_argument('--fetch', choices=['k10plus', 'crossref', 'openalex', 'bnf', 'nabu',
                                       'datacite', 'medra', 'ricas_locator', 'all'])
    args = p.parse_args()
    if (args.fetch or args.cdli_cache or args.export) and not args.cache:
        p.error('supply --cache for acquisition or export')
    if not any((args.fetch, args.cdli_cache, args.export, args.output, args.unmatched)):
        p.error('select --output, --unmatched, --fetch, --cdli-cache or --export')
    if args.cdli_cache:
        import_cdli(args.cache, args.cdli_cache)
    if args.fetch:
        ids = {x for _, _, group, _, _ in REVIEW for x in group.split()}
        for name in sorted({expected_registry(i) for i in ids} - {'cdli_article', *MANUAL}):
            if args.fetch in ('all', name):
                fetch_direct(args.cache, name, ids)
    if args.export or args.output or args.unmatched:
        works = citations(args.input, args.bdtns_cache)
        if args.export:
            observations = read(args.sources) if args.sources.exists() else ()
            blocks = source_blocks(args.cache, REVIEW, observations)
        else:
            blocks = list(read(args.sources))
        rows = list(build(works, REVIEW, source_records(blocks)))
        if args.export:
            print(write(args.sources, blocks), 'source responses')
        if args.output:
            print(write(args.output, rows), 'matched BDTNS works of', len(works))
        if args.unmatched:
            missing = sorted(works.keys() - {row['key'][6:] for row in rows})
            args.unmatched.write_text(''.join(key + '\n' for key in missing), encoding='utf-8')
            print(len(missing), 'BDTNS works without external records')


if __name__ == '__main__':
    main()
