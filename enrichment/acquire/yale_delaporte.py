"""Checked observations from Delaporte's 1920 Louvre seal catalogue, Tello section."""
from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path
import re
from typing import NamedTuple

from ..common import ROOT, compact, normalize, read, write

BOOK = 'https://archive.org/download/cataloguedescyli01muse/cataloguedescyli01muse.pdf'
KEY = 'cdli:99'
CREDIT = 'L. Delaporte, Musée du Louvre. University of Toronto scan via Internet Archive.'
RIGHTS = '1920 edition, public domain in the United States'
SEALS = {26, 88, 111, 121, 122, 154, 164, 214, 225}
MULTIPLE_SEALS = {140, 141, 142, 143, 144, 181, 182, 183, 184, 192, 194, 198, 219, 220, 221, 222}


class Entry(NamedTuple):
    pages: str
    inventory: str
    credit: str
    carrier_or_material: str
    mm: str
    plate: str
    date: str

    def scan(self, last=False):
        page = self.pages.split('-')[-1 if last else 0]
        return f'{BOOK}#page={2 * int(page) + 13}'


# Reviewed by entry and plate. Expand shared inventory prefixes and convert
# units and descriptions into fields. Preserve old date conventions and
# incomplete measurements. For an impression mm is never the tablet size.
CATALOGUE = """
26|3|MNB 1475|Sarzec|limestone|24 × 11|3.2|Époque archaïque
50|5|AOT c. 379|Sarzec|tablet|x + 20|-|Bour-Sin 9
67|6|AOT c. 388|Sarzec|envelope|26|8.8|Gimil-Sin 2
72|6|AOT c. 33|Sarzec|envelope|20|8.11|destruction of Simourou
73|6-7|AO 3708|acquisition|envelope|27|8.13|Doungi x + 39
88|8|MNB 1465|Sarzec 1879|brownish jasper|29 × 15|4.6|Époque d’Agadé (?)
109|13|AOT c. 389|Sarzec|tablet|26|-|Gimil-Sin 2
110|13|AO 447, AO 448|Sarzec|bulla fragments|27|10.1, 2|-
111|13|AO 4359|Cros 1904|whitish marble|40 × 25|5.8|Doungi, second period
112|13-14|AO 4623|acquisition|envelope|-|10.4|Doungi x + 44
113|14|AOT c. 37, AOT c. 369|Sarzec|envelope|23|10.3, 6|Bour-Sin 8
114|14|AOT c. 32|Sarzec|envelope|22|10.5|Bour-Sin 8
115|14|AO 2464|acquisition|envelope|26|-|Gimil-Sin 9
116|14|AO 3548, AO 3549|Sarzec 1898|envelopes|25|10.7, 9|Doungi x + 31
117|14|AO 3727|acquisition|tablet|x + 22|10.11|Bour-Sin 5
118|14|AOT c. 400|Sarzec|tablet|24|10.14|Gimil-Sin 9
119|14|AOT c. 35, AOT c. 367|Sarzec|envelopes|27|10.15|Bour-Sin 7 and 8
120|14|AOT c. 398|Sarzec|tablet|21|-|Gimil-Sin 2
121|14-15|MNB 1461|Sarzec 1878|serpentine|26 × 14|5.10|Époque d’Our
122|15|MNB 1462|Sarzec 1878|brown stone|24 × 14|5.11|Époque d’Our
124|15|AO 4201|Cros 1903|bulla|-|11.7|Doungi
125|15|AOT c. 19, AOT c. 361|Sarzec|envelopes|26|-|Bour-Sin 7 and 8
126|15|AOT c. 26, AOT c. 36|Sarzec|envelopes|-|-|Bour-Sin 8 and Gimil-Sin 1
127|15|AOT c. 18|Sarzec|envelope|-|-|Gimil-Sin 4
128|15|AOT c. 406|Sarzec|tablet|24|-|Époque d’Our, date lost
129|15|AOT c. 362, AOT c. 364|Sarzec|envelopes|-|10.16|Bour-Sin 7
130|15|AOT c. 43|Sarzec|envelope|-|11.2|Gimil-Sin 1
131|15|AO 4265–4281, AO 4283–4296|Cros 1904|tablets|25|-|Doungi x + 40
132|15-16|AO 4220|Cros 1904|envelope|20|-|Doungi x + 34
133|16|AOT c. 21|Sarzec|envelope|-|-|Gimil-Sin 5
134|16|AO 3713|acquisition|envelope|21|11.4|Bour-Sin 4
135|16|AOT c. 372, AOT c. 385|Sarzec|tablets|22|-|Bour-Sin 9 and Gimil-Sin 1
136|16|AOT c. 391|Sarzec|envelope|22|-|Gimil-Sin 3
137|16|AOT c. 378|Sarzec|tablet|19|11.1|Bour-Sin 9
138|16|AOT c. 396|Sarzec|tablet|-|-|Gimil-Sin 8
139|16|AOT c. 380|Sarzec|envelope|x + 21|-|Bour-Sin 9
140|16|AOT c. 28|Sarzec|envelope|-|-|Bour-Sin 9
141|16|AOT c. 15|Sarzec|envelope|A 23, B 23, C 22|-|Gimil-Sin 1
142|16-17|AOT c. 387|Sarzec|envelope|C 22|10.17|Gimil-Sin 2
143|17|AOT c. 42|Sarzec|envelope|-|10.12|Gimil-Sin 2
144|17|AOT c. 17|Sarzec|envelope|-|-|Gimil-Sin 9
145|17|AO 4627|acquisition|envelope|-|-|Doungi x + 45
146|17|AOT c. 371|Sarzec|tablet|26|-|Bour-Sin 8
147|17|AOT c. 23|Sarzec|envelope|26|-|Gimil-Sin 1
148|17|AO 3545|Sarzec 1900|envelope|x + 23|11.3|Doungi x + 30
151|17|AO 3702|acquisition|envelope|x + 27|-|Doungi x + 45
152|18|AO 3697|acquisition|envelope|24|-|Époque d’Our
153|18|AO 4624|acquisition|envelope|-|11.6|Doungi x + 43
154|18|MNB 1457|Sarzec 1879|serpentine|26 × 15|5.7|Époque d’Our
155|18|AO 4213|Cros 1904|envelope|26|-|Doungi x + 30
156|18|AO 3701|acquisition|envelope|-|11.9|Bour-Sin 3
157|18|AOT c. 365|Sarzec|envelope|-|-|Bour-Sin 7
158|18|AOT c. 24|Sarzec|envelope|24|-|Bour-Sin 7
159|18|AOT c. 41|Sarzec|tablet|19|-|Gimil-Sin 1
161|18|AO 4255|Cros 1904|envelope|-|-|Époque d’Our
164|18|MNB 1473|Sarzec 1879|serpentine|30 × 16|5.9|Époque d’Our
169|19|AOT c. 370|Sarzec|envelope|x + 20|-|Bour-Sin 8
170|19|AOT c. 22|Sarzec|envelope|23|-|first year of one of the last three kings of Ur
171|19|AO 3707|acquisition|envelope|-|-|Bour-Sin 4
172|19|AO 3550|Sarzec 1900|envelope|x + 27|-|Doungi x + 38
173|19|AOT c. 376|Sarzec|envelope|21|-|Bour-Sin 9
174|19|AOT c. 45|Sarzec|envelope|-|-|Gimil-Sin 1
175|19|AOT c.|Sarzec|envelope|30|-|Gimil-Sin 7
176|19|AOT c. 8|Sarzec|spherical bulla|-|-|Bour-Sin 9
177|19|AOT c. 377|Sarzec|tablet|21|11.10|Bour-Sin 9
178|19|AOT c. 360|Sarzec|envelope|-|-|Bour-Sin 1
179|19|AO 3546|Sarzec 1900|envelope|x + 24|-|Doungi x + 38
181|19|AOT c. 14|Sarzec|envelope|-|-|Gimil-Sin 4
182|19-20|AOT c. 374|Sarzec|envelope|C 16|-|Bour-Sin 9
183|20|AOT c. 27|Sarzec|envelope|-|-|Bour-Sin 7
184|20|AOT c. 30|Sarzec|envelope|B 15, C 15|-|Gimil-Sin 1
185|20|AO 4164|Cros 1903|envelope fragment|-|12.2|Doungi
186|20|AO 4198|Cros 1903|bulla|-|12.1|Doungi
187|20|AOT c. 5|Sarzec|bulla fragment|25|11.12|Époque d’Our
188|20|AO 2468, AOT c. 31|Sarzec|envelope|26|11.5|Bour-Sin 8
190|21|AOT c. 403|Sarzec|tablet|27|-|Ibi-Sin 1
191|21|AOT c. 1|Sarzec|bulla fragment|-|11.14|Époque d’Our
192|21|AOT c. 6|Sarzec|bulla fragment|-|-|Gimil-Sin
193|21|AOT c. 390, AOT c. 392|Sarzec|envelopes|25|-|Gimil-Sin 2 and 5
194|21|AOT c. 373|Sarzec|envelope|-|-|Bour-Sin 9
195|21|AOT c. 20|Sarzec|envelope|-|-|Gimil-Sin 2
196|21|AO 3716|acquisition|envelope|x + 28|-|Doungi x + 44
197|21|AOT c. 405|Sarzec|tablet|24|-|Ibi-Sin k
198|21|AOT c. 363|Sarzec|envelope|-|-|Bour-Sin 7
199|21|AO 4237|Cros 1904|heart-shaped bulla|30|-|Doungi x + 31
200|21|AOT c. 366|Sarzec|envelope|-|-|Bour-Sin 7
201|21-22|AO 4224, AO 4226|Cros 1904|envelopes|28|-|Doungi x + 34
203|22|AOT c. 29, AOT c. 44|Sarzec|envelopes|26|-|Bour-Sin 7
207|22|AOT c. 375|Sarzec|envelope|19|11.11|Bour-Sin 9
209|22|AOT c. 357, AOT c. 358|Sarzec|bullae|-|-|Époque d’Our
210|22|AO 3704|acquisition|envelope|-|-|Époque d’Our
211|22|AO 3698|acquisition|envelope|-|-|Doungi x + 44
212|22|AOT c. 359|Sarzec|tablet|-|-|Doungi x + 23
213|22|AOT c. 38|Sarzec|envelope|-|11.13|Gimil-Sin 8
214|22-23|MNB 1463|Sarzec|hematite|25 × 14|6.17|Époque d’Our
215|23|AO 3547b|Sarzec 1900|envelope|x + 27|12.6|Doungi x + 30
216|23|AOT c. 4|Sarzec|envelope fragment|25|12.3|Bour-Sin
217|23|AOT c. 3|Sarzec|envelope fragment|x + 30|12.7|Gimil-Sin
218|23|AO 2450, AOT c. 25|Sarzec|envelope|27|12.9|Gimil-Sin 9
219|23|AOT c. 2|Sarzec|bulla fragment|-|8.9/12.4|Gimil-Sin
220|23|AOT c. 7|Sarzec|bulla fragment|A 19|12.8|Époque d’Our
221|23-24|AOT c. 10|Sarzec|bulla fragment|31, 26, 25|12.5a, 5b|Ibi-Sin
222|24|AOT c. 11|Sarzec|bulla fragment|-|-|Ibi-Sin
224|24|AO 3544|Sarzec 1900|envelope|21|12.10|Doungi x + 30
225|24|MNB 1464|Sarzec|green jasper|19 × 10|6.20|Époque d’Our
226|24|AO 3709 + 3734|acquisition|envelope|16|-|Doungi x + 44
227|24|AOT c. 381|Sarzec|envelope|22|-|Gimil-Sin 1
"""
ENTRIES = {int(n): Entry(*fields) for n, *fields in
           (s.split('|') for s in CATALOGUE.strip().splitlines())}

