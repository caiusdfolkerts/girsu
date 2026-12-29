"""Reviewed work identifiers for the historical AST BDTNS sigla.

A journal article requires a volume and a page inside a checked range,
or an exact article number. A book locator requires its exact abbreviation
and, where applicable, a volume. Unknown citations retain their locators.
"""
from __future__ import annotations

import re

from ..common import compact

# Checked against the BDTNS bibliography and abbreviation register.
BOOKS = {
    'AAICAB 1/1': 811, 'AAICAB 1/2': 1247, 'AAICAB 1/3': 1248, 'AAICAB 1/4': 1249,
    'AnOr 45': 421, 'AuOr. Suppl. 11': 846, 'AuOr Suppl. 11': 846, 'CUSAS 3': 1206,
    'Dynastie Chald.': 60, 'Managing the Land, Diss.': 6457, 'Métal': 361,
    'Sadberk Hanim Museum': 5680, 'UCU': 932, 'YOS 15': 5743,
    'BE 1-2': 6, 'BE 3-1': 51, 'UCP 9-2-2': 190, 'Prima dell’ alfabeto': 718,
    'Letters': 765,
    'AAS': 428, 'ABTR': 5, 'AOS 32': 266, 'AUCT 1': 623, 'AUCT 2': 674, 'AUCT 3': 675,
    'Amherst': 40, 'Amorites': 397, 'Atiqot 4': 392, 'BBVO 10': 722, 'BCT 2': 773, 'BPOA 1': 966,
    'BPOA 2': 967, 'BPOA 6': 5756, 'BPOA 7': 5757, 'Bala, Diss.': 1027, 'Berens': 106,
    'CBCT-PUL': 141, 'CBCY 3': 889, 'CBT 1': 365, 'CBT 2': 817, 'CBT 3': 958, 'CBTLCU': 258,
    'CM 26': 1026, 'CST': 210, 'CT 1': 7, 'CT 10': 24, 'CT 3': 18, 'CT 5': 19, 'CT 7': 20,
    'CT 9': 23, 'CTNMC': 247, 'CUSAS 16': 6187, 'CUSAS 24': 6470, 'CUSAS 5': 5882,
    'Comptabilité': 31, 'Corrigenda for PTST 2': 6383, 'DAS': 633, 'Dispute Resolution': 6333,
    'DoCu EPHE': 585, 'DoCu Strasbourg': 564, 'EBH': 25, 'ENES': 1065, 'Essen in Sumer': 6505,
    'Farmer’s Instructions': 780, 'HLC 1': 5778, 'HLC 2': 5779, 'HLC 3': 5780, 'HSS 4': 103,
    'ITT 2': 50, 'ITT 3': 71, 'ITT 4': 68, 'ITT 5': 143, 'Kennelmen': 787, 'Ley más antigua': 856,
    'MTBM': 977, 'MVN 1': 473, 'MVN 10': 567, 'MVN 11': 593, 'MVN 12': 587, 'MVN 13': 622,
    'MVN 15': 736, 'MVN 17': 770, 'MVN 18': 766, 'MVN 19': 801, 'MVN 2': 474, 'MVN 20': 839,
    'MVN 22': 972, 'MVN 3': 481, 'MVN 4': 488, 'MVN 5': 522, 'MVN 6': 512, 'MVN 7': 520,
    'MVN 8': 525, 'MVN 9': 543, 'Manual Labor': 6382, 'Messenger Texts, Diss.': 692, 'NATN': 594,
    'NFT': 49, 'NSGU': 332, 'NYPL': 521, 'Nisaba 03-2': 903, 'Nisaba 10': 941, 'Nisaba 13': 956,
    'Nisaba 17': 1095, 'Nisaba 18': 5752, 'Nisaba 22': 5859, 'Nisaba 7': 936, 'Nisaba 8': 940,
    'OBO 160/3': 840, 'OBTR': 38, 'OIP 104': 1115, 'Ontario 2': 911, 'PDT 2': 678, 'PPAC 4': 5919,
    'PPAC 5': 5848, 'Pisan-dub-ba Texts, Diss.': 697, 'Princeton 1': 689, 'Princeton 2': 978,
    'QNAR 1': 6199, 'RIAA': 173, 'RTC': 30, 'Rochester': 737, 'SAT 1': 771, 'SAT 2': 880,
    'SAT 3': 881, 'SET': 368, 'SNAT': 975, 'STA': 149, 'SVS I/1': 973, 'Sale Documents': 720,
    'Santag 7': 893, 'TCS 1': 400, 'TCTI 1': 976, 'TCTI 2': 814, 'TIM 6': 445, 'TLB 3': 379,
    'TMH NF 1-2': 235, 'TSDU': 458, 'TUT': 28, 'TÉL': 414, 'UCP 9-2-1': 190, 'UDT': 138, 'UNT': 453,
    'WMAH': 422,
    'Aleppo': 704, 'AOAT 249': 1006, 'Babylonisches Schriftum 1921': 146,
    'BCT 1': 653, 'BPOA 10': 6312, 'Cat RSM': 526, 'CCL I': 1039,
    'Cooks and Kitchens': 950, 'CT St Louis': 1207, 'CUSAS 22': 6344,
    'DC II/2': 2, 'HWYR': 417, 'ITT 2/1': 50, 'Kultische Kalender': 1093,
    'L’uomo': 831, 'MDP 10': 42, 'MVN 14': 686, 'MVN 16': 791,
    'Mycenaean': 1157, 'Nisaba 15/2': 6403, 'PPAC 1': 1002, 'QqTabCun.': 22,
    'REFEMA, Ur III': 6401, 'SA': 159, 'SAKI': 1120, 'Sacred Foods': 5890, 'Santag 6': 878,
    'Schreiberwesen': 1191, 'SITU': 6214, 'Syracuse': 614, 'UTI 6': 879, 'YOS 18': 738,
}

