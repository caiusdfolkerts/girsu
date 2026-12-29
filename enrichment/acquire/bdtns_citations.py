"""Reconcile abbreviated BDTNS tablet citations against the BDTNS bibliography.

The existence of a reference and the identification of its work are separate
claims. The record's spelling, year, locator and any direct URL survive intact.
"""
from collections import defaultdict
import csv
from functools import lru_cache
import gzip
import hashlib
from pathlib import Path
import re
from typing import NamedTuple, Optional
import unicodedata
from urllib.parse import quote

from lxml import html

if __package__:
    from .edition_sales import bind_auction
else:
    from edition_sales import bind_auction


BASE = 'https://bdtns.cesga.es/'
BIB = BASE + 'resultado_bibliografia.php?id_bdts='
BROWSE = BASE + 'resultado_bibliografia.php?orden2=asc'
ABBREV = BASE + 'resultado_bibliografia.php?orden=asc'
WORK = BASE + 'resultado_bibliografia_img.php?id_bdts='
WORK_CHECKS = Path(__file__).with_name('bdtns_reviewed.tsv')


@lru_cache(maxsize=1)
def additional_checks():
    """Checks on the bibliography, distinct from each tablet's citation."""
    data = {}
    with WORK_CHECKS.open(encoding='utf-8') as src:
        for r in csv.DictReader(src, delimiter='\t'):
            k = r['bkey']
            if (not re.fullmatch(r'B[0-9]{6}',k) or k in data or
                    r['status'] not in ('candidate','confirmed') or
                    not re.fullmatch(r'[0-9a-f]{64}',r['source_hash']) or
                    not r['url'].startswith('https://')):
                raise ValueError('Check reviewed BDTNS work '+k)
            data[k] = r
    return data


def corroborate(bid, key, ref):
    """Only apply a check to the bibliographic form that was examined."""
    check = additional_checks().get(key)
    if not check or ref.get('key_evidence') or ref.get('key_scope'):
        return
    if (ref.get('authors'),ref.get('year'),ref.get('abbreviation')) != (
            check['author'],check['year'],check['stem']):
        return
    if check['locator'] and check['locator']!=ref.get('reference'):
        return
    printed = {'B000267':'017676', 'B007553':'038104'}
    if key in printed and bid!=printed[key]:
        return
    if hashlib.sha256(ref['citation'].encode()).hexdigest()!=check['source_hash']:
        return
    if ','.join(sorted(ref.get('key_issues',())))!=check['handled']:
        return
    proof = dict(key=check['authority'],url=check['url'],reference=check['reference'],
                 scope=check['scope'],note=check['note'])
    ref['key_evidence'] = proof
    if ref['key_status']=='asserted':
        return
    ref['key_basis'] += ', bibliographic check '+proof['key']
    if check['status']=='confirmed':
        if ref.get('key_issues'):
            proof['source_differences'] = ref.pop('key_issues')
        ref['key_status'] = 'confirmed'


# The CDLI bibliography records some individually numbered references under
# separate publication IDs. Keep this item-level scope and its P identifier.
KYOTO_ENTRIES = {
    '047789': ('2', '02', 'P143195', '49582', 275104916),
    '047790': ('8', '08', 'P143197', '49583', 275104917),
    '041421': ('9', '09', 'P143198', '49584', 275104918),
    '041930': ('A', 'A', 'P145425', '51801', 275107136),
    '047791': ('B', 'B', 'P145426', '51802', 276973830),
    '041962': ('C', 'C', 'P145427', '51803', 275107138),
    '047792': ('D', 'D', 'P145428', '51804', 275107139),
    '047793': ('E', 'E', 'P145429', '51805', 276973832),
    '056019': ('F', 'F', 'P145430', '51806', 275107141),
    '047794': ('G', 'G', 'P145431', '51807', 276973834),
    '047795': ('H', 'H', 'P145432', '51808', 275107143),
    '047796': ('I', 'I', 'P145433', '51809', 275107144),
}


def kyoto_entry(bid, ref):
    item, printed, pid, cdli, link = KYOTO_ENTRIES[bid]
    if (ref.get('authors'),ref.get('year'),ref['designation'])!=(
            'Maekawa, K.','2000','Kyoto 2000 no. '+item):
        return False
    if ref.get('url') and ref['url']!=BIB+bid:
        ref['source_url'] = ref['url']
    name = 'Kyoto2000 no. '+printed
    url = 'https://cdli.earth/publications/'+cdli
    ref.update(key='cdli:'+cdli, url=url, citation='Maekawa, Kazuya, '+name+', 2000',
               key_status='confirmed',key_scope='individual entry',
               key_basis='author, year, exact Kyoto item and CDLI publication on the linked tablet',
               key_evidence=dict(source_id=pid,link_id=link,url=url,reference=name))
    return True


def nisaba_appendix(bid, ref, container):
    """Keep the one BDTNS page distinct from the disputed chapter range."""
    if (bid, ref.get('authors'), ref.get('year'), ref.get('type'), ref['designation']) != (
            '041841', 'Santagati, E.', '2007', 'edition', 'Nisaba 17, p. 123'):
        return False
    if ('Appendix by E. Santagati' not in container
            or not container.endswith('Nisaba. Studi Assiriologici Messinesi 17, Messina 2007')):
        return False
    url = 'https://cdli.earth/publications/54460'
    if ref.get('url'):
        ref['source_url'] = ref['url']
    ref.update(
        key='cdli:54460', url=url, title='A tablet of barley from Ĝirsu',
        citation='Santagati, Elena, “A tablet of barley from Ĝirsu”, Nisaba 17 Appendix, '
                 'Messina 2007, pp. 129–132',
        key_status='candidate',
        key_basis='author, year, named appendix, volume and CDLI publication on the linked tablet',
        key_evidence=dict(source_id='P206359', link_id=275109792, url=url,
                          reference='Nisaba 17 Appendix, pp. 129–132',
                          source_differences=['BDTNS p. 123 differs from the CDLI chapter range']),
        container=dict(key='bdtns:B001095', citation=container, url=WORK+'B001095',
                       key_status='confirmed', key_basis='volume number, year and named appendix'))
    ref.setdefault('key_issues', []).append('locator outside listed page range')
    return True


# The BDTNS works list supplies the edited volume (B007649). A separate
# Orientalist bibliography and the printed chapter identify this contribution.
CULBERTSON = {
    'key': 'ocb:KEI00130343',
    'title': 'Women and Household Dependents in Ur III Court Records',
    'citation': 'Culbertson, Laura, “Women and Household Dependents in Ur III Court Records”, '
                'I. Peled (ed.), Structures of Power: Law and Gender Across the Ancient Near East '
                'and Beyond, Oriental Institute Seminars 12, Chicago 2017, pp. 115–129',
    'url': 'https://ocb.uni-tuebingen.de/Record/KEI00130343/Details',
    'chapter_url': 'https://oi.uchicago.edu/sites/default/files/uploads/shared/docs/Publications/OIS/ois12.pdf#page=124',
    'key_basis': 'author, year, OIS volume and page within chapter 6, KeiBi 76:220',
    'key_status': 'confirmed',
}