# Comparisons with Istanbul tablets. Keep distinct observations when a
# carrier is discussed in two entries. Letter belongs to Delaporte's entry.
MIO = {
    72: [('', (835,), 'same seal')],
    115: [('', (617,), 'same seal, fuller impressions in the preceding year')],
    135: [('', (5978, 6653), 'same seal as T. 135 and T. 183 B')],
    136: [('', (978,), 'probably the same seal')],
    138: [('', (838, 841, 842), 'same seal')],
    140: [('B', (951,), 'eagle detail on the seal of Bazi, compare T. 194 C')],
    141: [('A', (7279,), 'different seal, same owner and inscription')],
    147: [('', (7154,), 'different seal, same inscription')],
    161: [('', (7506,), 'same seal')],
    172: [('', (7226, 7491, 7497), 'same seal')],
    183: [('B', (5978, 6653), 'same seal as T. 135 and T. 183 B'),
          ('E', (7195, 7196), 'possibly the same inscription, nearly erased on T. 183 E')],
    184: [('C', (6639,), 'same seal')],
    187: [('', (999,), 'same seal')],
    188: [('', (945, 6630), 'different seal, same owner')],
    191: [('', (998,), 'same seal as T. 191, T. 192 A and T. 219 B')],
    193: [('', (7162,), 'different seal, same owner')],
    194: [('', (951,), 'same set of seals')],
    201: [('', (7478,), 'different seal, same inscription and different scene')],
    203: [('', (7232,), 'second seal of the same owner, identified with T. 67')],
    213: [('', (636,), 'third seal of the owner')],
    215: [('', (7241, 7217), 'same seal')],
    218: [('', (866,), 'same seal, year 6 of Gimil-Sin on the Istanbul envelope'),
          ('', (937,), 'third seal dedicated to Ibi-Sin')],
    221: [('B', (7002, 7003, 7022, 7023), 'same seal')],
}