ARTICLES = {
    'AAA 1': ((49, 80, 41),),
    'ABAA (KAO 4)': ((78, 79, 95),),
    'AfO 4': ((26, 26, 182),),
    'AfO 40-41': ((52, 63, 778),),
    'AJSL 39': ((136, 142, 6391),),
    'Akkadica 42': ((1, 23, 707),),
    'AOAT 240': ((73, 84, 796), (141, 200, 5698)),
    'AOAT 267': ((623, 638, 861),),
    'AOAT 274': ((239, 250, 909),),
    'AoF 24': ((35, 38, 5696),),
    'AOS 68': ((49, 71, 5699),),
    'ArOr 28': ((172, 173, 333),),
    'ArOr 62': ((227, 249, 788),),
    'AR RIM 7': ((1, 52, 1013),),
    'AuOr 10': ((87, 94, 750),),
    'Babyl. 7': ((67, 80, 80),),
    'BagM 16': ((211, 220, 636), (221, 227, 6390)),
    'BagM 19': ((469, 470, 716),),
    'BGDLWU 37': ((47, 58, 5704),),
    # p. 176 also has a separately attributed appendix.
    'BiMes 25': ((107, 175, 751),),
    'BiOr 66': ((629, 633, 6056),),
    'BJRL 64': ((87, 116, 565),),
    'BSA 1': ((73, 96, 1078),),
    'CRRAI 40': ((171, 179, 841),),
    'CRRAI 45-2': ((59, 70, 1034),),
    'CRRAI 47-2': ((359, 366, 1035), (413, 422, 1036), (621, 631, 1059)),
    'CRRAI 51': ((177, 189, 5905),),
    'Documenta Asiana 9': ((115, 131, 6397),),
    'Essays Machinist': ((459, 478, 6412),),
    'Fs. Attinger': ((31, 37, 6354), (39, 63, 6336)),
    'Fs. Pettinato': ((121, 128, 5673), (175, 184, 923)),
    'Genava 26': ((48, 72, 267),),
    'Fs. Röllig': ((109, 114, 821),),
    'Fs. Van Lerberghe': ((269, 279, 6355),),
    'I diritti del mondo cuneiforme': ((121, 139, 5889),),
    'JAC 22': ((1, 8, 5714),),
    'JAC 24': ((55, 76, 5906),),
    'JAOS 33': ((24, 32, 86),),
    'JAOS 111': ((380, 381, 1250),),
    'JAOS 121': ((143, 144, 1170),),
    'JCS 35': ((183, 188, 602),),
    'JCS 40': ((236, 244, 673),),
    'JCS 52': ((1, 53, 887),),
    'JCS 60': ((7, 13, 5875),),
    'JCS 61': ((25, 61, 5895),),
    'JCS 63': ((35, 49, 6243),),
    'JEOL 33': ((109, 142, 776),),
    'JESHO 31': ((121, 185, 1091),),
    'Kaskal 5': ((127, 158, 6238),),
    'Landless and Hungry': ((50, 73, 1156),),
    'Mesopotamia 8': ((77, 81, 700),),
    'MOS Studies 2': ((119, 133, 6386),),
    'Mél. Limet': ((87, 93, 813),),
    'OLP 4': ((17, 70, 463),),
    'OLZ 89': ((538, 546, 1179),),
    'OrSP 6': ((58, 63, 158),),
    'OrSP 17': ((47, 64, 166),),
    'Phoenix 34/1': ((46, 57, 6676),),
    'Priests and Officials': ((61, 102, 847),),
    'RA 9': ((39, 63, 69),),
    'RA 64': ((69, 72, 691),),
    'RA 70': ((9, 44, 1146),),
    'RA 75': ((75, 88, 570),),
    'RA 77': ((69, 71, 607),),
    'RA 79': ((17, 41, 637),),
    'RA 98': ((1, 12, 943),),
    'RSO 83': ((335, 364, 6275),),
    'Schätze': ((168, 168, 1188),),
    'Sefarad 64': ((397, 407, 5733),),
    'SEL 2': ((37, 42, 629),),
    'SEL 3': ((27, 38, 640),),
    'SEL 25': ((27, 35, 6244),),
    'SMEA 53': ((71, 96, 6378),),
    'Studi Mander': ((149, 168, 6455),),
    'Studies Leichty': ((259, 296, 906),),
    'Studies Sjöberg': ((49, 64, 717),),
    'Studies Veenhof': ((301, 324, 869),),
    'Sumer 55': ((133, 152, 6363),),
    'UF 25': ((1, 8, 759),),
    'WZKM 86': ((449, 459, 829),),
    'ZA 91': ((22, 84, 5909), (85, 109, 883)),
    'ZA 96': ((178, 184, 1141), (269, 270, 1142)),
    'ZA 97': ((215, 232, 1119),),
    'ZKO 4': ((225, 263, 39),),
    'Zinbun 16': ((1, 55, 5744),),
    'Al-Rafidan 9': ((195, 200, 5853),),
    'BiOr. 26': ((171, 176, 418),),
    'BSA 3': ((23, 56, 667),),
    'Fs. Owen': ((167, 179, 6248),),
    'Studies Greenfield': ((609, 618, 804),),
    'Studies Hilprecht': ((137, 141, 44),),
    'AION 31': ((165, 182, 446),),
    'AJSL 29': ((126, 137, 67),),
    'AOAT 25': ((75, 82, 489), (435, 450, 498)),
    'ASJ 2': ((1, 36, 550), (81, 125, 1077), (126, 140, 1023), (197, 224, 1210)),
    'ASJ 3': ((37, 61, 573), (63, 68, 575), (69, 76, 568), (77, 92, 579), (149, 184, 566)),
    'ASJ 4': ((85, 127, 590),),
    'ASJ 5': ((81, 111, 608),),
    'ASJ 6': ((55, 63, 621), (75, 98, 624), (139, 140, 1019)),
    'ASJ 8': ((85, 120, 647), (133, 218, 651), (309, 344, 1209), (345, 347, 648)),
    'ASJ 9': ((89, 129, 662), (203, 275, 665), (323, 345, 661)),
    'ASJ 10': ((19, 35, 1217), (37, 94, 1221), (243, 263, 679)),
    'ASJ 11': ((113, 144, 682), (315, 328, 680)),
    'ASJ 12': ((89, 109, 728),),
    'ASJ 13': ((195, 235, 734), (409, 417, 1022)),
    'ASJ 14': ((173, 243, 749), (317, 338, 755)),
    'ASJ 15': (
        (71, 79, 761), (107, 129, 764), (131, 152, 767), (193, 264, 1211),
        (289, 291, 768),
    ),
    'ASJ 16': ((77, 113, 781), (165, 176, 786)),
    'ASJ 17': ((175, 231, 800),),
    'ASJ 18': ((47, 92, 810), (103, 168, 815), (217, 228, 818)),
    'ASJ 19': ((113, 145, 834), (147, 228, 5781), (273, 291, 5782)),
    'ASJ 20': ((63, 110, 851),),
    'Akkadica 114-115': ((59, 107, 872),),
    'Anadolu Arastirmalari 15': ((257, 267, 984),),
    'ArOr 17': ((227, 229, 268),),
    'AuOr 16': ((193, 247, 858), (249, 254, 859)),
    'AuOr 31': ((151, 174, 6251),),
    'AuOr 17-18': ((215, 228, 857),),
    'BAOM 2': ((13, 43, 551),),
    'BBVO 18': ((301, 339, 5783),),
    'BPOA 5': ((63, 78, 5639),),
    'BSA 2': ((77, 96, 638), (97, 118, 635)),
    'DAA 1': ((119, 129, 733),),
    'Iraq 62': ((21, 63, 874),),
    'Mesopotamia 08-9': ((145, 166, 461),),
    'JCS 20': ((34, 47, 399),),
    'BagM 27': ((215, 228, 843),),
    'BagM 28': ((97, 183, 844),),
    'BiOr 64': ((289, 307, 5892),),
    'CDOG 4': ((121, 152, 6461),),
    'CUSAS 6': ((75, 152, 6281), (373, 390, 6235)),
    'CUSAS 17': ((221, 286, 6184),),
    'Care of the Elderly': ((23, 57, 867),),
    'Debt and Economic Renewal': ((109, 137, 916),),
    'From the 21st Century BC': (
        (105, 113, 6428), (207, 220, 6430), (267, 299, 6425), (347, 424, 6175),
    ),
    'JCS 24': ((87, 88, 436), (137, 173, 442)),
    'JCS 54': ((1, 23, 5879),),
    'JESHO 20': ((129, 165, 510),),
    'JRAS 1905': ((815, 829, 36),),
    'JRAS 1911': ((1039, 1062, 63),),
    'JSS 1': ((206, 215, 322),),
    'Kaskal 4': ((65, 82, 5777),),
    'LAOS 1': ((9, 34, 6309),),
    'MCS 1': ((20, 26, 273), (37, 44, 275), (46, 48, 276), (50, 55, 278)),
    'MCS 2': ((69, 76, 284),),
    'MCS 3': ((1, 15, 292), (25, 32, 293), (80, 83, 296), (84, 93, 297)),
    'MCS 4': ((12, 21, 310), (106, 108, 311)),
    'MCS 5': ((27, 32, 316),),
    'MCS 6': ((1, 19, 323), (55, 77, 325), (78, 84, 326), (85, 103, 327), (104, 113, 328)),
    'MCS 7': ((15, 24, 336), (25, 27, 337), (28, 28, 338)),
    'MCS 8': ((50, 82, 344), (83, 98, 345)),
    'OIP 138': ((139, 145, 6362),),
    'OLP 8': ((5, 31, 513),),
    'OMRO 56': ((1, 19, 483),),
    'OMRO 66': ((31, 76, 1101),),
    'OMRO 68': ((7, 11, 1102),),
    'OrAnt 7': ((165, 179, 411),),
    'OrAnt 13': ((199, 210, 1203),),
    'OrAnt 15': ((141, 144, 1204), (317, 328, 6215), (329, 332, 6216)),
    'OrAnt 18': ((227, 239, 532),),
    'OrSP 5': ((47, 63, 150),),
    'Orient 16': ((1, 110, 552),),
    'Orient 17': ((19, 48, 5845),),
    'RA 3': ((118, 146, 4),),
    'RA 5': ((67, 102, 29),),
    # CDLI 234 includes pp. 63–68, where BDTNS records six plates.
    'RA 10': ((41, 68, 82),),
    'RA 19': ((1, 44, 152), (187, 194, 153)),
    'RA 54': ((113, 130, 360),),
    'RA 55': ((77, 90, 369), (135, 146, 369)),
    'RA 57': ((79, 92, 1202), (93, 97, 376), (193, 200, 1098), (214, 215, 380)),
    'RA 58': ((97, 110, 387),),
    'RA 59': ((111, 114, 395), (145, 148, 396)),
    'RA 62': ((1, 15, 410),),
    'RA 65': ((15, 21, 440), (177, 179, 438)),
    'RA 71': ((176, 177, 504),),
    'RA 73': ((23, 35, 527),),
    'RA 74': ((1, 9, 561), (11, 28, 6207), (43, 59, 559)),
    'RA 80': ((9, 18, 646), (19, 29, 643), (31, 64, 1201), (75, 76, 1121)),
    'RA 84': ((165, 169, 726),),
    'RA 88': ((97, 119, 785),),
    'RB 92': ((570, 576, 5724),),
    'RJM': ((35, 68, 864),),
    'RT 18': ((64, 74, 8),),
    'RT 19': ((44, 64, 13), (185, 187, 17)),
    'RT 22': ((151, 154, 26),),
    'RT 31': ((121, 132, 5788),),
    'RevSem 11': ((76, 81, 32), (180, 186, 33)),
    'StOr 46': ((43, 76, 479), (259, 290, 6285)),
    'Studi Mayer': ((59, 74, 5911), (269, 291, 5858)),
    'Studi Saporetti': ((233, 251, 5775),),
    'Studies Beckman': ((309, 324, 6406),),
    'Studies Fales': ((637, 652, 6342),),
    'Studies Hallo': ((72, 78, 1074), (271, 280, 772)),
    'Studies Owen': ((9, 13, 6252), (41, 74, 6055), (85, 93, 6173), (159, 165, 6254)),
    'Studies Sigrist': (
        (11, 19, 5762), (25, 33, 5729), (93, 98, 5765), (99, 108, 5761),
        (109, 123, 5766), (125, 143, 5732), (145, 151, 5767), (159, 176, 5731),
        (177, 183, 5769), (223, 229, 5771), (231, 244, 5747),
    ),
    'ZA 53': ((51, 92, 350), (93, 96, 353)),
    'ZA 60': ((70, 87, 435),),
    'ZA 82': ((60, 91, 1100), (138, 141, 6102)),
    'ZA 90': ((161, 193, 1138),),
    'Zinbun 14': ((1, 54, 505),),
    'Zinbun 18': ((95, 121, 599),),
    'Zinbun 21': ((91, 157, 1099),),
}
LABELS = {
    'CDLB 2012: 3': 6274, 'CDLJ 2007: 1': 963, 'CDLJ 2009: 2': 5751, 'CDLJ 2012: 1': 6266,
    'CDLN 2005: 1': 5741, 'CDLN 2014: 12': 6503, 'NABU 1987 30': 657, 'NABU 1991:16': 1158,
    'NABU 1992:57': 1232, 'NABU 1994:82': 1233, 'NABU 1995: 11': 6484, 'NABU 1997:008': 5649,
    'NABU 1997:57': 822, 'NABU 1997:61': 1237, 'NABU 1998:060': 1236, 'NABU 2001: 7': 5655,
    'NABU 2004:017': 5660, 'NABU 2006:030': 5664, 'NABU 2011:050': 6256, 'NABU 2011:72': 6246,
    'NABU 2013: 23': 6388, 'NABU 2013: 62': 6422, 'NABU 2013: 66': 6424, 'NABU 2014: 43': 6465,
    'NABU 2000:010, 030': 5654, 'NABU 2006: 21': 'cdli:1693029', 'NABU 2014: 10': 6453,
}
EDITION = re.compile(r'^([A-Za-zÉŠḪ]+|AR RIM) (0*[0-9]+)(?:,? +)(.+)$')
PAGE = re.compile(r'^(?:pp?\. *)?([0-9]+)(?:[-–]([0-9]+))?(?= |,|;|$)')
NAMES = sorted(BOOKS.keys() | ARTICLES.keys(), key=lambda x: (-len(x), x))
EXCLUDE = re.compile(r'^(?:CDLI\b|BDTNS\b|BM \d|FLP \d|Unpub\. Ms\.|www\.|\d)|'
                     r'(?i:revisar|(?:^| )k |[=,?–-]$|Ã|�|[_^<>]| [ors]\. [0-9]| x |\bcast\b)')
