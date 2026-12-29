"""Reconcile French inventory labels, their component scope and publication references."""
from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path

from ..common import ROOT, read, write
from .paris_collections import overview
from .paris_publications import BNF
from .yale_parrot import citation

# CDLI inventory, BDTNS and ePSD2 label, edition number, historical count.
MVN = {
    'P115890': ('MPP 12875', 'MP 12875', 117, 3),
    'P115891': ('MPP 12876', 'MP 12876', 118, 3),
    'P115892': ('MPP 12877', 'MP 12877', 119, 3),
    'P115898': ('JMS C 21', 'M.d.S. C 21', 126, 17),
    'P115899': ('JMS C 18', 'M.d.S. C 18', 127, 17),
    'P115900': ('JMS C 20', 'M.d.S. C 20', 128, 17),
    'P115978': ('Seidl-Geuthner 11', 'S-G 11', 211, 11),
    'P115979': ('Seidl-Geuthner 12', 'S-G 12', 212, 11),
}
AYNARD = {'P127992': 1, 'P200992': 2, 'P200993': 3, 'P200994': 4}
ACCESSIONS = {
    'P108829': ('AO 02534', '037', 'p. 14 no. 22*', 113),
    'P109083': ('AO 02530', '369', 'p. 14 no. 22', 113),
    'P128445': ('AO 02512', '332', 'RTC 292', None),
}
COMPARISONS = {
    'P116101': ('cdli:23330', '87', 'MVN 11 no. 87, line 16', 7),
    'P133405': ('cdli:39298', '4244', 'TCTI 2 no. 4244, lines 2–3', 7),
    'P110941': ('cdli:17906', '3366', 'ITT 2 no. 3366, lines 1 and 3', 7),
    'P132870': ('cdli:39298', '3659', 'TCTI 2 no. 3659, lines 2–3', 7),
    'P110995': ('cdli:17906', '4108', 'ITT 2 no. 4108, line 2', 8),
}
COMPONENTS = {
    'P108810': ('AO 00447+ AO 00448', ['AO 447', 'AO 448'], 'DAS 13'),
    'P109016': ('AO 02436bis ?', ['AO 2436'], 'DAS 287'),
    'P109077': ('AO 27549', ['AO 27549 A', 'AO 27549 B'], 'DAS 363'),
    'P226944': ('AO 03298a/b', ['AO 3298 A', 'AO 3298 B'], 'E3/2.1.4.13'),
    'P227480': ('AO 03298a/g', ['AO 3298 A'], 'E3/2.1.4.13'),
    'P315454': ('AO 13003a', ['AO 13003'], 'FT 2, pl.XLV'),
    'P315455': ('AO 13003b', ['AO 13003'], 'FT 2, pl.XLV'),
}


def require(condition, pid):
    if not condition:
        raise ValueError(f'Check reference or inventory at {pid}')


def cited(record, key, number):
    return any(p['key'] == key and p.get('reference') == number for p in record.get('publications', ()))


def check_label(record, epsd, index, label, reference):
    pid = record['source_id']
    require(index['details']['p_labels'] == [pid] and index['object']['museum_no'] == label
            and epsd['object']['museum_no'] == label.replace('–', '-')
            and reference in epsd['details']['designation'], pid)
    bid, = [k['value'] for k in index['identifiers'] if k['scheme'] == 'bdtns']
    for source in (record, epsd):
        require(any(k['scheme'] == 'bdtns' and k['value'] == bid for k in source['identifiers']), pid)
    return dict(source='paris_labels', source_id=pid, url=index['url'], status='asserted',
                basis='BDTNS and ePSD2 give this label for the CDLI record and edition.',
                details=dict(cdli_inventory=record['object']['museum_no'], bdtns_inventory=label,
                             epsd2_inventory=epsd['object']['museum_no'], epsd2_url=epsd['url'],
                             bdtns_id=bid, scope='catalogue label', edition=reference))


