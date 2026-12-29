"""Read the literal media and attribution links embedded in the BDTNS catalogue.

This parser uses the stored HTML only. No script is evaluated or file fetched.
"""
from collections import defaultdict
import re
from urllib.parse import urljoin, urlsplit

if __package__:
    from .bdtns_citations import BASE, WORK, clean
else:
    from bdtns_citations import BASE, WORK, clean


# Keep only explicit resource targets. A search query, photograph credit or
# cast record by itself cannot establish a second identifier for the tablet.
RESOURCE_IDS = (
    ('ebl', 'eBL ', r'(?:www\.)?ebl\.lmu\.de/library/([A-Za-z0-9.+_-]+)'),
    ('bm', 'British Museum ', r'www\.britishmuseum\.org/collection/object/(W_[A-Za-z0-9_-]+)'),
    ('louvre', 'Musée du Louvre ', r'collections\.louvre\.fr/(?:en/)?ark:/53355/(cl\d+)'),
    ('pushkin', 'Pushkin State Museum ', r'cuneiform\.pushkinmuseum\.art/data/cuneiforms/([a-z0-9_]+)/index\.php(?:\?lang=\w+)?'),
    ('i3_mesopoil', 'i3.Mesopoil ', r'www\.i3-mesop-oil\.gwi\.uni-muenchen\.de/\?p=(\d+)'),
    ('yale_peabody', 'Yale BC ', r'collections\.peabody\.yale\.edu/search/Record/(YPM-BC-\d+)'),
    ('penn_museum', 'Penn Museum ', r'collections\.penn\.museum/collections/object/(\d+)'),
)


def resource_identifier(label, href):
    """Return one asserted link or an explicit discrepancy, never both."""
    # Short BDTNS routes on photographs are pointers to a source, never
    # evidence for a new tablet identifier. A title can follow the digits.
    if number := re.match(r'BDTNS ([0-9]{6})(?![0-9])', label):
        target = re.fullmatch(r'https?://bdtns\.cesga\.es/([0-9]{6})/?', href or '')
        if target and target[1] != number[1]:
            return None, dict(scheme='bdtns', label=label, url=href, target=target[1])
        return None, None
    if not href or re.search(r'[?()]|\b(?:cast|copy|replica)\b', label, re.I):
        return None, None
    for scheme, prefix, pattern in RESOURCE_IDS:
        if not label.startswith(prefix):
            continue
        match = re.fullmatch('https?://'+pattern+'/?', href)
        if not match:
            return None, None
        value = match[1]
        identity = label[len(prefix):]
        if scheme == 'bm':
            identity = 'W_'+re.sub('[,.]', '-', identity)
        if scheme == 'yale_peabody':
            identity = 'YPM-BC-'+identity
        if scheme not in ('louvre', 'pushkin') and value != identity:
            return None, dict(scheme=scheme, label=label, url=href, target=value)
        return dict(scheme=scheme, value=value, url=href, status='asserted',
                    basis='BDTNS external resource'), None
    return None, None


# A component must be named in both inventory fields. In captions the
# Chicago A numbers can omit OIM and Istanbul L numbers can omit Ist.
PART = re.compile(r'\b(BM|JRL|LB|OIM A|A|CBS|MAH|Ist L|L) *0*([1-9][0-9]*[A-Za-z]?)\b(?![./,-]\w)')


def part_key(match):
    prefix = {'OIM A': 'A', 'Ist L': 'L'}.get(match[1], match[1])
    return prefix, match[2].upper()


# Reviewed independently of the caption. Record the competing attribution,
# without substituting a holder for the rights wording supplied by BDTNS.
OWNER_CHECKS = {
    'JRL 0881': ('BM 013650', 'British Museum', 'John Rylands Library',
                 'https://cdli.earth/artifacts/108388'),
    'OIM A 31903': ('BM 021931', 'British Museum', 'ISAC Museum, University of Chicago',
                    'https://isac-idb.uchicago.edu/id/ad0faf7b-da39-4bf4-8fe5-baf030d39353'),
    'LB 0029': ('BM 024089', 'British Museum', 'de Liagre Böhl Collection, Leiden',
                'https://www.ebl.lmu.de/library/LB.29'),
    'MAH 16278': ('L 00866', 'Istanbul Archaeological Museum', 'Musée d’Art et d’Histoire, Geneva',
                  'https://epub.ub.uni-muenchen.de/105075/1/Colonna_d%27Istria_Sumerisch_Band_2.pdf#page=82'),
}