PARTS = re.compile(r'^(?:(?:ITT [2-5] \d{5})|(?:HLC [12] \d{3} \(pl\. \d{3}\)))'
                   r' *\+ *(?:(?:ITT [2-5] \d{5})|(?:HLC [12] \d{3} \(pl\. \d{3}\)))$')


def article(stem, locator):
    if begin := PAGE.match(locator):
        first, last = int(begin[1]), int(begin[2] or begin[1])
        # BDTNS B001214 and CDLI attribute this article to different authors.
        # Use the CDLI record for Hillard and flag no independent authorship.
        if stem == 'ASJ 16' and 308 <= first <= last <= 319:
            return locator, 'cdli:1656406', 'reviewed volume and page range, CDLI attribution'
        for low, high, key in ARTICLES[stem]:
            if low <= first <= last <= high:
                return locator, key, 'reviewed volume and page range'
    return locator, None, None


# Item numbers can coincide with pages of the same article. Compare the
# separate entries and pages in europe_leipzig (LAOS 1, SIL 67–71 etc.)
# and europe_omro (OMRO 56 nos. 7–10, pp. 8–16). The final hyphen in
# RA 3 is left uninterpreted.
NUMBERED = {
    'AR RIM 04': (r'07|12', 650, 9122),
    'Babyl. 8': (r'HG (?:01|02|09)', 164, 12330),
    'CTMMA 1': (r'39|40', 7673, 16167),
    'LAOS 1': (r'03|04|07|1[3-5]|1[67](?:a\+b)?|23|27|35|36', 6309, 207178),
    'OMRO 56': (r'0[7-9]|10', 483, 31750),
    'RA 03': (r'13[15]-2', 4, 117705),
    'RT 31': (r'130-1|131-2', 5788, 52976),
    'Zinbun 21': (r'pl\. (?:01 37|05 38|07 39|07 40|08 41|09 42|10 43|11 44|12 45)', 1099, 49568),
}
PAGINATION = {
    1013: 'The ORACC digital archive and scan give pp. 1–52. CDLI 9171 and BDTNS give pp. 1–54.',
    750: 'The printed article and CDLI 12267 give pp. 87–94. BDTNS gives pp. 71–80.',
    1019: 'CDLI 1652451 gives pp. 139–140. BDTNS gives pp. 140–141.',
    5673: 'CDLI 110891 gives pp. 121–128. BDTNS gives pp. 121–127.',
    267: 'CDLI 1777518 gives pp. 48–72. BDTNS gives only p. 48.',
    6354: 'CDLI 1649143 gives pp. 31–38. BDTNS gives pp. 31–37.',
}


