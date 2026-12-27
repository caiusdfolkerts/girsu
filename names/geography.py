"""Reviewed references for ePSD2 geographical headwords.

See docs/NAME_PLACES.md for sources, attribution and verification. These
links describe a glossary entry. They cannot resolve a textual reading.
"""

# (POS, citation form, guide word) -> (search label, Pleiades place number,
# ORACC Geonames headword, CIGS site reference). No coordinate assertions.
PLACES = {
    ('SN', 'Adab', '1'): ('Adab', 787747618, 'Adab[1]SN', 'ADB'),
    ('SN', 'Anšan', '1'): ('Anzan', 922729, 'Anzan[1]SN', 'ANS'),
    ('SN', 'Ar.bi₂.lum', '00'): ('Arbela', 874341, 'Arbela[1]SN', None),
    ('SN', 'Aššur', '1'): ('Assur', 893945, 'Aššur[1]SN', 'ASS'),
    ('SN', 'Ebla', '1'): ('Ebla', 869702586, 'Ebla[1]SN', 'EBA'),
    ('SN', 'Eridug', '1'): ('Eridu', 912845, 'Eridu[1]SN', 'ERI'),
    ('SN', 'Ešnuna', '1'): ('Ešnunna', 90720956, 'Ešnunna[1]SN', 'ESH'),
    ('SN', 'Gudua', '1'): ('Kutha', 893977, 'Kutha[1]SN', 'GUD'),
    ('SN', 'Irisaŋrig', '1'): ('Irisagrig', 237830124, 'Irisagrig[1]SN', None),
    ('SN', 'Isin', '1'): ('Isin', 912868, 'Isin[1]SN', 'ISN'),
    ('SN', 'Kiš', '1'): ('Kish', 894028, 'Kish[1]SN', 'KSH'),
    ('SN', 'Lagaš', '1'): ('Lagash', 959120263, 'Lagaš[1]SN', 'LAG'),
    ('SN', 'Larsam', '1'): ('Larsa', 912897, 'Larsa[1]SN', 'LAR'),
    ('SN', 'Larsam', 'Larsa'): ('Larsa', 912897, 'Larsa[1]SN', 'LAR'),
    ('SN', 'Marad', '1'): ('Marad', 912901, 'Marad[1]SN', 'MRD'),
    ('SN', 'Mari', '1'): ('Mari', 286681704, 'Mari[1]SN', 'MAR'),
    ('SN', 'Nibru', '1'): ('Nippur', 912910, 'Nippur[1]SN', 'NIP'),
    ('SN', 'Niŋin', '1'): ('Nigin', 912909, 'Tell_Zurghul[1]SN', 'NGN'),
    ('SN', 'Ŋirsu', '1'): ('Girsu', 912855, 'Girsu[1]SN', 'GIR'),
    ('SN', 'Pa.šim.e', '00'): ('Pašime', 108542249, None, 'PAS'),
    ('SN', 'Puzrišdagan', '1'): ('Puzriš-Dagan', 359215729, 'Puzriš-Dagan[1]SN', 'DRE'),
    ('SN', 'Susa', '1'): ('Susa', 912936, 'Susa[1]SN', 'SUS'),
    ('SN', 'Šuruppag', '1'): ('Šuruppak', 326150788, 'Šuruppak[1]SN', 'SUR'),
    ('SN', 'Šurrupag', '1'): ('Šuruppak', 326150788, 'Šuruppak[1]SN', 'SUR'),
    ('SN', 'Šušin', 'Susa'): ('Susa', 912936, 'Susa[1]SN', 'SUS'),
    ('SN', 'Tutub', '1'): ('Tutub', 490043590, 'Tutub[1]SN', 'TTB'),
    ('SN', 'Umma', '1'): ('Umma', 44626252, 'Umma[1]SN', 'JOK'),
    ('SN', 'Unug', '1'): ('Uruk', 912986, 'Uruk[1]SN', 'URU'),
    ('SN', 'Urbilum', '1'): ('Arbela', 874341, 'Arbela[1]SN', None),
    ('SN', 'Urim', '1'): ('Ur', 912985, 'Ur[1]SN', 'URI'),
    ('SN', 'Zabala', '1'): ('Zabala', 921099766, 'Zabala[1]SN', 'ZAB'),
    ('SN', 'Zabalam', '1'): ('Zabala', 921099766, 'Zabala[1]SN', 'ZAB'),
    ('SN', 'Zabala₃', '00'): ('Zabala', 921099766, 'Zabala[1]SN', 'ZAB'),
    ('GN', 'Dilmun', '1'): ('Dilmun', 912837, None, None),
    ('GN', 'Elam', '1'): ('Elam', 912842, None, None),
    ('GN', 'Kengir', '1'): ('Sumer', 202833934, None, None),
    ('GN', 'Kiuri', '1'): ('Akkad', 56567730, None, None),
    ('GN', 'Meluhha', '1'): ('Meluhha', 99829822, None, None),
    ('WN', 'Buranun', 'Euphrates'): ('Euphrates', 912849, None, None),
    ('WN', 'Idigna', '1'): ('Tigris', 912964, None, None),
    ('WN', 'Idigna', 'Tigris'): ('Tigris', 912964, None, None),
}

