"""Published concordances for French collections. Checked by hand against named pages."""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote

from ..common import ROOT, compact, p_number, read, write

CHECKED = "2026-12-26"
IA = "https://archive.org/"
SEPOA = "https://sepoa.fr/wp/wp-content/uploads/"
SEPOA_RIGHTS = "Link only. Authors retain rights. See https://sepoa.fr/nabu/"
IA_RIGHTS = "Link only. Check the source volume and holding library for reproduction terms."
BNF_URL = (
    "https://www.academia.edu/8112953/2014_Fourteen_Ur_III_texts_belonging_to_the_"
    "Biblioth%C3%A8que_de_l_Arsenal_and_the_D%C3%A9partement_des_Monnaies_m%C3%A9dailles_et_"
    "antiques_Akkadica_135_2014_73_106"
)


@dataclass(frozen=True)
class Edition:
    key: str
    designation: str
    title: str
    author: str
    year: int
    host: str
    url: str
    pdf: str = ""
    digest: str = ""
    rights: str = IA_RIGHTS

    def page(self, number):
        return self.pdf + "#page=" + str(number) if number else self.url

    def entry(self, pid, basis, locator, first_page=None, kind="edition", status="confirmed"):
        url = self.page(first_page)
        publication = compact(dict(
            key=self.key, type=kind, designation=self.designation, title=self.title,
            authors=self.author, year=str(self.year), reference=locator, url=url,
        ))
        details = compact(dict(source=self.host, source_url=self.url, checked=CHECKED,
                               pdf_sha256=self.digest, rights=self.rights))
        return dict(source_id=pid, source="paris_publications", url=url, status=status,
                    basis=basis, publications=[publication], details=details)

    def resource(self, kind, page, locator, scope, credit=None, language=None):
        return compact(dict(kind=kind, url=self.page(page), reference=locator, scope=scope,
                            credit=credit or f"{self.author} ({self.year}), {self.host}",
                            rights=self.rights, language=language))


def volume(key, name, title, author, year, scan, digest, library="", filename=None):
    host = library + " via Internet Archive" if library else "Internet Archive"
    return Edition(f"cdli:{key}", name, title, author, year, host, IA + "details/" + scan,
                   IA + "download/" + scan + "/" + quote(filename or scan + ".pdf"), digest)


def note(key, name, title, author, year, path, digest):
    url = SEPOA + path
    return Edition(key, name, title, author, year, "SÉPOA", url, url, digest, SEPOA_RIGHTS)


