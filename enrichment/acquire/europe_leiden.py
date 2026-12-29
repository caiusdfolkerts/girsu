"""Concordance for the Leiden NMA records, distinct from the Böhl collection.

Rebuild offline from reviewed table transcriptions. Optionally compare
the factual extract to the original RMO API responses and PDF checksums.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
from pathlib import Path
import re
from typing import NamedTuple
from xml.etree import ElementTree

from ..common import ROOT, compact, p_number, read, write

OBSERVED = "2026-12-26"
MUSEUM = "Rijksmuseum van Oudheden, Leiden"
AUTHOR = "W.H.Ph. Römer"
SERIES = "Keilschrifttexte im Leidener Staatlichen Altertumsmuseum"
UPLOAD = "https://www.rmo.nl/wp-content/uploads/2026/"
API = "http://api.rmo.nl:17521/action=get&command=search&query=*%3D"
IMAGE = "https://img.rmo.nl/imageproxy/proxy.aspx?cache=yes&filename="
IMAGE_CREDIT = "Creative Commons By-licensie: bron: Rijksmuseum van Oudheden, Leiden"
HANDLE = "https://hdl.handle.net/21.12126/"
TERMS = "https://www.rmo.nl/service/fotoservice/open-data/"
PRINT_RIGHTS = "Edition and photographs remain with the rights holders. Link only."


class Article(NamedTuple):
    publication_id: int
    title: str
    year: str
    file: str
    digest: str


ARTICLES = {
    56: Article(31750, SERIES + " I", "1975",
                "04/NR_56_1975_1-19_-_Roemer_-_Keilschrifttexte_im_Leidener_Staatlichen_Altertumsmuseum.reduced.pdf",
                "f84875e3bfb1af060bb799a7b76ddc88a651bcfd0dd196f3526fa197a5970d66"),
    66: Article(31756, SERIES + " II. Einige Urkunden aus der Ur III-Zeit", "1986",
                "06/NR_66_1986_31-76_-_Roemer_-_Keilinschrifttexte_im_Leidener_Staatlichen_Altertumsmuseum_II.reduced.pdf",
                "39e1d1efb08f1874e903df4afa907b6ab103437c2cdda153ffe4c3d9de6865f8"),
    68: Article(1597758, "Addenda zu einigen der in OMRO 66, 1986, 31 ff. veröffentlichten und "
                "bearbeiteten Ur III-Texte im Leidener Staatlichen Altertumsmuseum", "1988",
                "06/NR_68_1988_7-11_-_Roemer_-_Addenda_zu_einigen_der_in_OMRO_66_1986_31ff_"
                "veroeffentlichten_und_bearbeiteten_Ur_III-Texte_im_Leidener_Staatlichen_Altertumsmuseum.reduced.pdf",
                "a83dcf5f58bea11513f1fcb19fc29b4f3b1ac949b0b827ba3981c0b9554cbfe2"),
}
# Three API responses. The free-text search missed A 1899/3.8.
QUERIES = {
    "rmo.xml": ("spijkerschrift&range=1-150&fields=*",
                "e24abc6d3039f990dce35269ccc76e94b8a601dc6e5005d534e15462cc8fa045"),
    "rmo2.xml": ("spijkerschrift&range=151-959&fields=*",
                 "301c09f722ce370e880b10710ee2bb26b37f027fa6c71b8af90355708490003e"),
    "rmo-8.xml": ("%22A%201899%2F3.8%22&range=1-20&fields=*",
                  "a6a4cb4f138b1941b1e32882555c88ebc77083ce0f3a741a6a68c43d67c0bf5a"),
}


class Entry(NamedTuple):
    pid: int
    volume: int
    number: int
    pages: str
    printed_inventory: str
    measurements_cm: str
    clay_colour: str
    origin: str | None
    rmo: int


# Editorial punctuation and abbreviated years are retained for the historical
# inventory. The modern form below comes from RMO, not a series-wide rewrite.
ENTRIES = (
    Entry(124369, 56, 7, "8-9", "A 1899/3.22", "3,8 × 3,6 × 1,7", "dark brown", "Lagaš", 34130),
    Entry(124370, 56, 8, "9-12", "A 1899/3.6", "9 × 4,4 × 2", "red-brown", None, 33641),
    Entry(124371, 56, 9, "12-14", "A 1899/3.27", "9,5 + .. × 7,2 × 2,5", "red-brown", "Drēhim", 34122),
    Entry(124372, 56, 10, "14-16", "A 1899/3.10", "5 × 3,1 × 1,6", "light", None, 33643),
    Entry(124376, 66, 3, "33", "A 99/3.8", "6,3 × 4,7 × 2", "beige", "uncertain", 37853),
    Entry(124377, 66, 4, "34", "A 9(9!)/3.2", "11 × 7,2 × 2,7", "beige", "Girsu", 33639),
    Entry(124378, 66, 5, "36", "A 99/3.26", "6,8 × 9,7 × 2,5", "dark beige", "Lagaš (el-Hibā)?", 33654),
    Entry(124379, 66, 6, "38", "A 99/3.33", "4,8 × 4,1 × 2,4", "light brown", "probably Girsu", 33661),
    Entry(124380, 66, 7, "39", "A 99/3.31", "5,1 × 4,3 × 2,6", "dark brown", "Girsu", 33657),
    Entry(124381, 66, 8, "40", "A 99/3.32", "4,8 × 4 × 2,6", "beige", "Girsu", 33659),
    Entry(124382, 66, 9, "40", "A 1899/3.30", "4,8 × 4 × 2,7", "beige", "Girsu", 33655),
    Entry(124383, 66, 10, "41", "A 99/3.3", "11 × 7,7 × 2,8", "light brown", "Girsu?", 33640),
    Entry(124385, 66, 12, "47", "A 99/3.11", "4,2 × 4,1 × 1,7", "gray", "Girsu", 33644),
    Entry(124387, 66, 14, "48", "A 1951/2.6", "4,8 × 4,1 × 1,8", "gray", "Girsu", 33783),
    Entry(124391, 66, 18, "53", "A 99/3.13", "3,3 × 2,8 × 1,5", "light brown", "Girsu", 33645),
    Entry(124392, 66, 19, "54", "A 1950/1.5", "4,1 × 3,3 × 1,8", "gray", "Girsu", 33777),
    Entry(124393, 66, 20, "55", "A 1899/3.16", "4,2 × 2,8 × 1,6", "light brown", "Girsu", 33647),
)
# (volume, item) -> (plate, first figure, sequence of printed views)
PLATES = {
    (56, 7): [(3, 3, "- - -")],
    (56, 8): [(4, 1, "- - -")],
    (56, 9): [(4, 4, "- - -")],
    (56, 10): [(5, 1, "- - - - -")],
    (66, 3): [(2, 4, "O"), (3, 1, "R OR")],
    (66, 4): [(3, 3, "OR O R")],
    (66, 5): [(4, 1, "O R RR RT")],
    (66, 6): [(5, 1, "O R OR RL"), (6, 1, "T B")],
    (66, 7): [(6, 3, "O E"), (7, 1, "OR RR")],
    (66, 8): [(7, 3, "O R"), (8, 1, "OR RL RB RT")],
    (66, 9): [(9, 1, "O R OR RB"), (10, 4, "RL OB")],
    (66, 10): [(10, 1, "O R RR")],
    (66, 12): [(11, 4, "OR"), (12, 1, "O R")],
    (66, 14): [(13, 3, "RT O R")],
    (66, 18): [(16, 3, "RT O R OR"), (17, 1, "RB")],
    (66, 19): [(17, 2, "O R OR")],
    (66, 20): [(17, 5, "RB"), (18, 1, "O OR OR RL")],
    (68, 6): [(1, 1, "O R OT OB OR OL")],
    (68, 7): [(2, 1, "O R RT OL RB RR?")],
    (68, 8): [(3, 1, "O R OB OR OT RL")],
    (68, 9): [(4, 1, "O R OT OR OL RT")],
}
VIEWS = {"-": None, "O": "obverse", "R": "reverse", "E": "tablet in envelope",
         "T": "upper edge", "B": "lower edge", "RR?": "reverse, right edge (?)"}
for side, name in (("O", "obverse"), ("R", "reverse")):
    for edge, label in (("T", "upper"), ("B", "lower"), ("L", "left"), ("R", "right")):
        VIEWS[side + edge] = f"{name}, {label} edge"


class MuseumEntry(NamedTuple):
    inventory: str
    # Shortened L. B. H. field with units restored by the formatter.
    dimensions: str
    city: str
    photos: str
    incorrect_citation: str = ""


RMO = {
    34130: MuseumEntry("A 1899/3.22", "3,8 3,6 1,7", "Lagash", "005425 143369"),
    33641: MuseumEntry("A 1899/3.6", "9 4,4 2", "Lagash", "144069 016485 144070"),
    34122: MuseumEntry("A 1899/3.27", "9,5 7,2 2,5", "Tell Drehem",
                       "142730 142729 005430 142728 208017.TIFF 208016.TIFF"),
    33643: MuseumEntry("A 1899/3.10", "5 3,1 1,6", "Lagash", "005426 143361"),
    37853: MuseumEntry("A 1899/3.8", "L. 5,5 cm, B. 4,5 cm (2 3/16 x 1 3/4 in.)", "Onbekend", "232725.jpg"),
    33639: MuseumEntry("A 1899/3.2", "11 7,2 2,7", "Telloh", "174126.JPG 143357"),
    33654: MuseumEntry("A 1899/3.26", "6,8 9,7 2,5", "Lagash", "143378 143376 143377"),
    33661: MuseumEntry("A 1899/3.33", "4,8 4,1 2,4", "Telloh",
                       "006984 006980 006981 006983 006982 006978 006979 006977"),
    33657: MuseumEntry("A 1899/3.31", "envelop: L. 5,1 cm, B. 4,3 cm, H. 2,6 cm; "
                       "kleitablet: L. 3,8 cm, B ca. 3,1 cm, H ca. 1,5 cm", "Telloh",
                       "007279 143379 007274 007278 007280 007276 007273 143380 007282 007281 007277 007275", "39"),
    33659: MuseumEntry("A 1899/3.32", "4,8 4 2,6", "Telloh", "006985 006981 006982 142733 006986", "40"),
    33655: MuseumEntry("A 1899/3.30", "4,8 4 2,7", "Telloh", "142731 006934 006932 006935 006933", "40-41"),
    33640: MuseumEntry("A 1899/3.3", "11 7,7 2,8", "Telloh", "143360 143359 143358"),
    33644: MuseumEntry("A 1899/3.11", "4,2 4,1 1,7", "Telloh", "143362", "47"),
    33783: MuseumEntry("A 1951/2.6", "4,8 4,1 1,8", "Telloh", "143401", "48-49"),
    33645: MuseumEntry("A 1899/3.13", "3,3 2,8 1,5", "Telloh", "143364", "53-54"),
    33777: MuseumEntry("A 1950/1.5", "4,1 3,3 1,8", "Telloh", "143398", "54-55"),
    33647: MuseumEntry("A 1899/3.16", "4,2 2,8 1,6", "Telloh", "143366", "55-56"),
}
SHARED = {"006981.tiff", "006982.tiff"}


def filenames(item):
    return [f if "." in f else f + ".tiff" for f in item.photos.split()]


def museum_fields(rid):
    item = RMO[rid]
    if "cm" in item.dimensions:
        measurements = item.dimensions
    else:
        measurements = ", ".join(f"{k}. {v} cm" for k, v in zip("LBH", item.dimensions.split(), strict=True))
    region = {"Onbekend": "Onbekend, Onbekend", "Tell Drehem": "Al‑Qādisiyyah Governorate"}.get(
        item.city, "Dhi Qar governorate")
    return dict(Inventarisnummer=item.inventory, recordnumber=str(rid), Afmetingenlabel=measurements,
                Vindplaats=f"Irak, {region}, {item.city}", City=item.city, Objectnaam="kleitablet",
                Afdeling="Oude Midden-Oosten", Materiaal="klei , aardewerk", dc_rights=IMAGE_CREDIT,
                europeana_isShownAt=HANDLE + str(rid),
                Periode="z.d." if rid == 37853 else "Derde dynastie van Ur 2112 - 2004 v.Chr.")


def query_name(rid):
    if rid == 37853:
        return "rmo-8.xml"
    return "rmo.xml" if rid in (33777, 33783, 34122, 34130) else "rmo2.xml"


def verify_cache(cache):
    """Check all transcribed RMO XML fields and the edition files used for visual review."""
    for volume, article in ARTICLES.items():
        data = (cache / f"omro{volume}.pdf").read_bytes()
        if hashlib.sha256(data).hexdigest() != article.digest:
            raise ValueError(f"Changed OMRO {volume} PDF")
    seen = set()
    for name, (_, checksum) in QUERIES.items():
        data = (cache / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != checksum:
            raise ValueError(f"Changed RMO file {name}")
        root = ElementTree.fromstring(data)
        if root.findtext("index/indexCreationDate") != "01-12-2026 01:04:17":
            raise ValueError("Unexpected RMO data version")
        for record in root.findall(".//RMO_XML"):
            if record.findtext("Inventarisnummer") not in {r.inventory for r in RMO.values()}:
                continue
            rid = int(record.findtext("recordnumber"))
            if rid in seen or name != query_name(rid):
                raise ValueError(f"Ambiguous record for {rid}")
            seen.add(rid)
            for key, value in museum_fields(rid).items():
                if record.findtext(key) != value:
                    raise ValueError(f"Verify {rid} {key}")
            images = record.findall("image")
            if [x.text for x in images] != filenames(RMO[rid]) or any(
                    x.get("copyright") != IMAGE_CREDIT for x in images):
                raise ValueError(f"Check RMO images of {rid}")
            if (rid in {34122, 33654}) != record.findtext("Titel", "").startswith("Fragment "):
                raise ValueError(f"Check preservation of {rid}")
            lit = record.findtext("Literatuur", "")
            if RMO[rid].incorrect_citation and not lit.endswith(
                    "OMROL 56, p. " + RMO[rid].incorrect_citation):
                raise ValueError(f"Check RMO citation of {rid}")
            if rid == 37853 and not lit.endswith("OMROL 66, p. 33"):
                raise ValueError("Recheck link to the edition of A 1899/3.8")
    if seen != set(RMO):
        raise ValueError("Incomplete RMO coverage")


def pdf(volume, page):
    return UPLOAD + ARTICLES[volume].file + f"#page={page}"


def has_envelope(entry):
    return entry.volume == 66 and 6 <= entry.number <= 9


def articles(entry):
    return (entry.volume, 68) if has_envelope(entry) else (entry.volume,)


def page(entry, volume):
    if volume == 68:
        return 2
    return int(entry.pages.split("-")[0]) + (1 if volume == 56 else -29)


def reference(entry, volume):
    return "p. 7" if volume == 68 else f"p. {entry.pages} {entry.number}"


def check_target(entry, row):
    """Match item-level publication references, never the placeholder NMA number alone."""
    v, n = entry.volume, entry.number
    designation = f"OMRO 56, {n:02}" if v == 56 else f"OMRO 66, {entry.pages} {n:02}"
    if row["id"] != entry.pid or row["designation"] != designation or row["museum_no"] != "NMA —":
        raise ValueError(f"Check CDLI designation of {entry.pid}")
    if {c["collection_id"] for c in row["collections"]} != {1004}:
        raise ValueError(f"Check collection of {entry.pid}")
    for volume in articles(entry):
        article = ARTICLES[volume]
        refs = [p for p in row["publications"] if p["publication_id"] == article.publication_id]
        if (len(refs) != 1 or refs[0].get("exact_reference") != reference(entry, volume)
                or refs[0]["publication"]["id"] != article.publication_id
                or refs[0]["publication"].get("volume") != str(volume)
                or refs[0]["publication"].get("year") != article.year
                or refs[0]["entity_id"] != entry.pid):
            raise ValueError(f"Check OMRO {volume} reference of {entry.pid}")
    normalized = entry.printed_inventory.replace("9(9!)", "99").replace("A 99/", "A 1899/")
    if RMO[entry.rmo].inventory != normalized:
        raise ValueError(f"Check OMRO to RMO cross-reference for {entry.pid}")


def edition_resources(entry, volume):
    """Separate the 1986 edition of the envelopes from the 1988 inner tablets."""
    n = entry.number
    start = page(entry, volume)
    first_text = start + (1 if volume == 66 and n in (9, 18, 19) else 0)
    scope = "envelope" if has_envelope(entry) and volume == 66 else "tablet"
    locator = f"OMRO {volume}, no. {n}"
    yield dict(kind="transliteration", url=pdf(volume, first_text), locator=locator, scope=scope,
               credit=AUTHOR, rights=PRINT_RIGHTS)
    if volume != 68:
        yield dict(kind="translation", language="de", url=pdf(volume, first_text), locator=locator,
                   scope=scope, credit=AUTHOR, rights=PRINT_RIGHTS)
    photo_credit = "Zentrale Photostelle, University of Groningen" if volume == 56 else MUSEUM
    for plate, first, views in PLATES[volume, n]:
        # OMRO 66 repeats pp. 58-59 in the PDF, before plate 2.
        pdf_page = {56: 20, 66: 31, 68: 2}[volume] + plate
        plate_no = {3: "III", 4: "IV", 5: "V"}[plate] if volume == 56 else str(plate)
        figures = [compact(dict(number=first + i, caption_view=VIEWS[view]))
                   for i, view in enumerate(views.split())]
        last = figures[-1]["number"]
        suffix = f"fig. {first}" if last == first else f"figs. {first}–{last}"
        yield dict(kind="photo", url=pdf(volume, pdf_page),
                   locator=f"{locator}, pl. {plate_no}, {suffix}", figures=figures,
                   scope="partly opened envelope with tablet" if (volume, n) == (66, 7) else scope,
                   credit=photo_credit, rights=PRINT_RIGHTS)


def edition_row(entry):
    v, n = entry.volume, entry.number
    pubs, resources, issues = [], [], []
    for volume in articles(entry):
        article = ARTICLES[volume]
        pubs.append(dict(key=f"cdli:{article.publication_id}", title=article.title,
                         designation=f"OMRO {volume}", authors=AUTHOR, year=article.year,
                         reference=reference(entry, volume), url=pdf(volume, page(entry, volume)),
                         sha256=article.digest, type="collation" if volume == 68 else "edition"))
        resources.extend(edition_resources(entry, volume))
    origin, treatment, seals, columns, preservation = entry.origin, None, None, None, None
    size = entry.measurements_cm + " cm"
    if v == 56:
        purchase = "Antiquities trade (OMRO 56, p. 1)"
        issues.append(dict(kind="provenience_review", detail=(
            "Römer reports no reliable individual findspots for this market acquisition. "
            "Any origin in the edition is a scholarly attribution.")))
    else:
        seller = "E. Beer, Brussels" if n in (14, 19) else "I. E. Géjou, Paris"
        purchase = "Purchased from " + seller
        if n in (4, 10):
            columns = 4
        if n == 5:
            preservation = "Fragment with a partly illegible reverse"
            columns = "multiple"
        if n == 3:
            seals = "Impressions on obverse, reverse and right edge"
        if n == 12:
            seals = "Faint impressions on all sides"
        if n == 20:
            issues.append(dict(kind="caption_review", detail=(
                "OMRO 66, plate 18 labels both figures 2 and 3 as the obverse right edge.")))
    if has_envelope(entry):
        size = "envelope " + size
        seals = "Impressions on all sides of the envelope"
        if n == 7:
            size += ", tablet 3,8 × ca. 3,1 × ca. 1,5 cm"
            preservation = "Envelope partly open in the 1986 description"
        if n == 9:
            seals += " with a poorly preserved design"
        treatment = "OMRO 68, p. 7 reports firing and removal of the tablet from its envelope at the British Museum."
    obj = compact(dict(
        museum_no=entry.printed_inventory, collection=MUSEUM, dimensions=size,
        artifact_type="tablet with envelope" if has_envelope(entry) else "tablet",
        material="clay", material_color=entry.clay_colour, acquisition=purchase,
        preservation=preservation, provenience=origin,
    ))
    details = compact(dict(
        retrieved=OBSERVED, heading=f"OMRO {v}, no. {n}", printed_inventory=entry.printed_inventory,
        seal_impressions=seals, columns=columns, conservation=treatment,
        initial_description_year=ARTICLES[v].year,
    ))
    return compact(dict(
        source="europe_omro", source_id=p_number(entry.pid), status="confirmed", url=pubs[0]["url"],
        basis="Exact CDLI article, item number and page in the Leiden edition, checked against the printed heading",
        object=obj, publications=pubs, resources=resources, details=details, issues=issues,
    ))


def museum_row(entry):
    rid = entry.rmo
    item = RMO[rid]
    fields = museum_fields(rid)
    url = fields["europeana_isShownAt"]
    query, digest = QUERIES[query_name(rid)]
    obj = compact(dict(
        collection=MUSEUM, museum_no=item.inventory, dimensions=fields["Afmetingenlabel"],
        department=fields["Afdeling"], material=fields["Materiaal"], artifact_type=fields["Objectnaam"],
        provenience=fields["Vindplaats"], preservation="fragment" if rid in (34122, 33654) else None,
    ))
    issues = []
    if item.incorrect_citation:
        issues.append(dict(kind="bibliography_review", detail=(
            f"RMO cites OMROL 56 (1975), p. {item.incorrect_citation}. The printed entry for "
            f"{item.inventory} is in OMRO 66 (1986), p. {entry.pages}, no. {entry.number}.")))
    if rid == 37853:
        issues.append(dict(kind="dimensions_review", detail=(
            "RMO and OMRO 66, p. 33 agree on the inventory and bibliographic locator. "
            "RMO gives 5,5 × 4,5 cm and the edition gives 6,3 × 4,7 × 2 cm.")))
    if item.city in ("Lagash", "Tell Drehem"):
        issues.append(dict(kind="provenience_review", detail=(
            f"RMO lists {item.city} under Vindplaats. CDLI catalogues the record under Girsu. "
            "The historical place names and their geographical scope need review.")))
    resources = []
    for filename in filenames(item):
        if not re.fullmatch(r"[0-9]+\.(?:jpg|tiff)", filename, re.I):
            raise ValueError(f"Check RMO image filename {filename}")
        resources.append(dict(kind="image", url=IMAGE + filename, credit=MUSEUM,
                              rights=IMAGE_CREDIT, status="candidate" if filename in SHARED else "asserted",
                              access="HTTP 200 image/jpeg response headers on 2026-12-26. Content unchecked."))
    if SHARED.intersection(filenames(item)):
        issues.append(dict(kind="shared_image_review", detail=(
            "RMO assigns 006981.tiff and 006982.tiff to both A 1899/3.32 and A 1899/3.33. "
            "Their visual subjects need verification.")))
    details = dict(retrieved=OBSERVED, api_query=API + query, api_sha256=digest, service_terms=TERMS,
                   index_creation_date="01-12-2026 01:04:17", period=fields["Periode"],
                   edition_inventory=entry.printed_inventory, edition_url=pdf(entry.volume, page(entry, entry.volume)))
    return compact(dict(
        source="europe_rmo", source_id=p_number(entry.pid), status="confirmed", url=url,
        basis="Römer item in the CDLI primary reference and exact RMO inventory, allowing the printed year abbreviation",
        identifiers=[dict(scheme="rmo", value=str(rid), url=url)], object=obj,
        resources=resources, details=details, issues=issues,
    ))


def build(records):
    targets = {entry.pid: entry for entry in ENTRIES}
    if (len(targets) != len(ENTRIES) or {e.rmo for e in ENTRIES} != set(RMO)
            or len(ENTRIES) != len(RMO) or len({r.inventory for r in RMO.values()}) != len(RMO)):
        raise ValueError("Check Leiden concordance for duplicate items")
    counter = Counter(name for item in RMO.values() for name in filenames(item))
    if {name for name, count in counter.items() if count > 1} != SHARED:
        raise ValueError("Changed image name collisions")
    for row in records:
        if any(c["collection_id"] == 1004 for c in row.get("collections", ())):
            check_target(targets.pop(row["id"]), row)
    if targets:
        raise ValueError("Missing Leiden target")
    entries = sorted(ENTRIES, key=lambda e: e.pid)
    return [edition_row(e) for e in entries], [museum_row(e) for e in entries]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--verify-cache", type=Path, help="Compare saved source files to the reviewed transcription")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "evidence")
    args = parser.parse_args()
    if args.verify_cache:
        verify_cache(args.verify_cache)
    edition, museum = build(read(args.cdli))
    print(write(args.output_dir / "europe_omro.jsonl.gz", edition), "OMRO items")
    print(write(args.output_dir / "europe_rmo.jsonl.gz", museum), "RMO records")


if __name__ == "__main__":
    main()