# Supplements for articles absent from the BDTNS works list. Each requires
# the named author, year, exact series and volume, and comparable pagination.
ARTICLES = {
    ('Culbertson, L.', '2017', 'OIS 12'): CULBERTSON,
    ('Garfinkle, S.J.', '2026', 'SANER 36'): {
        'key': 'doi:10.1515/9781501520358-011',
        'doi': '10.1515/9781501520358-011',
        'title': 'Merchants on the Frontier: Patterns of Non-institutional Activity at Irisaĝrig, '
                 'Socio-economic Networks and the Growth of State Power in Early Mesopotamia',
        'citation': 'Garfinkle, Steven J., “Merchants on the Frontier”, M. Molina and P. Notizia (eds.), '
                    'New Perspectives on the History of Early Mesopotamia: The Region of Irisagrig '
                    'and Malgum, Studies in Ancient Near Eastern Records 36, De Gruyter 2026, pp. 217–226',
        'url': 'https://doi.org/10.1515/9781501520358-011',
        'key_basis': 'author, year, SANER volume and page within publisher’s chapter range',
        'key_status': 'confirmed',
    },
    ('Hillard, K.', '1994', 'ASJ 16'): {
        'key': 'cdli:1656406',
        'title': 'Corrections and additions to "Collations to the Rosicrucian and Stanford University texts in SET" (ASJ 15)',
        'citation': 'Hillard, Kent G., “Corrections and additions to "Collations to the Rosicrucian '
                    'and Stanford University texts in SET" (ASJ 15)”, Acta Sumerologica 16 (1994) 308–319',
        'url': 'https://cdli.earth/publications/1656406',
        'key_basis': 'author, year, ASJ volume and cited page within CDLI article 1656406',
        'key_status': 'confirmed',
    },
}

# Each item is identifiable in the authorized 2017 reprint. The reprint
# supplies a check on the article, not on the original pagination.
CIVIL_ITEMS = {
    '000234': ('p. 262', 'BM 17759', 'pp. 162–163, item 1'),
    '001117': ('p. 263', 'HLC 245', 'pp. 163–164, item 3'),
    '005710': ('p. 263', 'ITT 5 6856', 'p. 163, item 2'),
}


# Brill's public list of texts provides titles, numbers and links. Its reader
# requires separate access. The print page and contributor are BDTNS claims.
COS_INDEX = 'https://scholarlyeditions.brill.com/cso/list-of-texts/'
COS_SECTIONS = {
    '135A': 'The Marriage of Ur-Nanše and Šašunigin',
    '135B': 'The Marriage of Puzur-haya and Ubartum',
    '136F': 'A Loan of Silver to Ur-Enlila',
    '142': 'A Functional Courtcase',
}


def scripture_section(ref, container):
    """Keep the editor's volume distinct from a numbered contribution."""
    hit = re.fullmatch(r'3\.(\d+[A-Z]?),? p\. \d+', ref.get('reference', ''))
    if not (hit and ref.get('year') == '2003'
            and 'The Context of Scripture. Volume III' in container
            and publication_year(container, '2003')):
        return
    title = COS_SECTIONS.get(hit[1])
    ref['container'] = dict(key='bdtns:B006174', citation=container, url=WORK+'B006174',
                            key_status='confirmed' if title else 'candidate',
                            key_basis='COS volume number and year')
    if not title:
        return
    key = 'urn:cts:suxLit:cso-sux.3-'+hit[1]+'.cso-1-tr1-eng'
    if ref.get('url'):
        ref['source_url'] = ref['url']
    ref.update(key=key, title=title, key_status='confirmed',
               key_basis='volume and section number in Brill’s public list of texts',
               key_evidence=dict(url=COS_INDEX, reference='3.'+hit[1],
                                 scope='title, section number and reader link only',
                                 note='Contributor and printed page from BDTNS. Reader text not consulted.'),
               citation='“'+title+'”, The Context of Scripture III, 3.'+hit[1]+', Leiden 2003',
               url='https://scholarlyeditions.brill.com/reader/'+quote(key+':1', safe='')+'/')


def clean(s):
    return ' '.join((s or '').split())


def bibliography(data):
    doc = html.fromstring(data.decode('utf-8', 'replace'))
    result = {}
    for link in doc.xpath('//a[contains(@onclick,"idbibliografia=B")]'):
        key = re.search(r'idbibliografia=(B[0-9]+)', link.get('onclick'))[1]
        entry = clean(link.xpath('ancestor::td[1]')[0].text)
        if entry and '�' not in entry:
            result[key] = entry
    return result


# Typography is folded solely for lookup. Keep diacritics and token boundaries.
MARKS = str.maketrans('’‘“”„–—‐‑', "''\"\"\"----")


def folded(s):
    return unicodedata.normalize('NFC', s).casefold().translate(MARKS)


def unpad(s):
    return re.sub(r'\b0+(?=[0-9])', '', s)


def author_matches(author, citation):
    """Allow omitted conjunctions and abbreviated initials in combined credits."""
    if not author or not citation:
        return False
    author, citation = author.translate(MARKS), citation.translate(MARKS)
    if citation.startswith(author+','):
        return True
    parts = re.split(r', (?:and )?', author)
    available = re.split(r', (?:and )?', citation, maxsplit=len(parts))
    if len(parts) % 2 or len(available) <= len(parts):
        return False
    for i, part in enumerate(parts):
        if part == available[i]:
            continue
        if i % 2 == 1 and part.endswith('.') and available[i].startswith(part):
            continue
        return False
    return True


def reordered_authors(author, citation):
    """Some multi-author credits list precisely the same people in another order."""
    parts = re.split(r', (?:and )?', author)
    if len(parts) < 4 or len(parts) % 2:
        return False
    names = re.split(r', (?:and )?', citation, maxsplit=len(parts))
    if len(names) != len(parts)+1:
        return False
    return sorted(zip(parts[::2], parts[1::2])) == sorted(zip(names[::2], names[1::2]))