HAV = volume(
    16770, "Hilprecht Anniversary Volume", "Tablettes d’Ur", "Henri de Genouillac", 1909,
    "hilprechtanniver00leip", "b72b42d83deb406f7ca0900f4e1e3fd5ce560ba6dac92e2e05eff9cb57e7ec66",
    "University of California Libraries (sponsor MSN)",
)
RT = volume(
    52976, "RT 31", "Textes divers babyloniens", "Paul Toscanne", 1909,
    "recueildetravaux31masp", "102e290c9b3620b895092107abb2992adf87fa61c2668c00b82a318256cf7afe",
    "Harold B. Lee Library (sponsor Brigham Young University)",
)
SA = volume(
    175916, "ŠA", "Šumer et Akkad. Contribution à l’histoire de la civilisation dans la Basse-Mésopotamie",
    "Charles-François Jean", 1923,
    "sumer-et-akkad-contribution-a-lhistoire-de-la-civilisation-dans-la-basse-mesopotamie",
    "d1daabdda6f9b6af8920abd3be53214ff1f427fdebf1d2ba23bdbd47c92be83e",
    filename="Šumer et Akkad ; contribution à l'histoire de la civilisation dans la Basse-Mésopotamie.pdf",
)
TRU = volume(
    41709, "TRU", "Le temps des rois d’Ur", "Léon Legrain", 1912,
    "letempsdesroisdu00legr", "ce11f841d9187ee353253bc6abd7d6224e8bad43ae382946916f039c6bc89d93",
    "University of California Libraries (sponsor University of Ottawa)",
)
LYON = note(
    "cdli:226242", "N.A.B.U. 2017/4 no. 92", "Une tablette d’Ur III au musée des Confluences de Lyon",
    "Sophia Witzig", 2017, "2018/01/NABU-_2017-4_DEF.pdf",
    "664245f4013e2c5bc1922bf1bbec7faacaeecea90f55be60c0aa61230c2e2a86",
)
BLOIS = note(
    "", "N.A.B.U. 2012/2 no. 36",
    "Quelques objets du Proche-Orient ancien au Musée des Beaux-Arts du Château de Blois",
    "Brigitte Lion", 2012, "2023/04/NABU-2012-2.pdf",
    "4bfec86b1021b394c6bb5a6cfd4830ca86607b2486a47d1d12341281a4c9521e",
)
RELIEF = note(
    "cdli:1749471", "N.A.B.U. 2018/1 no. 6", "AO 58: Ein Relief Šulgis, nicht Gudeas",
    "Manfred Krebernik", 2018, "2023/04/NABU-2018-1.pdf",
    "119105e829c6b7ed0db4d70b7e2dfbf6a94462eba213ed63dc2a62418bcbef99",
)
SOLESMES = note(
    "", "N.A.B.U. 1990/1 no. 19", "Tablettes de l’Abbaye de Solesmes",
    "Bertrand Lafont", 1990, "2023/04/NABU-1990-1.pdf",
    "73f5ab66db6682c13a1265e8088dcf00ba9a69074787b3f95d768aadd16c0cea",
)
IRRIGATION = note(
    "cdli:1649311", "N.A.B.U. 2015/3 no. 61", "A Group of Girsu/Lagaš Texts Dealing with Irrigation",
    "Piotr Steinkeller", 2015, "2023/04/NABU-2015-3.pdf",
    "9a49fde64a80b7773eb626a716523ef834baba27c816cbca76a3ba3be4ccee82",
)
BALA = note(
    "", "N.A.B.U. 2012/2 no. 27", "A Remark on the bala Payment of Barley by the Province of Lagaš-Girsu",
    "Francesco Pomponio", 2012, "2023/04/NABU-2012-2.pdf",
    "4bfec86b1021b394c6bb5a6cfd4830ca86607b2486a47d1d12341281a4c9521e",
)
BNF = Edition(
    "cdli:216156", "Akkadica 135/1",
    "Fourteen Ur III texts belonging to the Bibliothèque de l’Arsenal and the Département des Monnaies, médailles et antiques",
    "Zoltán Niederreiter", 2014, "Centre Assyriologique Georges Dossin", BNF_URL,
    rights="Link only. © Centre Assyriologique Georges Dossin. See the offprint for restrictions.",
)
ARTCURIAL = Edition(
    "artcurial:2365/18-a", "Artcurial 2365", "Arts d’Orient et de l’Islam – Quatre collections privées",
    "Artcurial", 2014, "Artcurial, Paris", "https://www.artcurial.com/en/sales/2365/lots/18-a",
    rights="Link only. Consult Artcurial for reproduction terms. No images reproduced.",
)


def check(items, pid, collection, inventory, publication=None, ref=None, seal=None):
    """Re-review changed source rows. Never match by page, integer or seal alone."""
    item = items[pid]
    if ({c["collection_id"] for c in item["collections"]} != {collection}
            or item["museum_no"] != inventory):
        raise ValueError(f"{pid} collection or museum number changed")
    if publication and (publication, ref) not in {
        (p["publication_id"], p.get("exact_reference")) for p in item["publications"]
    }:
        raise ValueError(f"{pid} CDLI publication or locator changed")
    if seal and seal not in {s["seal_no"] for s in item["seals"]}:
        raise ValueError(f"{pid} CDLI seal concordance changed")
    return item


def cross_check(epsd, pid, museum_no=None, citation=None):
    record = epsd[pid]
    title = record["details"]["designation"]
    if museum_no and record["object"].get("museum_no") != museum_no:
        raise ValueError(f"{pid} ePSD2 museum number changed")
    if citation and citation not in title.split(" = "):
        raise ValueError(f"{pid} ePSD2 citation changed")
    return dict(url=record["url"], designation=title)


