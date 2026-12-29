"""Page-level evidence for articles and book reviews with Girsu references."""
from literature_review import ARCHIVE_TERMS


MOLINA, TCTI = 1661338, 39298
MOLINA_URL = "https://sefarad.filol.csic.es/PDFs/Molina_2001_JAOS_121.pdf"
JRAS_CREDIT = "Archaeological Survey of India, Indira Gandhi National Centre for the Arts"
JRAS = {19728: ("in.gov.ignca.24625", "1905"), 81817: ("in.gov.ignca.24631", "1911")}

# Numbered entries and their continuations in the ASI volume. The 1905
# paper explicitly identifies its script for nos. 3 and 4 on p. 819, n. 1.
# It is a typeset recasting rather than a drawing of the original tablet.
CASE_TABLETS = {
    "817 1": {
        815: ("collection", "Introduction and n. 1 assign nos. 1 and 2 to Lord Amherst of Hackney."),
        817: ("both", "Grain received by Akalla. Pinches contrasts the receipt formulae."),
        818: ("notes", "Variants in ll. 4–5 and in the date formula."),
    },
    "818 2": {
        815: ("collection", "Introduction and n. 1 assign nos. 1 and 2 to Lord Amherst of Hackney."),
        818: ("both", "Grain received by Sur-nigin-gara. The two versions differ at l. 2 and in the month."),
        819: ("notes", "Pinches considers a scribal error in the tablet’s date."),
    },
    "819 3": {
        819: ("obverse", "Clothing, ll. 1–5. See n. 1 for the use of late Babylonian signs."),
        820: ("reverse", "Lines 6–8 and the variant after l. 6. Pinches also mentions a variant in l. 1."),
        821: ("notes", "Continuation of the note on the name Lu-Dumuzi."),
        828: ("notes", "Comparison of the name of the garment in no. 3, l. 1 with a syllabary."),
    },
    "821 4": {
        821: ("tablet", "Tablet obverse ll. 1–4 and reverse ll. 5–8. Animals due to Tammuz."),
        822: ("envelope", "Envelope obverse ll. 1–4 and reverse ll. 5–6. Differences in wording and date."),
        823: ("notes", "Pinches places the envelope later and proposes a revision of the year list."),
        824: ("notes", "Alternative explanations of the two dates."),
    },
}

# Pinches's 1911 collection labels survive as secondary labels in the 1915
# Berens edition, although the edition numbers have changed.
PRIVATE = {
    "1047 9": ("Berens 9", "024", "003985", {
        1047: ("dhtn", "Grain shipment to Nippur. Five compartments on each face. "
               "The reverse has a space after the third compartment."),
        1048: ("n", "Notes on names. The date appears as Radau’s no. 39 here, but the "
               "Berens edition gives 49 at no. 24."),
    }),
    "1048 3b": ("Berens 3b", "020", "003981", {
        1048: ("dht", "Grain-ship workers. Obverse ll. 1–5, each in its own compartment. "
               "The reverse has five lines in three compartments."),
        1049: ("tn", "Reverse ll. 6–10 and date corresponding to Radau’s 37th of Dungi."),
    }),
    "1049 6b": ("Berens 6b", "025", "003986", {
        1049: ("dht", "Grain receipt. Four lines on each face with a space after reverse l. 2."),
    }),
    "1050 10": ("Berens 10", "027", "003988", {
        1050: ("dhtn", "Six obverse lines in five compartments and four reverse lines in two. "
               "Pinches notes an erasure in l. 1 of the grain receipt."),
        1051: ("n", "Restoration of the reverse and date, including l. 9. Radau’s date 50a of Dungi."),
    }),
    "1051": ("Berens 2b", "019", "003980", {
        1051: ("dh", "Seven obverse lines in four compartments, nine reverse lines in seven."),
        1052: ("dtn", "Transcription and translation of obverse ll. 1–7 and reverse ll. 8–16."),
        1053: ("n", "Pinches equates his eighth year of Dungi with Radau’s date 13."),
    }),
    "1053 83": ("Harding Smith 83", "", "", {
        1053: ("dhc", "Unopened case, six obverse and five reverse lines. Cylinder impressions "
               "in spaces between obverse ll. 5–6 and reverse ll. 2–3."),
        1054: ("tsn", "Account of grain. Seal legend in three lines. Pinches describes a presentation "
               "scene with a crescent and sun disc and a small lion-like figure holding a standard."),
        1055: ("n", "Pinches interprets the deity’s seat as a living goat and compares another cylinder."),
        1056: ("n", "Conclusion of the discussion of possible reasons for changing seals."),
    }),
    "1056 93": ("Harding Smith 93", "", "", {
        1056: ("dht", "Six obverse lines in three compartments and eight lines in six compartments "
               "on reverse and edges. Translation of ll. 1–7."),
        1057: ("tn", "Wool account, ll. 8–14. Pinches discusses the shortfall, day 7, unspecified "
               "month and the second date of Ibi-Sin."),
    }),
}