# Printed internal cross-references. These statements refer to cylinders.
# Two tablets bearing impressions of the same cylinder remain separate.
NOTES = {
    67: 'Second seal of Our-Galalim. Compare T. 203, first seal, and the note there on MIO 7232.',
    109: 'First seal of Our-doun. A further impression from the 1894 excavations is mentioned.',
    110: 'Second seal of Our-doun. Figures 1 and 2 correspond to AO 447 and AO 448 respectively.',
    119: 'The two envelopes are grouped in print. The suffix b in CDLI is absent here.',
    129: 'The figure is explicitly based on AOT c. 364.',
    130: 'First seal of Azida. T. 142 C is the second.',
    132: 'First seal of Our-aba. T. 136 is the second.',
    135: 'Same seal as T. 183 B.',
    136: 'Second seal of Our-aba. The first is T. 132.',
    140: 'A is the second seal of Our-Ningizida, compared with T. 183 A. C refers to T. 141 B.',
    141: 'B bears an added name of a second owner. C refers to T. 130.',
    142: 'A and B refer to T. 141 A and B. C is distinguished from T. 130 by the eagle design.',
    143: 'A and B are first seals, compared with T. 144 C and A respectively. C refers to T. 142 C.',
    144: 'A and C are second seals, compared with T. 143 B and A respectively.',
    153: 'First seal of Mansouna. The second is T. 174.',
    174: 'Second seal of Mansouna. The first is T. 153.',
    181: 'C refers to T. 142 C.',
    182: 'A refers to T. 140 A and B to T. 141 B.',
    183: 'A is distinguished from T. 140 A. B refers to T. 135 and D to T. 130.',
    184: 'A refers to T. 183 A and B to T. 182 C.',
    191: 'Also impressed on T. 192 and T. 219.',
    192: 'A refers to T. 191 and B to T. 219, pl. 8 fig. 9.',
    194: 'C refers to T. 140 B.',
    198: 'A refers to T. 140 B.',
    203: 'First seal of Our-Galalim. Compare the second on T. 67 and MIO 7232.',
    217: 'First (?) seal of Arad-Nannar, citing Ward fig. 52b and RTC 430.',
    218: 'Second (?) seal of Arad-Nannar, citing RTC 429.',
    219: 'A reappears with a changed royal name on T. 221 A. B refers to T. 191 and C to T. 192.',
    220: 'B and C refer to T. 221.',
    221: 'A is identified with T. 219 A after recutting the royal name from Gimil-Sin to Ibi-Sin.',
    222: 'Impressions of the four cylinders described at T. 220 and T. 221.',
}