def identify(value):
    """Return a literal locator with an optional, separately qualified work key."""
    for stem, (pattern, key, cdli) in NUMBERED.items():
        if value.startswith(stem+' ') and re.fullmatch(pattern, value[len(stem)+1:]):
            return value[len(stem)+1:], key, f'reviewed volume and item in CDLI {cdli}'
    if m := re.fullmatch(r'Messaggeri, Diss\., (0[1-9]|[1-6][0-9]|7[0-5])', value):
        return m[1], 'bdtns-abbrev:messaggeri-diss', 'BDTNS abbreviation register, Messaggeri, Diss.'
    if m := re.fullmatch(r'Kyoto 2000 no\. ([BDEG])', value):
        key = {'B': 51802, 'D': 51804, 'E': 51805, 'G': 51807}[m[1]]
        return value[6:], 'cdli:'+str(key), 'exact lettered CDLI entry'
    if value == 'MVN 15 364 x-rays (unpubl.)':
        return value, 5842, 'BDTNS work title identifies the envelope and unpublished images'
    if value == 'ANESJ II-1-10':
        return 'II-1-10', 'cdli:52961', 'exact CDLI entry'
    if value == 'BSA 5, 147ff.':
        return '147ff.', 1076, 'reviewed article opening page'
    if value == 'PSBA 21 164+':
        return '164+', 21, 'reviewed article opening page'
    if value == 'Foods AME 9':
        return '9', 779, 'BDTNS abbreviation register, Foods AME'
    if m := re.fullmatch(r'COS 3\.(135A|135B|136F|142),? p\. (302|304|312)', value):
        if m[2] == {'135A':'302', '135B':'302', '136F':'304', '142':'312'}[m[1]]:
            return (value[4:], 'urn:cts:suxLit:cso-sux.3-'+m[1]+'.cso-1-tr1-eng',
                    'reviewed volume and section, Brill list of texts')
    if re.fullmatch(r'RA 4, pl\. (?:28, no\. 77|31, no\. 80)', value):
        return value[6:], 16, 'reviewed volume and plate range'
    if value == 'ZVO 13 12. 1':
        return '12. 1', 27, 'reviewed volume and page range'
    if value == 'Bull. Buffalo SNS 11-2 138 07':
        return '138 07', 102, 'reviewed issue and item in CDLI 14901'
    if re.fullmatch(r'Babyl\. 3, pl\. [2-8] [0-9]+', value):
        return value[10:], 52, 'reviewed volume and plate range'
    if re.fullmatch(r'RIM E3/2\.[0-9.]+[a-z]?', value):
        return value[4:], 855, 'reviewed series and volume'
    for name in LABELS:
        if value == name or value.startswith(name+' '):
            return value, LABELS[name], 'reviewed article locator'
    if m := EDITION.fullmatch(value):
        stem, locator = f'{m[1]} {int(m[2])}', m[3]
        if stem in BOOKS:
            return locator, BOOKS[stem], 'reviewed abbreviation and volume'
        if stem in ARTICLES:
            return article(stem, locator)
    for name in NAMES:
        if value.startswith((name+' ', name+', ')):
            rest = value[len(name):].lstrip(' ,')
            if name in ARTICLES:
                return article(name, rest)
            return rest, BOOKS[name], 'reviewed abbreviation'
    if m := re.match(r'^.+?,? +((?:no\.|pp?\.) +[0-9].*)$', value):
        return m[1], None, None
    return value, None, None