PRIVATE_OBJECTS = {
    "1047 9": {"dimensions": "45 × 35.5 mm", "material": "unbaked clay"},
    "1048 3b": {"dimensions": "38.5 × 34.75 mm", "material": "unbaked clay", "preservation": "Well preserved."},
    "1049 6b": {"dimensions": "38 × 31 mm", "material": "unbaked clay"},
    "1050 10": {"dimensions": "36 × 33 mm", "material": "unbaked clay"},
    "1051": {"dimensions": "48.5 × 39 mm", "material": "unbaked clay",
             "preservation": "Pinches attributes damage to the soft surface and chemical action."},
    "1053 83": {"dimensions": "53.5 × 47 mm", "material": "baked clay",
                "preservation": "Unopened case-tablet."},
    "1056 93": {"dimensions": "4[9?]·2 × 44 mm", "material": "baked clay", "colour": "black"},
}
ARTICLE_CODES = {
    "d": ["description"], "h": ["hand_copy"], "t": ["transcription", "translation"],
    "c": ["typeset_cuneiform"], "s": ["seal_legend"], "n": ["notes"],
}


def jr_page(artifact, number, ref, page, index, details, basis, status="asserted"):
    name, year = JRAS[number]
    details.update(scope="historical", scan_index=index, scan_id=name)
    return locator(artifact, number, ref, page, details, basis, status,
                   f"https://archive.org/details/{name}/page/n{index}/mode/1up",
                   {"authors": "Theophilus G. Pinches", "year": year,
                    "credit": JRAS_CREDIT, "rights_url": ARCHIVE_TERMS})


def private_tablets(artifact, refs):
    for ref, (label, berens, bdtns, pages) in PRIVATE.items():
        direct = (81817, ref) in refs
        via = {}
        if direct:
            basis = "CDLI cites the page of this entry in Pinches’s 1911 article"
        elif berens and (13235, berens) in refs and artifact.get("museum_no") == "CBL CT " + berens:
            via = {"via_publication_id": 13235, "via_reference": berens, "bdtns_number": bdtns,
                   "concordance_url": f"https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS={bdtns}"}
            basis = "The Berens label matches the secondary number in Pinches’s 1915 edition and BDTNS"
        else:
            continue
        for page, (codes, note) in pages.items():
            contents = [kind for c in codes for kind in ARTICLE_CODES[c]]
            details = {"section": "entry" if page == min(pages) else "continuation",
                       "printed_item": label, "contents": contents, "historical_note": note, **via}
            if "t" in codes:
                details["translation_language"] = "English"
            if "h" in codes:
                details.update(illustration="hand_copy",
                               captions=[{"label": label, "faces": ["obverse", "reverse"]}])
            if "c" in codes:
                details["script_as_published"] = "late Babylonian"
            row = jr_page(artifact, 81817, ref, page, page + 84, details, basis,
                          "asserted" if direct else "candidate")
            if page == min(pages):
                row["object"] = {"collection": "Berens" if berens else "Harding Smith", **PRIVATE_OBJECTS[ref]}
                if ref == "1053 83":
                    row["issues"] = [{"kind": "historical_dimensions",
                                      "detail": "Pinches gives 53.5 × 47 mm. CDLI gives 53 × 42 mm for KVM 32.1223."}]
                if ref == "1056 93":
                    row["issues"] = [{"kind": "indistinct_measurement",
                                      "detail": "The second digit of the height is unclear in this scan. "
                                                "The width reads 44 mm."}]
            yield row
    for ref, page in (("044", 76), ("045", 78), ("061", 120), ("077", 145),
                      ("105", 180), ("108", 183), ("111", 186)):
        if (8213, ref) in refs:
            details = {"section": "annotations", "via_publication_id": 8213, "via_reference": ref,
                       "cited_as": f"Amherst Tablets, p. {page}", "annotated_item": "Berens 9"}
            yield jr_page(artifact, 81817, f"p. 1048, Amherst p. {page}", 1048, 1132, details,
                          "Pinches cites the Amherst page in a discussion of names", "candidate")
    if artifact.get("museum_no") == "BM 017753" and (15952, "39-41, BM 017753") in refs:
        details = {"section": "annotations", "via_publication_id": 15952, "via_reference": "39-41, BM 017753",
                   "cited_as": "BM 17753, Cuneiform Texts V, pls. 39 ff.", "locus": "n. 1"}
        yield jr_page(artifact, 81817, "p. 1052 n. 1, BM 17753", 1052, 1136, details,
                      "Pinches compares BM 17753 and cites the opening plate of the same CT V copy", "candidate")


