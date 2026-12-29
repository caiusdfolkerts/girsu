"""Flag comparable catalogue locator differences without changing the links."""
from collections import defaultdict
import csv
import gzip
import json
from pathlib import Path
import re
from typing import NamedTuple


# A bare number can also denote a page. Accept it only for editions or
# registers with known item numbering, never for a journal article by default.
NUMBERED = re.compile(
    r'(?:AAS|ABTR|Amherst|AUCT [123]|BCT [12]|BE 3/1|Berens|BM Messenger|BPOA [12]|'
    r'Comptabilité|CST(?: \(JRL\))?|CTNMC|CTPSM 1|CUSAS 16|DAS|HSS 0?4|ITT [1-5]|'
    r'MVN \d+|NG 2|NSGU|NATN|Nisaba \d+|OB?TR|PDT 2|PPAC [45]|RIAA(?: \(1925\))?|'
    r'Rochester|RTC|SAT [123]|SET|SNAT|STA|STH 2 = HSS 4|SVS [1I]/1|TCL 2|TCS 1|'
    r'TCTI [123]|TLB 3|TMH NF 1[-/]2|TUT|TÉL|UDT|UTI 6|WAW \d+|WMAH|YOS \d+)')
POSITIVE = r'0*[1-9][0-9]*'
ITEM = rf'({POSITIVE})([a-z]?)'
SAME_WORK = {'same_work', 'same_work_year_conflict', 'same_work_pages_conflict',
             'same_work_authorship_conflict'}


class Pair(NamedTuple):
    cdli: str
    bdtns: str
    method: str
    status: str
    relation: str = 'same_work'


def work_pairs(path):
    if path is None:
        with Path(__file__).with_name('reviewed_works.tsv').open(encoding='utf-8') as src:
            for r in csv.DictReader(src, delimiter='\t'):
                if r['relation'] in SAME_WORK:
                    yield Pair('cdli:'+r['cdli'], 'bdtns:'+r['bdtns'], 'reviewed_works.tsv',
                               'confirmed', r['relation'])
        # Keep the Gomi observation available during a cold rebuild before
        # the optional work_links file has been generated.
        yield Pair('cdli:167287', 'bdtns:B000552',
                   'Gomi, Orient 16 (1980), article title and pp. 1–110', 'asserted')
    else:
        with gzip.open(path) as src:
            for r in map(json.loads, src):
                if (r['key'].startswith('cdli:') and r['target'].startswith('bdtns:')
                        and r['status'] in ('confirmed', 'asserted')
                        and r['relation'] in SAME_WORK):
                    yield Pair(r['key'], r['target'], r['method'], r['status'], r['relation'])


class Locator(NamedTuple):
    kind: str
    number: str
    page: int | None = None
    plate: int | None = None


def locator(label, reference, *, cdli):
    """Only parse entire, unambiguous locators. Keep ranges and notes out."""
    text = ' '.join((reference or '').split())
    if not text:
        return
    m = re.fullmatch(rf'p\. ({POSITIVE})', text)
    if m:
        return Locator('page', str(int(m[1])))
    m = re.fullmatch(rf'pl\. ?({POSITIVE}),? (?:no\. )?'+ITEM, text)
    if m:
        return Locator('item', str(int(m[2]))+m[3], plate=int(m[1]))
    m = re.fullmatch(rf'pl\. ({POSITIVE})', text)
    if m:
        return Locator('plate', str(int(m[1])))
    if re.fullmatch(r'(?:CT 0*(?:1|3|5|7|9|10)|FT 2)', label):
        plate = re.fullmatch(rf'(?:pl\. )?({POSITIVE}),? (?:BM|AO) \d+', text)
        if plate:
            return Locator('plate', str(int(plate[1])))
        return
    # In CDLI the initial number can stand for a page without a "p.".
    # Require the explicit type of locator in the BDTNS reference.
    prefix = (rf'(?:p\. )?({POSITIVE})(?:,? |:)(?:no\. )?' if cdli
              else rf'p\. ({POSITIVE}),? no\. ')
    m = re.fullmatch(prefix+ITEM, text)
    if m:
        return Locator('item', str(int(m[2]))+m[3], page=int(m[1]))
    m = re.fullmatch(r'no\. '+ITEM, text)
    if m:
        return Locator('item', str(int(m[1]))+m[2])
    if NUMBERED.fullmatch(label):
        m = re.fullmatch(ITEM+rf'(?:, p\. ({POSITIVE}))?', text)
        if m:
            return Locator('item', str(int(m[1]))+m[2], page=int(m[3]) if m[3] else None)


class Checks:
    """One exact work relation and one comparable reference per catalogue."""
    def __init__(self, pairs):
        targets = defaultdict(dict)
        for pair in pairs:
            targets[pair.cdli][pair.bdtns] = pair
        self.work = {c:next(iter(d.values())) for c,d in targets.items() if len(d)==1}
        self.by_pid = {}

    def add_cdli(self, pid, publications):
        hits = {}
        for r in publications:
            pair = self.work.get('cdli:'+str(r.get('publication_id')))
            if not pair:
                continue
            if pair.bdtns in hits:
                hits[pair.bdtns] = None
                continue
            ref = r.get('exact_reference')
            name = (r.get('publication') or {}).get('designation') or ''
            loc = locator(name, ref, cdli=True)
            valid = loc and name and r.get('id') is not None
            hits[pair.bdtns] = (pair, name, ref, r['id'], loc) if valid else None
        unique = {key:v for key,v in hits.items() if v}
        if unique:
            self.by_pid[pid] = unique

    def issues(self, pid, publications):
        candidates = self.by_pid.get(pid, {})
        hits = defaultdict(list)
        for parent in publications:
            for q in parent.get('components') or (parent,):
                if q.get('key') in candidates:
                    hits[q['key']].append(q)
        for bkey, claims in hits.items():
            if len(claims) != 1:
                continue
            q = claims[0]
            pair, name, ref, link_id, left = candidates[bkey]
            right = locator(q.get('abbreviation',''), q.get('reference'), cdli=False)
            if not right or left.kind != right.kind:
                continue
            if left.plate and right.page or left.page and right.plate:
                continue
            if left.number != right.number:
                field = left.kind
            elif left.page and right.page and left.page != right.page:
                field = 'page'
            elif left.plate and right.plate and left.plate != right.plate:
                field = 'plate'
            else:
                continue
            yield dict(kind='publication_locator_conflict', field=field,
                       detail=f'CDLI {name} {ref} differs from BDTNS '+q['designation'],
                       cdli_key=pair.cdli, cdli_link_id=link_id, cdli_reference=ref,
                       bdtns_key=bkey, bdtns_designation=q['designation'],
                       key_status=q.get('key_status','candidate'), work_match=pair.method,
                       work_relation=pair.relation, work_status=pair.status)