# Other witnesses explicitly cited for the Tello objects in this extract.
CITED = {
    88: 'Ward fig. 561',
    110: 'Ward figs. 421, 1240',
    111: 'NFT p. 143',
    116: 'RTC 420 and 421, Ward fig. 39a',
    124: 'NFT p. 248',
    148: 'RTC 422',
    172: 'RTC 424',
    176: 'RTC 427',
    179: 'RTC 423',
    185: 'NFT p. 185',
    186: 'NFT p. 185',
    188: 'RTC 425',
    199: 'NFT p. 185',
    215: 'RTC 418, Ward fig. 51a',
    217: 'RTC 430, Ward fig. 52b',
    218: 'RTC 429',
    222: 'RTC 431',
    224: 'RTC 417',
}

# These are differently reported years of reign. No attempt is made to
# convert the author's Doungi x + n dates using a modern chronology.
DIFFERING_YEARS = {67: 'SS08', 120: 'SS08', 139: 'SS01', 156: 'AS04', 178: 'AS02'}

# Conflicts concern the specific reference, not the archaeological field number.
LOUVRE_ERRORS = {
    'P511424': ('louvre:cl010140157:bibliography:0', 'T. 301'),
    'P128445': ('louvre:cl010149799:bibliography:1', 'T. 309'),
    'P480689': ('louvre:cl010123856:bibliography:0', 'T. 210'),
}


def mark_parts(number):
    text = ENTRIES[number].inventory
    if number == 131:
        # Only endpoints actually printed in the range are used.
        return re.findall(r'AO \d+', text.replace('–', ' AO '))
    if number == 175:
        return []  # Prefix printed with a blank.
    return text.split(', ')


def physical_marks(obj):
    for key in ('museum_no', 'accession_no', 'excavation_no'):
        mark = obj.get(key, '')
        if re.fullmatch(r'(?:AO|MNB)\s*\d+|AOT ?c\.?\s*\d+', mark, re.I):
            yield normalize(mark)
        elif mark == 'AO 00447+ AO 00448':
            yield 'ao 447'
            yield 'ao 448'
        elif mark == 'AO 03709 + AO 03734':
            yield normalize('AO 3709 + 3734')


def citation(number, *, part='', comparison=None):
    entry = ENTRIES[number]
    locator = ('pp. ' if '-' in entry.pages else 'p. ') + entry.pages
    ref = f'T. {number}' + (f' {part}' if part else '')
    if comparison:
        ref += f', comparison with MIO {comparison}'
    return dict(key=KEY, designation='CCL 1', year='1920', locator=locator, reference=ref,
                authors='Louis Delaporte, with F. Thureau-Dangin',
                title='Catalogue des cylindres, cachets et pierres gravées de style oriental. '
                      'I. Fouilles et missions',
                type='comparison' if comparison else 'seal_catalogue',
                url=entry.scan(last=bool(comparison)))