# Reviewed differences in the author strings found on the two BDTNS pages.
# Restrict to the particular work. Require title/volume plus year or pagination.
AUTHOR_VARIANTS = {
    ('Lafont, S.', 'B007436'): '[Démare]-Lafont, S.',
    ('Proust, C.', 'B006589'): 'Proust, Ch.',
    ('Allred, L.', 'B000950'): 'Allred, LB.',
    ('Allred, L.', 'B005762'): 'Allred, LB.',
    ('Lehmann, U.', 'B007252'): 'Lehman, U.',
    ('Meakawa, K.', 'B001146'): 'Maekawa, K.',
    ('Strand, E.A., Cybulska, M.', 'B006556'): 'E.A. Strand, and M. Cybulska',
    ('Lambert, M.', 'B000414'): 'Virolleaud, C., and Lambert, M.',
    ('Jacobsen, T.', 'B000247'): 'Jacobsen, Th.',
    ('Fales, F.M., et al.', 'B007741'): 'Fales, F.M., Del Fabbro, R.',
    ('Deonna, W.', 'B007696'): 'Deonna, W',
    ('Graef, K. De', 'B001226'): 'De Graef, K.',
    ('Graef, K. De', 'B007240'): 'De Graef, K.',
    ('Neumann, G.', 'B007488'): 'Neumann, H.',
    ('Al-Rawi, F.', 'B000874'): 'Rawi, F. al-',
    ('Pettinato, G., Picchioni, S.A., Waetzoldt, H.', 'B000520'):
        'Pettinato, G., and Picchioni, S.A. (in collaborazione con H. Waetzoldt)',
    ('Capitani, M.', 'B000903'): 'Milone, M.E., Spada, G., and Capitani, M.',
    ('Sharlach, T.M.', 'B005769'): 'Sharlach, T.',
    ('Sharlach, T.M.', 'B006056'): 'Sharlach, T.',
    ('Bauer, J.', 'B006702'): 'Bauer, T.',
    ('Alivernini, S., Greco, A.', 'B006832'): 'Foster, B.R., Alivernini, S., and Greco, A.',
}


YEAR = re.compile(r'(?<!\d)(?:18|19|20)\d\d(?:[-–]\d{1,4})?(?!\d)')


def interval(start, end=''):
    """Interpret 255–80 and 1910–14 while retaining the source strings."""
    if end:
        end = start[:max(0, len(start)-len(end))] + end
    return int(start), int(end or start)


@lru_cache(maxsize=4096)
def citation_year(citation):
    # Avoid a reviewed book's year, dates in URLs and earlier editions in
    # trailing parentheses. The result is only evidence for matching works.
    text = re.sub(r'https?://\S+', '', citation).split(' [= ', 1)[0].strip()
    text = re.sub(r'(?<=\d{4}) \(\d{4}\)\.?$', '', text)
    years = list(YEAR.finditer(text))
    if not years:
        return ''
    last = years[-1]
    return last[0] + ('+' if text[last.end():].startswith(('--','––')) else '')


def publication_year(citation, year):
    cited = citation_year(citation)
    if not cited or not YEAR.fullmatch(year):
        return False
    low, high = interval(*re.split('[-–]', year))
    if cited.endswith('+'):
        return low >= int(cited[:-1])
    first, last = interval(*re.split('[-–]', cited))
    return max(first, low) <= min(last, high)


# The bibliography uses disjoint runs (e.g. 77-90, 135-146) and sometimes
# distinguishes languages. Plate numbers and a total such as "19 pp." are
# not ranges. Only compare explicit page locators, never edition numbers.
PAGE_RANGE = r'\d+(?:\s*[-–—]\s*\d+)?'
PAGES = re.compile(r'\bpp?\.\s*('+PAGE_RANGE+r'(?:\s*[,;+]\s*'+PAGE_RANGE+r')*)')
BIB_PAGES = re.compile(
    r'(?:\((?:18|19|20)\d\d(?:[-–]\d+)?\)|\bpp\.)\s+'
    r'(\d+(?:[-–]\d+)?(?:\s*\[[^]]+\])?(?:[,;] *\d+(?:[-–]\d+)?(?:\s*\[[^]]+\])?)*)'
    r'(?=$|[.,;+ ](?! *pp\.))')


@lru_cache(maxsize=4096)
def pagination(citation):
    match = BIB_PAGES.findall(citation)
    if not match:
        return ()
    return tuple(interval(x, y) for x, y in re.findall(r'(?:^|[,;] *)(\d+)(?:[-–](\d+))?', match[-1]))


def page_match(citation, reference):
    pages = [interval(*re.split(r'\s*[-–—]\s*', span))
             for group in PAGES.findall(reference) for span in re.split(r'\s*[,;+]\s*', group)]
    ranges = pagination(citation)
    if not pages or not ranges:
        return None
    return all(any(a <= start <= end <= b for a, b in ranges) for start, end in pages)


def plate_match(citation, reference):
    """Some references give only a plate, with Roman numerals in the bibliography."""
    plate = re.search(r'\bpl\. (\d+)\b', reference)
    span = re.search(r'\bpls?\. (\d+|[ivxlcd]+)[-–](\d+|[ivxlcd]+)\b', citation, re.I)
    if not plate or not span:
        return None

    def numeric(s):
        if s.isdigit():
            return int(s)
        digits = {'i':1, 'v':5, 'x':10, 'l':50, 'c':100, 'd':500}
        nums = [digits[x] for x in s.lower()]+[0]
        return sum(a if a >= b else -a for a, b in zip(nums, nums[1:]))

    return numeric(span[1]) <= int(plate[1]) <= numeric(span[2])


# Handle explicit locators before consulting the abbreviations index. A year
# and article number in an electronic journal identify the work itself.
ELECTRONIC = re.compile(r'(.+? (?:19|20)\d{2}):\s*(\d+\b.*)')
LABEL = (r'(?:pp?\.|pls?\.|nos?\.|fig\.|Abb\.|Taf\.|Tf\.|T\.|T(?=\d)|Ashm\.|Ch\.|App\.|'
         r'§|Bod\.|(?:BM|NBC|YBC|T|Table|Ex|exhibit) (?=\d))')
