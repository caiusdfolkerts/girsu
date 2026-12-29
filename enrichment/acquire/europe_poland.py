"""Warsaw museum inventory and the history of the Toruń museum deposit."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from xml.etree import ElementTree as ET

from ..common import ROOT, p_number, read, write

OBSERVED = "2026-12-26"
BDTNS = "https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS="
MNW = "Muzeum Narodowe w Warszawie"
WARSAW = "https://cyfrowe.mnw.pl/pl/zbiory/485467"
API = "https://cyfrowe-api.mnw.art.pl/api/object/485467?extractDepartments=1"
OAI = ("https://cyfrowe-oaipmh.mnw.art.pl/?verb=GetRecord&metadataPrefix=oai_dc"
       "&identifier=oai:cyfrowe-oaipmh.mnw.art.pl:485467")
CDN = "https://cyfrowe-cdn.mnw.art.pl/upload/cache/multimedia_big/"
TNT = "https://www.tnt.torun.pl/pl/zbiory/zbiory-archiwalne-i-muzealne-towarzystwa"
REPORT = "https://kpbc.umk.pl/Content/208801/PDF/Czasopisma_POPC_001_200_42_HD_008.pdf"
HASHES = {
    "mnw-485467.json": "4e441cf8e430ed34ac9b851039f56ca3bf40615e60aabccc5e4b435cbbd04d03",
    "mnw-oai485467.xml": "c9558a50f7eb86a437f4ec9645a32735c1201c933b4eb208703fd82cad46c278",
    "torun1989.pdf": "9502ad35865646a47ebbad8cb2264f725d3795bc5699cbebb749daf307873881",
}
# Position, file id, published path, HTTP HEAD Content-Length for the big JPEG.
IMAGES = (
    (1, 811738, "cb/c7/cbc7382b871779f80f3690eb013eef3f", 233469),
    (2, 811740, "2e/2f/2e2fe9d8d5610d7b750694443f39a2c1", 243543),
    (3, 811735, "4c/fb/4cfb272cb270326267f6a425f646729f", 134670),
    (4, 811739, "b1/10/b110571fe6aa305642acf37b9e72c8c1", 163337),
    (5, 811737, "dc/db/dcdbaef9e74ada27886e7ac5a9b8ff58", 159105),
)


def warsaw():
    gallery = [dict(kind="photo", credit=MNW, rights="Public domain (museum record)",
                    url=CDN + path + ".jpg", image_id=str(identifier), position=position,
                    media_type="image/jpeg", byte_count=size, checked=OBSERVED,
                    check="HTTP HEAD 200 and image/jpeg")
               for position, identifier, path, size in IMAGES]
    return dict(
        source_id="P128091", source="europe_mnw", status="confirmed", url=WARSAW,
        basis="Both numbers in BDTNS 006714 match one museum record, including the prewar inventory",
        identifiers=[dict(scheme="mnw", value="485467", url=WARSAW),
                     dict(scheme="mnw_inventory", value="199655 MNW"),
                     dict(scheme="mnw_prewar_inventory", value="42788")],
        object=dict(
            museum_no="199655 MNW", collection=MNW,
            department="Kolekcja Sztuki Antycznej, Starożytnego Egiptu i Wschodu",
            artifact_type="cuneiform tablet", material="clay",
            dimensions="4,8 cm high × 2,9 cm wide × 1,6 cm deep",
            acquisition="Gift of Władysław Semerau-Siemianowski, 1 December 1921",
            provenience="Azja / Irak / Tello / Girsu",
        ),
        resources=gallery,
        details=dict(
            retrieved=OBSERVED, metadata_url=API, oai_url=OAI, museum_publication_date="2026-06-25",
            title="Tabliczka z pismem klinowym", prewar_inventory="42788", bdtns_url=BDTNS + "006714",
            inventory_in_bdtns="MNW 042788 = 199655", raw_measurements="wys. 4,8 cm, szer. 2,9 cm, gł. 1,6 cm",
            measurement_order=["height", "width", "depth"], acquisition_date="1921-12-01",
            acquisition_method="dar", museum_date="ok. 2100 - ok. 2000 p.n.e.",
            techniques=["lepienie", "wypalanie", "odcisk"], find_place_role="miejsce znalezienia",
            museum_location_at_record_date="Galeria Sztuki Starożytnej, Sala G4, Wschód",
        ),
    )


def torun():
    # The 1989 report explicitly identifies the ten published texts by the
    # earlier Szachno-Romanowicz group. It has no row-by-row concordance.
    return dict(
        source_id="P128102", source="europe_torun", status="confirmed", url=REPORT + "#page=39",
        basis="published_collection",
        object=dict(
            collection="Muzeum Okręgowe w Toruniu",
            acquisition="Deposit of Towarzystwo Naukowe w Toruniu from the W. Amrogowicz collection",
        ),
        publications=[
            dict(key="tnt:1989:stepien", authors="Marek Stępień", year="1990", type="collection_history",
                 designation="Sprawozdania Towarzystwa Naukowego w Toruniu 43 (1989), pp. 37–39",
                 title="Zapomniana kolekcja sumeryjskich tekstów klinowych",
                 reference="p. 37, bequest and deposit. pp. 38–39, catalogue and previous edition.",
                 url=REPORT + "#page=39"),
            dict(key="tnt:collections", authors="Towarzystwo Naukowe w Toruniu", type="collection_history",
                 title="Zbiory archiwalne i muzealne Towarzystwa", url=TNT,
                 reference="Amrogowicz collection, item 6, Sumerian tablets, and museum deposit"),
        ],
        details=dict(
            retrieved=OBSERVED, scope="collection", historical_department="Dział Militariów (1989 report)",
            group_basis="The report links the ten Neo-Sumerian documents to Szachno-Romanowicz, "
                        "Rocznik Orientalistyczny 11 (1935). The CDLI primary reference is p. 99 no. 9.",
            prior_publication=dict(key="cdli:35287", reference="99 09"),
            historical_owner="Towarzystwo Naukowe w Toruniu", donor_in_society_register="Walery Cyryl Amrogowicz",
            society_reported_gift_year=1931, reported_bequest_period="mid-1930s (Stępień, p. 37)",
            collection_count=13, published_neo_sumerian_count=10, bdtns_url=BDTNS + "009179",
        ),
        issues=[
            dict(kind="acquisition_review", detail=(
                "The Society reports a 1931 gift by Walery Cyryl Amrogowicz. Stępień refers to "
                "Walerian Amrogowicz and a bequest in the mid-1930s. The date of the individual "
                "tablet's deposit in the museum is unspecified.")),
            dict(kind="provenience_review", detail=(
                "Stępień's preliminary study assigns the ten published texts to either Drehem or "
                "Umma. CDLI and BDTNS 009179 assign Girsu here. The table does not supply a "
                "number-by-number concordance, so no individual alternative place is assigned.")),
        ],
    )


def verify_cache(cache):
    for file, expected in HASHES.items():
        if hashlib.sha256((cache / file).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Check Polish evidence for {file}")
    src = json.loads((cache / "mnw-485467.json").read_bytes())["data"]
    row = warsaw()
    if (src["id"] != 485467 or src["noEvidence"] != row["object"]["museum_no"]
            or src["owner"]["name"] != MNW or src["dimensionText"] != row["details"]["raw_measurements"]
            or src["originPeriod"]["name"] != row["details"]["acquisition_date"]
            or src["purchaseMethod"]["name"] != "dar"
            or [n["number"] for n in src["extraNumPatterns"]] != ["42788"]):
        raise ValueError("Check Warsaw inventory")
    images = [src["image"]] + src["additionalImages"]
    if ([(i["position"], i["id"], i["filePath"]) for i in images] != [p[:3] for p in IMAGES]
            or not all(i["extension"] == "jpg" for i in images)):
        raise ValueError("Check Warsaw gallery")
    record = ET.parse(cache / "mnw-oai485467.xml")
    values = {e.text for e in record.iter()}
    if not {"Public domain", "199655 MNW", "https://cyfrowe.mnw.art.pl/pl/zbiory/485467"} <= values:
        raise ValueError("Check Warsaw OAI metadata")


def build(records, bdtns):
    expected = {128091: (217, "006714", 35269, "17 16"), 128102: (607, "009179", 35287, "99 09")}
    seen = []
    for row in records:
        pid = row["id"]
        if pid not in expected:
            continue
        collection, key, work, reference = expected[pid]
        seen.append(pid)
        if ({c["collection_id"] for c in row["collections"]} != {collection}
                or [x["external_resource_key"] for x in row["external_resources"]
                    if x["external_resource"]["abbrev"] == "BDTNS"] != [key]
                or [(p["publication_id"], p.get("exact_reference")) for p in row["publications"]
                    if p["publication_type"] == "primary" and p["entity_id"] == pid] != [(work, reference)]):
            raise ValueError(f"Check Polish collection or work for {p_number(pid)}")
    if sorted(seen) != sorted(expected):
        raise ValueError("Missing or repeated Polish CDLI record")
    seen = []
    for row in bdtns:
        if row["source_id"] in ("P128091", "P128102"):
            pid = int(row["source_id"][1:])
            if (row["status"] != "confirmed" or row["url"] != BDTNS + expected[pid][1]
                    or (pid == 128091 and row["object"].get("museum_no") != "MNW 042788 = 199655")):
                raise ValueError("Check Polish BDTNS attribution")
            seen.append(pid)
    if sorted(seen) != sorted(expected):
        raise ValueError("Missing or repeated Polish BDTNS record")
    return warsaw(), torun()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--bdtns", type=Path, default=ROOT / "evidence/bdtns.jsonl.gz")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "evidence")
    parser.add_argument("--verify-cache", type=Path)
    args = parser.parse_args()
    if args.verify_cache:
        verify_cache(args.verify_cache)
    for row in build(read(args.cdli), read(args.bdtns)):
        name = row["source"]
        print(write(args.output_dir / f"{name}.jsonl.gz", [row]), name)


if __name__ == "__main__":
    main()
