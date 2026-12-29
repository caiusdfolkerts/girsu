"""Reproduce the reviewed New York Public Library entries in Oppenheim 1948."""
from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path
import re

from ..common import ROOT, compact, p_number, read, sha, write

BOOK = "catalogueofcunei00oppe"
BOOK_HASH = "8aa32e4dd45a4939c8bd24a98b638aa910703d753fb304424165b5bff47a0ff0"
TITLE = ("Catalogue of the Cuneiform Tablets of the Wilberforce Eames Babylonian Collection "
         "in the New York Public Library. Tablets of the Time of the Third Dynasty of Ur")

# AOS 32 label, museum number, Sauren (NYPL 1978) number, printed pages,
# size pair in the printed order (mm), shape, condition, line count,
# historical provenience, historical date, synopsis. Names are simplified.
ITEMS = {
    "J 8": (292, "192", "100–101", "", "case and tablet", "damaged", "4 and 10",
            "uncertain", "Šulgi 42", "Barley received for seed. The case is shorter."),
    "J 9": (293, "391", "101–102", "69/105", "oblong", "damaged", "±80",
            "Umma?", "Ibbi-Sin 2", "Four columns of barley allocations grouped by deity or official."),
    "J 10": (294, "193", "102", "48/88", "oblong", "damaged", "18",
             "Nibru?", "Ibbi-Sin 3", "Barley accounting. The remainder and date are badly broken."),
    "KK 24": (317, "205", "104–105", "", "oblong", "intact", "17",
              "Umma?", "Ibbi-Sin 3/III", "Textile receipts and weights. Lines 10–14 use smaller signs."),
    "M 4": (338, "217", "111", "", "oblong", "damaged", "21",
            "uncertain", "Šulgi 44 or 46", "Flour allowances, seed barley and an accounting deficit."),
    "M 5": (339, "218", "111–112", "53/100", "long and thick", "damaged", "±33",
            "uncertain", "Šu-Sin 8", "List of workers. Reverse 4 refers to hired men."),
    "M 7": (341, "219", "112", "49/96", "oblong", "damaged", "28",
            "uncertain", "", "Barley entries including offerings and rations. Summary from line 27."),
    "N 29": (369, "237", "115–116", "68/103", "oblong", "damaged", "±36",
             "uncertain", "", "Two obverse columns of garments and their weight."),
    "P 5": (405, "387", "126–127", "", "case and tablet", "damaged", "11",
            "Lagaša", "Amar-Sin 9/VIII", "Silver loan with repayment at harvest."),
    "P 6": (406, "265", "127–128", "", "case and tablet", "intact", "9",
            "uncertain", "Šulgi 40/I,XII", "Barley and brickwork. Case and tablet agree."),
    "P 7": (407, "266", "128", "", "case and tablet", "intact", "9",
            "uncertain", "Šulgi 40/I,XII", "Barley and brickwork. Case and tablet agree."),
    "X 5": (498, "315", "154", "29/47", "small", "intact", "21",
            "Lagaša", "no date formula", "Provisions for seven people from Anšan and Nippur."),
    "X 6": (499, "316", "154", "25/48", "small", "intact", "29",
            "Lagaša", "no date formula", "Provisions for seven from Anšan. Elamites in lines 21–26."),
    "X 8": (500, "317", "154", "30/54", "oblong", "intact", "25",
            "Lagaša?", "no date formula", "Provisions for eight from Nippur and Anšan."),
    "Bab. 13": (53, "346", "164–165", "", "case and tablet", "intact", "16",
                "Umma?", "Šulgi 46", "Seed grain in granaries. Field designations differ on the case."),
    "Bab. 14": (54, "347", "165", "", "case and tablet", "intact", "11",
                "Lagaša", "Amar-Sin 1/IX", "Barley for workers and ox drivers. Case and tablet differ."),
    "Bab. 20": (1, "352 & 371", "166–167", "", "case and tablet", "damaged", "12",
                "uncertain", "Šu-Sin 4/VII,X", "Barley loan with oath to repay. Case and tablet agree."),
}

