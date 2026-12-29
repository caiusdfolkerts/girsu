"""French collection and edition history, kept separate from object-level assertions."""
from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

from ..common import ROOT, compact, p_number, read, write

ECHO = "https://echo.mpiwg-berlin.mpg.de/content/cdli.html"
ICP = "https://echo.mpiwg-berlin.mpg.de/content/cdli/icp.html"
EPHE = "https://archeo.ens.fr/humanite-numerique/numerisation-des-tablettes-cuneiformes-de-l-ephe/"
EPHE_LIST = "https://www.ephe.psl.eu/sites/default/files/2023-02/Catalogue_HEO_2023.pdf#page=3"
EPHE_REPORT = "https://archeo.ens.fr/wp-content/uploads/2026/09/hceres2023-2024_activites_poleHN.pdf#page=7"
DIGIBARCHI = "https://sepoa.fr/wp/wp-content/uploads/2017/04/NABU-2017-2-DEF.pdf#page=23"
EPHE_HISTORY = ("https://www.academia.edu/164688968/R%C3%A9flexions_sur_le_prisme_Ninive_B_d_"
                "Assarhaddon_et_l_exemplaire_HE_323")
FELS = "https://www.icp.fr/a-propos-de-licp/actualites/a-la-decouverte-des-tresors-de-licp"
MOLINA = (
    "https://www.academia.edu/10126771/_The_Corpus_of_Neo_Sumerian_Tablets_an_Overview_en_S_Garfinkle_"
    "J_C_Johnoson_eds_The_Growth_of_an_Early_State_in_Mesopotamia_Studies_in_Ur_III_Administration_"
    "Biblioteca_del_Pr%C3%B3ximo_Oriente_Antiguo_5_Madrid_2008_pp_19_53"
)
AAS_REVIEW = "https://www.persee.fr/doc/syria_0039-7946_1972_num_49_3_8535_t1_0451_0000_1"
ANNUAIRE = "https://www.persee.fr/doc/ephe_0000-0001_1978_num_1_1_6515"
ROUEN = (
    "https://www.cambridge.org/core/journals/iraq/article/abs/tablettes-de-la-collection-de-michel-"
    "de-genouillac/0F5F5E9DD62450665D89B7A7023897A0"
)
DATE = "2026-12-26"
TOTALS = {71: 83, 1062: 34, 820: 11, 761: 12, 1394: 1, 808: 3, 334: 1, 247: 5, 788: 6}
ANNUAIRE_IDS = {"P200992": 53212, "P200993": 53213, "P200994": 53214}
CCFR = "https://ccfr.bnf.fr/portailccfr/ark:/16871/006FRFONDS-"
LIBRARIES = {
    247: ("786466101-4216", "Bibliothèque municipale de Versailles", "2022-04-04",
          1962, 22, 20, 23, {"BV 13": "148", "BV 14": "149", "BV 15": "150", "BV 16": "151", "BV 17": "152"}),
    788: ("173006102-4777", "Médiathèque Michel-Crépeau, La Rochelle", "2023-06-19",
          1957, 15, 14, 22, {"LR 04": "161", "LR 05": "162", "LR 06": "163", "LR 07": "164",
                             "LR 08b": "166", "LR 09": "167"}),
}


def overview(reference):
    return dict(authors="Manuel Molina", year="2008", title="The Corpus of Neo-Sumerian Tablets: An Overview",
                designation="BPOA 5", reference=reference, url=MOLINA, type="collection_history")


def municipal_library(item, cid, pubs):
    ark, name, revision, year, total, surveyed, page, entries = LIBRARIES[cid]
    museum_no = item["museum_no"]
    if (museum_no not in entries or pubs.get(23176) != entries[museum_no]
            or item["designation"] != "MVN 10, " + entries[museum_no]):
        raise ValueError(f"Check MVN 10 municipal collection {item['id']}")
    row = context(item, cid, CCFR + ark,
                  "CDLI library, inventory prefix and MVN 10 reference. The CCFr notice describes the collection.",
                  f"{name}, Catalogue collectif de France, Bibliothèque nationale de France")
    row["details"].update(
        collection=name, notice_revised=revision, cdli_museum_no=museum_no, cdli_locator=item["designation"],
        collection_history=dict(prior_collection="François-Maurice Allotte de la Fuÿe",
                                event="family gift", year=year, item_count=total),
        historical_ur_iii_count=surveyed, count_year=2008, count_reference=f"Molina p. {page}",
        related_collection_url=CCFR + LIBRARIES[788 if cid == 247 else 247][0],
        activity="CDLI digitization reported for the collection.",
        limit=("Counts have different scopes. The CCFr notice has no item numbers. "
               "No individual transfer, image, publication or date follows from the notice."),
    )
    row["publications"] = [overview(f"p. {page}, France")]
    if cid == 247:
        row["details"].update(named_donor="Mme de Chalain", notice_ur_iii_count=20,
                              notice_bibliography="Grégoire, MVN 10 (1981)")
    else:
        row["issues"] = [dict(
            kind="collection_notice_difference",
            detail=("The La Rochelle CCFr notice gives 2340–2200 BCE in its date field and the dynasty "
                    "of Ur in its gift history. The history attributes the 1957 donation to the family."),
        )]
    return row