def case_tablets(artifact, ref):
    for page, (kind, note) in CASE_TABLETS[ref].items():
        section = ("introduction" if kind == "collection" else
                   "notes" if kind == "notes" else "edition")
        details = {"section": section, "printed_item": ref[-1], "historical_note": note}
        if section == "edition":
            details["contents"] = ["transcription", "translation"]
            details["translation_language"] = "English"
            if kind == "both":
                details["components"] = ["tablet", "envelope"]
            else:
                details["contents"].append("typeset_cuneiform")
                details["script_as_published"] = "late Babylonian (p. 819 n. 1)"
                if kind in {"obverse", "reverse"}:
                    details["face"] = kind
                else:
                    details["components"] = [kind]
                    details["faces"] = ["obverse", "reverse"]
        row = jr_page(artifact, 19728, ref, page, page + 28, details,
                      "Pinches’s numbered case-tablet or an explicit note on that entry")
        if kind == "collection":
            row["object"] = {"collection": "Lord Amherst of Hackney"}
        yield row

# JAOS 121.1 (2001), p. 143. The numbered list supplies additional
# bibliographical references. These point to the earlier publications,
# distinct from links to the review itself.
EARLIER_EDITIONS = {
    2751: (1644530, "Fish and Lambert, RA 57 (1963)", "p. 96 no. 15"),
    3372: (19883, "Michalowski, Letters from Early Mesopotamia (1993)", "p. 99 no. 186"),
    3390: (1648110, "Lambert, RA 54 (1960)", "p. 128 no. 31"),
    3418: (19883, "Michalowski, Letters from Early Mesopotamia (1993)", "p. 110 no. 220"),
    3538: (1649398, "Neumann, AoF 23 (1996)", "pp. 257–259"),
    3600: (19883, "Michalowski, Letters from Early Mesopotamia (1993)", "p. 60 no. 89"),
    3608: (19883, "Michalowski, Letters from Early Mesopotamia (1993)", "p. 98 no. 185"),
    3649: (1649418, "de Genouillac, RA 7 (1909)", "p. 161"),
    3704: (1648060, "Pettinato, OA 7 (1968)", "p. 171 no. 5"),
    3757: (1647805, "Lambert, RA 57 (1963)", "p. 197 no. 52"),
    3859: (1657644, "Lafont, Mélanges Limet (1996)", "p. 89"),
    4123: (1647805, "Lambert, RA 57 (1963)", "p. 197 no. 53"),
}

# Page, locus in the tablet, and related commentary/index pages in TCTI.
MOLINA_COMMENTS = {
    2567: (143, "3 and passim", [369]),
    2677: (143, "2", [281]),
    2707: (144, "3 and passim", [372, 373]),
    2810: (144, "iii 4", [305, 371]),
    3354: (144, "3 and passim", [305, 371]),
    2816: (144, "iv 8", []),
    3211: (144, "1", [370]),
    3240: (144, "1 and passim", [370]),
    3264: (144, "2 and passim", [375]),
    3495: (144, "10", []),
}