DELIMITER = re.compile(r'[,;] (?=(?:'+LABEL+r'|\d|[IVX]+, p\.))| (?='+LABEL+r')')
SERIES = re.compile(r'(.+) (\d+(?:[/-]\d+)*|[IVX]+(?:/\d+)?)')
# Historical references also occur in compressed forms without "p." or "no.".
# Limit these splits to attested headings. No implied page marker is inserted.
PACKED = re.compile(
    r'(AuOr 17-18|AuOr\. Suppl\. 11|Studies Sigrist|Studies Greenfield|'
    r'Studi Mayer|DAA 1|Fs\. Owen|BSA 3|AnOr 45|Letters) (\d+.*)'
)
ARCHIVE_ITEM = re.compile(r"(Farmer's Instructions) (\d+(?:\.\d+)+)")
AUCTION_LOCATORS = re.compile(
    r"(Sotheby's \d{4}\.\d\d\.\d\d [A-Z]\d+) (L\d+(?: \d+)?)"
    r"|(Kleinanzeigen \d{4}\.\d\d\.\d\d) (#\d+)"
    r"|(Bonhams \d+) (L\. \d+ \d+)"
    r"|(BC Galleries) (x\d+(?: \d+)?)"
    r"|(Edgar L\. Owen Ltd) (B\d+)"
    r"|(Gili_senove Delcampe) (#\d+)"
    r"|(Ifergan Gallery|Subastas Durán - Ifergan|Artemission\.com) (\d+(?:\.\d+)?)"
)
COMPONENT_MARK = re.compile(r'\s*[+=]\s*(?=[A-Z]{2,} \d+ \d+)')
# Reviewed, volume-specific titles from the BDTNS bibliography. A year in a
# combined citation may describe only one volume, so it cannot be propagated.
COMPONENT_WORKS = {
    'ITT 1': ('B001173', 'Tello conservées au Musée Impérial Ottoman 1'),
    'ITT 2': ('B000050', 'Tello conservées au Musée Impérial Ottoman 2'),
    'ITT 3': ('B000071', 'Tello conservées au Musée Impérial Ottoman 3'),
    'ITT 4': ('B000068', 'Tello conservées au Musée Impérial Ottoman IV'),
    'ITT 5': ('B000143', 'Tello conservées au Musée Impérial Ottoman 5'),
    'HLC 1': ('B005778', 'Temple Archives of Telloh, Part I'),
    'HLC 2': ('B005779', 'Temple Archives of Telloh, Part II'),
    'HLC 3': ('B005780', 'Temple Archives of Telloh, Part III'),
}


# The bibliography gives a Roman numeral for ITT IV and names the Testi part
# of SVS I without its part number. Independent catalogue descriptions supply
# the missing correspondence. See bibliography.jsonl.gz for the full records.
REVIEWED_PARTS = {
    ('Delaporte, L.', '1912', 'ITT 4', 'B000068'): (
        'Inventaire des tablettes de Tello conservées au Musée Impérial Ottoman IV.',
        'bnf:cb32008279d', 'https://catalogue.bnf.fr/ark:/12148/cb32008279d', 'Tome IV'),
    ('Pettinato, G., Waetzoldt, H.', '1985', 'SVS I/1', 'B000973'): (
        'Tempelurkunden aus Telloh. Testi, Studi per il Vocabolario Sumerico I,',
        'k10plus:253214556', 'https://opac.k10plus.de/DB=2.299/PPNSET?PPN=253214556', '1,1 Testi'),
}


def locator(name, abbrevs):
    """Split only at an explicit locator or after a recognized series label."""
    article = ELECTRONIC.fullmatch(name)
    if article:
        return article.groups()
    if name in abbrevs:
        return name, ''
    packed = PACKED.fullmatch(name)
    if packed:
        return packed.groups()
    section = ARCHIVE_ITEM.fullmatch(name)
    if section:
        return section.groups()
    sale = AUCTION_LOCATORS.fullmatch(name)
    if sale:
        return tuple(v for v in sale.groups() if v)
    if name == 'Rochester XX1':
        return 'Rochester', 'XX1'
    labelled = re.fullmatch(r'(AAICAB 1/4), ((?:TCICA|Letailleur|Ruddy) \d+)', name)
    if labelled:
        return labelled.groups()
    numbered = re.fullmatch(
        r"(L'uomo|ANESJ|I-A-120|James Madison University|NM|FLP|BDTNS) "
        r"((?:II-)?\d+(?:[.-]\d+)*(?: \((?:unpubl\.|Faux)\))?)", name)
    if numbered:
        return numbered.groups()
    inscription = re.fullmatch(r'(RIM) (E3/2\.\d+(?:\.\d+)+.*)', name)
    if inscription:
        return inscription.groups()
    roman = re.fullmatch(r'(MVN \d+) ([IVXLC]+[-–][IVXLC]+\b.*)', name)
    if roman:
        return roman.groups()
    explicit = re.fullmatch(r'(CDLI|Zenodo|eBay|Owen|EAH) ((?:P?\d).*)', name)
    if explicit:
        return explicit.groups()
    # Oppenheim's catalogue uses lettered groups (J 08, KK24, X 5, Bab 13).
    group = re.fullmatch(r'(AOS 32) ([A-Za-z]+ ?\d+.*)', name)
    if group:
        return group.groups()
    appendix = re.fullmatch(r'(MVN 11) ([A-Z]{1,2})', name)
    if appendix:
        return appendix.groups()
    auction = re.fullmatch(r'(.+?) (Lot \d+.*)', name)
    if auction:
        return auction.groups()
    pair = DELIMITER.split(name, maxsplit=1)
    # "TCTI 1 00628, p. 34" names item 00628 in volume 1. The item is
    # part of the locator, whereas the 2 in "ASJ 2, p. 206" is the volume.
    for number in reversed(list(re.finditer(r' (?=\d)', pair[0]))):
        stem = name[:number.start()]
        if len(pair) == 2 and not re.search(r'\d', stem) and stem != 'COS':
            continue
        serial = SERIES.fullmatch(stem)
        if unpad(stem) in abbrevs or (serial and serial[1] in abbrevs):
            return stem, name[number.end():]
    if len(pair) == 2:
        return pair
    return name, ''


def token(text, phrase):
    # In particular, volume 7 cannot stand in for volume 17 or 7/2.
    return re.search(r'(?<!\w)' + re.escape(phrase) + r'(?!\w|[/\-]\d)', text) is not None