def component_media(record, cdli_mark):
    """Scope only explicit single-part labels in a joined record."""
    inventory = record.get('object', {}).get('museum_no', '')
    if ('+' not in inventory or not re.search(r'[+&]', cdli_mark)
            or 'cast' in inventory.lower() or 'cast' in cdli_mark.lower()):
        return
    cdli = {part_key(m) for token in re.split(r'[+&]', cdli_mark)
            if (m := PART.fullmatch(token.strip()))}
    marks, labels = {}, defaultdict(set)
    for token in re.split(r'\s+(?:\+|\(\+\))\s+', inventory):
        match = PART.match(token)
        if not match or part_key(match) not in cdli:
            continue
        mark = marks[part_key(match)] = match[0]
        # Alternate publication or role supplied next to that mark.
        if role := re.search(r'\((CST [0-9]+|tab\.|env\.)(?:,|\))', token):
            labels[role[1]].add(mark)
    if len(marks) < 2 or not record.get('resources'):
        return
    # assignments() can reuse the parsed resource list for another P.
    record['resources'] = list(record['resources'])
    for index, item in enumerate(record['resources']):
        if item['kind'] not in ('photo', 'hand_copy', 'image', 'external_record'):
            continue
        credit = item.get('credit', '')
        caption = item.get('label') or credit.partition('©')[0]
        if (re.search(r'[+&?]|\bcomposition\b', caption) or
                any(pid != record['source_id'] for pid in re.findall(r'CDLI (P[0-9]+)', caption))):
            continue
        named = {marks.get(part_key(m)) for m in PART.finditer(caption)}
        for role in re.findall(r'\((CST [0-9]+|tab\.|env\.)\)', caption):
            named.update(labels.get(role, {None}))
        if len(named) != 1 or None in named:
            continue
        mark, = named
        entry = dict(item, scope='component', component=mark)
        record['resources'][index] = entry
        if mark in OWNER_CHECKS:
            other, owner, holding, url = OWNER_CHECKS[mark]
            if other in marks.values() and f'© {owner} [artifact owner]' in credit:
                entry.update(status='candidate', credit_status='candidate')
                record.setdefault('issues', []).append(dict(
                    kind='image_owner_conflict', component=mark, url=url, resource_url=entry['url'],
                    detail=f'The caption refers to {mark}, catalogued under {holding}. '
                           f'The owner credit names {owner}, associated with {other}.'))


# The source writes two paths with different counts of leading "./".
# Restrict the original input before joining, so no traversal, query string or
# external URL can be silently normalized into an apparently valid file link.
FILE = re.compile(
    r'(?:https://bdtns\.cesga\.es/|/|(?:\./)*)UR3_imagenes/'
    r'(?P<tree>(?:CDLI_)?imagenes)/(?P=tree)_[0-9]+/'
    r'U(?P<bid>[0-9]{6})_[0-9]+\.(?i:jpg|jpeg|gif|png|tiff?|webp)'
)
OPEN = re.compile(r"AbrirImagen\('([^']+)'\);?")
TIP = re.compile(r"hiLite\('([^']+)',\s*'[^']+',\s*'(.*?)'\s*,\s*'(.*)'\);?", re.S)
LABEL = re.compile(r'(?:Photograph|Hand copy|Scanned|Picture) from (.+?)(?:\.(?: ©|$)|, (?:drawing|photo) by )')
BKEY = re.compile(r'https?://'+re.escape(WORK.removeprefix('https://'))+r'(B[0-9]{6})')


def credit_link(value):
    """Accept an explicit HTTP(S) target or the local bibliography endpoint."""
    if value.startswith('resultado_bibliografia_img.php?'):
        value = BASE+value
    if not value.startswith(('https://','http://')) or re.search(r'[\s\x00-\x1f\x7f<>"\\]|%(?![\da-fA-F]{2})', value):
        return None
    try:
        parts = urlsplit(value)
        if not re.fullmatch(r'[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+', parts.netloc):
            return None
    except ValueError:
        return None
    return value