def cited(value):
    if (len(value) > 85 or value.count('(') != value.count(')') or
            not re.search(r'[0-9]', value) or EXCLUDE.search(value)):
        return None
    loc, work, basis = identify(value)
    if not loc or not re.search(r'[0-9]', loc):
        return None
    # "unpubl." may refer to a cited manuscript or a catalogue number.
    # Preserve the wording without claiming a published edition.
    if value.endswith('(unpubl.)') and not work and value != 'BM IV, p. 23 BM 012411 (unpubl.)':
        return None
    key = f'bdtns:B{work:06d}' if isinstance(work, int) else work
    result = compact(dict(
        key=key, designation=value, reference=loc,
        key_basis=basis, key_status='asserted' if work else None,
        type='reported_reference', status='candidate' if '?' in value else 'asserted'))
    if work == 82:
        result.update(key_basis='RA 10 article and page range in CDLI 234',
                      key_issues=['BDTNS gives pp. 41–62 and plates I–VI. CDLI gives pp. 41–68.'])
    if work == 733:
        result['key_issues'] = ['The last page is 129 in BDTNS, 130 in CDLI 52936.']
    if work == 102:
        result['key_issues'] = ['The BDTNS bibliography renders 11/2 as 112.']
    if work in PAGINATION:
        result['key_issues'] = [PAGINATION[work]]
    if work == 'bdtns-abbrev:messaggeri-diss':
        result.update(authors='P. Notizia', title='Testi di messaggeri di Ur III',
                      publication_status='unpublished doctoral manuscript',
                      authority_url='https://bdtns.cesga.es/resultado_bibliografia.php?orden=asc')
    if work in (1191, 6214):
        result.update(publication_status='unpublished manuscript')
    if value == 'BM IV, p. 23 BM 012411 (unpubl.)':
        result.update(publication_status='unpublished as cited')
    if work == 5842:
        result.update(publication_status='unpublished photographs', coverage='envelope')
    if work == 779:
        result['key_issues'] = ['The BDTNS abbreviation register and CDLI 52960 label the '
                                'author anonymous. BDTNS B000779 credits T. Otsu and M. Fujimoto.']
    if work == 6275:
        result['key_issues'] = ['CDLI 52460 gives 2010. The BDTNS bibliography gives 2011.']
    if work == 751:
        result['key_issues'] = ['CDLI 52882 gives 1990. The BDTNS bibliography gives 1992.']
    if value == 'Letters 081134':
        result['key_issues'] = ['The CDLI 19883 locator for this record separates the numbers as 081:134.']
    return result