# The Pleiades records for Irisagrig and Meluhha identify the ancient
# names. Even a precise point in the export can be a proposed location.
UNCERTAIN = {237830124, 99829822}

# Guide words belong to a project. Reuse an Ur III reference only for
# these independently checked entries in other administrative corpora.
OTHER_PROJECTS = {
    'epsd2/admin/lagash2/qpn': {('SN', 'Ŋirsu', '1'), ('SN', 'Niŋin', '1'), ('SN', 'Šušin', 'Susa')},
    'epsd2/admin/oakk/qpn': {('SN', 'Umma', '1')},
}


def lookup(pos, cf, gw='', namespace='qpn') -> dict[str, str] | None:
    """Look up an exact headword in its own glossary (qpn is Ur III)."""
    key = pos, cf, gw
    if namespace != 'qpn' and key not in OTHER_PROJECTS.get(namespace, ()):
        return None
    row = PLACES.get(key)
    if row is None:
        return None
    label, place, geonames, cigs = row
    links = {'label': label, 'pleiades': f'https://pleiades.stoa.org/places/{place}'}
    if geonames:
        links['oracc_geonames'] = geonames
    if cigs:
        links['cigs'] = cigs
    if place in UNCERTAIN:
        links['location'] = 'uncertain'
    return links


# RlA articles discuss names, including alternative readings and competing
# proposals for their location. Never use these citations as gazetteer IDs.
# Each record has the BAdW digital index row ID, citation with printed
# page, and the index's page file. Printed and scanned page numbers differ.
RLA = {
    ('SN', 'Adamšah', '1'): (161, 'E. Unger, Adamdun, RlA 1, p. 33', '1.56.jpg'),
    ('SN', 'Simanum', '1'): (1032, 'E. Ebeling, Ašimanu, RlA 1, p. 167', '1.204.jpg'),
    ('SN', 'Šimanum', '0'): (1032, 'E. Ebeling, Ašimanu, RlA 1, p. 167', '1.204.jpg'),
    ('SN', 'Gaeš', '1'): (4239, 'E. Unger, Ga-eš, RlA 3, p. 132', '3.143.jpg'),
    ('SN', 'Gi.ša', '00'): (4634, 'D. O. Edzard, Giša, RlA 3, p. 402', '3.415.jpg'),
    ('SN', 'Guʾabak', '1'): (4786, 'D. O. Edzard, Guʾaba, RlA 3, p. 721', '3.738.jpg'),
    ('SN', 'Harši', '1'): (5143, 'D. O. Edzard, Ḫarši, RlA 4, p. 125', '4.154.jpg'),
    ('SN', 'Hu.rim₃', '00'): (5513, 'D. O. Edzard, Ḫurim, RlA 4, p. 504', '4.534.jpg'),
    ('SN', 'Huhnuri', '1'): (5459, 'W. Hinz, Huhnur, RlA 4, p. 488', '4.518.jpg'),
    ('SN', 'Hurti', '1'): (5562, 'W. Röllig, Ḫuʾurti, Ḫumurti, RlA 4, p. 527', '4.557.jpg'),
    ('SN', 'Irisaŋrig', '1'): (12263, 'D. I. Owen, URU-Saĝrig, RlA 14, p. 498', '14.561.jpg'),
    ('SN', 'Karhar', '1'): (5119, 'L. D. Levine, Ḫarḫar, RlA 4, p. 120', '4.149.jpg'),
    ('SN', 'Kiessa', '1'): (6474, 'D. O. Edzard, Kiʾesa, RlA 5, p. 589', '5.626.jpg'),
    ('SN', 'Kimaš', '1'): (6494, 'D. O. Edzard and W. Röllig, Kimaš, RlA 5, p. 593', '5.630.jpg'),
    ('SN', 'Kinunir', '1'): (6519, 'D. O. Edzard, Kinunir, Kinirša, RlA 5, p. 603', '5.640.jpg'),
    ('SN', 'Lulubum', '1'): (7309, 'H. Klengel, Lullu(bum), RlA 7, p. 164', '7.197.jpg'),
    ('SN', 'Madga', '1'): (7367, 'W. Röllig, Madga, RlA 7, p. 195', '7.228.jpg'),
    ('SN', 'Mahili', '1'): (7397, 'D. O. Edzard, Maḫ(i)li, RlA 7, p. 258', '7.291.jpg'),
    ('SN', 'Marhaši', '1'): (7544, 'P. Steinkeller, Marḫaši, RlA 7, p. 381', '7.414.jpg'),
    ('SN', 'Sabum', '1'): (
        10119,
        'D. I. Owen, Sabum A. Frühdynastisch-Ur III, RlA 11, p. 478',
        '11.529.jpg',
    ),
    ('SN', 'Sag.ub₃', '00'): (10192, 'M. Hilgert, Saĝub, RlA 11, p. 531', '11.582.jpg'),
    ('SN', 'Saŋdana', '0'): (10165, 'C. Wilcke, Saĝ-da-na, RlA 11, p. 518, § 2 (Girsu)', '11.569.jpg'),
    ('SN', 'Simurrum', '1'): (10826, 'D. Frayne, Simurrum, RlA 12, p. 508', '12.565.jpg'),
    ('SN', 'Sippar', '1'): (
        10867,
        'G. Kalla, Sippar A. I. Im 3. und 2. Jahrtausend, RlA 12, p. 528',
        '12.585.jpg',
    ),
    ('SN', 'Tummal', '2'): (11845, 'M. Hilgert, Tummal, RlA 14, p. 183', '14.246.jpg'),
    ('SN', 'Tuttul', '0'): (
        11903,
        'C. Pappi, Tuttul A. Philologisch, RlA 14, p. 233, § 1 (Elamite homonym)',
        '14.296.jpg',
    ),
    ('SN', 'Uru', '0'): (12246, 'K. Volk, URU×ganatenû, RlA 14, p. 445', '14.508.jpg'),
    ('SN', 'Urua', '1'): (12238, 'M. Molina, Urua, RlA 14, p. 444', '14.507.jpg'),
    ('SN', 'Zabala₃', '00'): (12585, 'M. Molina, Zabala/u(m), RlA 15, p. 170, § 1', '15.170.pdf'),
    ('SN', 'Zabšali', '1'): (12589, 'I. Schrakamp, Zabšali, RlA 15, p. 174', '15.174.pdf'),
    ('SN', 'Šašrum', '1'): (10485, 'M. Hilgert, Šaš(u)rum, RlA 12, p. 88', '12.143.jpg'),
    ('GN', 'Magan', '1'): (7371, 'W. Heimpel, Magan, RlA 7, p. 195', '7.228.jpg'),
    ('GN', 'Meluhha', '1'): (7691, 'W. Heimpel, Meluḫḫa, RlA 8, p. 53', '8.82.jpg'),
    ('GN', 'Šimaški', '1'): (10812, 'P. Michalowski, Šimaški, RlA 12, p. 503', '12.560.jpg'),
}


def references():
    """Yield the exact Ur III glossary key and its bibliographic reference."""
    for (pos, cf, gw), (row_id, citation, page) in RLA.items():
        yield 'qpn', pos, cf, gw, str(row_id), citation, f'https://publikationen.badw.de/de/rla/a/{page}'