# CDLI locator, section, span, copy and measurement pages, dimensions in cm,
# and observations as of publication. No assumed thickness or axis order.
SCHLUMBERGER = {
    "P109333": ("138 1", "I", "137–138", 137, 137, "5.50 × 7.75 cm", "Fired fragment. Beginning and end lost."),
    "P109335": ("140 2", "II", "138–139", 138, 138, "4.65 × 6.80 cm", "Fired. Obverse poorly preserved."),
    "P109334": ("139 3", "III", "139", 139, 139,
                "Height 5.30 cm, widths 3.80 and 4.60 cm", "Part of the envelope still adheres to the tablet."),
    "P109336": ("140 4", "IV", "139–140", 140, 139, "3.25 × 6.50 cm", "Unfired."),
    "P109337": ("140 5", "V", "140–141", 140, 141, "4 × 5.25 cm", "Unfired."),
    "P109338": ("141 6", "VI", "141", 141, 141, "3 × 4 cm", "Fired."),
}


def schlumberger(items, epsd):
    for pid, (ref, section, span, copy, dimensions, size, state) in SCHLUMBERGER.items():
        collection, inv = ((1109, "AMS 11.987.0144 & AMS 11.987.0145") if section == "III"
                           else (1297, "Schlumberger —"))
        check(items, pid, collection, inv, 16770, ref)
        number = ref.split()[1]
        epsd_check = cross_check(epsd, pid, citation=f"Studies Hilprecht, p. {copy} no. {number}")
        row = HAV.entry(pid, "Numbered edition in CDLI and ePSD2. Roman numeral checked in the scan.",
                        f"{section}, pp. {span}", copy + 44)
        row["object"] = dict(dimensions=size, preservation=state)
        row["details"].update(
            historical_collection="G. Schlumberger (1909)", collection_url=HAV.page(181),
            reader_url=f"{HAV.url}/page/n{copy + 43}/mode/1up",
            dimensions_reference=f"p. {dimensions}", dimensions_url=HAV.page(dimensions + 44),
            cdli_reference=ref, cross_check=epsd_check,
        )
        row["resources"] = [HAV.resource("hand_copy", copy + 44, f"p. {copy}, {section}",
                                         "tablet and envelope" if section == "III" else "tablet")]
        if int(ref.split()[0]) != copy:
            row["issues"] = [dict(kind="publication_locator_difference",
                                  detail=f"CDLI gives {ref}. The hand copy of {section} is on p. {copy}.")]
        yield row


# The letter, position and seal owner disambiguate overlapping references.
# The S numbers belong to CDLI and do not occur in the 1909 article.
SEALS = {
    "P108826": ("129", "M", "129", "S005223", "Ur-Ninmar, son of Lugal-ušumgal", 129, "lower", 129),
    "P500139": ("130-131", "N", "129–130", "S003129", "Lu-an-na-ru, son of Ur-Bau", 130, "upper", 130),
    "P200647": ("130-131", "O", "130–131", "S002888", "Lu-gid-da, son of Na-mu", 130, "lower", 131),
    "P200648": ("131-132", "Q–R", "131–132", "S004626", "Ur-Nigin-gar", 131, "lower", 131),
}


def toscanne(items):
    for pid, (ref, section, span, seal, owner, drawing, position, reading) in SEALS.items():
        check(items, pid, 647, "AO 02469" if section == "M" else "AO —", 52976, ref, seal)
        locator = f"{section}, pp. {span}" if "–" in span else f"{section}, p. {span}"
        row = RT.entry(pid, "CDLI RT 31 citation and seal legend agree with the illustrated section.",
                       locator, drawing + 28)
        row["details"].update(cdli_reference=ref, cdli_seal_no=seal, published_section=section,
                              seal_owner_as_read_by_toscanne=owner)
        ref_seal = f"{section}, p. {reading}"
        row["resources"] = [
            RT.resource("drawing", drawing + 28, f"{section}, p. {drawing} ({position})", "seal impression"),
            RT.resource("hand_copy", reading + 28, ref_seal, "seal legend"),
            RT.resource("transliteration", reading + 28, ref_seal, "seal legend"),
            RT.resource("translation", reading + 28, ref_seal, "seal legend", language="fr"),
        ]
        if section in ("N", "O"):
            other = "P200647" if section == "N" else "P500139"
            detail = "CDLI gives pp. 130–131 for both. The upper and lower drawings on p. 130 show different seals."
            row["issues"] = [dict(kind="overlapping_publication_locator", detail=detail)]
            row["relations"] = [dict(kind="distinct_publication_sections", target=other,
                                     evidence="Toscanne 1909, N and O, pp. 129–131.", identity_merge=False)]
        if section == "N":
            row["issues"].append(dict(
                kind="unverified_inventory",
                detail="Toscanne gives no AO number for N. CDLI mentions AO 04623 as a possibility.",
            ))
        yield row


