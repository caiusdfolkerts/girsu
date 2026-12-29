"""Reproduce typed observations from BDTNS Remarks without exporting the prose.

Reads the same private SQLite cache as bdtns.py. Each accepted annotation
either matches a checked digest or an explicitly recognized structured form.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
from pathlib import Path
import re
import sqlite3
import zlib

from lxml import etree, html

from ..common import ROOT, compact, read, write
from . import bdtns_matches
from .bdtns_citations import WORK, Works, citation_year, clean, locator
from .bdtns_media import credit_link


REVIEW = Path(__file__).with_suffix('.jsonl')
AVSAR = 'https://ermanreads.com/ur3/'
BID = re.compile(r'[0-9]{6}')
BP = re.compile(r'\bBDTNS\s+([0-9]{6})\b')
PID = re.compile(r'\bP[0-9]{6}\b')
PAIR = re.compile(r'BDTNS ([0-9]{6}) // BDTNS ([0-9]{6})')
ATTRIBUTION = re.compile(r'\[(.*)]\s*-{4,}')


def digest(body, by):
    return hashlib.sha256((body+'\n'+by).encode()).hexdigest()


def split_notes(cell):
    """Split at each displayed attribution, preserving intervening links."""
    text, links = [cell.text or ''], []
    # A transliteration can contain an unescaped angle-bracketed sign that
    # HTML treats as a new element, nesting the attribution (e.g. 021510).
    events = etree.iterwalk(cell,events=('start','end'))
    for event,element in events:
        if element is cell or not isinstance(element.tag,str):
            continue
        if event=='end':
            if element.tail:
                text.append(element.tail)
            continue
        style = (element.get('style') or '').replace(' ','').lower()
        match = (ATTRIBUTION.fullmatch(clean(element.text_content())) if
                 element.tag=='span' and '696969' in style else None)
        if match:
            body = clean(''.join(text))
            if body:
                yield body, match[1], links
            text, links = [], []
            events.skip_subtree()
        elif element.tag=='br':
            text.append(' ')
        else:
            if element.tag=='a':
                href = credit_link(element.get('href') or '')
                if href and href not in links:
                    links.append(href)
            text.append(element.text or '')
    body = clean(''.join(text))
    if body:
        yield body, '', links


def notes(raw):
    doc = html.fromstring(raw.decode('utf-8','replace'))
    for tag in doc.xpath('//script|//style'):
        tag.drop_tree()
    for tr in doc.xpath('//tr[td[@class="azul"]]'):
        title = tr.xpath('preceding-sibling::tr[td[@class="pblanco"]][1]/td')
        if title and clean(title[0].text_content())=='Remarks':
            for cell in tr.xpath('td'):
                yield from split_notes(cell)


def reviewed(rows):
    by_id = {}
    for entry in rows:
        signature = entry['sha256']
        if not re.fullmatch('[0-9a-f]{64}',signature):
            raise ValueError('Malformed remark digest')
        if not any(entry.get(k) for k in ('facts','relations','publications','issues')):
            raise ValueError('Empty review '+signature)
        for bid in entry['bids']:
            if not BID.fullmatch(bid) or (bid,signature) in by_id:
                raise ValueError('Duplicate or malformed review '+bid+' '+signature)
            by_id[bid,signature] = entry
    return by_id


def inventory_disputes(db):
    """Read only digest-verified rejections that explicitly identify another record."""
    pairs = {}
    for (bid, signature), entry in reviewed(read(REVIEW)).items():
        for relation in entry.get('relations', ()):
            if relation['kind'] not in ('rejected_inventory_assignment', 'rejected_identity'):
                continue
            target = relation['target']
            if not target.startswith('bdtns:'):
                continue
            result = db.execute('SELECT body FROM pages WHERE bid=?', (bid,)).fetchone()
            if not result:
                continue
            for index, (text, by, _) in enumerate(notes(zlib.decompress(result[0])), 1):
                if digest(text, by) == signature:
                    pairs[bid, target[6:]] = dict(source_bid=bid, remark=index, sha256=signature,
                                                  predicate=relation['kind'])
    return pairs


def avsar(bid, body, links):
    """Report only the explicitly paired numbers involving this record."""
    pairs, _, clause = body.partition(':')
    if not ('Erman Utku Avşar' in clause and '(July 2026)' in clause and AVSAR in links):
        return
    targets = []
    for pair in pairs.split('; '):
        m = PAIR.fullmatch(pair)
        if not m or bid not in m.groups() or m[1]==m[2]:
            return
        target = m[2] if m[1]==bid else m[1]
        if target not in targets:
            targets.append(target)
    return dict(relations=[dict(kind='text_parallel',target='bdtns:'+target,authority='Erman Utku Avşar',
                                date='2026-07',url=AVSAR) for target in targets])


def publication(src, row, works, index):
    """A bibliographic reference in a remark may differ from the main entry."""
    article = dict(src)
    article.setdefault('status','asserted')
    article.setdefault('type','remark_reference')
    article['remark'] = index
    name = article['designation']
    stem, ref = locator(name, works.abbrevs)
    if name == 'Kyoto 2000' and article.get('year') == '2000':
        ref = None  # year of the paper, no item number in this remark
    if ref:
        article.setdefault('abbreviation',stem)
        article.setdefault('reference',ref)
    exact = [p for p in row.get('publications',()) if p['designation']==name]
    if len(exact)==1:
        for field in ('authors','year','key','citation','key_status','key_basis','key_issues','url',
                      'key_scope','abbreviation','reference'):
            if field in exact[0]:
                article.setdefault(field,exact[0][field])
    if key := article.get('key'):
        if key.startswith('bdtns:'):
            bkey = key.split(':',1)[1]
            article.setdefault('url',WORK+bkey)
            if bkey in works.catalogue:
                article.setdefault('citation',works.catalogue[bkey])
                if not article.get('year') and (date := citation_year(article['citation'])):
                    article['key_year'] = date
            else:
                article['key_status'] = 'candidate'
                article['key_issues'] = ['work absent from the current bibliography snapshot']
        article.setdefault('key_status','candidate')
        article.setdefault('key_basis','work or volume cited in BDTNS remark')
    article.setdefault('url',row['url'])
    return bdtns_matches.match(row, article, remark=True)


def relationship(src, index, by):
    """A rejection is a distinct assertion, never a positive relation."""
    claim = dict(src, remark=index)
    claim.setdefault('status','asserted')
    target = claim['target']
    if target in ('P533185','S999999') or not target:
        raise ValueError('Invalid remark target')
    if 'target_scheme' not in claim:
        if PID.fullmatch(target):
            claim['target_scheme'] = 'cdli'
        elif target.startswith('bdtns:') and BID.fullmatch(target[6:]):
            claim['target_scheme'] = 'bdtns'
        else:
            raise ValueError('Missing target scheme on '+target)
    if by:
        claim['attribution'] = by
    return claim


def corrected_edition(row, entry, pub):
    """The reviewed inventory correction can identify the starred edition.

    BDTNS 039274 explicitly corrects the museum mark for RA 58 no. 85.
    A star alone proves nothing. RA 62 nos. 22 and 22* are different texts.
    """
    if (pub.get('key_status') != 'candidate' or row['status'] != 'confirmed' or not entry.get('sha256')
            or pub.get('key_basis') != 'work or volume cited in BDTNS remark'
            or pub.get('key_issues') or not pub.get('citation') or not pub.get('reference')
            or row['details'].get('linked_p_ids') != [row['source_id']]):
        return pub
    mark = row.get('object', {}).get('museum_no')
    if not mark or not any(
            issue['kind'] == 'remark_inventory_error' and issue.get('reference') == pub['designation']
            and issue.get('record_inventory') == mark and issue.get('as_published') not in (None, '', mark)
            and any(rel['kind'] == 'rejected_inventory_assignment' and rel.get('status') == 'asserted'
                    and rel['target'] == issue.get('belongs_to')
                    and rel.get('target_inventory') == issue.get('as_published')
                    for rel in entry.get('relations', ()))
            for issue in entry.get('issues', ())):
        return pub
    editions = [p for p in row.get('publications', ())
                if p.get('type') == 'edition' and p.get('key_status') == 'confirmed'
                and p.get('status', 'confirmed') == 'confirmed' and p.get('key') == pub['key']
                and p.get('citation') == pub['citation'] and p.get('authors') == pub.get('authors')
                and p.get('designation') == pub['designation'] + '*'
                and p.get('reference') == pub['reference'] + '*']
    if len(editions) != 1:
        return pub
    proof = dict(source_id=row['source_id'], direct_designation=editions[0]['designation'],
                 scope='work', url=row['url'], remark_sha256=entry['sha256'])
    return dict(pub, key_status='asserted', key_evidence=proof,
                key_basis='Reviewed inventory correction and starred edition on the same BDTNS record')


def evidence(row, raw, lookup, works, unresolved):
    bid = row['identifiers'][0]['value']
    if not raw.startswith(('BDTNS '+bid+' ').encode()):
        raise ValueError('BDTNS identifier mismatch for '+bid)
    remarks, relations, publications, issues = [], [], [], []
    for index,(text,by,links) in enumerate(notes(raw),1):
        signature = digest(text,by)
        entry = lookup.get((bid,signature)) or avsar(bid,text,links)
        # A mentioned number has no inferred relationship to the current
        # object. This distinction matters for comparisons and wrong labels.
        mention = compact(dict(index=index, sha256=signature,
                              bdtns_mentions=sorted(set(BP.findall(text))-{bid}),
                              p_mentions=sorted(set(PID.findall(text))),
                              links=[u for u in links if not u.endswith(']')],
                              malformed_links=[u for u in links if u.endswith(']')]))
        remarks.append(mention)
        if not entry:
            unresolved.add((bid,index,signature))
            mention['review'] = 'unresolved'
            continue
        if by:
            mention['attribution'] = by
        mention['review'] = 'individual' if 'sha256' in entry else 'paired_identifiers'
        if facts := entry.get('facts'):
            mention['facts'] = [{'status':'asserted',**fact} for fact in facts]
        for src in entry.get('relations',()):
            claim = relationship(src,index,by)
            if claim['target']=='bdtns:'+bid:
                raise ValueError('Self-reference in remark review '+bid)
            relations.append(claim)
        for src in entry.get('publications',()):
            pub = publication(src,row,works,index)
            publications.append(corrected_edition(row, entry, pub))
        for src in entry.get('issues',()):
            issues.append(dict(src,remark=index))
    if not remarks:
        raise ValueError('No matching remark structure for '+bid)
    info = row['details']
    return compact(dict(source='bdtns_remarks', source_id=row['source_id'], url=row['url'],
                        status=row['status'], basis=row['basis'], publications=publications,
                        relations=relations, issues=issues,
                        details=dict(bdtns=bid, fetched=info['fetched'], sha256=info['sha256'], remarks=remarks)))


def build(db, rows, lookup, works, unresolved):
    for row in rows:
        if not row.get('details',{}).get('remarks_available'):
            continue
        bid = row['identifiers'][0]['value']
        result = db.execute('SELECT digest, body FROM pages WHERE bid=?',(bid,)).fetchone()
        if not result or row['details']['sha256']!=result[0]:
            raise ValueError('BDTNS cache differs from record evidence at '+bid)
        yield evidence(row, zlib.decompress(result[1]), lookup, works, unresolved)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache',type=Path,required=True)
    parser.add_argument('--bdtns',type=Path,default=ROOT/'evidence'/'bdtns.jsonl.gz')
    parser.add_argument('--output',type=Path,default=ROOT/'evidence'/'bdtns_remarks.jsonl.gz')
    parser.add_argument('--pending',type=Path,help='optional private list of unresolved identifiers and hashes')
    args = parser.parse_args()
    db = sqlite3.connect((args.cache/'bdtns.sqlite').resolve().as_uri()+'?mode=ro', uri=True)
    pending = set()
    rows = list(build(db,read(args.bdtns),reviewed(read(REVIEW)),Works(args.cache),pending))
    if args.pending:
        args.pending.write_text(''.join(f'{bid}\t{index}\t{sha}\n' for bid,index,sha in sorted(pending)),
                                encoding='utf-8')
    counts = Counter(note['review'] for row in rows for note in row['details']['remarks'])
    print('Remarks records',write(args.output,rows),'note blocks',dict(counts),'pending',len(pending))


if __name__ == '__main__':
    main()