def context(item, collection, url, basis, credit, scope="collection"):
    return dict(
        source_id=p_number(item["id"]), source="paris_collections", url=url, status="asserted",
        basis=basis, details=dict(
            scope=scope, checked=DATE, attribution=credit, cdli_collection_id=collection,
            rights="Links and historical facts only. See each source for reproduction terms.",
        ),
    )


def institute(item, pubs):
    # Molina distinguishes physically catalogued holdings from an inferred
    # remainder. A collection number in CDLI does not imply an individual scan.
    row = context(item, 71, ECHO, "CDLI collection 71. Archive history of the digitization project.",
                  "ECHO, Max Planck Institute for the History of Science, with CDLI and the Institut Catholique de Paris")
    row["details"].update(
        collection="Institut Catholique de Paris", archive=True, agreement_date="2002-05-22",
        campaign="2002-06", staff=["Bertrand Lafont (CNRS)", "Jacob Dahl (CDLI, UCLA)", "ICP staff"],
        activity="Collection scanning, followed by cataloguing and transliteration checks.",
        image_rights="ECHO credits the Institut Catholique de Paris for image copyright.",
        image_rights_url=ICP, permanent_id="MPIWG:4YWQU4UE",
        institutional_notice=dict(url=FELS, collection="Bibliothèque de Fels", date="2021",
                                  total_cuneiform_tablets="approximately 800"),
        limit="No individual scan, photographer, transfer or present location follows from the campaign.",
    )
    row["publications"] = [overview("p. 23 n. 9")]
    if 34975 in pubs or 175916 in pubs:
        row["details"]["historical_group"] = (
            "Molina counted Jean’s remaining Ur III group at the Institut after allowing for "
            "Kenrick-Glennon and a Paris private collection. Some attributions were inferred."
        )
        row["details"]["cdli_locator"] = compact(dict(ra19=pubs.get(34975), sa=pubs.get(175916)))
        if item["museum_no"] == "ICP —":
            row["details"]["limit"] = (
                "CDLI gives no ICP inventory number. Collection history alone cannot verify physical custody "
                "or digitization of this tablet."
            )
    return row


def college(item, pubs):
    row = context(item, 1062, MOLINA, "CDLI collection 1062. Molina lists the Collège de France in 2008.",
                  "Manuel Molina, BPOA 5 (2008), p. 23")
    row["details"].update(
        collection="Collège de France, Paris", historical_ur_iii_count=150, count_year=2008,
        limit="The total covers the collection as surveyed, beyond the present Girsu corpus.",
    )
    row["publications"] = [overview("p. 23, France")]
    if 56942 in pubs:
        if item["designation"] != "AAS " + pubs[56942]:
            raise ValueError(f"Check AAS designation for {item['id']}")
        row["details"].update(
            reviewed_work="cdli:56942", cdli_locator=item["designation"],
            historical_department="Cabinet d’Assyriologie du Collège de France",
            historical_department_basis="Lambert names this cabinet among the sources of Grégoire’s 210 texts.",
        )
        row["publications"].append(dict(
            type="review", authors="Maurice Lambert", year="1972", designation="Syria 49/3–4",
            reference="pp. 451–452 (collection p. 451)", url=AAS_REVIEW,
            title="Jean-Pierre Grégoire, Archives Administratives sumériennes.",
        ))
    return row