def images(number, pid, *, composite):
    entry = ENTRIES[number]
    # Do not assume order corresponds to figure numbers in a group, or
    # assign a photograph of multiple impressions to a particular seal.
    if composite and number in MULTIPLE_SEALS:
        return []
    if not composite and (number in {113, 119} or (number == 129 and pid != 'P109078')):
        return []
    plates = entry.plate
    if number == 116 and not composite:
        plates = {'P128573': '10.7', 'P128574': '10.9'}[pid]
    links = []
    if plates != '-':
        for plate in plates.split('/'):
            pl, figures = plate.split('.', 1)
            links.append(dict(kind='photo', url=f'{BOOK}#page={2 * int(pl) + 205}',
                              locator=f'pl. {pl}, fig. {figures}', rights=RIGHTS, credit=CREDIT,
                              face='seal illustrations' if number in SEALS else 'seal impressions'))
    if number in {110, 224}:
        links.append(dict(kind='drawing', url=entry.scan(), credit=CREDIT, rights=RIGHTS,
                          locator=f'p. {entry.pages}, T. {number}'))
    return links


def louvre_issue(pid, detail):
    key, value = LOUVRE_ERRORS[pid]
    return dict(kind='disputed_publication', key=key, reference=value, value=value, detail=detail)


def outside_series(pid):
    message = ('The 1920 Tello series has 256 numbers. Pottier lists its scope on p. VIII, '
               'T. 256 ends the series on p. 26, and the next section begins on p. 27.')
    issues = [louvre_issue(pid, message)]
    if pid == 'P511424':
        issues.append(dict(kind='cdli_publication_reference_conflict', key=KEY, value='T.301',
                           detail=message + ' The excavation number T 0301 is a separate identifier.'))
    return dict(source='yale_delaporte', source_id=pid, status='unresolved', issues=issues,
                basis='Checked the disputed locators against the preface and consecutive printed pages.',
                url=BOOK + '#page=13',
                details=dict(scope='publication reference check', catalogue='Delaporte 1920, CCL 1',
                             series='T', last_number=256, end_url=BOOK + '#page=65',
                             next_section_url=BOOK + '#page=67'))


def issues_for(number, pid, oracc):
    if number in {26, 88}:
        yield dict(kind='period_difference', detail='The printed period is '
                   + ENTRIES[number].date + '. CDLI reports Ur III.')
    if number in DIFFERING_YEARS and pid in oracc:
        year = oracc[pid].get('details', {}).get('date_of_origin', '')
        if year.split(' ')[0] != DIFFERING_YEARS[number]:
            raise ValueError(f'Check ePSD2 year at {pid}')
        yield dict(kind='year_difference', detail=f'CCL gives {ENTRIES[number].date}. '
                   f'Compare ePSD2 {year}. These historical and modern dates are kept separately.')
    if pid == 'P480689':
        yield louvre_issue(pid, 'AO 4224 is with AO 4226 at T. 201. T. 210 lists AO 3704 on the same page.')
    if pid in {'P108801', 'P108808'}:
        mismatch = {
            'P108801': ('cl010148928', 'CCO T. 187', 'T. 191', 'AOT c. 1', 'AOT c. 5'),
            'P108808': ('cl010148934', 'CCO T. 192', 'T. 221', 'AOT c. 10', 'AOT c. 6'),
        }
        ark, value, preferred, mark, alternate = mismatch[pid]
        yield dict(kind='louvre_catalogue_number_conflict', value=value, preferred=preferred,
                   related_labels=['AOTc 6'] if pid == 'P108808' else [],
                   url='https://collections.louvre.fr/ark:/53355/' + ark,
                   detail=f'The Louvre catalogue number is {value}. Its bibliography and CDLI give '
                          f'{preferred}, where Delaporte lists {mark}. {value[4:]} lists {alternate}.')
    if pid == 'P128584':
        yield dict(kind='catalogue_scope', value='CCO T. 220', preferred='CCO T. 222',
                   url='https://collections.louvre.fr/ark:/53355/cl010148935',
                   detail='The Louvre lists CCO T. 220 and T. 222. The latter identifies AOT c. 11 '
                          'and refers to the cylinders at T. 220 and T. 221. T. 220 lists AOT c. 7.')
    if pid == 'P480969':
        yield dict(kind='cdli_publication_reference_conflict', key=KEY, value='T.153, T. 174',
                   preferred='T.153', detail='T. 153 lists AO 4624. T. 174 lists AOT c. 45 '
                   'and describes a second seal of the same owner.')
    if pid in {'P454586', 'P457704', 'P456482'}:
        refs = {'P454586': 'T. 130 and T. 142 C', 'P457704': 'T. 143 A and T. 144 C',
                'P456482': 'T. 153 and T. 174'}[pid]
        yield dict(kind='seal_distinction', detail=f'CDLI cites {refs} together on one composite. '
                   'Delaporte treats them as different seals of one owner.')
    if pid in {'P457315', 'P457856'}:
        yield dict(kind='seal_ownership', detail='Two CDLI composites cite T. 141 B. Delaporte '
                   'describes a second owner’s added name on one cylinder.')
    if pid in {'P109100', 'P457654', 'P457663', 'P108836'}:
        yield dict(kind='seal_distinction', detail='CDLI links AOT c. 388 to P457654, cited as T. 203. '
                   'CCL gives AOT c. 29 and 44 there and assigns AOT c. 388 to a second seal, T. 67.')
    if pid == 'P121767':
        yield dict(kind='campaign_chronology', detail='CCL credits Cros 1903. Louvre cl010123845 '
                   'dates acquisition by partage to 1904. The events may differ.')
    if pid == 'P121768':
        yield dict(kind='campaign_chronology', detail='CCL credits Cros 1903. NFT p. 248, final '
                   'comparison and n. 1, tentatively places AO 4198 among the 1904 finds.',
                   url='https://archive.org/download/nouvellesfouille00crosuoft/'
                       'nouvellesfouille00crosuoft.pdf#page=262')
    if number == 175:
        yield dict(kind='incomplete_inventory', detail='T. 175 prints AOT c. without a number.')
    if pid == 'P109083':
        yield dict(kind='uncertain_accession', detail='CDLI reports AO 2530 missing. AOT c. 369 '
                   'is a possible correspondence via DAS 369. The catalogue groups it with AOT c. 37.')
    if pid == 'P500139':
        yield dict(kind='missing_cdli_inventory', detail='CDLI has AO —. Firth’s comment of '
                   '2017-02-22 tentatively suggests AO 04623. CCL and ePSD2 give this number. '
                   'Toscanne RT 31 p. 130 N has no inventory number.')