SEALS = {
    "J 8": "Ma-an-[sum], scribe, father lost. On case.",
    "J 10": "Nin-si-na-ka, brewer, son of Ka-gi-[na].",
    "M 4": "Ur-Baba son of Sipa-da-ri.",
    "P 5": "Illegible. Three lines.",
    "P 6": "Lugal-engar son of Ur-giš-gigir.",
    "P 7": "Ur-S[in], son of Šu-D[agan or -mu].",
    "Bab. 13": "Nimgir-AN-i-zu, scribe, son of Lugal-URU-da.",
    "Bab. 14": "Ze-na son of U-bar.",
    "Bab. 20": "[Ur]-gi6-[par5], son of Ur-[...].",
}

CHRONOLOGY = {
    "J 8": (171, "Šulgi 42, B/nn, n. 2"),
    "J 9": (175, "Ibbi-Sin 3, B/f"),
    "J 10": (175, "Ibbi-Sin 3, B/c"),
    "KK 24": (175, "Ibbi-Sin 3, B/c"),
    "M 4": (175, "Defective date formula, Šulgi 44 or 46"),
    "P 5": (173, "Amar-Sin 9, B/a"),
    "P 6": (171, "Šulgi 40, B/b"),
    "P 7": (171, "Šulgi 40, B/b"),
    "Bab. 13": (172, "Šulgi 46, A/a, n. 6"),
    "Bab. 14": (172, "Amar-Sin 1, A/a"),
    "Bab. 20": (174, "Šu-Sin 4, A/e"),
}

# Each caption was checked against the scan. The book has the case of
# P 1 above Bab. 20, and a different case on the plate with J 9.
COPIES = {
    "Bab. 20": ("V", 26, "lower pair, obverse and reverse"),
    "P 5": ("XII", 33, "tablet and case, obverse and reverse"),
    "J 9": ("XIII", 34, "right pair, obverse and reverse"),
    "KK 24": ("XV", 36, "excerpt, cf. p. 105 n. b"),
    "P 7": ("XV", 36, "excerpt, cf. p. 128 n. a"),
}

EDITIONS = {
    "J 8": ("transliteration", "translation"),
    "J 9": ("transliteration",),
    "J 10": ("transliteration", "translation"),
    "KK 24": ("transliteration", "translation"),
    "M 4": ("translation",),
    "P 5": ("transliteration", "translation"),
    "P 6": ("transliteration", "translation"),
    "P 7": ("transliteration",),
    "X 6": ("translation",),
    "Bab. 13": ("transliteration", "translation"),
    "Bab. 14": ("transliteration", "translation"),
    "Bab. 20": ("transliteration", "translation"),
}
PASSAGES = {"J 8": "case translated and tablet edited", "J 10": "readable portion only",
            "X 6": "lines 21–26"}
DATE_DIFFERENCES = {
    "J 8": "Šulgi.44.", "M 4": "Ibbi-Suen.03.", "P 6": "Amar-Suen.06.",
    "P 7": "Amar-Suen.06.", "Bab. 13": "Šulgi.48.",
}
OTHER_PAGES = {
    "Bab. 14": [(2, "capacity unit"), (18, "scribal variation")],
    "Bab. 20": [(73, "line 8"), (126, "line 7")],
    "KK 24": [(12, "textile term"), (14, "wool"), (35, "garment"), (96, "garment"),
              (110, "garment"), (116, "garment")],
    "X 6": [(20, "line 23")], "M 4": [(20, "line 13"), (96, "lines 18–19")],
    "P 5": [(73, "line 8")], "P 6": [(82, "cross-reference"), (128, "parallel")],
    "N 29": [(105, "line 3")], "M 5": [(142, "comparison")],
}
COMPARISONS = [
    ("P 7", "P 6", 128, "textual_parallel", "Same creditor, year and month in Oppenheim’s reading."),
    ("N 29", "KK 24", 116, "compared_with", "The garment and its weight. Compare also p. 105 n. c."),
    ("X 6", "X 5", 154, "compared_with", "Oppenheim groups the two lists of seven recipients."),
    ("X 8", "X 5", 154, "compared_with", "Similar list, here with eight recipients."),
    ("X 8", "X 6", 154, "compared_with", "Same rate according to the editor."),
]


