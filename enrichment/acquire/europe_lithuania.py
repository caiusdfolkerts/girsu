"""Šiauliai Aušros Museum, Lithuanian national catalogue and Liu's 2015 edition."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import NamedTuple

from ..common import ROOT, compact, p_number, read, write

OBSERVED = "2026-12-26"
LIMIS = "https://www.limis.lt"
MUSEUM = "Šiaulių „Aušros“ muziejus"
COLLECTION = "https://www.ausrosmuziejus.lt/archeologijos-skyriaus-rinkiniai/"
FOUNDATION = "https://www.ausrosmuziejus.lt/apie-mus/"
URBONAVICIUTE = ("https://www.snaujienos.lt/kultura-ir-pramogos/1261-siauliu-ausros-muziejaus-"
                 "molines-dantirascio-lenteles-aprasomos-kinijos-moksliniame-leidinyje")
SIREIKA = ("https://www.radviliskiokrastas.lt/kas-bendro-tarp-siauliu-ausros-muziejaus-ir-"
           "buvusio-sirijos-kataliku-patriarcho-ignace-denis-ephrem-ii-rahmani/")
PDF = "https://www.ub.edu/ipoa/wp-content/uploads/2021/08/20152AuOrChangyu.pdf"
LIU = dict(key="cdli:178349", authors="Changyu Liu", designation="AuOr 33/2, pp. 215–219",
           title="Cuneiform Texts in Lithuania", year="2015", url=PDF)
LICENCE = "https://creativecommons.org/publicdomain/zero/1.0/deed.lt"
PDF_SHA256 = "b02970b4612745d1c66943981766150eadb97a3ad5f269110f70419423a6859e"
LIMIS_SHA256 = "c27331062d4a428322c426aeaf99201398f0d8838658ccaafcff2c02414ad6cc"


class Plate(NamedTuple):
    digital_object: int
    description: int
    jpeg: int
    view: str
    byte_count: int


class Tablet(NamedTuple):
    inv: int
    gek: int
    exhibit: int
    text: int
    bdtns: str
    dimensions: tuple[str, str, str]
    images: tuple[Plate, ...]


# digitalObjectDataList, in museum sort order. The original filenames
# distinguish obverse (av) and reverse (re) for two views per inventory.
ITEMS = {
    431427: Tablet(1033, 265, 5270205, 1, "191928", ("38,5", "36", "22,5"), (
        Plate(5518747, 5278623, 150000000503352, "re-fragm-2", 3055742),
        Plate(5518744, 5278496, 150000000503370, "av-fragm-1", 3094567),
        Plate(5518752, 5278737, 150000000503343, "fragm-3", 2879012),
        Plate(5518762, 5279275, 150000000503361, "fragm-4", 2844019))),
    431429: Tablet(1035, 267, 5281611, 3, "191930", ("25", "24", "13,5"), (
        Plate(5518924, 5289731, 150000012501840, "av-fragm-1", 381355),
        Plate(5518927, 5289917, 150000012501845, "re-fragm-2", 392970),
        Plate(5518932, 5290261, 150000012501835, "fragm-3", 361297),
        Plate(5518935, 5290475, 150000012501983, "fragm-4", 415940))),
}
PARALLELS = {
    111397: ("Ist L 06592", 18242, "6592", "ITT 3 6592", 216, "1b", "P431427, name and patronymic"),
    105236: ("A.1150_1982", 12623, "134", "BCT 1 134", 217, "2f", "Text 2, office of Ea-bani"),
}


def api(exhibit):
    return f"{LIMIS}/api/valuables/EXHIBIT/805391/{exhibit}?language=lt"


def gallery(item, plate):
    filename = f"I-A-120_{item.inv}-{plate.view}_auksciausia.jpeg"
    face = {"re-fragm-2": "reverse", "av-fragm-1": "obverse"}.get(plate.view)
    return compact(dict(
        kind="photo", face=face, url=f"{LIMIS}/api/media/{item.exhibit}/{plate.jpeg}/false",
        credit="Monika Pocienė, " + MUSEUM, rights="CC0", rights_url=LICENCE, date="2012-03-28",
        filename=filename, media_type="image/jpeg", width_px=2048, height_px=1536,
        byte_count=plate.byte_count, digital_object_id=str(plate.digital_object),
        credit_url=f"{LIMIS}/api/valuables/digital-object-description-metadata/{plate.description}?language=lt",
        check="HTTP HEAD 200, JPEG MIME type and filename verified", checked=OBSERVED,
    ))


def limis(pid, item):
    first = item.inv == 1033
    url = f"{LIMIS}/valuables/e/805391/{item.exhibit}"
    inv = f"ŠAM I–A 120/{item.inv}"
    gek = f"ŠAM GEK 1225/{item.gek}"
    notes = "Girsu (?)." if first else "Girsu (?), Puzriš-Dagan (?)"
    measurements = [f"{k} – {v} mm" for k, v in zip(("ilgis", "plotis", "storis"), item.dimensions)]
    details = dict(
        retrieved=OBSERVED, metadata_url=api(item.exhibit), inventory_updated="2024-09-20",
        primary_accounting_no=gek, measurement_order=["length", "width", "thickness"],
        raw_measurements=measurements, authenticity="originalas", vocabulary_type="dantiraščio lentelė",
        condition="gera", techniques=["rašymas", "lipdyba"],
        museum_date="2052–2050 m. pr. Kr." if first else "XXI a. vid. pr. Kr.",
        manufacture_location="Mesopotamija, III Ūro karalystė, Girsu", location_notes=notes,
        former_collection="Kunigo Juozapo Žiogo kolekcija", collector="Juozapas Žiogas",
        discovery_record=dict(country="Irakas", date="1935 m. (iki tos datos)",
                              discoverer="Juozapas Žiogas", researcher="Juozapas Žiogas"),
        acquisition_year=1961, acquisition_basis="Three clay tablets of the Žiogas collection. "
                                                "Urbonavičiūtė explicitly identifies Liu's edition.",
        museum_collection_url=COLLECTION, legacy_cdli_link="P431428" if first else "P431429",
        colour="brownish" if first else "dark grey", inscribed_surfaces="both faces and one side",
    )
    issues = []
    if first:
        details["comparison_metadata_url"] = api(5279386)
        issues.append(dict(kind="identifier_review", detail=(
            "The old CDLI link on 1033 gives P431428. LIMIS repeats that link for 1034. "
            "The museum inventory, image filenames, Liu text 1 and BDTNS 191928 identify "
            "1033 with P431427. No equivalence to P431428 is asserted.")))
    else:
        issues.append(dict(kind="provenience_review", detail=(
            "LIMIS qualifies both Girsu and Puzriš-Dagan. Liu assigns the text to Puzriš-Dagan.")))
    return dict(
        source_id=p_number(pid), source="europe_limis", status="confirmed", url=url,
        basis="Exact ŠAM inventory and image inventory, cross-checked against Liu and BDTNS number",
        identifiers=[dict(scheme="limis", value=str(item.exhibit), url=url),
                     dict(scheme="sam_inventory", value=inv), dict(scheme="sam_gek", value=gek)],
        object=dict(
            museum_no=inv, accession_no=gek, collection=MUSEUM, department="Archeologijos skyrius",
            artifact_type="cuneiform tablet", material="clay",
            dimensions=" × ".join(item.dimensions) + " mm",
            preservation="good, surface spotted" if first else "good", provenience=notes,
            acquisition="With the Juozapas Žiogas collection, 1961 (reported for the three tablets)",
        ),
        resources=[gallery(item, plate) for plate in item.images],
        publications=[
            dict(key="ausrosmuziejus:archaeology", type="collection_history",
                 title="Archeologijos skyriaus rinkiniai", url=COLLECTION,
                 reference="Kunigo Juozapo Žiogo kolekcija, mention of the three clay tablets"),
            dict(key="snaujienos:1261", type="collection_history", authors="Romualda Urbonavičiūtė", year="2016",
                 title="Šiaulių „Aušros“ muziejaus molinės dantiraščio lentelės aprašomos Kinijos moksliniame leidinyje",
                 designation="Šiaulių naujienos, 8 April 2016", url=URBONAVICIUTE,
                 reference="Paragraph 2 and closing account of Liu's study"),
            dict(key="radviliskiokrastas:rahmani", type="collection_history", authors="Jonas Sireika", year="2026",
                 title="Kas bendro tarp Šiaulių „Aušros“ muziejaus ir buvusio Sirijos katalikų patriarcho "
                       "Ignace Denis Ephrem II Rahmani?",
                 designation="Radviliškio kraštas, 28 January 2026", url=SIREIKA,
                 reference="Paragraph 3, acquisition of the three tablets"),
        ], details=details, issues=issues,
    )


def edition(pid, item):
    first = item.text == 1
    pages = "pp. 215–216" if first else "p. 217"
    ref = f"{pages}, text {item.text} (I-A-120 {item.inv})"
    url = PDF + f"#page={item.text}"
    resources = [dict(kind="transliteration", locator=ref, url=url),
                 dict(kind="translation", language="en", locator=ref, url=url)]
    for face in ("obverse", "reverse"):
        resources.append(dict(kind="hand_copy", face=face, locator=f"p. 219, text {item.text}, {face}",
                              url=PDF + "#page=5"))
    details = dict(retrieved=OBSERVED, bdtns_number=item.bdtns, bdtns_footnote=2 if first else 4,
                   date_in_edition="Šulgi 44/xi" if first else "Šulgi 42/vii/3",
                   holding_history="Liu, p. 215, suggests a nineteenth-century transfer by J. Žiogas.",
                   foundation_url=FOUNDATION)
    issues = [dict(kind="acquisition_review", detail=(
        "Liu's tentative nineteenth-century transfer predates the museum's foundation in 1923. "
        "The museum reports that the collection arrived after Žiogas died in 1935. "
        "The 2016 and 2026 accounts date the arrival of the three tablets to 1961."))]
    obj = dict(museum_no=f"I-A-120 {item.inv}", provenience="Girsu (?)" if first else "Puzriš-Dagan")
    if first:
        obj["seal"] = "impression, Lu-gina, scribe, son of Lu-Baba"
        details["seal_locator"] = "p. 216, seal impression, three lines"
        details["comparison"] = "p. 216, 1b, ITT 3 6592 (P111397), another occurrence of the name and patronymic"
        details["subject"] = "Barley receipt"
    else:
        details.update(archive="Šulgi-simtum", subject="Livestock withdrawal",
                       event_place="Ur (interpretation in note 3d)")
        issues.append(dict(kind="provenience_review", detail=(
            "The edition names Puzriš-Dagan in both its introduction and the text heading. "
            "CDLI assigns Girsu. The mention of Ur in the commentary concerns the transaction.")))
    return dict(
        source_id=p_number(pid), source="europe_liu", status="confirmed", url=url,
        basis="Printed inventory, text number, BDTNS identifier and CDLI primary reference",
        object=obj, publications=[dict(LIU, type="edition", reference=ref + " and p. 219")],
        resources=[dict(r, credit="Changyu Liu", rights="Link only. Rights remain with the author and publisher.")
                   for r in resources], details=details, issues=issues,
    )


def verify_cache(cache):
    if hashlib.sha256((cache / "Lithuania2015.pdf").read_bytes()).hexdigest() != PDF_SHA256:
        raise ValueError("Check Liu article")
    paths = [cache / f"limis-public-{x}.json" for x in (5270205, 5279386, 5281611)]
    paths += [cache / f"limis-desc-{plate.description}.json"
              for item in ITEMS.values() for plate in item.images]
    digest = hashlib.sha256()
    for path in sorted(paths):
        digest.update(path.read_bytes())
    if digest.hexdigest() != LIMIS_SHA256:
        raise ValueError("Check LIMIS metadata and image descriptions")
    for pid, item in ITEMS.items():
        src = json.loads((cache / f"limis-public-{item.exhibit}.json").read_bytes())
        dst = limis(pid, item)
        if (src["inventoryNo"] != dst["object"]["museum_no"]
                or src["primaryAccountingNo"] != dst["object"]["accession_no"]
                or src["measurements"] != dst["details"]["raw_measurements"]
                or src["manufactureLocation"]["notes"] != dst["details"]["location_notes"]
                or src["digitalObjectAccessibility"] != "PUBLIC" or len(src["digitalObjectDataList"]) != 4):
            raise ValueError("Check LIMIS exhibit metadata")
        for observed, photo in zip(src["digitalObjectDataList"], dst["resources"]):
            file = observed["media"]["highestQualityImage"]
            if (file["name"] != photo["filename"] or not photo["url"].endswith(f"/{file['id']}/false")
                    or file["resolution"] != "2048x1536" or file["format"] != "JPEG"
                    or observed["licence"]["abbreviation"] != "CC0" or not observed["licence"]["allowDownload"]
                    or observed["licence"]["link"] != LICENCE or str(observed["id"]) != photo["digital_object_id"]
                    or not photo["credit_url"].endswith(f"/{observed['descriptionId']}?language=lt")):
                raise ValueError("Check LIMIS image record or rights")
            info = json.loads((cache / f"limis-desc-{observed['descriptionId']}.json").read_bytes())
            description = info["descriptionInfo"]
            if (description["creationDateStr"] != photo["date"]
                    or [a["title"] for a in description["authors"]] != ["Monika Pocienė"]):
                raise ValueError("Check LIMIS image credit")


def build(records):
    groups = [], [], []
    for row in records:
        pid = row["id"]
        if pid not in ITEMS and pid not in PARALLELS:
            continue
        refs = [(p["publication_id"], p.get("exact_reference")) for p in row["publications"]
                if p["publication_type"] == "primary" and p["entity_id"] == pid
                and p["publication_id"] == p["publication"]["id"]]
        if pid in PARALLELS:
            inventory, work, number, ref, page, note, comparison = PARALLELS[pid]
            if refs != [(work, number)] or row["museum_no"] != inventory:
                raise ValueError(f"Check {ref}")
            groups[2].append(dict(
                source="europe_liu_citations", source_id=p_number(pid), status="confirmed",
                url=f"{PDF}#page={page - 214}", basis=f"{ref} matches the primary reference",
                publications=[dict(LIU, type="discussion", reference=f"p. {page}, {note}, {ref}")],
                details=dict(retrieved=OBSERVED, comparison=comparison),
            ))
            continue
        item = ITEMS[pid]
        if (row["museum_no"] != f"I-A-120, {item.inv}" or refs != [(178349, f"Text {item.text}")]
                or {c["collection_id"] for c in row["collections"]} != {219}
                or [x["external_resource_key"] for x in row["external_resources"]
                    if x["external_resource"]["abbrev"] == "BDTNS"] != [item.bdtns]):
            raise ValueError("Check Šiauliai inventory or edition")
        groups[0].append(limis(pid, item))
        groups[1].append(edition(pid, item))
    for group, expected in zip(groups, (ITEMS, ITEMS, PARALLELS)):
        group.sort(key=lambda r: r["source_id"])
        if [r["source_id"] for r in group] != sorted(map(p_number, expected)):
            raise ValueError("Missing or repeated Lithuanian evidence")
    return groups


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "evidence")
    parser.add_argument("--verify-cache", type=Path)
    args = parser.parse_args()
    if args.verify_cache:
        verify_cache(args.verify_cache)
    for group in build(read(args.cdli)):
        name = group[0]["source"]
        print(write(args.output_dir / f"{name}.jsonl.gz", group), name)


if __name__ == "__main__":
    main()