def title_cues(stem, abbrevs):
    """Bibliographic signals independent of author, year and cited page."""
    name = unpad(stem)
    name = {'AuOr. Suppl. 11':'AuOr Suppl. 11', 'Fs. Owen':'Studies Owen'}.get(name,name)
    catalogue_label = name
    if name == 'Corrigenda for PTST 2':
        yield 'manuscript title', folded(name)
        return
    # These numbered parts have a common title. Require the number in the
    # bibliographic entry even when one author/year pair appears unique.
    if name in ('TCTI 1', 'TCTI 2', 'TCTI 3'):
        volume = {'TCTI 1': 'I', 'TCTI 2': 'II', 'TCTI 3': 'III'}[name]
        yield 'volume', folded("Dynastie d'Ur. "+volume)
        return
    if name in ('HLC 1', 'HLC 2', 'HLC 3'):
        volume = {'HLC 1': 'I', 'HLC 2': 'II', 'HLC 3': 'III'}[name]
        yield 'volume', folded('Temple Archives of Telloh, Part '+volume)
        return
    if name.startswith('CT '):
        for expansion in sorted(abbrevs.get(name, ())):
            part = re.search(r'in the British Museum\. Part [IVXLC]+\b', expansion)
            if part:
                yield 'volume', folded(part[0])
                return
    # The abbreviated table occasionally describes a whole set. Restrict
    # the corresponding expansions to the cited volume or named title.
    reviewed = {
        'AION 31': 'Annali Istituto Universitario Orientale 31',
        'Nisaba 3-2': 'Girsu Messenger Texts in the British Museum [M. Capitani]',
        'DAA 1': 'De Anatolia Antiqua. Eski Anadolu I',
        'Dynastie Chald.': 'Une dynastie chaldéenne',
        'Letters': 'Letters from Early Mesopotamia',
        'AAICAB 1/1': '(AAICAB). I. Les Sources',
        'AAICAB 1/2': '(AAICAB). II. Les Sources',
        'CRRAI 40': 'Houses and Households in Ancient Mesopotamia',
        'SVS I/1': 'Studi per il Vocabolario Sumerico I',
        'ITT 4': 'Inventaire des Tablettes de Tello conservées au Musée Impérial Ottoman IV',
        'ITT 2/1': 'Inventaire des Tablettes de Tello conservées au Musée Impérial Ottoman 2',
        'SJMRC 8': 'Studies of the Jewish Music Research Centre 8',
        'TSDU': "Textes sumériens de la IIIe dynastie d'Ur",
        'CTNMC': 'Cuneiform Texts in the National Museum Copenhagen',
        'Fs. Wilcke': 'Festschrift für Claus Wilcke',
        'BGDLWU 37': 'Bulletin of the Graduate Division of Literature of Waseda University, Post Graduate Course: Philosophy-History 37',
        'Mél. Laroche': 'Florilegium Anatolicum: Mélanges offerts à Emmanuel Laroche',
        'UNL 2': 'Untersuchungen zur neusumerischen Landwirtschaft. I. Die Felder. 1-2',
        'Nisaba 31-2': 'Nisaba. Studi Assiriologici Messinesi 31',
        'COS': 'The Context of Scripture',
        'Métal': 'Le travail du métal au pays de Sumer',
        'REFEMA, Ur III': '(REFEMA)',
        'Sumerisch III': 'Band III. Die Texte in Bearbeitung',
        "Sauren's ms": 'Unpublished cuneiform tablets copied by Herbert Sauren',
    }
    if name in reviewed:
        yield 'reviewed abbreviation', folded(reviewed[name])
    if name in ('UCP 9/2 1', 'UCP 9/2 2'):
        yield 'volume', folded('University of California Publications in Semitic Philology 9/2')
        return
    if name == 'Unpub. Ms.':
        yield 'manuscript type', 'unpubl. ms.'
    name = re.sub(r', (?:Ph\.D\. )?Diss\.?$', '', name)
    series = SERIES.fullmatch(name)
    if series:
        journal, volume = series.groups()
        # The full title may be supplied instead of its abbreviation.
        if len(journal) >= 4:
            yield 'volume', folded(name)
        elif len(journal) >= 2 and journal in abbrevs:
            yield 'abbreviated journal', folded(name)
        for expansion in sorted(abbrevs.get(journal, ())):
            journal_title = expansion.partition(',')[0].partition(' (=')[0]
            if volume.isdigit() and len(volume) == 4:
                # JRAS is frequently cited by year instead of volume.
                yield 'journal by year', folded(journal_title)
            for part in dict.fromkeys([journal_title]+re.split(r'\. | – | / ', journal_title)):
                if len(part) >= 4:
                    yield 'volume', folded(part+' '+volume)
    elif len(name) >= 7:
        # A plain short title can be a supplied name or a title fragment.
        yield 'title' if len(name) >= 12 else 'short title', folded(name)
    for expansion in sorted(abbrevs.get(catalogue_label, ())):
        for part in expansion.split(', ')[1:]:
            if len(part) >= 18 and not re.search(r'\b\d{4}$', part):
                yield 'expanded title', folded(part)


def support(citation, cues, article):
    # A title inside the article, e.g. the object of a review, is not the
    # title of its host journal or book. Search the host after the close quote.
    text = folded(citation)
    if 'unpubl. ms.' in text:
        for kind, cue in cues:
            if kind == 'manuscript title' and ', "'+cue+'", ' in text:
                return kind
    if '", ' in text:
        text = text.rsplit('", ', 1)[1]
    for kind, cue in cues:
        if article:
            if kind == 'volume' and re.search(r'(?<!\w)'+re.escape(cue)+r':\s*0*'+article+r'\b', text):
                return 'journal and article number'
        elif kind == 'abbreviated journal':
            if re.match(re.escape(cue)+r' \(\d{4}\)',text):
                return kind
        elif token(text, cue):
            return kind
        elif kind == 'volume' and re.search(r'(?<!\w)'+re.escape(cue)+r'/\d+ \(', text):
            return 'volume with issue'
    return ''


class Candidate(NamedTuple):
    key: str
    alias: bool
    signal: str
    date: bool
    pages: Optional[bool]
    plates: Optional[bool]