def hautes_etudes(item, pubs, authority):
    if 131988 not in pubs or item["museum_no"] != "HE " + pubs[131988]:
        raise ValueError(f"Check HE number for {item['id']}")
    row = context(item, 820, EPHE, "CDLI collection 820 and HE number consistent with the DoCu locator.",
                  "Archéologie et Philologie d’Orient et d’Occident (AOROC), programme Manent, IRIS Scripta")
    volume, = [p["publication"] for p in item["publications"] if p["publication_id"] == 131988]
    if (volume["year"] != "1982" or volume["number"] != "18" or volume["series"] != "Hautes Études Orientales"
            or item["designation"] != "DoCu " + pubs[131988]):
        raise ValueError(f"Check catalogue volume at {item['id']}")
    row["details"].update(
        collection="École Pratique des Hautes Études, Paris",
        programme="Manent (IRIS Scripta)", project="Numérisation des tablettes cunéiformes de l’EPHE",
        activity="3D digitization for conservation and study.",
        team={"AOROC": ["Jean-Baptiste Houal", "Thierry Lejars", "Mattéo Tanghe", "Linda Papi", "Benjamin Houal"],
              "EPHE": ["Michael Guichard"]},
        project_collection_size="630 tablets or envelopes", limit="Individual 3D model availability unverified.",
        project_report=dict(url=EPHE_REPORT, reference="p. 111", project_start="2019",
                            scope="630 tablets or envelopes and about ten inscribed bricks"),
        collection_history=dict(first_catalogue="Vincent Scheil, 1932",
                                recataloguing="Jean-Marie Durand, from 1976",
                                reported_entries=628, reported_in_school_at_publication=486,
                                reference="A. Caron, MAGUR 2026, no. 5, p. 36 and n. 2",
                                url=EPHE_HISTORY),
        photographic_project=dict(name="Digibarchi", reported="2017", lead="Dominique Charpin",
                                  photographers=["Michael Guichard", "Manon Ramez"],
                                  aim="Photographic coverage of the collection",
                                  url=DIGIBARCHI, reference="N.A.B.U. 2017/41, p. 75"),
        catalogue_record=dict(cdli_key="cdli:131988", cdli_locator=item["designation"],
                              bdtns_key=authority["key"], bdtns_url=authority["url"],
                              ephe_url=EPHE_LIST, ephe_reference="Hautes Études Orientales 18, p. 3",
                              ephe_year="1981", cdli_year="1982", bdtns_year="1982",
                              preface="Michel Fleury"),
    )
    row["issues"] = [dict(kind="publication_year_difference", url=EPHE_LIST,
                          detail="The EPHE publication list gives 1981 for volume 18. CDLI, BDTNS "
                                 "and the historical study give 1982. The collection counts have "
                                 "different scopes. The projects supply no individual model or image here.")]
    return row


def genouillac(item, cid, pubs):
    if 12330 in pubs:
        if item["museum_no"] not in ("HG 01", "HG 02", "HG 09") or not pubs[12330].endswith(item["museum_no"]):
            raise ValueError(f"Check HG locator for {item['id']}")
        row = context(item, cid, MOLINA, "CDLI’s HG label falls in the eleven items explicitly named by Molina.",
                      "Manuel Molina, BPOA 5 (2008), p. 23 n. 10", scope="group")
        row["details"].update(
            historical_collection="Henri de Genouillac", cited_group="Babyloniaca 8, HG 1–11",
            cdli_locator=pubs[12330], reported_location="Musée des Antiquités, Rouen (2008)",
        )
        row["publications"] = [overview("p. 23 n. 10")]
        return row

    if 226199 not in pubs:
        raise ValueError(f"Unreviewed de Genouillac publication on {item['id']}")
    row = context(item, cid, ROUEN, "CDLI edition number falls in the group published in Iraq 79.",
                  "Camille Lecompte and Christine Pariselle, Iraq 79 (2017), abstract", scope="group")
    row["details"].update(
        historical_collection="Michel de Genouillac", cdli_locator=pubs[226199],
        collection_history=("On Henri de Genouillac’s death most of his collection went to Rouen. "
                            "His nephew Michel retained a smaller group."),
        group_size="The abstract reports 20 Ur III tablets in Michel’s group, including 10 from Girsu.",
        limit="The abstract describes the historical group. It supplies no present-day item inventory.",
    )
    row["publications"] = [dict(
        key="cdli:226199", type="collection_history", authors="Camille Lecompte and Christine Pariselle",
        title="Tablettes de la collection de Michel de Genouillac", year="2017", designation="Iraq 79",
        reference="pp. 105–127 (abstract)", url=ROUEN, doi="10.1017/irq.2017.8",
    )]
    return row


def aynard(item, pubs, bdtns):
    pid = p_number(item["id"])
    if ANNUAIRE_IDS[pid] not in pubs or item["museum_no"] != "Aynard —":
        raise ValueError(f"Check Aynard citation for {pid}")
    row = context(item, 808, ANNUAIRE, "CDLI item citation and BDTNS title match Durand’s Annuaire contribution.",
                  "Persée, Annuaire de l’École pratique des hautes études, 4e section", scope="edition")
    row["details"].update(cdli_locator=item["designation"], cdli_publication=f"cdli:{ANNUAIRE_IDS[pid]}",
                          bdtns_url=bdtns["url"], limit="Article-level bibliographic record only.")
    row["publications"] = [dict(key=bdtns["key"], type="edition", designation="Annuaire EPHE 1978–1979",
                                title="Sumérien", authors="Jean-Marie Durand", year="1982",
                                reference="pp. 144–155", url=ANNUAIRE)]
    row["issues"] = [dict(kind="publication_year_difference",
                          detail="Persée gives 1982. The BDTNS bibliography gives 1981 for the 1978–1979 volume.")]
    return row