def describe(number):
    e = ENTRIES[number]
    details = dict(entry=number, printed_pages=e.pages, entry_inventory=e.inventory,
                   entry_credit=e.credit, catalogue_note=NOTES.get(number), other_citations=CITED.get(number),
                   inventory_page_url=e.scan(last=True) if '-' in e.pages else None,
                   entry_date=e.date if e.date != '-' else None,
                   entry_plate_figures=e.plate if e.plate != '-' else None)
    if number not in SEALS:
        details.update(carrier=e.carrier_or_material, impression_height_mm=e.mm if e.mm != '-' else None)
    return compact(details)


def observation(number, pid, details, basis, status, oracc, *, part='', obj=None):
    e = ENTRIES[number]
    links = images(number, pid, composite=details['role'] == 'seal record')
    return compact(dict(
        source='yale_delaporte', source_id=pid, status=status, basis=basis, url=e.scan(),
        publications=[citation(number, part=part)], resources=links, object=obj,
        details=compact(dict(describe(number), **details)),
        issues=list(issues_for(number, pid, oracc)),
    ))


def physical(number, pid, marks, oracc):
    entry = ENTRIES[number]
    obj = {}
    status = 'confirmed'
    details = dict(role='impression on carrier')
    basis = 'Printed inventory in the Louvre catalogue and CDLI'
    if number == 110:
        obj['museum_no'] = entry.inventory
        basis = 'Both printed fragment numbers occur together in the CDLI museum number'
    elif number == 215:
        basis = 'AO 3547b is the envelope in ePSD2 AO 03547a+b. CCL also cites RTC 418.'
        details.update(scope='envelope component', component=entry.inventory)
    elif pid in ('P108832', 'P109083'):
        status = 'asserted'
        basis = 'Explicit CDLI seal-information citation, supported by the linked composite'
        if number == 113:
            details['possible_accession'] = 'AOT c. 369'
        # Neither an unnumbered prefix nor a possible correspondence is an alias.
    else:
        for mark in marks:
            field = 'accession_no' if mark.startswith('AOT') else 'museum_no'
            if field in obj:
                raise ValueError(f'Unexpected repeated inventory at {pid}')
            obj[field] = mark
        if number == 112:
            basis = 'AO 4623 in CCL and ePSD2 plus a CDLI link to the T. 112 composite P455839'
            obj['museum_no_status'] = 'asserted'
            details.update(
                compare_url='https://archive.org/download/recueildetravaux31masp/'
                            'recueildetravaux31masp.pdf#page=158',
                comparison='Toscanne N, upper drawing, and pl. 10 fig. 4 share the arrangement '
                           'of the central seal legend and writing at both edges. The carrier '
                           'identification is a historical attribution.',
            )
        elif number == 176:
            basis = 'Louvre cl010124553 has AOTc 8. CCL and CDLI both give RTC 427.'
        elif number == 131:
            basis = 'Exact inventory at a printed range endpoint and direct CDLI citation'
            details['scope'] = 'one numbered tablet in a group'
        elif number == 226:
            basis = 'Both printed joined inventory numbers in the same order as CDLI'
    if number in SEALS:
        details['role'] = 'physical seal'
        obj.update(material=entry.carrier_or_material, dimensions=entry.mm + ' mm',
                   artifact_type='cylinder seal')
    return observation(number, pid, details, basis, status, oracc, obj=obj)