def locator_key(value):
    """Keep number boundaries, joins, alternatives, ranges, and issue punctuation.

    The historical entry can omit page and item markers and pad its numbers.
    Different order, extra modifiers, different volumes, and different numbers
    do not match. A record number is also required by the caller.
    """
    value = value.casefold().replace('–', '-').replace('—', '-')
    value = re.sub(r'\b(?:pp?|nos?)\. *(?=\d)', '', value)
    tokens = re.findall(r'[0-9]+|[^\W\d_]+|[^\w\s,]', value)
    return ' '.join((s.lstrip('0') or '0') if s.isdecimal() else s for s in tokens)


def register_works(index, publications):
    """Scope the published work identifiers to one confirmed BDTNS record."""
    for pub in publications:
        key, label = pub.get('key', ''), pub.get('designation', '')
        if (not label or not re.fullmatch(r'bdtns:B[0-9]{6}', key) or pub.get('key_issues')
                or pub.get('key_status') not in ('asserted', 'confirmed')
                or pub.get('status') in ('candidate', 'unresolved')
                or any(c in label for c in '?=+')):
            continue
        index.setdefault(locator_key(label), {}).setdefault(key, label)


def compare_work(pub, index, bid):
    """One exact catalogue cross-reference may supply an otherwise missing key."""
    if not index or pub['status'] != 'asserted' or 'compound_designation' in pub:
        return None
    options = index.get(locator_key(pub['designation']), {})
    if not options:
        return None
    if len(options) > 1 or (pub.get('key') and pub['key'] not in options):
        return dict(kind='ast_work_key_difference', edition_entry=bid,
                    detail='The current record and the historical citation have competing work keys.',
                    designation=pub['designation'], keys=sorted(set(options) | ({pub['key']} if pub.get('key') else set())))
    if not pub.get('key'):
        key, label = next(iter(options.items()))
        pub.update(key=key, key_status='asserted', modern_designation=label, modern_bdtns=bid,
                   key_basis='same full citation on the confirmed BDTNS record')
    return None


