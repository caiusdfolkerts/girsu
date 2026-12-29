"""Clay tablets and envelopes in material studies and published photographs."""
from __future__ import annotations

import argparse
from pathlib import Path

from ..common import ROOT, read, write
from .glyptic import Study, record, require_inventory, require_publication, publication


TAYLOR = Study(
    'scant:17:taylor-cartwright', 'Scienze dell’Antichità 17, 297–324',
    'The Making and Re-Making of Clay Tablets', 'Jonathan Taylor and Caroline Cartwright', '2011',
    'https://www.academia.edu/2225793/The_making_and_re_making_of_clay_tablets')
HANDBOOK = Study(
    'oxfordhb:9780199557301:1', 'The Oxford Handbook of Cuneiform Culture, ch. 1, 4–31',
    'Tablets as Artefacts, Scribes as Artisans', 'Jonathan Taylor', '2011',
    'https://www.academia.edu/2216869/Tablets_as_artefacts_scribes_as_artisans',
    '10.1093/oxfordhb/9780199557301.013.0001')
WIDELL = Study(
    'sjac:7:widell', 'Supplements to the Journal of Ancient Civilizations 7, 289–315',
    'Administrative and Archival Procedures in Early Babylonia. '
    'With an Addendum on the Implications on Sealing Practices',
    'Magnus Widell', '2021', 'https://www.academia.edu/51706347/'
    'Administrative_and_Archival_Procedures_in_Early_Babylonia_With_an_Addendum_on_the_Implications_on_Sealing_Practices')
XRPD = Study(
    'npjhs:13:605', 'npj Heritage Science 13, 605',
    'A synchrotron X-ray powder diffraction study of cuneiform clay artefacts',
    'Riccardo Cameli Manzo, Zsombor J. Földi, Szilvia Jáka-Sövegjártó and Martin Etter', '2025',
    'https://www.nature.com/articles/s40494-025-02182-z',
    '10.1038/s40494-025-02182-z', '© The Author(s) 2025. CC BY 4.0. See individual credits.')
XRPD_COPY = ('https://www.researchgate.net/publication/397967703_'
             'A_synchrotron_X-ray_powder_diffraction_study_of_cuneiform_clay_artefacts')

# Published figures have their own ordering. A side label here locates the
# figure panel, never the obverse or reverse of the artefact.
BM = {
    'P101698': ('12391', 'pp. 311–312', 'fig. 5, right',
                'Field survey text. The authors identify a later addition to the inscription.'),
    'P206678': ('23687', 'p. 311', None,
                'The authors report shallow wedges consistent with writing after the clay began to dry.'),
    'P208254': ('26783', 'pp. 299–300', None,
                'The authors describe overlapping strips of clay visible in a damaged tablet. '
                'They suggest water may have bonded the layers.'),
    'P315663': ('12923', 'p. 311', 'fig. 4, right',
                'The authors place the last column on the left after the clay began to dry.'),
    'P315695': ('13141', 'p. 312', 'fig. 5, left',
                'The authors propose a practice tablet with three attempts at writing as the clay dried.'),
    'P319109': ('19719', 'p. 311', 'fig. 4, left',
                'The authors identify additional writing after the main inscription.'),
}

# Table 2, p. 7. Preserve the reported total for the four clay minerals,
# including its precision. The other columns have blanks in the source.
HAMBURG = {
    'P603078': ('Girsu', {'1920.107.a': '46.3', '1920.107.b': '47.6'}),
    'P603084': ('Girsu?', {'1898.135': '44.0'}),
    'P603086': ('Girsu', {'1920.108.a': '21.0', '1920.108.b': '23.4'}),
    'P603087': ('Girsu/Adab?', {'1898.134.a': '34.1', '1898.134.b': '29.2'}),
}

# The source cites BM 13059a separately. The museum index lists only
# the unsuffixed inventory. Keep that panel as a candidate within the row.
HANDBOOK_FIGURES = {
    'P108611': ('24964', 'p. 9, fig. 1.2a, top'),
    'P202257': ('19525', 'p. 9, fig. 1.2a, middle'),
    'P129807': ('13059', 'p. 9, fig. 1.2a, middle'),
    'P202243': ('19176', 'p. 9, fig. 1.2a, middle'),
    'P202784': ('26972', 'p. 9, fig. 1.2a, middle'),
    'P102519': ('26950', 'p. 9, fig. 1.2a, middle'),
    'P208254': ('26783', 'p. 12, fig. 1.3'),
    'P320125': ('22903', 'p. 20, fig. 1.7, right'),
}
HANDBOOK_NOTES = {
    'P206679': ('23688', 'p. 8', 'A sealed blank cited among examples of tablets without writing.'),
    'P208254': ('26783', 'p. 11', 'Taylor observes a flap holding the folds together and an outer layer '
                'folded crosswise over the core.'),
    'P116411': ('13038', 'p. 13', 'Taylor attributes paired wedge impressions to a split stylus.'),
    'P206678': ('23687', 'p. 16', 'The last column was written after the clay began to harden.'),
    'P202243': ('19176', 'p. 16', 'Taylor places the upper lines of the reverse after the lower lines.'),
    'P320125': ('22903', 'p. 20', 'The figure shows a tablet inside its envelope.'),
}


def bm_photo(study, locator):
    return dict(kind='photo', url=study.url, locator=locator,
                credit='© The Trustees of the British Museum', rights='Link only.')