def impression_targets(row):
    return {link['target'] for link in row.get('relations', ()) if link['kind'] == 'impressed_on'}


def composite(number, row, part, physical_ids, oracc):
    pid = row['source_id']
    targets = impression_targets(row)
    checked = sorted(targets & physical_ids)
    details = dict(role='seal record', part=part, cross_checked_carriers=checked)
    status = 'confirmed' if checked else 'asserted'
    basis = ('CDLI citation and explicit impression link to the catalogued carrier' if checked else
             'Explicit CDLI seal citation without a direct match to the printed carrier')
    if number == 67:
        # Delaporte's comparison in T. 203 supplies the other carrier of T. 67.
        if 'P114683' not in targets:
            raise ValueError('Check MIO 7232 for T. 67')
        details.update(cross_checked_carriers=['P114683'], comparison_url=ENTRIES[203].scan())
        basis = 'CDLI citation and link to MIO 7232, identified with T. 67 under T. 203'
        status = 'confirmed'
    if number == 175:
        status = 'asserted'
        details.pop('cross_checked_carriers')
        basis = 'CDLI cites this entry. No numbered inventory is printed.'
    return observation(number, pid, details, basis, status, oracc, part=part)


def comparison(number, part, mid, meaning, row):
    pid = row['source_id']
    volume = 2 if mid < 1000 else (3 if mid < 7000 else 4)
    if mid == 7002:
        if not cited(row, 'MVN 6', '2'):
            raise ValueError('Check the Istanbul mark for MVN 6, 2')
        basis = 'MIO number matches the Ist L inventory. CDLI cites MVN 6 no. 2.'
    else:
        if not cited(row, f'ITT {volume}', str(mid)):
            raise ValueError(f'Check the Istanbul inventory or ITT locator at {pid}')
        basis = 'MIO number in Delaporte matches the Ist L inventory and ITT item in CDLI'
    details = compact(dict(role='seal comparison', entry=number, part=part,
                           printed_page=int(ENTRIES[number].pages.split('-')[-1]),
                           compared_carrier=f'MIO {mid}', comparison=meaning,
                           scope='Istanbul envelope only' if mid == 866 else None))
    issues = []
    if number in {141, 147, 201, 213}:
        issues.append(dict(kind='seal_distinction', detail='The two carriers have a shared '
                           'CDLI composite link. Delaporte distinguishes the cylinders.'))
    if number == 161:
        issues.append(dict(kind='seal_distinction', detail='Delaporte gives the same cylinder on '
                           'AO 4255 and MIO 7506. CDLI links different composites.'))
    return compact(dict(
        source='yale_delaporte', source_id=pid, basis=basis, status='confirmed',
        publications=[citation(number, part=part, comparison=mid)], details=details, issues=issues,
        url=ENTRIES[number].scan(last=True),
    ))


def cited(row, title, reference):
    return any(p.get('designation') == title and p.get('reference') == reference
               for p in row.get('publications', ()))


def accession_key(s):
    return normalize(s.replace('AOT c.', 'AOTc'))