# Oppenheim’s discussion cites these earlier publications. The numbers are
# text numbers, followed by the printed pages of AOS 32. Each page is listed once.
CITED = {
    (8213, "Amherst"): {
        24: (44,), 25: (65,), 36: (91,), 38: (144,), 44: (94, 135), 50: (85,), 52: (23, 120),
        54: (23, 44), 69: (7, 27, 57, 158), 75: (129,), 82: (135,), 84: (18,), 89: (15,), 100: (14,),
        111: (26,),
    },
    (37507, "STA"): {
        6: (88,), 7: (30, 73), 8: (20, 61, 103, 117, 130), 9: (134, 135), 10: (3, 12, 26, 121),
        17: (73, 131), 21: (20,), 28: (87,), 29: (49,), 30: (25,),
    },
    (17304, "HLC"): {
        2: (15, 44), 3: (81,), 16: (72,), 24: (26, 45, 85), 27: (117, 120, 121, 123), 30: (3, 163),
        32: (20,), 35: (80,), 46: (26, 46), 57: (5,), 60: (72,), 63: (66, 90, 94), 68: (66,),
        71: (158,), 80: (73,), 82: (66,), 84: (67,), 88: (20,), 91: (93,), 94: (19, 26), 96: (25,),
        97: (51,), 98: (13,), 99: (18, 78), 102: (23,), 112: (4,), 151: (26,), 160: (18,), 161: (146,),
        162: (5, 146), 175: (6, 25, 54), 178: (154,), 193: (98,), 197: (121,), 221: (90,), 236: (18,),
        238: (16,), 240: (27, 57, 90), 241: (4, 28), 246: (19,), 253: (20,), 259: (20,), 284: (151,),
        287: (9,), 306: (84,), 319: (34,), 322: (25,), 350: (107,), 362: (139,), 366: (3,), 370: (73,),
        374: (3, 147), 375: (19,), 386: (51,), 391: (69,), 393: (96,), 394: (46,), 395: (16, 62, 135),
        401: (62,),
    },
    (17696, "HSS 4"): {
        3: (84, 129, 166), 4: (130,), 5: (7, 55, 66, 67, 69, 79, 89, 129, 154), 9: (145, 151, 166),
        12: (16,), 14: (26,), 16: (71,), 17: (4,), 23: (107,), 28: (36,), 35: (90,), 42: (62,),
        48: (105,), 52: (3, 51), 54: (5, 97), 58: (97,), 75: (12,), 82: (147,), 89: (61,), 92: (90,),
        95: (166,), 97: (72,), 108: (137,), 122: (74,), 125: (117,), 133: (158,),
    },
    (17906, "ITT 2"): {
        702: (65,), 745: (163,), 755: (37,), 766: (39,), 768: (66,), 793: (41,), 795: (85,), 819: (45,),
        889: (41,), 892: (7, 27, 45, 66, 97, 100, 122), 902: (69,), 907: (144, 146), 909: (67,),
        962: (18, 90, 123), 970: (6, 155), 2766: (141,), 3418: (58,), 3488: (18, 85),
        3503: (6, 18, 25, 155), 3512: (140,), 3536: (130, 144), 3672: (46,), 3683: (26, 28),
        3757: (26,), 3802: (47,), 3851: (74,), 3959: (126,), 3975: (88,), 4006: (123, 134), 4130: (26,),
        4192: (130,),
    },
    (18242, "ITT 3"): {
        4912: (34,), 4926: (9,), 4954: (41,), 4968: (42,), 4977: (31,), 5036: (25,), 5054: (26,),
        5059: (37,), 5083: (151,), 5094: (123,), 5095: (14,), 5108: (37,), 5111: (121,), 5114: (122,),
        5131: (163,), 5155: (12,), 5184: (93,), 5206: (139,), 5223: (120,), 5225: (18,),
        5258: (30, 129), 5270: (131,), 5286: (67,), 5315: (135,), 5364: (100,), 5401: (69,),
        5408: (138,), 5470: (35,), 5541: (129,), 5547: (66,), 5552: (2, 30, 83), 5560: (129,),
        5607: (57,), 5630: (121,), 5632: (81,), 6031: (118,), 6077: (42,), 6126: (122,), 6139: (5,),
        6141: (66,), 6169: (9,), 6172: (45,), 6174: (35,), 6175: (19,), 6176: (58,), 6207: (49,),
        6216: (41,), 6231: (26, 115, 127), 6258: (139,), 6294: (75,), 6351: (29,), 6375: (108, 122),
        6414: (18,), 6418: (55, 132, 151), 6554: (122,), 6574: (144,), 6583: (67,),
    },
    (62024, "ITT 4"): {
        7038: (42,), 7039: (2,), 7056: (161,), 7099: (13,), 7178: (41,), 7214: (3, 70), 7268: (27,),
        7289: (123,), 7371: (78, 88), 7381: (27,), 7386: (51, 107), 7805: (15, 149), 7857: (78,),
        8060: (123,),
    },
    (18567, "ITT 5"): {
        6706: (117,), 6717: (28,), 6719: (105,), 6738: (67,), 6744: (14,), 6755: (64,), 6773: (14,),
        6775: (64,), 6778: (5,), 6780: (130,), 6801: (18,), 6805: (24,), 6809: (67,), 6811: (118,),
        6812: (14,), 6817: (159,), 6823: (45,), 6850: (89,), 6854: (10,), 6858: (129,), 6865: (52,),
        6866: (140,), 6868: (45,), 6875: (48, 51, 111), 6876: (48,), 6879: (35,), 6880: (41,),
        6882: (41,), 6885: (26, 147), 6886: (3,), 6887: (41,), 6888: (67,), 6889: (42,),
        6893: (21, 140), 6902: (163,), 6906: (46,), 6911: (55,), 6912: (105,), 6913: (16,), 6915: (42,),
        6917: (147,), 6924: (24,), 6925: (38,), 6927: (47,), 6928: (14,), 6930: (46,), 6935: (120,),
        6940: (29,), 6943: (107,), 6949: (105, 132), 6964: (80,), 6966: (117,), 6969: (135,),
        6970: (85,), 6972: (122,), 6973: (147,), 6976: (64, 113), 6978: (37,), 6980: (46,),
        6984: (79, 109, 123), 6989: (26,), 6990: (26,), 6998: (55,), 8217: (105,), 8218: (83,),
        8223: (127,), 8231: (16,), 8235: (36,), 8237: (107,), 8239: (71, 75), 10005: (50,),
        10008: (90,), 10011: (6, 7),
    },
    (30383, "OTR"): {
        5: (43,), 16: (135,), 84: (23,), 98: (54, 122), 102: (5,), 126: (9, 12, 146), 141: (64,),
        157: (47,), 159: (66,), 173: (12, 93), 177: (133,), 178: (38,), 194: (30,), 211: (158,),
        244: (79,), 252: (21,), 254: (83,),
    },
    (43123, "UDT"): {
        1: (7, 81, 89), 15: (28,), 16: (142,), 20: (29,), 23: (27,), 26: (3, 28), 39: (5,), 40: (12,),
        41: (6, 19, 25, 120), 42: (43, 81, 90), 43: (90,), 48: (27,), 55: (36,), 57: (117,), 58: (16,),
        59: (146,), 63: (72,), 68: (20,), 69: (73, 120, 144), 71: (73, 144), 74: (3,),
    },
    (1648732, "RTC"): {
        263: (81,), 265: (73,), 270: (65,), 273: (65,), 276: (14, 65, 67), 284: (65,), 301: (14,),
        304: (15, 31, 60, 65, 154), 306: (8, 54, 55),
        307: (7, 8, 10, 16, 20, 24, 27, 45, 54, 55, 66, 97, 100), 317: (64,), 318: (4,), 319: (26,),
        332: (33,), 380: (13,), 392: (12,), 394: (28,), 395: (28,), 399: (53, 74, 166), 401: (3, 166),
        402: (18, 85, 128), 409: (108,), 425: (18, 117), 426: (19,), 428: (121,), 429: (30,),
    },
    (42566, "TUT"): {
        1: (71,), 2: (26, 28, 53), 3: (28, 75), 5: (7, 23, 36), 10: (106,), 12: (98,), 14: (39,),
        16: (120,), 17: (71, 142), 23: (88, 115), 28: (90, 134), 42: (105,), 43: (144,), 47: (23,),
        49: (21,), 56: (164,), 74: (51, 88), 76: (25,), 79: (51,), 82: (134,), 83: (89,), 87: (89,),
        93: (9, 120), 94: (142,), 95: (55,), 101: (3, 26), 103: (63,), 108: (53,), 111: (20,),
        112: (16,), 113: (8, 55, 122), 114: (100, 112), 116: (27,), 117: (135,), 118: (124,),
        119: (93,), 121: (1, 16, 37, 89), 123: (47, 57), 126: (18, 80, 81, 84, 89, 106, 164),
        128: (10, 41, 128), 130: (123,), 131: (85,), 132: (18,), 134: (14, 106), 135: (66,),
        137: (17, 21), 139: (3, 19), 140: (19,), 144: (3,), 146: (145, 151), 151: (4, 84),
        152: (61, 78, 117), 154: (107,), 157: (16, 106), 159: (18,), 160: (4, 147), 162: (93,),
        171: (28,), 172: (18,), 173: (18, 19, 25, 45, 120, 155), 174: (93,), 175: (27, 28), 178: (113,),
        191: (65,), 208: (9,), 212: (146,), 215: (26,), 223: (33,), 227: (9,), 229: (9, 21), 230: (9,),
        233: (146,), 234: (90,), 235: (90,), 254: (10, 164), 256: (28,), 261: (135,), 271: (54,),
        274: (21,), 275: (85,), 283: (67,), 285: (66,), 287: (117,), 289: (136,), 290: (19,),
        295: (53,), 303: (85,), 310: (19,),
    },
}