def label_entries(records, epsd, index):
    for pid, (mark, label, number, total) in MVN.items():
        record = records[pid]
        require(record['object']['museum_no'] == mark and cited(record, 'cdli:23176', str(number)), pid)
        item = check_label(record, epsd[pid], index[pid], label, f'MVN 10 {number}')
        item['object'] = dict(museum_no=label)
        item['details']['historical_ur_iii_count'] = total
        item['details']['count_year'] = 2008
        item['publications'] = [overview('p. 23, France' if total == 3 else 'p. 24, France')]
        if total == 11:
            item['details']['note'] = ('Molina reports 11 pieces in 2008. Grégoire had published 12. '
                                       'The reported transfer of S-G 14 concerns a different object.')
            item['publications'][0]['reference'] = 'pp. 23–24 and n. 17'
        yield item
    for pid, number in AYNARD.items():
        record = records[pid]
        label = f'Aynard {number} (= AF –––)'
        ref = f'Annuaire EPHE 1978-79 no. {number}'
        require(record['object']['museum_no'] == 'Aynard —' and
                (cited(record, 'cdli:35195', 'p. 26 2') if number == 1
                 else record['designation'] == ref), pid)
        item = check_label(record, epsd[pid], index[pid], label, ref)
        item['object'] = dict(museum_no=f'Aynard {number}')
        item['details']['note'] = 'The AF cross-reference has no number. No ownership history is inferred.'
        item['publications'] = [overview('p. 23, France, private collections')]
        yield item
    pid = 'P127824'
    record = records[pid]
    require(record['object']['museum_no'] == 'Blanchet 2' and cited(record, 'cdli:35056', None), pid)
    item = check_label(record, epsd[pid], index[pid], 'Chandon de Briailles 1', 'RA 47, p. 141')
    item['status'] = 'candidate'
    item['issues'] = [dict(kind='collection_conflict', value='Chandon de Briailles 1',
                           detail='CDLI gives Blanchet 2. BDTNS and ePSD2 give Chandon de Briailles 1. '
                                  'Molina lists both collections separately in 2008. The labels alone '
                                  'supply no transfer history.')]
    item['publications'] = [overview('p. 23, France, private collections')]
    yield item