ICP = {
    "P128704": ("140", "CXXV", 218, 125),
    "P128646": ("141", "LXVII", 191, 67),
}


def institut(items, epsd):
    for pid, (number, plate, page, arabic) in ICP.items():
        item = check(items, pid, 71, "ICP —", 175916, number)
        check_ref = cross_check(epsd, pid, citation=f"ŠA {number} (pl. {arabic})")
        row = SA.entry(pid, "Numbered item in CDLI, plate in ePSD2 and number on Jean’s hand copy.",
                       f"no. {number}, pp. 70, 122, pl. {plate}", page)
        row["details"].update(
            historical_collection="Charles-François Jean (1923)",
            group_acquisition="Jean reports purchases in Paris in 1914 and 1918 for the collection.",
            preface_url=SA.page(5), index_url=SA.page(74), cross_check=check_ref,
        )
        row["resources"] = [
            SA.resource("hand_copy", page, f"pl. {plate}, no. {number}", "tablet"),
            SA.resource("translation", 126, f"p. 122, no. {number}", "tablet", language="fr"),
        ]
        row["issues"] = [dict(
            kind="historical_group_provenience",
            detail="Jean’s preface (p. I) groups the early texts under Drehem and Umma. CDLI gives Girsu.",
        )]
        if number == "140":
            if item.get("dates_referenced") != "Amar-Suen.06.11d.00 (intercalated)":
                raise ValueError("ŠA 140 date changed")
            row["issues"].append(dict(kind="date_reading_difference",
                                      detail="Jean gives month 1 on p. 122. CDLI gives intercalary 11d."))
        yield row

    pid = "P134907"
    check(items, pid, 71, "ICP 0143", 41709, "143")
    row = TRU.entry(pid, "TRU 143 in CDLI and ePSD2. Legrain’s entry gives a scribe’s seal and Ibbi-Suen year 1.",
                    "p. 63, no. 143", 75, kind="catalogue")
    row["details"].update(
        cross_check=cross_check(epsd, pid, "ICP 143", "TRU 143"), preface_url=TRU.page(13),
        group_acquisition="Legrain describes 390 tablets acquired in 1911 (p. 1).",
        seal_owner_as_read_by_legrain="Dù(g)-ga, scribe",
    )
    row["issues"] = [dict(kind="historical_group_provenience",
                          detail="Legrain associates the collection with Drehem (p. 1). CDLI gives Girsu for TRU 143.")]
    yield row


COMPARISONS = {
    "P116496": ("BM 013001", "234"),
    "P116518": ("BM 017835", "256"),
    "P116519": ("BM 013557", "257"),
}