# CT numbers are separated by museum number, since several tablets can
# share a plate. The CT 10 reference to BM 21355 gives pl. 33 in the text.
BRITISH_MUSEUM = {
    (15906, "CT 3"): {13882: (25,), 18343: (55, 123)},
    (15952, "CT 5"): {19024: (73,)},
    (15969, "CT 7"): {12925: (159,), 12942: (39,), 17775: (155,)},
    (16084, "CT 10"): {14313: (147,), 14316: (159,), 15322: (75,), 21355: (3,)},
}


def scan(n):
    return f"https://archive.org/details/{BOOK}/page/n{n}/mode/1up"


def page(number):
    return scan(number + 37)


def publication(reference, url, kind="catalogue"):
    return dict(key="cdli:1653846", designation="AOS 32", authors="A. Leo Oppenheim",
                title=TITLE, year="1948", type=kind, reference=reference, url=url)


def label(reference):
    match = re.fullmatch(r"(Bab|KK|[JMNPX])\s*0*([1-9][0-9]*)", reference)
    if not match:
        raise ValueError(f"Unrecognized Eames label {reference!r}")
    return ("Bab." if match[1] == "Bab" else match[1]) + " " + match[2]


def make_row(p, r, key, nypl):
    no, sauren, pages, size, shape, condition, lines, site, date, synopsis = ITEMS[key]
    original = "Eames Bab " + key.split()[1] if key.startswith("Bab.") else (
        "Eames " + key.split()[0] + key.split()[1].zfill(2))
    mark = f"NYPLC {no:03}"
    if (r["museum_no"].split()[0:2] != mark.split() or r["accession_no"].split(" & ")[0].split(" = ")[0] != original
            or [x.get("exact_reference") for x in r["publications"] if x["publication_id"] == 29986] != [sauren]):
        raise ValueError(f"Verify three-way NYPL concordance at {p}")
    location = f"{key}, {'pp.' if '–' in pages else 'p.'} {pages}"
    url = page(int(pages.split("–")[0]))
    issues, resources, refs = [], [], []
    details = compact(dict(
        serial=key, sauren_1978=sauren, scope="historical", historical_date=date,
        historical_provenience=site, historical_seal=SEALS.get(key), historical_subject=synopsis,
        group="NYPL Manuscript Division" if key.startswith("Bab.") else "lettered series",
        shape=shape, lines_as_printed=lines, dimensions_mm_as_printed=size,
    ))
    # No modern name or measured axis is inferred from Oppenheim’s pair.
    obj = compact(dict(dimensions=size.replace("/", " × ") + " mm" if size else None,
                       preservation=condition, artifact_type=shape if "case" in shape else "tablet"))
    if size and r.get("height") and r.get("width"):
        modern = [float(r[k]) for k in ("height", "width")]
        if sorted(modern) != sorted(map(int, size.split("/"))):
            issues.append(dict(kind="dimensions_difference",
                               detail=f"Oppenheim {size} mm. CDLI height and width {modern[0]:g}/{modern[1]:g} mm."))
    if key in DATE_DIFFERENCES:
        current = r.get("dates_referenced", "")
        if not current.startswith(DATE_DIFFERENCES[key]):
            raise ValueError(f"Review historical dating at {p}")
        issues.append(dict(kind="historical_date_difference",
                           detail=f"Oppenheim gives {date}. CDLI gives {current}. Regnal systems may differ."))
    if key == "J 9":
        issues.append(dict(kind="date_difference", detail="P. 101 reads Ibbi-Sin 2, the list on p. 175 gives year 3."))
        issues.append(dict(kind="historical_provenience", detail="Umma questioned on p. 101, unbracketed on p. 169."))
    if site in ("Umma?", "Nibru?"):
        issues.append(dict(kind="historical_provenience_difference",
                           detail=f"Oppenheim questions {site[:-1]}. CDLI classifies the item under Girsu."))
    if key in ("P 5", "P 7"):
        entry = nypl[p]["details"]
        if "tablet missing" not in entry["item_title"]:
            raise ValueError(f"Review NYPL case at {p}")
        details["nypl_title"] = entry["item_title"]
        issues.append(dict(kind="case_preservation",
                           detail="Oppenheim describes both parts. Compare the later NYPL title and its qualification."))
    if key in ("J 10", "Bab. 13", "Bab. 14", "Bab. 20"):
        issues.append(dict(kind="inventory_qualification",
                           detail="The entry confirms the printed serial only. CDLI qualifies another number or part."))
    for kind in EDITIONS.get(key, ()):
        resources.append(compact(dict(kind=kind, locator=location, portion=PASSAGES.get(key),
                                      url=url, credit="A. Leo Oppenheim")))
    if key in COPIES:
        plate, n, panel = COPIES[key]
        resources.append(dict(kind="hand_copy", locator=f"pl. {plate}, {key}, {panel}",
                              url=scan(n), credit="A. Leo Oppenheim"))
    origin_page = 169 if site == "Umma?" else 170
    details["provenience_index"] = dict(page=origin_page, url=page(origin_page))
    if key in CHRONOLOGY:
        n, formula = CHRONOLOGY[key]
        details["chronological_index"] = dict(page=n, url=page(n), entry=formula)
    for number, passage in OTHER_PAGES.get(key, ()):
        refs.append(dict(page=number, passage=passage, url=page(number)))
    if refs:
        details["other_mentions"] = refs
    return compact(dict(source_id=p, source="american_eames", url=url, status="confirmed",
                        basis="Oppenheim’s serial agrees with the AOS 32 reference and the NYPL accession in CDLI.",
                        publications=[publication(location, url)], resources=resources,
                        object=obj, issues=issues, details=details))