def component_entries(records, museums, epsd, bdtns):
    for pid, (mark, inventory, reference) in COMPONENTS.items():
        record = records[pid]
        sources = sorted(museums[pid], key=lambda r: r['object']['museum_no'])
        expected = 'confirmed' if pid in ('P109077', 'P108810') else 'candidate'
        require(record['object']['museum_no'] == mark and
                [r['object']['museum_no'] for r in sources] == inventory and
                all(r['status'] == expected and
                    any(p.get('reference') == reference for p in r.get('publications', ()))
                    for r in sources), pid)
        details = dict(cdli_inventory=mark, museum_numbers=inventory, museum_urls=[r['url'] for r in sources],
                       museum_reference=reference, epsd2_url=epsd[pid]['url'],
                       epsd2_inventory=epsd[pid]['object']['museum_no'])
        item = dict(source='paris_labels', source_id=pid, url=sources[0]['url'], status='candidate',
                    details=details, basis='CDLI and Louvre share the publication reference.')
        if pid in ('P109016', 'P109077', 'P108810'):
            number = reference.split()[1]
            b = bdtns[pid]
            require(cited(record, 'cdli:16269', number) and b['details']['linked_p_ids'] == [pid]
                    and b['object']['accession_no'] == 'AOTc ' + number.zfill(3)
                    and any(p['designation'] == 'DAS ' + number.zfill(3) for p in b['publications'])
                    and sources[0]['object']['excavation_no'] == 'AOTc ' + number, pid)
            details.update(bdtns_url=b['url'], bdtns_inventory=b['object']['museum_no'],
                           bdtns_accession_no=b['object']['accession_no'])
        if pid == 'P109016':
            require(details['epsd2_inventory'] == details['bdtns_inventory'] == 'AO 02436', pid)
            details['scope'] = 'DAS 287 and AOTc 287'
            item['basis'] = ('Louvre, BDTNS and ePSD2 agree on AO 2436 and DAS 287. '
                             'The Louvre and BDTNS also give AOTc 287.')
            item['issues'] = [dict(kind='inventory_suffix', value=mark, alternative='AO 2436',
                                   url='https://oracc.museum.upenn.edu/etcsri/Q001056',
                                   detail='ETCSRI Q001056 also lists AO 02436 on the Eannatum stele '
                                          '(P222399). The Louvre entry combines DAS 287 with E1.9.1.3 '
                                          'and ABW Ean. 1. Retain the uncertain CDLI suffix.')]
        elif pid == 'P109077':
            require(details['epsd2_inventory'] == details['bdtns_inventory'] == mark
                    and epsd[pid]['details']['object_type'] == b['details']['object_type'] == 'Tablet and Envelope'
                    and [r['object']['type'] for r in sources] == ['enveloppe de tablette', 'tablette']
                    and all(any(p.get('reference') == 'T. 198' for p in r['publications']) for r in sources), pid)
            details['scope'] = 'tablet and envelope'
            item['status'] = 'confirmed'
            details['component_roles'] = {'AO 27549 A': 'envelope', 'AO 27549 B': 'tablet'}
            item['basis'] = ('AO 27549 and DAS 363 agree in CDLI, BDTNS and ePSD2. Both Louvre entries '
                             'give DAS 363 and T. 198. The envelope also gives AOTc 363.')
            item['issues'] = [dict(kind='carrier_scope', detail='CDLI calls the object a tablet. '
                                   'BDTNS and ePSD2 describe tablet and envelope. The Louvre lists '
                                   'both sets of measurements together under A.')]
        elif pid == 'P108810':
            require(b['object']['museum_no'] == 'AO 00447/ 00448' and
                    all(r['object']['excavation_no'] == 'AOTc 13' for r in sources)
                    and cited(record, 'cdli:99', 'T.110 (seal)'), pid)
            details['scope'] = 'two fragments bearing impressions'
            item['basis'] = 'Both inventories, DAS 13 and AOTc 13 agree with the combined CDLI and BDTNS labels.'
            item['status'] = 'confirmed'
        elif pid in ('P315454', 'P315455'):
            require(record['object']['excavation_no'] == 'TG 3013' and
                    [n['value'] for n in sources[0]['details']['numbers']] == ['AO 13003', 'TG 3013', 'TG 3012']
                    and epsd[pid]['object']['museum_no'] == mark.upper()
                    and record['designation'].endswith(mark.upper()), pid)
            details.update(scope='shared catalogue entry', other_record='P315455' if pid == 'P315454' else 'P315454',
                           museum_field_numbers=['TG 3013', 'TG 3012'])
            item['issues'] = [dict(kind='component_scope', detail='The Louvre lists two excavation numbers '
                                   'and no letter suffix. Both CDLI records use TG 3013. Neither museum '
                                   'photograph is assigned to a specific CDLI entry here.')]
        else:
            require(epsd[pid]['object']['museum_no'] == mark and
                    all(r['object']['type'] == 'crapaudine' for r in sources), pid)
            details['scope'] = 'door socket fragments'
            item['publications'] = [citation('p. 227, n. 387, AO 3298 a', 257, 'discussion')]
            details['printed_note'] = ('Parrot mentions two discoveries by de Sarzec and one by Cros. '
                                       'The note gives AO 3298 a without distinguishing the two exemplars.')
            item['issues'] = [dict(kind='component_scope', detail='CDLI gives a/b and a/g for separate '
                                   'exemplars. The Louvre uses A and B. The shared A label alone cannot '
                                   'distinguish the exemplars.')]
        yield item


def comparison_entries(records):
    for pid, (key, ref, locator, note) in COMPARISONS.items():
        require(cited(records[pid], key, ref), pid)
        item = BNF.entry(pid, 'Explicit P number and edition locator in Niederreiter’s note.',
                         f'p. 76 n. {note}, {locator}', kind='comparison')
        item['source'] = 'paris_labels'
        item['details'].update(compared_record='P480065', cited_as=locator,
                               topic='Reeds from En-gal-DU-DU’s garden' if note == 7
                               else 'Oil for a mašdaria delivery')
        yield item