class Works:
    def __init__(self, cache):
        self.catalogue = bibliography((cache/'allbib').read_bytes())
        doc = html.fromstring((cache/'abbrevbib').read_bytes().decode('utf-8', 'replace'))
        self.abbrevs = defaultdict(set)
        for cell in doc.xpath('//td[@width="20%"]'):
            label = clean(cell.text)
            if label and cell.getnext() is not None:
                title = clean(cell.getnext().text)
                self.abbrevs[label].add(title)
                if label == 'NSGU / NSGU 2':
                    for alias in label.split(' / '):
                        self.abbrevs[alias].add(title)
                elif label == 'SA' and 'Šumer et Akkad' in title:
                    self.abbrevs['ŠA'].add(title)
        self.records = {}
        for file in sorted((cache/'bib').glob('*.html.gz')):
            entries = bibliography(gzip.decompress(file.read_bytes()))
            self.records[file.name[:6]] = entries
            self.catalogue.update(entries)

    @lru_cache(maxsize=4096)
    def by_author(self, author):
        # A few reference rows end a multi-author list with an extra comma.
        author = author.rstrip(',')
        surnames = tuple(re.split(r', (?:and )?', author.translate(MARKS))[::2])
        hits = {}
        for key, text in self.catalogue.items():
            if text.startswith(surnames) or ('’' in text[:28] and text[:28].translate(MARKS).startswith(surnames)):
                if author_matches(author, text):
                    hits[key] = False
                elif reordered_authors(author, text):
                    hits[key] = True
        for (label, key), prefix in AUTHOR_VARIANTS.items():
            if label == author and self.catalogue.get(key, '').startswith(prefix+','):
                hits.setdefault(key, True)
        return tuple(hits.items())

    @lru_cache(maxsize=16384)
    def by_title(self, author, stem, article):
        cues = tuple(title_cues(stem, self.abbrevs))
        hits = tuple((key, alias, signal) for key, alias in self.by_author(author)
                     if (signal := support(self.catalogue[key], cues, article)))
        # A series title may repeat across volumes issued in the same year.
        precise = tuple(row for row in hits if row[2] in ('volume', 'volume with issue'))
        return precise or hits

    def components(self, bid, designation):
        """Preserve each exact volume and locator in a compound reference."""
        for part in COMPONENT_MARK.split(designation):
            match = re.fullmatch(r'([A-Z]{2,} \d+) (\d+.*)',part)
            if not match:
                yield dict(designation=part,url=BIB+bid)
                continue
            stem, number = match.groups()
            entry = dict(designation=part,abbreviation=stem,reference=number,url=BIB+bid)
            key, title = COMPONENT_WORKS.get(unpad(stem), ('',''))
            citation = self.catalogue.get(key,'')
            if citation and token(folded(citation),folded(title)):
                entry.update(key='bdtns:'+key,key_status='confirmed',url=WORK+key,citation=citation,
                             key_basis='named volume in compound citation and checked series title and volume')
                if year := citation_year(citation):
                    entry['year'] = year
            yield entry

    def ra57_components(self, bid):
        """P108785 has two article-specific links for one combined page label."""
        for key, author, words, ref, cdli, link, reported in (
                ('B001202', 'Lambert, M.', "L'usage de l'argent-métal à Lagash",
                 'p. 89', '1650941', 276978927, '89, 1'),
                ('B000376', 'Fish, T., and Lambert, M.', "'Vérification' dans la bureaucratie sumérienne",
                 'p. 095 no. 2', '1644530', 276978925, '95 no. 2')):
            entry = dict(designation='RA 57, '+ref, abbreviation='RA 57', reference=ref, url=BIB+bid,
                         key_evidence=dict(key='cdli:'+cdli, source_id='P108785', link_id=link,
                                           reference=reported, url='https://cdli.earth/publications/'+cdli))
            citation = self.catalogue.get(key,'')
            if (citation.startswith(author+',') and words in citation and 'Orientale 57 (1963)' in citation
                    and page_match(citation, ref) is True):
                entry.update(key='bdtns:'+key, authors=author, year='1963', citation=citation, url=WORK+key,
                             key_status='confirmed', key_basis='CDLI article link and matching RA 57 page range')
            yield entry

    def fish_components(self, bid):
        """One CDLI reference reports both pages. Match each to its article."""
        if bid=='024153':
            pid, link, reported = 'P116038', 276480818, '79+106'
            parts = [('MCS 6', 'p. 79', 'B000326', 'Manchester Cuneiform Studies 6 (1956)', '78-84'),
                     ('MCS 6', 'p. 106', 'B000328', 'Manchester Cuneiform Studies 6 (1956)', '104-113')]
        else:
            pid, link, reported = 'P116085', 276865982, '214+MCS 8,60 H 6334'
            parts = [('JSS 1', 'p. 214', 'B000322', 'Journal of Semitic Studies 1 (1956)', '206-215'),
                     ('MCS 8', 'p. 60 H6334', 'B000344', 'Manchester Cuneiform Studies 8 (1958)', '50-82')]
        for stem, ref, key, host, pages in parts:
            entry = dict(designation=stem+', '+ref, abbreviation=stem, reference=ref, url=BIB+bid,
                         key_evidence=dict(source_id=pid, link_id=link, reference=reported,
                                           scope='compound CDLI reference'))
            citation = self.catalogue.get(key,'')
            if (citation.startswith('Fish, T.,') and host+' '+pages in citation
                    and page_match(citation, ref) is True):
                entry.update(key='bdtns:'+key, authors='Fish, T.', year=citation_year(citation),
                             citation=citation, url=WORK+key, key_status='confirmed',
                             key_basis='Fish, journal volume, article page range and CDLI locator')
            yield entry

    def identify(self, bid, ref, local_keys):
        """Return at most one key, with the evidence for that particular link."""
        author, year = ref.get('authors',''), ref.get('year','')
        name = ref['designation']
        stem, reference = locator(name, self.abbrevs)
        if reference:
            ref.update(abbreviation=stem, reference=reference)
        elif name == 'Unpub. Ms.':
            ref['locator_status'] = 'not supplied'
        if (bid, author, year, name) == ('012174', 'Lambert, M.', '1963', 'RA 57, p. 89+095 no. 2'):
            ref['components'] = list(self.ra57_components(bid))
            ref['key_issues'] = ['combined designation spans two articles with different author lists']
        elif author=='Fish, T.' and year=='1956' and (bid,name) in (
                ('024153','MCS 6, p. 79+106'),
                ('024200','JSS 1, p. 214 + MCS 8, p. 60 H6334')):
            ref['components'] = list(self.fish_components(bid))
            ref['key_issues'] = ['combined designation spans two articles']
            if bid=='024200':
                ref['key_issues'].append('MCS 8 article dated 1958, JSS 1 article dated 1956')
        if ref.get('components'):
            if local_keys:
                ref['key_scope'] = 'image credit'
            else:
                return
        parts = re.findall(r'[+=]\s*([A-Z]{2,} \d+) \d+', reference)
        compound = any(part != stem for part in parts)
        if compound:
            ref.setdefault('key_issues', []).append('designation spans multiple volumes')
            ref['components'] = list(self.components(bid, name))
            if local_keys:
                ref['key_scope'] = 'image credit'
        if len(local_keys) > 1:
            ref['credit_keys'] = sorted('bdtns:'+k for k in local_keys)
        if len(local_keys) == 1:
            return next(iter(local_keys)), 'asserted', 'image credit for this designation'
        if not author or not year or compound:
            return
        # A photograph can cite a different work from the edition, even if
        # it contains the edition's whole designation. Never substitute one
        # for the other on the strength of the cited title alone.
        if not local_keys and ref.get('type')=='photo':
            rays = self.catalogue.get('B005842','')
            if (author, year, name)==('Owen, D.I.','2007','MVN 15 364 x-rays (unpubl.)') and (
                    rays.startswith('Owen, D.I., "x-rays images of MVN 15 364 (envelope)", 2007,')
                    and (bid not in self.records or 'B005842' in self.records[bid])):
                return 'B005842', 'confirmed', 'author, year, x-ray photographs and exact MVN item'
            if name=='BDTNS '+bid and ref.get('url') in (BASE+bid, 'http://bdtns.cesga.es/'+bid):
                ref['reference_scope'] = 'photograph credited to the BDTNS record itself'
                return
            if '(unpubl.)' in name:
                return
            if (bid, author, year, name) == ('196727', 'Lecompte, C.', '2017',
                                             'M. de Genouillac collection no. 12 unpubl.'):
                if self.catalogue.get('B006694', '').startswith(
                        'Lecompte, C., Pictures of the tablets of Michel de Genouillac collection, '
                        'unpubl. ms., 2016 [sent to M. Molina by C. Lecompte, 2016.03.26]'):
                    return 'B006694', 'candidate', 'author, collection and unpublished photographs, year differs'
        if (not local_keys and bid in CIVIL_ITEMS and (author, year, stem) == ('Civil, M.', '1999', 'CRRAI 48')
                and (bid not in self.records or 'B000870' in self.records[bid])):
            expected, item, reprint = CIVIL_ITEMS[bid]
            article = self.catalogue.get('B000870', '')
            if (reference == expected and article.startswith('Civil, M., "Of Reed Fences and Furrows"')
                    and 'XLI.' in article and publication_year(article, year)
                    and page_match(article, reference) is True):
                ref['key_issues'] = ['CRRAI 48 conflicts with CRRAI 41 (BBVO 18) in the reprint']
                ref['key_evidence'] = dict(key='handle:2445/129686', url='https://hdl.handle.net/2445/129686',
                                           reference='I.14, '+reprint, item=item)
                return 'B000870', 'candidate', 'same tablet in the 2017 reprint, author, year, page in range'
        # A few collation rows give an inventory number in place of a title.
        # Require the matching collection and work type, and expose the
        # resulting association only as a candidate.
        if not local_keys and bid not in self.records and stem=='BM':
            index = {
                ('Langa Morales, C.', '2015', 'collation'):
                    ('B006559','Unpublished collations of Ur III texts from the British Museum'),
                ('Such-Gutiérrez, M.', '2005', 'edition'):
                    ('B000995','Texts from the British Museum'),
                ('Flores, M.', '2025', 'study'):
                    ('B007585','BM 18744'),
            }
            if entry := index.get((author,year,ref.get('type'))):
                key, title = entry
                citation = self.catalogue.get(key,'')
                if (re.fullmatch(r'\d{6}(?: \(unpubl\.\))?', reference)
                        and citation == author+', '+title+', unpubl. ms., '+year):
                    if key=='B007585':
                        if reference=='018744 (unpubl.)':
                            return key, 'candidate', 'author, year, unpublished manuscript and exact inventory number'
                    elif key=='B006559' or reference.endswith(' (unpubl.)'):
                        return key, 'candidate', 'author, year, British Museum inventory and unpublished work type'
        if author == 'Molina, M.' and not local_keys and bid not in self.records:
            yale = self.catalogue.get('B006839', '')
            bm = self.catalogue.get('B000991', '')
            if (ref.get('type') == 'collation' and stem in ('YBC', 'NBC', 'MLC')
                    and any('Yale' in s for s in self.abbrevs.get(stem, ()))
                    and yale.startswith(author+', Transliterations and collations')
                    and 'Yale Babylonian Collection' in yale and publication_year(yale, year)):
                return 'B006839', 'candidate', 'author, year, collation, Yale collection'
            if (re.fullmatch(r'BM (?:I|II|III|IV)', stem)
                    and ('(unpubl.)' in reference or
                         (ref.get('type') == 'collation' and re.fullmatch(r'p\. \d+ BM \d+', reference)))
                    and bm.startswith(author+', Cuneiform Tablets from the British Museum, unpubl. ms., 4 vols.')
                    and publication_year(bm, year)):
                return 'B000991', 'candidate', 'author, year in range, British Museum volume and manuscript or collation'
            if (stem=='BM IV' and year=='2017' and ref.get('type') in ('collation','edition')
                    and (bid,reference) in (('035309','p. 34 BM 012295'),('040948','p. 34 BM 019472'),
                                            ('041835','p. 33-34 BM 021132'),('068744','p. 37 BM 109497'),
                                            ('068750','p. 37 BM 109505'),('066789','p. 35 BM 094080'),
                                            ('067158','p. 36 BM 094972'),('065777','p. 36 BM 088657'),
                                            ('067819','p. 36 BM 096072'))
                    and bm == author+', Cuneiform Tablets from the British Museum, unpubl. ms., 4 vols., 1996-2015'):
                return 'B000991', 'candidate', 'author, British Museum volume IV and manuscript locator, date outside range'
            if (stem == 'BM' and ref.get('type') == 'collation'
                    and re.fullmatch(r'\d{6} \(unpubl\.\)', reference)
                    and any('British Museum' in s for s in self.abbrevs.get(stem, ()))
                    and bm.startswith(author+', Cuneiform Tablets from the British Museum, unpubl. ms., 4 vols.')
                    and publication_year(bm, year)):
                return 'B000991', 'candidate', 'author, year in range, unpublished British Museum collation, no volume given'
        if (stem, author, year, reference) == ('JAC 26', 'Liu, C.', '2013', 'p. 136-139'):
            review = self.catalogue.get('B006475', '')
            if (review.startswith('Liu, C., "[Review of] T. Ozaki and M. Sigrist, Tablets in Jerusalem')
                    and review.endswith('Journal of Ancient Civilizations 28 (2013) 136-139')):
                ref['key_issues'] = ['journal volume 26 differs from bibliography volume 28']
                return 'B006475', 'candidate', 'author, journal, year and exact page range'
        if (stem, author, year) == ('Nisaba 13', 'Pomponio, F., Verderame, L.', '2006'):
            # The volume has a different author. Its number alone does not
            # identify the contribution behind the tablet-level credit.
            volume = self.catalogue.get('B000956', '')
            if (re.fullmatch(r'12[1-9]|13[0-5]', reference)
                    and volume.startswith('Notizia, P., Testi amministrativi Neo-Sumerici da Girsu')
                    and volume.endswith('Nisaba. Studi Assiriologici Messinesi 13, Messina 2006')):
                ref['key_scope'] = 'volume'
                ref['key_issues'] = ['volume author differs from tablet credit']
                return 'B000956', 'candidate', 'volume and year only'
        if (bid, name, author, year) == ('172943', 'Subastas Durán - Ifergan 875304', 'Molina, M.', '2011'):
            if self.catalogue.get('B006191') == (
                    'Molina, M., Cuneiform tablets from Ifergan Gallery deposited at Subastas Durán (Madrid), '
                    'pictured and studied by M. Molina, January-March 2011, unpubl. ms.'):
                return 'B006191', 'confirmed', 'author, year, gallery and auction house in manuscript title'
        if (bid, name, author, year) == ('071100', 'Owen 2001-04', 'Owen, D.I.', '2001'):
            if self.catalogue.get('B001043') == (
                    'Owen, D.I., Ur III Tablets from Various Collections, unpubl. ms. or photographs, 2001--'):
                return 'B001043', 'candidate', 'author, manuscript and numbering pattern, year in range'
        if stem == 'Zenodo':
            direct = [k for k, alias in self.by_author(author) if not alias
                      and re.search(r'10\.5281/zenodo\.'+re.escape(reference)+r'\b', self.catalogue[k])]
            if len(direct) == 1:
                return direct[0], 'confirmed', 'author and Zenodo record number in DOI'
        article = str(int(re.match(r'\d+', reference)[0])) if ELECTRONIC.fullmatch(name) else ''
        candidates = []
        lookup = 'RIME 3/2' if stem == 'RIM' and reference.startswith('E3/2.') else stem
        for key, alias, signal in self.by_title(author, lookup, article):
            citation = self.catalogue[key]
            if stem=='Princeton 2' and key=='B006383' and '"Corrigenda for PTST 2"' in citation:
                # The corrigenda give their parent book in square brackets.
                continue
            if key == 'B000903' and author == 'Capitani, M.' and unpad(stem) != 'Nisaba 3-2':
                continue
            date = publication_year(citation, year)
            pages = page_match(citation, reference)
            plates = plate_match(citation, reference)
            if author == 'Neumann, G.' and key == 'B007488' and (not date or pages is not True):
                continue
            if signal in ('journal by year', 'volume with issue', 'abbreviated journal') and (
                    pages is not True or not date):
                continue
            if signal == 'journal by year' and not publication_year(citation, stem[-4:]):
                continue
            if alias and not date and pages is not True:
                continue
            if not date and pages is False:
                continue
            if local_keys and key not in local_keys:
                continue
            if bid in self.records and key not in self.records[bid]:
                continue
            candidates.append(Candidate(key, alias, signal, date, pages, plates))
        # Prefer page agreement to date when the page disambiguates articles.
        # Leave ties open. No fallback to a unique author/year alone.
        for test in (lambda c: c.pages is True, lambda c: c.pages is not False,
                     lambda c: c.plates is True, lambda c: c.date):
            hits = [c for c in candidates if test(c)]
            if hits:
                candidates = hits
        if len(candidates) != 1:
            return
        key, alias, signal, date, pages, plates = candidates[0]
        if key == 'B006832' and stem == 'Nisaba 31-2':
            ref['key_scope'] = 'volume'
            ref['key_issues'] = ['tablet credit names the second contribution only']
        basis = ['author variant' if alias else 'author', signal]
        if date:
            basis.append('year')
        if pages is True:
            basis.append('cited page in range')
        if plates is True:
            basis.append('cited plate in range')
        if key in local_keys or bid in self.records:
            basis.insert(0, 'image credit' if key in local_keys else 'record bibliography')
            status = 'asserted'
        elif (not alias and date and pages is not False and plates is not False
              and (part := REVIEWED_PARTS.get((author, year, stem, key)))
              and part[0] in self.catalogue[key]):
            ref['key_evidence'] = dict(key=part[1], url=part[2], reference=part[3])
            basis.append('independent volume identification '+part[1])
            status = 'confirmed'
        elif (alias or not date or pages is False or plates is False
              or signal in ('short title', 'manuscript type', 'manuscript title', 'reviewed abbreviation')):
            status = 'candidate'
        else:
            status = 'confirmed'
        return key, status, ', '.join(basis)

    def resolve_rows(self, bid, publications, image_keys):
        """One credit can name a designation shared by different publications."""
        credits = defaultdict(set)
        for ref in publications:
            credits[ref['designation']].add((ref.get('authors'), ref.get('year')))
        for ref in publications:
            name = ref['designation']
            keys = image_keys.get(name, set())
            if keys and len(credits[name]) > 1:
                # The image still carries its own work identifier. Transfer it
                # to a particular row only if both author and date corroborate it.
                named = {k for k in keys
                         if author_matches(ref.get('authors'), self.catalogue.get(k))
                         and publication_year(self.catalogue[k], ref.get('year', ''))}
                if not named:
                    ref['key_issues'] = ['image credit shared by different citation rows']
                keys = named
            self.resolve(bid, ref, keys)

    def resolve(self, bid, ref, local_keys):
        if not local_keys and ref.get('designation', '').startswith('COS 3.'):
            stem, reference = locator(ref['designation'], self.abbrevs)
            if stem == 'COS' and reference:
                ref.update(abbreviation=stem, reference=reference)
                scripture_section(ref, self.catalogue.get('B006174', ''))
                if 'container' in ref:
                    return
        hit = self.identify(bid, ref, local_keys)
        if hit is None:
            if not local_keys and bid in KYOTO_ENTRIES and kyoto_entry(bid,ref):
                return
            if not local_keys and bid == '041841' and nisaba_appendix(bid, ref, self.catalogue.get('B001095','')):
                return
            if not local_keys and ref.get('type') == 'auction':
                bind_auction(bid, ref)
                return
            # A volume may be known even when its chapter is absent from the
            # works list. Keep the expansion separate from any author claim.
            stem = ref.get('abbreviation', ref['designation'])
            article = ARTICLES.get((ref.get('authors'), ref.get('year'), stem))
            if (not local_keys and article
                    and page_match(article['citation'], ref.get('reference', '')) is True):
                if ref.get('url') and ref['url'] != BIB+bid:
                    ref['source_url'] = ref['url']
                ref.update(article)
                return
            titles = self.abbrevs.get(unpad(stem), ())
            if len(titles) == 1:
                ref['abbreviation_expansion'] = next(iter(titles))
            if (stem in ('BM', 'SM') and ref.get('reference', '').endswith(' (unpubl.)')
                    and ref.get('type') in ('cataloguing', 'collation', 'study', 'photo', 'edition', 'check')):
                ref['reference_scope'] = 'unpublished record identified only by collection and inventory'
            elif stem == 'CDLI' and re.fullmatch(r'P\d{6}', ref.get('reference', '')):
                ref['reference_scope'] = 'record in CDLI'
            return
        key, status, basis = hit
        if ref.get('url') and ref['url'] != BIB+bid and ref['url'] != WORK+key:
            ref['source_url'] = ref['url']
        ref.update(key='bdtns:'+key, key_status=status, key_basis=basis, url=WORK+key)
        if key in self.catalogue:
            citation = self.catalogue[key]
            ref['citation'] = citation
            year = ref.get('year','')
            if ref.get('authors') and not author_matches(ref['authors'], citation):
                ref.setdefault('key_issues', []).append('author strings differ')
            if year and citation_year(citation) and not publication_year(citation, year):
                ref['key_year'] = citation_year(citation)
                ref.setdefault('key_issues', []).append('year differs from bibliography')
            elif year and not citation_year(citation):
                ref.setdefault('key_issues', []).append('no parsed bibliography year')
            reference = ref.get('reference','')
            if ref.get('key_scope')=='image credit':
                # Exclude locators that demonstrably belong to other works.
                reference = next((p['reference'] for p in ref['components'] if p.get('key')==ref['key']), '')
            if page_match(citation, reference) is False:
                ref.setdefault('key_issues', []).append('locator outside listed page range')
            if plate_match(citation, reference) is False:
                ref.setdefault('key_issues', []).append('locator outside listed plate range')
            corroborate(bid, key, ref)