COMPONENTS = {
    ('012174', 'RA 57 089+095 2'): ('RA 57 089', 'RA 57 095 2'),
    ('024153', 'MCS 6 079+106'): ('MCS 6 079', 'MCS 6 106'),
    ('024200', 'JSS 1, 214+MCS 860 H6334'): ('JSS 1, 214', 'MCS 8, 60 H6334'),
}


def reports(record, source_key, ref, target):
    seen = set()
    for pos, label in enumerate([record['name'], *record.get('aliases', ())]):
        if label in seen:
            continue
        seen.add(label)
        place = 'heading' if pos == 0 else 'bibliography'
        reviewed = COMPONENTS.get((record.get('id'), label))
        if PARTS.fullmatch(label) or reviewed:
            # A single work identifier cannot describe both halves of
            # an ITT 3 + ITT 5 citation. Preserve the printed combination.
            for i, piece in enumerate(reviewed or label.split('+'), 1):
                entry = cited(piece.strip())
                if not entry or 'key' not in entry:
                    raise ValueError(f'Check compound citation {label}')
                if reviewed and record['id'] == '024200' and i == 2:
                    entry.update(status='candidate', key_status='candidate',
                                 key_basis='The combined CDLI citation separates volume 8 from page 60.')
                yield dict(**entry, reported_by=source_key, reported_at=ref, url=target,
                           location=place, compound_designation=label, component=i)
            continue
        uncertain = '?' in label or 'probably' in label or label == 'TCTI 1 00734 = 00892'
        label = label.split(' (probably envelope')[0].split(': destroyed')[0].split(' (uncollated, destroyed)')[0]
        label = label.split(' (wrong number?')[0].split(' (last ref.=?')[0]
        entry = cited(label)
        if entry:
            if uncertain:
                entry['status'] = 'candidate'
            entry.update(reported_by=source_key, reported_at=ref, url=target, location=place)
            yield entry