def disputed_reference(rows, items, oracc):
    # Neither the publication number nor the connection between Jean and the
    # Souvay collection establishes a shared object. Retain the full strings.
    pair = {
        "P218035": ("Souvay 20", "no. 072; p. 29, 31, 33", "00.00.06.00", "165602"),
        "P275228": ("ICP 1267", "072", "Šū-Suen.01.05.23", "170551"),
    }
    checked = {}
    for pid, (inventory, ref, date, external) in pair.items():
        item = items[pid]
        if (item["museum_no"] != inventory or item["dates_referenced"] != date
                or not any(p["publication_id"] == 34975 and p.get("exact_reference") == ref
                           for p in item["publications"])
                or not any(r["external_resource_id"] == 1 and r["external_resource_key"] == external
                           for r in item["external_resources"])
                or oracc[pid]["object"]["museum_no"] != inventory):
            raise ValueError(f"Check competing RA 19 citation for {pid}")
        checked[pid] = dict(cdli_museum_no=inventory, cdli_reference=ref, cdli_date=date,
                            cdli_bdtns_key=external, oracc_url=oracc[pid]["url"])
    for pid, other in [("P218035", "P275228"), ("P275228", "P218035")]:
        row = rows[pid]
        row["details"]["competing_ra19_references"] = checked
        row["relations"] = [dict(kind="competing_publication_number", target=other, status="candidate",
                                 evidence="CDLI 34975 includes 072 on both citations.", identity_merge=False)]
        row["issues"] = [dict(
            kind="overlapping_publication_locator",
            detail="RA 19 no. 72 occurs under Souvay 20 and ICP 1267, with different dates and BDTNS keys.",
        )]


def build(cdli, oracc, bdtns):
    authorities = {r["key"]: r for r in read(bdtns) if r["key"] in ("bdtns:B000701", "bdtns:B000585")}
    authority = authorities["bdtns:B000701"]
    docu = authorities["bdtns:B000585"]
    if not all(t in docu["citation"] for t in ("Durand", "Documents cunéiformes", "Tome I", "1982")):
        raise ValueError("Check BDTNS B000585")
    if not all(t in authority["citation"] for t in ("Durand", "Sumérien", "1978-79", "1981", "144-155")):
        raise ValueError("Check BDTNS B000701")
    rows, counts, pair = {}, Counter(), {}
    for item in read(cdli):
        pid = p_number(item["id"])
        collections = {c["collection_id"] for c in item["collections"]} & TOTALS.keys()
        if not collections:
            continue
        cid, = collections
        if (cid == 808 and pid not in ANNUAIRE_IDS) or (cid == 334 and pid != "P218035"):
            continue
        if pid in rows:
            raise ValueError(f"Duplicate CDLI source {pid}")
        pubs = {p["publication_id"]: p.get("exact_reference") for p in item["publications"]}
        if cid == 71:
            row = institute(item, pubs)
        elif cid == 1062:
            row = college(item, pubs)
        elif cid == 820:
            row = hautes_etudes(item, pubs, docu)
        elif cid in (761, 1394):
            row = genouillac(item, cid, pubs)
        elif cid == 808:
            row = aynard(item, pubs, authority)
        elif cid in LIBRARIES:
            row = municipal_library(item, cid, pubs)
        else:
            row = context(item, cid, "https://oracc.museum.upenn.edu/epsd2/catalogue/P218035",
                          "ORACC and CDLI agree on Souvay 20. The RA 19 number in CDLI needs review.",
                          "CDLI catalogue and ORACC catalogue export", scope="edition")
            row["details"]["limit"] = "The ORACC museum label does not resolve the shared RA 19 number."
        if pid in ("P218035", "P275228"):
            pair[pid] = item
        counts[cid] += 1
        rows[pid] = row
    if counts != TOTALS:
        raise ValueError(f"Changed collection coverage {counts}")
    disputed_reference(rows, pair, {r["source_id"]: r for r in read(oracc) if r["source_id"] in pair})
    for pid in sorted(rows):
        yield rows[pid]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--oracc", type=Path, default=ROOT / "evidence/oracc.jsonl.gz")
    parser.add_argument("--bdtns", type=Path, default=ROOT / "evidence/bdtns_works.jsonl.gz")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/paris_collections.jsonl.gz")
    args = parser.parse_args()
    print(write(args.output, build(args.cdli, args.oracc, args.bdtns)), "contextual references")