def file_links(row, img, bid, problem):
    targets = {}
    onclick = img.get('onclick')
    opened = OPEN.fullmatch(onclick or '')
    if onclick and not opened:
        problem('image_url_problem', 'Cannot parse AbrirImagen link', True)
    for field, raw in (('img.src', img.get('src')), ('AbrirImagen', opened[1] if opened else None)):
        if not raw:
            continue
        found = FILE.fullmatch(raw)
        if not found:
            problem('image_url_problem', 'Unsupported '+field+' file path', True)
            continue
        targets[field] = (urljoin(BASE, raw), found['bid'])
    if not targets:
        row['url_basis'] = 'catalogue record'
        if not img.get('src') and not onclick:
            problem('image_url_problem', 'No file link in image label', True)
        return
    row['url'] = next(iter(targets.values()))[0]
    row['url_basis'] = ' and '.join(targets)
    if len(set(targets.values())) > 1:
        row.update(open_image_url=targets['AbrirImagen'][0], url_basis='img.src')
        problem('image_path_conflict', 'img.src and AbrirImagen point to different files', True)
    for number in sorted({number for _,number in targets.values()} - {bid}):
        problem('image_record_conflict', 'File name contains U'+number+' on BDTNS '+bid, True)


def media(doc, url, bid, catalogue=None):
    rows, issues = [], []
    keys = defaultdict(set)
    for img in doc.xpath('//img[@onmouseover]'):
        tip = TIP.fullmatch(img.get('onmouseover'))
        credit = clean(tip[2].replace("\\'", "'")) if tip else ''
        kind = ('photo' if credit.startswith('Photograph') else 'hand_copy'
                if credit.startswith('Hand copy') else 'image')
        row = dict(kind=kind, url=url, record_url=url, status='asserted')
        marker = img.get('name') or (tip[1] if tip else '')
        if marker:
            row['source_image'] = marker

        def problem(kind, detail, uncertain=False):
            item = dict(kind=kind, detail=detail, scheme='bdtns', value=bid)
            if marker:
                item['source_image'] = marker
            issues.append(item)
            if uncertain:
                row['status'] = 'candidate'

        rows.append(row)
        file_links(row, img, bid, problem)
        if not tip:
            problem('image_credit_problem', 'Cannot parse hiLite credit')
            continue
        if marker != tip[1]:
            problem('image_credit_conflict', 'Image name and credit label disagree', True)
        if credit:
            row['credit'] = credit
            if '©' in credit:
                row['rights'] = credit[credit.index('©'):]
        # An apostrophe may be unescaped in the final argument (015355).
        # Preserve its linked IRI but record the malformed source expression.
        if re.search(r"(?<!\\)'", tip[3]):
            problem('image_credit_problem', 'Unescaped apostrophe in hiLite credit URL')
        target = tip[3].replace("\\'", "'")
        href = credit_link(target)
        if not href:
            problem('image_credit_url_problem', 'Empty or unsupported credit URL')
            continue
        label = LABEL.match(credit)
        key = BKEY.fullmatch(href)
        if key:
            row.update(credit_url=href, work='bdtns:'+key[1])
            if catalogue is not None and key[1] not in catalogue:
                row['work_status'] = 'candidate'
                problem('image_credit_key_problem', key[1]+' absent from BDTNS bibliography snapshot')
            elif label:
                title = clean(label[1])
                keys[title].add(key[1])
                if title.endswith(' [Reproduction or cast]'):
                    keys[title.removesuffix(' [Reproduction or cast]')].add(key[1])
        elif 'resultado_bibliografia' in href or 'id_bdts=' in href:
            problem('image_credit_key_problem', 'Missing or malformed BDTNS bibliography key or endpoint')
        else:
            row['credit_url'] = href
            if not label:
                continue
            _, conflict = resource_identifier(label[1], href)
            number = re.fullmatch(r'(?:CDLI (P[0-9]{6})|BDTNS ([0-9]{6}))', label[1])
            if conflict or (number and (number[1] or number[2]) != urlsplit(href).path.rstrip('/').split('/')[-1]):
                problem('image_credit_conflict', label[1]+' differs from credit URL '+href, True)
    return rows, keys, issues