# Explicit secondary comparisons, confined to the named inventory or
# edition. The museum numbers in this lookup also guard the joins.
MOLINA_COMPARISONS = {
    "BM 013667": (28140, "29", "BM 13667", "passim", [2677]),
    "BM 022871": (52941, "p. 183, 3", "BM 22871", "5′, 13′", [2810, 3354]),
    "BM 025208": (39028, "42", "TCS 1, 42", "4", [2707]),
    "MAH 16223": (20625, "232", "MVN 2, 232", "rev. 15", [2707]),
}


def locator(artifact, number, ref, page, details, basis, status, url, credit):
    details["printed_page"] = page
    resource = {"kind": "publication_scan", "url": url, "publication_id": number,
                "reference": ref, "status": status, "printed_page": page, **credit}
    return {"source_id": f"P{artifact['id']:06d}", "source": "literature_pages",
            "publication_id": number, "reference": ref, "status": status,
            "basis": basis, "url": url, "resources": [resource], "details": details}


def review(artifact, page, identifier, details, basis, status="candidate"):
    pdf = page - 141
    details.update(cited_as=identifier, pdf_page=pdf)
    if "scope" not in details:
        details["scope"] = "comparative_reference"
    return locator(artifact, MOLINA, f"p. {page}, {identifier}", page, details, basis, status,
                   f"{MOLINA_URL}#page={pdf}",
                   {"authors": "Manuel Molina", "year": "2001",
                    "credit": "Journal of the American Oriental Society, CSIC author copy",
                    "rights_url": "https://www.jstor.org/stable/606761"})


def molina(artifact, refs):
    museum = artifact.get("museum_no")
    if museum == "BM 027844" and (MOLINA, None) in refs:
        details = {"scope": "historical", "section": "edition",
                   "contents": ["transliteration", "translation", "seal_legend"],
                   "translation_language": "English", "loci": {"obverse": "1–6", "reverse": "1–6"},
                   "compared_with": "TCTI 2, L. 2816 iv 8", "date_as_published": "IS5, month VI",
                   "subject": "Claim over a branded donkey"}
        yield review(artifact, 144, "BM 27844", details,
                     "CDLI cites the review. The inventory number occurs in Molina’s edition on p. 144.",
                     "asserted")
    if museum in MOLINA_COMPARISONS:
        via, ref, title, locus, texts = MOLINA_COMPARISONS[museum]
        if (via, ref) in refs:
            details = {"section": "textual_comparison", "via_publication_id": via,
                       "via_reference": ref, "locus": locus,
                       "compared_with": [f"TCTI 2, L. {n}" for n in texts]}
            yield review(artifact, 144, title, details, "Explicit comparison in Molina’s notes to TCTI 2")
    for pub, ref in refs:
        if pub != TCTI or not ref or not ref.isdigit() or museum != f"Ist L {int(ref):05d}":
            continue
        n = int(ref)
        details = {"via_publication_id": TCTI, "via_reference": ref, "via_museum_no": museum}
        basis = "Molina names the Istanbul L number, which also matches the TCTI 2 reference"
        if n in EARLIER_EDITIONS:
            details["section"] = "bibliographical_additions"
            row = review(artifact, 143, f"L. {n}", details.copy(), basis)
            work, title, cited = EARLIER_EDITIONS[n]
            row["publications"] = [{"key": f"cdli:{work}", "designation": title, "reference": cited,
                                    "type": "cited_edition", "status": "candidate"}]
            yield row
        if n in MOLINA_COMMENTS:
            first, locus, pages = MOLINA_COMMENTS[n]
            details.update(section="textual_comment", locus=locus)
            if pages:
                details["related_pages_in_reviewed_book"] = pages
            yield review(artifact, first, f"L. {n}", details.copy(), basis)
            if n == 2677:
                details["continuation_of_page"] = first
                yield review(artifact, 144, f"L. {n}", details.copy(), basis)


def article_rows(artifact):
    refs = {(r["publication_id"], r.get("exact_reference")) for r in artifact["publications"]}
    yield from molina(artifact, refs)
    yield from private_tablets(artifact, refs)
    for n, ref in refs:
        if n == 19728 and ref in CASE_TABLETS:
            yield from case_tablets(artifact, ref)