def accession_entries(records, museums, epsd, bdtns, catalogue):
    for pid, (mark, number, ref, entry) in ACCESSIONS.items():
        c, b, e, d = records[pid], bdtns[pid], epsd[pid], catalogue[pid]
        accession = 'AOTc ' + number
        require(all(r['object']['museum_no'] == mark for r in (c, b, e))
                and cited(c, 'cdli:16269', str(int(number)))
                and b['details']['linked_p_ids'] == [pid]
                and b['object']['accession_no'] == accession
                and ref in e['details']['designation']
                and any(p['designation'] == 'DAS ' + number for p in b['publications']), pid)
        details = dict(cdli_inventory=mark, bdtns_accession_no=accession, epsd2_url=e['url'],
                       delaporte_url=d['url'], edition='DAS ' + number)
        item = dict(source='paris_labels', source_id=pid, url=b['url'], status='asserted', details=details,
                    basis='The BDTNS record gives the accession and shares the inventory and edition with CDLI.')
        if entry:
            require(d['details']['entry'] == entry and d['details']['entry_inventory'] == 'AOT c. 37, AOT c. 369'
                    and cited(c, 'cdli:35159', ref.replace('no. ', ''))
                    and cited(b, 'bdtns:B000410', ref), pid)
            details.update(scope='T. 113, grouped envelopes', ra_reference='RA 62, ' + ref,
                           other_record='P108829' if pid == 'P109083' else 'P109083')
            item['issues'] = [dict(kind='publication_locator',
                                   detail='RA 62 p. 14 no. 22* belongs to AO 2534 in the three catalogues. '
                                          'The unstarred 22 belongs to AO 2530. Keep the two records separate.')]
            if pid == 'P109083':
                require(c['object']['artifact_comments'] == 'missing' and
                        d['details']['possible_accession'] == 'AOT c. 369', pid)
                details['note'] = ('BDTNS explicitly gives AOTc 369. CDLI reports the tablet missing. '
                                   'Delaporte describes an envelope. The impression remains a group reference.')
            else:
                require(c['object']['accession_no'] == e['object']['accession_no'] == accession
                        and d['object']['accession_no'] == 'AOT c. 37', pid)
                item['status'] = 'confirmed'
                item['basis'] = 'CDLI, BDTNS, ePSD2 and the printed T. 113 group agree on AOT c. 37.'
        else:
            museum, = museums[pid]
            require(museum['object']['museum_no'] == 'AO 2512' and d['status'] == 'unresolved'
                    and {'CCO T 309', accession} <= {n['value'] for n in museum['details']['numbers']}
                    and any(p.get('reference') == ref for p in museum['publications']), pid)
            details.update(museum_url=museum['url'], scope='AOTc 332 and RTC 292')
            item['status'] = 'confirmed'
            item['basis'] = 'Louvre and BDTNS agree on AOTc 332, DAS 332, RTC 292 and AO 2512.'
            item['issues'] = [dict(kind='catalogue_scope', detail='The CCO T 309 number remains unresolved '
                                   'as a citation to Delaporte’s 256 Tello entries.')]
        yield item


def build(cdli, oracc, bdtns, index, louvre, delaporte):
    wanted = MVN.keys() | AYNARD.keys() | COMPARISONS.keys() | COMPONENTS.keys() | ACCESSIONS.keys() | {'P127824'}
    records, epsd, direct, labels = (
        {r['source_id']: r for r in read(path) if r['source_id'] in wanted}
        for path in (cdli, oracc, bdtns, index)
    )
    museums = defaultdict(list)
    for r in read(louvre):
        if r['source_id'] in COMPONENTS or r['source_id'] in ACCESSIONS:
            museums[r['source_id']].append(r)
    catalogue = {r['source_id']: r for r in read(delaporte) if r['source_id'] in ACCESSIONS}
    items = list(label_entries(records, epsd, labels))
    items.extend(component_entries(records, museums, epsd, direct))
    items.extend(comparison_entries(records))
    items.extend(accession_entries(records, museums, epsd, direct, catalogue))
    require({r['source_id'] for r in items} == wanted, 'French catalogue coverage')
    return sorted(items, key=lambda r: r['source_id'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('cdli', 'oracc', 'bdtns', 'index', 'louvre', 'yale_delaporte'):
        source = 'bdtns_index' if name == 'index' else name
        parser.add_argument('--' + name, type=Path, default=ROOT / f'evidence/{source}.jsonl.gz')
    parser.add_argument('--output', type=Path, default=ROOT / 'evidence/paris_labels.jsonl.gz')
    args = parser.parse_args()
    print(write(args.output, build(args.cdli, args.oracc, args.bdtns, args.index, args.louvre, args.yale_delaporte)),
          'French inventory and edition cross-checks')