def collect(cdli, evidence):
    nypl = {x["source_id"]: x for x in read(evidence / "yale_us.jsonl.gz") if x["source"] == "nypl"}
    rows = {}
    for r in read(cdli):
        if not any(x["collection_id"] == 603 for x in r["collections"]):
            continue
        refs = [x["exact_reference"] for x in r["publications"] if x["publication_id"] == 1653846]
        if not refs:
            continue
        ref, = refs
        key = label(ref)
        if key in rows:
            raise ValueError(f"Repeated Eames serial {key}")
        rows[key] = make_row(p_number(r["id"]), r, key, nypl)
    if rows.keys() != ITEMS.keys():
        raise ValueError("Check Oppenheim catalogue coverage")
    for a, b, n, kind, note in COMPARISONS:
        rows[a].setdefault("relations", []).append(dict(
            kind=kind, target=rows[b]["source_id"], identity_merge=False, status="asserted",
            evidence=f"Oppenheim 1948 p. {n}, {a} and {b}. {note}", url=page(n)))
    return sorted(rows.values(), key=lambda row: row["source_id"])


def reference_rows(cdli):
    """Match only unambiguous work and tablet numbers, retaining the source page."""
    by_number = {}
    references = {}
    wanted = {k[0] for k in CITED} | {k[0] for k in BRITISH_MUSEUM}
    for r in read(cdli):
        for ref in r["publications"]:
            work = ref["publication_id"]
            if work not in wanted:
                continue
            printed = ref.get("exact_reference", "")
            if work == 17304:
                match = re.fullmatch(r"HLC (\d+) \(pl. \d+(?: & \d+)?\)", printed)
            elif work in {15906, 15952, 15969, 16084}:
                match = re.search(r"BM (\d+)$", printed)
                if match and r.get("museum_no") != f"BM {int(match[1]):06}":
                    continue
            else:
                match = re.fullmatch(r"(\d+)", printed)
            if match:
                key = work, int(match[1])
                by_number.setdefault(key, set()).add(p_number(r["id"]))
                references[key] = printed
    rows = {}
    for table in (CITED, BRITISH_MUSEUM):
        for (work, name), numbers in table.items():
            for number, pages in numbers.items():
                key = work, number
                if len(by_number.get(key, ())) != 1:
                    raise ValueError(f"Check {name} {number} in the CDLI snapshot")
                p, = by_number[key]
                loc = references[key] if name == "HLC" else f"{name} {references[key]}"
                row = rows.setdefault(p, dict(
                    source_id=p, source="american_eames_refs", status="asserted",
                    basis="Oppenheim cites an earlier text with a unique CDLI work and number.",
                    url=page(pages[0]), publications=[], details={"citations": []}))
                row["details"]["citations"].append(dict(
                    work=f"cdli:{work}", reference=references[key], cited_as=loc, pages=list(pages)))
                for n in pages:
                    row["publications"].append(publication(f"p. {n}, citing {loc}", page(n), "citation"))
                if name == "CT 10" and number == 21355:
                    row["issues"] = [dict(kind="plate_difference",
                                          detail="Oppenheim p. 3 gives plate 33. CDLI lists plate 32. Both cite BM 21355.")]
    return [rows[p] for p in sorted(rows)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--evidence", type=Path, default=ROOT / "evidence")
    parser.add_argument("--pdf", type=Path, help="Verify a local copy of the public-domain scan.")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/american_eames.jsonl.gz")
    parser.add_argument("--references", type=Path, default=ROOT / "evidence/american_eames_refs.jsonl.gz")
    args = parser.parse_args()
    if args.pdf and sha(args.pdf) != BOOK_HASH:
        raise ValueError("The PDF differs from the reviewed scan")
    references = reference_rows(args.cdli)
    rows = collect(args.cdli, args.evidence)
    print("Citations", write(args.references, references))
    print(write(args.output, rows), Counter(i["kind"] for row in rows for i in row.get("resources", ())))


if __name__ == "__main__":
    main()