def nabu(items, epsd):
    pid = "P507933"
    check(items, pid, 1361, "D979-3-0648", 226242, seal="S003544")
    row = LYON.entry(pid, "Note number and museum inventory. CDLI pads the final component with a zero.",
                     "pp. 165–166", 7)
    row["details"].update(
        cross_check=cross_check(epsd, pid, "MCL D979-3-648"),
        acquisition_reference="p. 165", date_as_published="Šulgi 47",
        seal_impressions="Both faces and one edge of the envelope.",
    )
    row["object"] = dict(
        museum_no="D979-3-648", collection="Musée des Confluences, Lyon", provenience="Girsu",
        dimensions={"tablet": "3.5 × 3 × 1 cm", "envelope": "4 × 4 × 1.5 cm"},
        preservation="Envelope accidentally broken, almost complete and partly attached.",
        acquisition=("Collected by the Carmes de Bagdad in the late 19th or early 20th century. "
                     "The Œuvres pontificales missionnaires de Lyon deposited the collection "
                     "at the muséum de Lyon in 1979."),
    )
    row["resources"] = [
        LYON.resource("transliteration", 7, "p. 165", "tablet and envelope"),
        LYON.resource("translation", 7, "p. 165", "tablet and envelope", language="fr"),
    ]
    row["details"]["compared_grain_receipts"] = list(COMPARISONS)
    yield row

    for pid, (museum, number) in COMPARISONS.items():
        check(items, pid, 868, museum, 23579, number)
        row = LYON.entry(pid, "Witzig explicitly cites the MVN 12 item. CDLI and ePSD2 agree on the edition.",
                         f"p. 165 (MVN 12 {number})", 7, kind="comparison")
        row["details"].update(
            cross_check=cross_check(epsd, pid, citation=f"MVN 12 {number}"),
            comparison="Witzig compares the occurrence of Ur-Tur in grain receipts of Šulgi 47.",
        )
        row["relations"] = [dict(kind="scholarly_comparison", target="P507933",
                                 evidence="Witzig (2017), p. 165, Ur-Tur.", identity_merge=False)]
        yield row

    fragment, account = "P235286", "P500226"
    check(items, fragment, 1185, "KM 85.10.05", seal="S003544")
    check(items, account, 284, "GMII 0297", 220595, "42")
    for pid, other, relation, key in [
        (fragment, account, "possibly_recapped_in", "P235286"),
        (account, fragment, "possibly_recaps", "CTPSM 1 042"),
    ]:
        if not items[pid]["dates_referenced"].startswith("Šulgi.47.02.00"):
            raise ValueError(f"{pid} date changed")
        row = LYON.entry(pid, f"Witzig names {key} on p. 166. The date agrees with CDLI.",
                         f"p. 166 ({key})", 8, kind="discussion")
        row["relations"] = [dict(
            kind=relation, target=other, status="candidate", identity_merge=False,
            evidence=("Witzig (2017), p. 166, suggests that CTPSM 1 042 summarizes information "
                      "no longer visible on the envelope fragment P235286."),
        )]
        yield row

    pid = "P139509"
    check(items, pid, 628, "Blois 73-7-68", 46481)
    row = BLOIS.entry(pid, "Lion gives P139509 and the Blois inventory. CDLI uses hyphens.",
                      "p. 47, no. 73.7.68", 17, kind="catalogue")
    row["object"] = dict(
        museum_no="73.7.68", collection="Musée des Beaux-Arts du Château de Blois",
        acquisition="André Frank bequest, 1973.",
    )
    row["details"].update(date_as_published="Šu-Sîn 3", historical_cdli_credits={
        "reference": "Lion (2012), p. 47", "photo": "Christian Dugrenier",
        "transliteration": "Thomas E. Balke", "corrections": "B. Lafont",
        "scope": "As reported in 2012. Current CDLI asset identity unverified.",
    })
    yield row

    pid = "P234639"
    check(items, pid, 647, "AO 00058", 1749471)
    row = RELIEF.entry(pid, "Inventory AO 58 in the title and matching CDLI publication.",
                       "p. 9", 9, kind="collation")
    row["object"] = dict(museum_no="AO 58")
    row["details"].update(
        attribution="Krebernik reassigns the relief from Gudea to Šulgi.",
        cited_image="L’histoire commence en Mésopotamie, Louvre-Lens (2016), p. 111, no. 98",
    )
    row["resources"] = [
        RELIEF.resource("photo", 9, "p. 9", "inscribed relief",
                        credit="Photo in M. Krebernik (2018), SÉPOA. Photographer uncredited in the note."),
        RELIEF.resource("transliteration", 9, "p. 9", "inscription, earlier and revised readings"),
    ]
    yield row

    text = items["P432028"]
    if (text["composite_no"] != "Q001524" or not any(p["publication_id"] == 1749471 for p in text["publications"])
            or {w["artifact_id"] for w in text["witnesses"]} != {234639}):
        raise ValueError("Check Q001524 witness and publication")
    row = RELIEF.entry("P432028", "CDLI cites the note on Q001524 and lists the discussed AO 58 as its witness.",
                       "p. 9", 9, kind="collation")
    row["details"].update(scope="edition", witness=pid)
    yield row

    pid = "P128060"
    check(items, pid, 1058, "ASPS —", 35251, "015 12")
    row = SOLESMES.entry(pid, "The acquisition statement covers all twelve tablets of RA 80, pp. 9–18.",
                         "p. 14 (lot of 12)", 14, kind="collection_history", status="asserted")
    row["object"] = dict(acquisition="Dom Grégoire Poras bought the lot on the antiquities market for the abbey.")
    row["details"].update(scope="lot", cited_publication="cdli:35251",
                          cross_check=cross_check(epsd, pid, citation="RA 80, p. 15 no. 12"),
                          limit="The Jean Viau concordance on this page refers only to nos. 6 and 7.")
    yield row

    for pid, other, inv, pub, locator in [
        ("P108496", "P108614", "BM 012926", 15969, "pl. 08, BM 012926"),
        ("P108614", "P108496", "BM 012922", 16084, "pl. 18-19, BM 012922"),
    ]:
        item = check(items, pid, 868, inv, pub, locator)
        if item.get("dates_referenced") != "Amar-Suen.02.00.00":
            raise ValueError(f"{pid} catalogue date changed")
        row = BALA.entry(pid, "Museum number, CT plate and regnal year agree with CDLI.",
                         "p. 37", 7, kind="discussion")
        row["relations"] = [dict(
            kind="scholarly_comparison", target=other, identity_merge=False,
            evidence="Pomponio (2012), p. 37, compares one barley subtotal in the two accounts of Amar-Suen 2.",
        )]
        yield row


