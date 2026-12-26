"""Reviewed references for ePSD2 Ur III geographical headwords.

See docs/NAME_PLACES.md for sources, attribution and verification. These
links describe a glossary entry. They cannot resolve a textual reading.
"""

# (POS, citation form, guide word) -> (search label, Pleiades place number,
# ORACC Geonames headword, CIGS site reference). No coordinate assertions.
PLACES = {
    ('SN', 'Adab', '1'): ('Adab', 787747618, 'Adab[1]SN', 'ADB'),
    ('SN', 'Anšan', '1'): ('Anzan', 922729, 'Anzan[1]SN', 'ANS'),
    ('SN', 'Aššur', '1'): ('Assur', 893945, 'Aššur[1]SN', 'ASS'),
    ('SN', 'Ebla', '1'): ('Ebla', 869702586, 'Ebla[1]SN', 'EBA'),
    ('SN', 'Eridug', '1'): ('Eridu', 912845, 'Eridu[1]SN', 'ERI'),
    ('SN', 'Ešnuna', '1'): ('Ešnunna', 90720956, 'Ešnunna[1]SN', 'ESH'),
    ('SN', 'Gudua', '1'): ('Kutha', 893977, 'Kutha[1]SN', 'GUD'),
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
    ('GN', 'Dilmun', '1'): ('Dilmun', 912837, None, None),
    ('GN', 'Elam', '1'): ('Elam', 912842, None, None),
    ('GN', 'Kengir', '1'): ('Sumer', 202833934, None, None),
    ('GN', 'Kiuri', '1'): ('Akkad', 56567730, None, None),
    ('WN', 'Buranun', 'Euphrates'): ('Euphrates', 912849, None, None),
    ('WN', 'Idigna', '1'): ('Tigris', 912964, None, None),
    ('WN', 'Idigna', 'Tigris'): ('Tigris', 912964, None, None),
}


def lookup(pos, cf, gw='') -> dict[str, str] | None:
    """Look up an exact ePSD2 headword. Missing guide words never match."""
    row = PLACES.get((pos, cf, gw))
    if row is None:
        return None
    label, place, geonames, cigs = row
    links = {'label': label, 'pleiades': f'https://pleiades.stoa.org/places/{place}'}
    if geonames:
        links['oracc_geonames'] = geonames
    if cigs:
        links['cigs'] = cigs
    return links