def british(cdli):
    for pid, (number, page, figure, observation) in BM.items():
        row = cdli[pid]
        require_inventory(row, 'BM ' + number.zfill(6))
        if row['object']['collection_ids'] != [868]:
            raise ValueError(f'Check British Museum authority for {pid}')
        locator = ', '.join(part for part in (page, figure, 'BM ' + number) if part)
        item = record(
            pid, TAYLOR, None, locator, 'Unique British Museum inventory in the Girsu corpus',
            details=dict(scope='tablet', inventory_as_printed='BM ' + number, observation=observation))
        if figure:
            item['resources'] = [bm_photo(TAYLOR, page + ', ' + figure)]
        if pid == 'P315695':
            item['details']['proposed_use_status'] = 'candidate'
        if pid == 'P208254':
            require_publication(row, 'cdli:110505', '519')
            item['publications'].append(publication(WIDELL, None, 'pp. 297–298, fig. 3'))
            item['resources'] = [bm_photo(WIDELL, 'p. 298, fig. 3')]
            item['details']['second_study'] = dict(
                url=WIDELL.url, explicit_pid='P208254', inventory_as_printed='BM 26783',
                reference='PPAC 5 519', qualification='Widell questions whether the technique was widespread.')
        yield item


def handbook(cdli, museum):
    for pid in sorted(set(HANDBOOK_FIGURES) | set(HANDBOOK_NOTES)):
        row = cdli[pid]
        figure = HANDBOOK_FIGURES.get(pid)
        passage = HANDBOOK_NOTES.get(pid)
        number = (figure or passage)[0]
        require_inventory(row, 'BM ' + number.zfill(6))
        if row['object']['collection_ids'] != [868] or (passage and passage[0] != number):
            raise ValueError(f'Check handbook inventory {pid}')
        label = 'BM ' + number
        references = [part[1] for part in (figure, passage) if part]
        item = record(
            pid, HANDBOOK, None, ', '.join(dict.fromkeys(references)) + ', ' + label,
            'Unique British Museum inventory in the Girsu corpus',
            details=dict(scope='tablet', inventory_as_printed=label))
        if figure:
            item['resources'] = [bm_photo(HANDBOOK, figure[1])]
        if passage:
            item['details']['observation'] = passage[2]
        if pid == 'P129807':
            require_inventory(museum[pid], '13059')
            item['resources'].append(dict(
                bm_photo(HANDBOOK, 'p. 20, fig. 1.7, left, BM 13059a'),
                status='candidate', scope='envelope fragment'))
            item['issues'] = [dict(kind='component_suffix', detail=(
                'The left panel is labelled BM 13059a. Both CDLI and the museum index omit the suffix.'))]
        if pid == 'P320125':
            require_inventory(museum[pid], '22903,a')
            item['details']['scope'] = 'tablet and envelope'
            item['details']['museum_inventory'] = '22903,a'
            item['resources'][0]['scope'] = 'tablet inside envelope'
        if pid == 'P206679':
            item['details']['seal_report'] = 'sealed'
            item['details']['recorded_as_blank'] = True
        yield item


def hamburg(cdli, museum):
    for pid, (origin, totals) in HAMBURG.items():
        row = cdli[pid]
        if row['object']['collection_ids'] != [745]:
            raise ValueError(f'Check Hamburg collection for {pid}')
        inventory = {i['value'].split('/')[1] for i in row['identifiers'] if i['scheme'] == 'mkgh'}
        components = {r['object']['museum_no']: r for r in museum[pid]}
        if set(totals) != inventory or inventory != set(components):
            raise ValueError(f'Check component assignments for {pid}')
        samples = []
        for mark, value in totals.items():
            component = components[mark]
            if component['status'] != 'confirmed':
                raise ValueError(f'Check museum inventory {mark}')
            samples.append(dict(
                sample=mark, sum_clay_wt_percent=value, component=component['details']['component'],
                museum_url=component['url']))
        result = record(
            pid, XRPD, 7, 'p. 7, table 2, ' + ', '.join(totals),
            'Exact specimen numbers in the study, CDLI and the Hamburg museum catalogue',
            object={'provenience': origin}, details=dict(
                scope='component measurements', method='Synchrotron X-ray powder diffraction',
                beamline='PETRA III P02.1, DESY', measured_quantity='Combined weight percent of '
                'illite, chlorite, kaolinite and palygorskite', samples=samples,
                checked_copy=XRPD_COPY, period='Ur III', provenience_status='candidate' if '?' in origin else 'asserted'))
        if pid == 'P603078':
            result['resources'] = [dict(
                kind='photo', url=XRPD.at(3), locator='p. 3, fig. 2g',
                credit=XRPD.authors, rights=XRPD.rights, scope='tablet and envelope')]
        yield result


def extract(cdli_path, museum_path, bm_path):
    targets = set(BM) | set(HAMBURG) | set(HANDBOOK_FIGURES) | set(HANDBOOK_NOTES)
    cdli = {r['source_id']: r for r in read(cdli_path) if r['source_id'] in targets}
    museum = {pid: [] for pid in HAMBURG}
    for row in read(museum_path):
        if row['source_id'] in museum:
            museum[row['source_id']].append(row)
    bm = {r['source_id']: r for r in read(bm_path) if r['source_id'] in {'P129807', 'P320125'}}
    studies = [*british(cdli), *handbook(cdli, bm), *hamburg(cdli, museum)]
    for result in sorted(studies, key=lambda row: (row['source_id'], row['publications'][0]['key'])):
        result['source'] = 'glyptic_material'
        yield result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cdli', type=Path, default=ROOT / 'evidence/cdli.jsonl.gz')
    parser.add_argument('--museum', type=Path, default=ROOT / 'evidence/museums_mkgh.jsonl.gz')
    parser.add_argument('--bm', type=Path, default=ROOT / 'evidence/bm.jsonl.gz')
    parser.add_argument('--output', type=Path, default=ROOT / 'evidence/glyptic_material.jsonl.gz')
    args = parser.parse_args()
    print(write(args.output, extract(args.cdli, args.museum, args.bm)), 'material study observations')