# Six distinct declarations. Preserve the differences between the named
# official, the sealing and the shared translation of the formula.
OATHS = {
    "P111179": ("Ist L 05395", "S005882", "ITT 3 5395", "Ba-ad-da-ri₂", "Gu-lum"),
    "P115922": ("BV 17", "S002957", "MVN 10 152", "Lu₂-Lagaš", "Ka₅a-mu"),
    "P133386": ("Ist L 04225", "S004677", "TCTI 2 4225", "Ur-šag₅-ga", "E₂-ne-bi"),
    "P111022": ("Ist L 04847", "S004664", "ITT 3 4847", "Ur-šag₅-ga", "Ur-gu-la"),
    "P110914": ("Ist L 02730", "S004376", "ITT 2 2730", "Ur-Ba-u₂", None),
    "P416105": ("Ist L 06005", "S004868", "Fs Owen 167 L.6005", "Ur-En-gal-DU.DU", "Ur-Ba-[u₂]"),
}


def irrigation(items, epsd):
    for position, (pid, (inventory, seal, label, official, father)) in enumerate(OATHS.items(), 1):
        check(items, pid, 247 if inventory == "BV 17" else 326, inventory, 1649311, seal=seal)
        number = inventory.replace("Ist L ", "L. ")
        row = IRRIGATION.entry(pid, "Explicit edition and item on p. 98. CDLI cites this note on the tablet.",
                               f"pp. 98–100, item ({position}), {label}", 10, kind="discussion")
        row["details"].update(
            cross_check=cross_check(epsd, pid, number), cdli_seal_no=seal,
            published_item=position, published_label=label,
            official=compact(dict(name=official, father=father)),
            group_date="Steinkeller dates the set to Amar-Suen or later on the evidence of ITT 3 5395.",
            shared_formula={
                "scope": "group", "members": list(OATHS), "identity_merge": False,
                "transliteration": dict(url=IRRIGATION.page(10), credit="Piotr Steinkeller", reference="p. 98"),
                "translations": dict(url=IRRIGATION.page(11), reference="p. 99",
                                     en=["Miguel Civil", "Piotr Steinkeller"], fr=["Bertrand Lafont"]),
            },
        )
        if pid == "P110914":
            row["details"]["sealing"] = dict(
                name="Ur-ba-gara₂", father="Utu-mu", source="p. 100 n. 1", url=IRRIGATION.page(12),
            )
        if pid == "P416105":
            row["issues"] = [dict(
                kind="printed_inventory_difference",
                detail="Steinkeller prints L.60005 within item 6. The opening list and p. 100 n. 2 give L.6005.",
            )]
        yield row


# Durand 1979, RA 73, pp. 27–29. Niederreiter 2014, p. 73 n. 2 gives
# fourteen references, of which ten correspond to records in this corpus.
DMMA = {
    "P127999": (27, 11, None),
    "P128002": (28, 13, "H.882"),
    "P128003": (28, 14, None),
    "P128004": (28, 15, None),
    "P128005": (28, 16, "H.878"),
    "P128007": (29, 17, "H.880"),
    "P128008": (29, 18, "H.876"),
    "P128009": (29, 19, "H.881"),
    "P128010": (29, 20, "H.883"),
    "P128011": (29, 21, "H.886"),
}