def extract(cdli, louvre, oracc):
    # This is an accession crosswalk, never a join by reading, date or owner.
    wanted_marks = {accession_key(m) for n in ENTRIES for m in mark_parts(n)}
    wanted_mio = {i for comparisons in MIO.values() for _, ids, _ in comparisons for i in ids}
    marks = defaultdict(set)
    sources, istanbul = {}, {}
    seals = []
    for row in read(cdli):
        pid = row['source_id']
        obj = row.get('object', {})
        museum = obj.get('museum_no', '')
        match = re.fullmatch(r'Ist L 0*(\d+)(?: & MAH 16278)?', museum)
        if match and int(match[1]) in wanted_mio:
            mid = int(match[1])
            if mid in istanbul:
                raise ValueError(f'Ambiguous Ist L {mid}')
            istanbul[mid] = row
        refs = [p['reference'] for p in row.get('publications', ()) if p['key'] == KEY]
        if 647 in obj.get('collection_ids', ()):
            for mark in physical_marks(obj):
                if mark in wanted_marks:
                    marks[mark].add(pid)
            sources[pid] = row
        elif refs:
            if museum or obj.get('artifact_type') != 'seal (not impression)':
                raise ValueError(f'Check seal record {pid}')
            for ref in refs:
                for n, part in re.findall(r'T\. *(\d+)([A-Z]?)', ref):
                    seals.append((int(n), row, part))
    for pid, ref in [('P511424', 'T.301'), ('P480969', 'T.153, T. 174')]:
        if not cited(sources[pid], 'CCL 1', ref):
            raise ValueError(f'Check the disputed citation on {pid}')
    checked = set()
    catalogue = {}
    for row in read(louvre):
        pid = row['source_id']
        if pid == 'P128580' and row['status'] == 'confirmed':
            obj = row['object']
            if obj.get('excavation_no') == 'AOTc 8' and cited(sources[pid], 'RTC', '427'):
                marks['aotc 8'].add(pid)
        if pid in LOUVRE_ERRORS:
            if any((p['key'], p.get('reference')) == LOUVRE_ERRORS[pid]
                   for p in row.get('publications', ())):
                checked.add(pid)
        if pid in {'P108801', 'P108808', 'P128584'}:
            catalogue[pid] = {n['value'] for n in row['details']['numbers']}
            if not any(pub.get('reference') == {'P108801': 'T. 191', 'P108808': 'T. 221',
                                                'P128584': 'T. 222'}[pid]
                       for pub in row.get('publications', ())):
                raise ValueError(f'Check the Louvre bibliography at {pid}')
    for pid, labels in {'P108801': {'CCO T. 187', 'AOTc 1'},
                        'P108808': {'CCO T. 192', 'AOTc 10', 'AOTc 6'},
                        'P128584': {'CCO T. 220', 'CCO T. 222', 'AOTc 11'}}.items():
        if not labels <= catalogue[pid]:
            raise ValueError(f'Check the Louvre labels at {pid}')
    if checked != set(LOUVRE_ERRORS):
        raise ValueError('Recheck Louvre CCL locators')
    epsd = {r['source_id']: r for r in read(oracc) if r['source_id'] in sources}
    for pid, mark in [('P500139', 'AO 04623'), ('P128571', 'AO 03547a+b')]:
        if epsd[pid]['object'].get('museum_no') != mark:
            raise ValueError(f'Check the ePSD2 inventory at {pid}')
    if ('possibly AO 04623' not in sources['P500139']['details'].get('cdli_comments', '') or
            not any(r['target'] == 'P455839' for r in sources['P500139'].get('relations', ()))):
        raise ValueError('Check the CDLI comment and seal link at P500139')
    marks['ao 4623'].add('P500139')
    marks[accession_key('AO 3547b')].add('P128571')
    if wanted_marks - set(marks) != {'aotc 35', 'aotc 369'}:
        raise ValueError('Recheck missing or new Louvre inventories')
    rows = []
    carriers = defaultdict(set)
    for n in ENTRIES:
        matched = defaultdict(list)
        for label in mark_parts(n):
            key = accession_key(label)
            if key in marks:
                pid, = marks[key]
                matched[pid].append(label)
        for pid, labels in matched.items():
            rows.append(physical(n, pid, labels, epsd))
            if n not in SEALS:
                carriers[n].add(pid)
    for pid, number, target in [('P108832', 175, 'P457870'), ('P109083', 113, 'P454308')]:
        row = sources[pid]
        if (row['object'].get('seal_information') != f'Delaporte, CCL 1, T.{number}' or
                not any(r['target'] == target and r['kind'] == 'impression_of'
                        for r in row.get('relations', ()))):
            raise ValueError(f'Check reported CCL citation on {pid}')
        rows.append(physical(number, pid, [], epsd))
    for number, row, part in seals:
        rows.append(composite(number, row, part, carriers[number], epsd))
    if wanted_mio - set(istanbul) != {7003, 7022, 7023}:
        raise ValueError('Recheck the subset of Istanbul marks')
    for n, comparisons in MIO.items():
        for part, ids, meaning in comparisons:
            for mid in ids:
                if mid in istanbul:
                    rows.append(comparison(n, part, mid, meaning, istanbul[mid]))
    rows.extend(outside_series(pid) for pid in ('P511424', 'P128445'))
    return sorted(rows, key=lambda row: (row['source_id'], row['details'].get('entry', 0)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('cdli', 'louvre', 'oracc'):
        parser.add_argument('--' + name, type=Path, default=ROOT / f'evidence/{name}.jsonl.gz')
    parser.add_argument('--output', type=Path, default=ROOT / 'evidence/yale_delaporte.jsonl.gz')
    args = parser.parse_args()
    print(write(args.output, extract(args.cdli, args.louvre, args.oracc)), 'Delaporte references')