def bnf(items, epsd):
    for pid, (page, number, inv) in DMMA.items():
        check(items, pid, 264, "DMMA —", 35195, f"p. {page} {number}")
        via = f"RA 73, p. {page} no. {number}"
        check_ref = cross_check(epsd, pid, inv.replace(".", ". ") if inv else None, via)
        printed = "15sic" if number == 16 else str(number)
        row = BNF.entry(pid, "Durand’s Collection E and item number checked against CDLI and ePSD2.",
                        f"p. 73 n. 2, Durand 1979 no. {printed}", kind="concordance",
                        status="candidate" if number == 16 else "confirmed")
        row["object"] = compact(dict(
            collection="Département des Monnaies, médailles et antiques, Bibliothèque nationale de France",
            museum_no=inv,
        ))
        row["details"].update(cross_check=check_ref, cited_publication="cdli:35195",
                              cdli_locator=via, durand_number_as_cited=printed)
        if number == 16:
            row["basis"] = "The second 15 precedes 17. ePSD2 puts H. 878 at no. 16."
            row["issues"] = [dict(
                kind="publication_number_difference",
                detail="Niederreiter prints 15 followed by 15sic (H.878). CDLI and ePSD2 distinguish 15 and 16.",
            )]
        yield row
    pid = "P480065"
    check(items, pid, 264, "DMMA AA.TC.66", 216156, "p. 74-76 1")
    row = BNF.entry(pid, "Item number, inventory AA.TC.66 and department agree with CDLI.",
                    "pp. 74–76, no. 1 (measurements p. 74)")
    row["object"] = dict(
        museum_no="AA.TC.66", provenience="Girsu",
        collection="Département des Monnaies, médailles et antiques, Bibliothèque nationale de France",
        dimensions={"height": "48 mm", "width": "31 mm", "thickness": "16 mm"},
    )
    row["details"].update(alternate_label="Tablette VI", date_as_published="ŠS01-IX-...")
    yield row


def artcurial(items, epsd):
    pid = "P472718"
    item = check(items, pid, 1246, "Anonymous 472718")
    if item["artifact_type"]["artifact_type"] != "tablet & envelope":
        raise ValueError("Check auction object type")
    check_lot = cross_check(epsd, pid, citation="www.artcurial.com 20140512 S. 2365 Lot 18 (Auction, photo)")
    row = ARTCURIAL.entry(pid, "ORACC supplies the date, sale number and lot. The object type agrees with CDLI.",
                          "12 May 2014, lot 18", kind="auction_catalogue", status="asserted")
    row["object"] = dict(type="tablet inside sealed envelope", material="clay", dimensions="4.8 × 3.7 cm")
    row["details"].update(
        sale_url="https://www.artcurial.com/en/sales/2365", date="2014-05-12", cross_check=check_lot,
        historical_collection="Allotte de la Fuÿe", seal_description="A worshipper faces a goddess.",
        limit="The lot entry identifies neither the buyer nor a subsequent museum number.",
    )
    return row


REVIEWED = (set(SCHLUMBERGER) | set(SEALS) | set(ICP) | set(DMMA) | set(OATHS) | set(COMPARISONS) |
            {"P472718"} |
            {"P128060", "P108496", "P108614"} |
            {"P134907", "P507933", "P235286", "P500226", "P139509", "P234639", "P432028", "P480065"})


def build(cdli, oracc):
    items = {}
    for item in read(cdli):
        pid = p_number(item["id"])
        if pid in REVIEWED:
            if pid in items:
                raise ValueError(f"Duplicate CDLI source {pid}")
            items[pid] = item
    epsd = {r["source_id"]: r for r in read(oracc)
            if r["source_id"] in REVIEWED and r["source"] == "oracc"}
    rows = [*schlumberger(items, epsd), *toscanne(items), *institut(items, epsd), *nabu(items, epsd),
            *irrigation(items, epsd), *bnf(items, epsd), artcurial(items, epsd)]
    if len(rows) != len(REVIEWED) or {r["source_id"] for r in rows} != REVIEWED:
        raise ValueError("Unexpected publication coverage")
    yield from sorted(rows, key=lambda row: row["source_id"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--oracc", type=Path, default=ROOT / "evidence/oracc.jsonl.gz")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/paris_publications.jsonl.gz")
    args = parser.parse_args()
    print(write(args.output, build(args.cdli, args.oracc)), "illustrations and concordances")
