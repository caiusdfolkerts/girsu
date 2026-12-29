"""Pinches's Amherst (1908) and Berens (1915) editions, read from the Toronto scans."""
from collections import defaultdict
import csv
from pathlib import Path

from literature_labels import archive_locator, secondary_issue, secondary_reference


AMHERST, BERENS = 8213, 13235
PAGE_CODES = {
    "f": ("tablet", "obverse"), "r": ("tablet", "reverse"), "e": ("tablet", "edge"),
    "F": ("envelope", "obverse"), "R": ("envelope", "reverse"),
}
CONTENTS = {
    "c": ("hand_copy",), "s": ("seal_drawing_or_legend",), "i": ("seal_legend",),
    "t": ("transcription", "translation"), "x": ("transcription",), "y": ("translation",),
    "n": ("notes",), "d": ("description",),
}
# The captions distinguish the tablet and the envelope. Some of the
# photographed envelopes were still unopened when Pinches published them.
AMHERST_PHOTOS = {
    "031": (240, "II", 1, {"tablet": "fr"}),
    "052": (240, "II", 2, {"tablet": "r"}),
    "054": (242, "III", 1, {"tablet": "frl"}),
    "066": (242, "III", 2, {"tablet": "fr"}),
    "025": (244, "IV", 1, {"tablet": "fra"}),
    "044": (244, "IV", 2, {"envelope": "frab"}),
    "053": (244, "IV", 3, {"envelope": "frla"}),
    "100": (246, "V", 1, {"tablet": "fra"}),
    "108": (246, "V", 2, {"tablet": "fraub"}),
    "060": (246, "V", 3, {"tablet": "fa"}),
    "p.199": (246, "V", 4, {"tablet": "fra", "envelope": "frua"}),
}
PHOTO_FACES = dict(f="obverse", r="reverse", a="right edge", b="lower edge",
                   l="left edge", u="upper edge")

# Amherst, Some Notes and Corrections, unnumbered leaf after the introduction.
AMHERST_NOTES = {
    "021": "Reassessment of the Harši date on pp. 39–43.",
    "022": "Alternative rendering on p. 41, l. 2, revised reading on p. 42, l. 4, and reassessment of the Harši date.",
    "038": "Doubt about a name on p. 68, col. III, ll. 5 and 7.",
    "049": "Alternative reading of a name on p. 84, l. 6.",
    "052": "Names on pp. 95–99, cols. I 8, IX 13, X 14 and XI 21.",
    "059": "Restoration of pp. 117–118 using a parallel in the collection of John Quinn, Jr.",
    "066": "Comparison on p. 128, reverse l. 14, for the reading in no. 49.",
    "074": "Revised translation of the occupation on p. 142, l. 8.",
    "083": "Comparison on p. 150, ll. 8–9, for the restoration of no. 59.",
    "084": "Revised reading on p. 153, reverse l. 1, with consequences for p. 154.",
    "108": "Correction on p. 183, l. 4.",
    "116": "Alternative name reading on p. 191, l. 7, compared with no. 52.",
}

# Berens, Additional Notes. The reference there to p. 30 about spices
# does not fit the last line on that page, so no tablet is inferred from it.
BERENS_NOTES = {
    "016": (152, "Clarification of the last sign in obverse l. 3 on p. 11."),
    "019": (152, "Alternative reading on p. 14."),
    "034": (152, "Botanical interpretation on pp. 37–38."),
    "037": (152, "Alternative readings for the guarantee on p. 42."),
    "052": (152, "Reconsideration of the sign for weavers or looms discussed on p. 61."),
    "058": (152, "Interpretation of l. 10 on p. 67."),
    "061": (153, "Garments and their weight in the translation on p. 71, ll. 1–2."),
    "067": (153, "Uncertainty about l. 6 in the hand copy on p. 78."),
    "070": (153, "Alternative rendering of the fish on p. 82."),
    "073": (153, "Alternative reading on p. 85, l. 9."),
    "078": (152, "Phonetic complement in ll. 12–13. Correction to readings on pp. 90–91."),
    "082": (153, "Revised translation for p. 96 based on a parallel in the collection of Arthur E. Relph."),
}
BERENS_PREFACE = {
    "Cylinder impressions": (26, 29, 31, 38),
    "Envelopes": (44, 60, 63),
    "Distributions of drink, food and oil": (16, 17, 42, 49, 77),
    "Šelibum of Sabum": (79,),
}

# Berens p. 166 is expressly identified on p. 154 as a corrected list.
# These are historical dates in Pinches's own chronology.
COLOPHONS = (
    ("Dungi", (("23", (19,)), ("37", (20,)), ("46", (21,)), ("47a", (22, 23)),
               ("49", (24, 25)), ("50", (26,)), ("50a", (27,)), ("no year", (28,)))),
    ("Bûr-Sin", (("1", (29,)), ("3", (30,)), ("3b", (31, 32)), ("4", (33, 34)),
                 ("4a", (35,)), ("5", (36, 37, 38)), ("6", (39,)), ("8", (40, 41)), ("9", (42,)))),
    ("Šu-Sin", (("1", (43, 44, 45)), ("2b", (46, 48)), ("3a", (47, 49, 50)), ("4", (51,)),
                ("5", (52,)), ("6", (53, 54, 55)), ("7", (56, 57, 58)), ("7a", (59,)), ("8", (60,)))),
    ("Ibe-Sin", (("1", (61, 62, 63, 64, 65)), ("2", (66, 68)), ("2b", (67,)))),
)
BERENS_DATES = {f"{n:03}": f"{name}, {date}" for name, groups in COLOPHONS
                for date, numbers in groups for n in numbers}
CORRECTED = {19, 30, 31, 32, 33, *range(35, 43), *range(46, 61), 66, 67, 68}


def scan_index(pub, page):
    if pub == AMHERST:
        # Two pairs of pages are interchanged in the Toronto copy.
        return {99: 136, 100: 137, 101: 134, 102: 135}.get(page, page + 35)
    if pub == BERENS:
        return page + 19
    raise ValueError(f"Unknown Pinches edition: {pub}")


def pinches_entries():
    result = {}
    with (Path(__file__).parent / "literature_pinches.tsv").open(encoding="utf-8") as src:
        for item in csv.DictReader(src, delimiter="\t"):
            key = int(item["publication_id"]), item["reference"]
            if key in result or key[0] not in {AMHERST, BERENS} or not item["pages"]:
                raise ValueError(key)
            result[key] = item
    return result


def name_index(entries):
    """Keep the original lookup in the Berens volume separate from any modern identification."""
    result = defaultdict(lambda: defaultdict(list))
    with (Path(__file__).parent / "literature_pinches_index.tsv").open(encoding="utf-8") as src:
        for row in csv.DictReader(src, delimiter="\t"):
            section = row["section"]
            pub = AMHERST if section.startswith("amherst_") else BERENS
            page = int(row["page"])
            if not (155 <= page <= 172):
                raise ValueError(row)
            for label in row["numbers"].split():
                refs = [f"{int(label):03}"]
                if pub == AMHERST:
                    if label == "122":
                        refs = ["p.199"]
                    if label == "80":
                        # The common entry for the two tablets has identical
                        # text at lines 3 and 4, cited in the name index.
                        refs = ["080a", "080b"]
                for ref in refs:
                    if (pub, ref) not in entries:
                        raise ValueError(row)
                    result[pub, ref][page].append({"index": section, "name": row["heading"]})
    return result


def introductions(entries):
    """Keep the editor’s chronology distinct from the present catalogue dating."""
    found = defaultdict(lambda: defaultdict(list))
    with Path(__file__).with_name("literature_amherst.tsv").open(encoding="utf-8") as src:
        for line in csv.DictReader(src, delimiter="\t"):
            index = int(line["scan_index"])
            by_item = defaultdict(list)
            for token in line["references"].split():
                ref, separator, page = token.partition(".")
                key = AMHERST, "p.199" if ref == "appendix" else ref
                entry = entries[key]
                pages = by_item[key]
                if separator:
                    first = int(entry["printed_page"])
                    if not first <= int(page) < first + len(entry["pages"].split()):
                        raise ValueError(f"Page outside Amherst entry: {token}")
                    pages.append(int(page))
            for key, pages in by_item.items():
                note = {"section": line["section"], "locus": line["locus"], "note": line["note"]}
                if pages:
                    note["cited_pages"] = pages
                found[key][index, line["printed_page"]].append(note)
    return found


def introduction_rows(artifact, found):
    for citation in artifact["publications"]:
        key = citation["publication_id"], citation.get("exact_reference")
        for (index, page), references in found.get(key, {}).items():
            details = {"section": "introduction" if index >= 20 else "preface", "scope": "historical",
                       "printed_page": page, "references": references}
            yield archive_locator(artifact, AMHERST, key[1], "", index, details,
                                  "Pinches identifies the item or its printed page in the Amherst volume",
                                  "asserted")
        for index, roman, cited, topic in AMHERST_COMPARISONS.get(key, ()):
            details = {"scope": "comparative_reference", "section": "introduction", "printed_page": roman,
                       "cited_as": cited, "contents": ["notes"], "historical_note": topic,
                       "via_publication_id": key[0], "via_reference": key[1]}
            issues = []
            if key[0] == 15906:
                issues.append({"kind": "plate_range", "detail": (
                    "Pinches cites plates 3–8. The drawings of BM 18343 occupy CT III plates 5–8.")})
            yield archive_locator(artifact, AMHERST, f"p. {roman}, {cited}", "", index, details,
                                  "Pinches identifies the earlier edition in a comparison", "candidate", issues)


AMHERST_COMPARISONS = {
    (1648732, "325"): [(23, "xii", "RTC 325", "Name or title in Amherst 60.")],
    (1648732, "326"): [(23, "xii", "RTC 326", "Name or title in Amherst 60."),
                       (32, "xxi", "RTC 326", "Variation in a month name.")],
    (1648732, "328"): [(23, "xii", "RTC 328", "Name or title in Amherst 60.")],
    (42566, "164-21"): [(23, "xii", "Reisner 164²¹, 163 on pl. 134",
                         "Terminology in Amherst 121. Reisner’s errata correct label 163.")],
    (42566, "256"): [(25, "xiv", "Berlin tablet on Amherst p. 30",
                      "Pinches identifies this tablet as Reisner 256 on p. 30. Date by the image of Nin-lilla.")],
    (15906, "pl. 05-08, BM 018343"): [
        (32, "xxi", "BM 18343, CT III pls. 3–8", "Sequence of months and the start of the year.")],
    **{(1648732, str(n)): [(32, "xxi", f"RTC {n}", "Variation in a month name.")]
       for n in (357, 366, 397)},
}


def comparisons():
    result = defaultdict(list)
    with (Path(__file__).parent / "literature_pinches_notes.tsv").open(encoding="utf-8") as src:
        for row in csv.DictReader(src, delimiter="\t"):
            result[int(row["via_publication_id"]), row["via_reference"]].append(row)
    return result


def comparative_rows(artifact, notes):
    """Use only the precise cited edition and reference or the Hoffman collection mark."""
    for citation in artifact["publications"]:
        key = citation["publication_id"], citation.get("exact_reference")
        for row in notes.get(key, ()):
            pub, page = int(row["publication_id"]), int(row["printed_page"])
            contents = row["contents"].split()
            details = {"scope": "comparative_reference", "section": "annotations",
                       "printed_page": page, "contents": contents, "cited_as": row["cited_as"],
                       "via_publication_id": key[0], "via_reference": key[1]}
            if "translation" in contents:
                details["translation_language"] = "English"
            if row["annotated_item"]:
                details["annotated_item"] = row["annotated_item"]
            ref = f"p. {page}, notes ({row['cited_as']})"
            issues = []
            if pub == BERENS and page == 23 and key == (42566, "164-16"):
                issues.append({"kind": "reference_conflict", "detail": (
                    "Pinches prints 164¹⁶, rev. 19. Reisner’s own name index on p. 48 gives "
                    "164¹⁸, rev. 19 for Lugal-ki-gal-la.")})
            yield archive_locator(artifact, pub, ref, "", scan_index(pub, page), details,
                                  "Pinches cites the item in a comparison or annotation", "candidate", issues)
    if artifact.get("museum_no") == "EAH 00061":
        for pub, page, item in ((AMHERST, 43, "22"), (BERENS, 32, "29")):
            details = {"scope": "comparative_reference", "section": "annotations",
                       "printed_page": page, "cited_as": "Radau p. 251, Hoffman collection no. 61",
                       "via_museum_no": "EAH 00061", "annotated_item": item}
            yield archive_locator(artifact, pub, f"p. {page}, notes (Hoffman 61)", "",
                                  scan_index(pub, page), details,
                                  "Pinches names the Hoffman collection and number in a seal comparison", "candidate")
    # Page xviii is not one of Amherst's numbered entries. Pinches owned
    # the tablet himself. The ePSD2 catalogue supplies the explicit concordance.
    links = {(r["publication_id"], r.get("exact_reference")) for r in artifact["publications"]}
    if artifact["id"] == 114389 and {(19728, "821 4"), (21545, "169")} <= links:
        details = {
            "scope": "historical", "section": "introduction", "printed_page": "xviii",
            "via_publication_id": 19728, "via_reference": "821 4",
            "concordance_url": "https://oracc.museum.upenn.edu/epsd2/catalogue/P114389",
            "external_concordance": "JRAS 1905, p. 821 no. 4 = Amherst, p. xviii = MVN 05 169 = Pinches 110",
            "contents": ["transcription", "translation", "notes"], "translation_language": "English",
            "loci": {"tablet": {"obverse": "1–4", "reverse": "5–8"},
                     "envelope": {"obverse": "1–4", "reverse": "5–6"}},
            "historical_note": ("Pinches assigns the envelope to a later year than the tablet. "
                                "His reference to a seal in envelope l. 4 is part of the translation."),
            "subject": "34 sheep and six kids due to Tammuz",
            "historical_dates": {"tablet": "Izin-Dumuzi, Gimil-Sin the king",
                                 "envelope": "Izin-Bau, investiture of the lord of Nannar-kar-zi"},
        }
        row = archive_locator(artifact, AMHERST, "p. xviii", "", 29, details,
                              "ePSD2 identifies the page with both CDLI citations. JRAS 1905, pp. 821–822 "
                              "has the same two texts.", "candidate")
        row["object"] = {"acquisition": "Pinches reports acquiring this case-tablet in 1904."}
        yield row


def indexed_pages(artifact, pub, ref, index):
    for page, tags in sorted(index.get((pub, ref), {}).items()):
        details = {"scope": "historical", "section": "name_index", "printed_page": page,
                   "historical_index_entries": tags}
        issues = []
        if pub == AMHERST:
            details.update(via_publication_id=pub, via_reference=ref)
            cited = "Appendix" if ref == "p.199" else ref.lstrip("0").rstrip("ab")
            details["cited_as"] = "Amherst " + cited
            locator = f"p. {page}, index (Amherst {cited})"
            basis = "Pinches’s Berens name index explicitly cites the Amherst edition"
        else:
            if page == 166 and ref in BERENS_DATES:
                # The same page also contains the corrected colophon list.
                continue
            locator = ref
            basis = "Explicit tablet number in the historical Berens index"
            if (page, ref) == (168, "052"):
                issues.append({"kind": "index_conflict",
                               "detail": "Habdu is indexed at 52, col. III 9. No. 52 has no such column. Compare no. 22 on p. 156."})
            if (page, ref) == (170, "020"):
                issues.append({"kind": "index_conflict",
                               "detail": "The entry for Šu-êli gives 20, l. 7. Pages 157 and 163 refer to no. 42."})
            if (page, ref) == (170, "079"):
                issues.append({"kind": "index_conflict",
                               "detail": "Page 157 gives no. 78 for Šelibum. Page 170, the preface and the text on p. 92 agree on no. 79."})
        status = "candidate" if pub == AMHERST or (page, ref) in {(168, "052"), (170, "020")} else "asserted"
        yield archive_locator(artifact, BERENS, locator, "", scan_index(BERENS, page),
                              details, basis, status, issues)


def entry_details(details, item, ref, pub, issues):
    details["scope"] = "catalogue_entry"
    if item["secondary_label"]:
        details["printed_secondary_label"] = item["secondary_label"]
    if item["heading_date"]:
        details["historical_heading_date"] = item["heading_date"]
    if item["physical_notes"]:
        details["physical_notes"] = item["physical_notes"]
    details["description_pages"] = [int(item["printed_page"])]
    if pub == AMHERST:
        if ref in {"032", "080a"}:
            issues.append({"kind": "unexpected_dimensions",
                           "detail": "Unusual measurements retained as printed. No unit or decimal correction applied."})
        if ref == "119":
            issues.append({"kind": "missing_unit",
                           "detail": "The envelope height is given without an explicit unit."})
    else:
        if ref in {"022", "064", "073", "079"}:
            detail = ("The heading label 11b occurs at nos. 22 and 64."
                      if ref in {"022", "064"} else "The heading label 57 occurs at nos. 73 and 79.")
            issues.append({"kind": "repeated_heading_label", "detail": detail})
        if ref in {"038", "063", "067", "079", "090"}:
            details["description_pages"].append(int(item["printed_page"]) + 1)
        if ref == "028":
            details["description_pages"].extend([28, 29, 30, 31])
        if ref == "047":
            details["description_pages"].append(55)


def page_details(pub, ref, page, codes, first):
    printed = ref.lstrip("0") if ref != "p.199" else "Appendix"
    if ref in ("080a", "080b"):
        printed = "80"
    contents = ["description"] if first else []
    details = {"section": "entry" if first else "continuation", "printed_page": page,
               "printed_item": printed}
    faces = defaultdict(list)
    for code in codes:
        if code in PAGE_CODES:
            component, face = PAGE_CODES[code]
            faces[component].append(face)
            contents.append("hand_copy")
        else:
            contents.extend(CONTENTS[code])
    if "hand_copy" in contents:
        details["illustration"] = "hand_copy"
    if faces:
        details["captions"] = [{"label": printed, "component": part, "faces": labels}
                               for part, labels in faces.items()]
    details["contents"] = list(dict.fromkeys(contents))
    if "translation" in contents:
        details["translation_language"] = "English"
    if pub == AMHERST and ref == "052" and 99 <= page <= 102:
        details["historical_note"] = "Printed pages 101–102 precede 99–100 in this scan."
    return details


def edition_rows(artifact, item, pub, ref):
    for offset, codes in enumerate(item["pages"].split()):
        page = int(item["printed_page"]) + offset
        details = page_details(pub, ref, page, codes, offset == 0)
        issues = []
        status = "asserted"
        basis = ("Checked numbered entry in Pinches’s edition" if not offset
                 else "Checked continuation of Pinches’s entry")
        if ref in ("080a", "080b"):
            day = "08" if ref == "080a" else "10"
            details["printed_day"] = day
            details["position"] = "left" if day == "08" else "right"
            days = {value["date"]["day_no"] for value in artifact.get("dates") or () if value.get("date")}
            if days == {day}:
                basis = "Amherst 80 groups two tablets. The day in CDLI agrees with the position given in the footnotes."
            else:
                basis = "Amherst 80 groups two tablets in a single entry."
                status = "candidate"
                issues.append({"kind": "day_unverified", "detail": "The day does not independently confirm the suffix."})
        if ref == "p.199":
            basis = "Exact page citation to Pinches’s unnumbered appendix and its continuation"
        if not offset:
            entry_details(details, item, ref, pub, issues)
        row = archive_locator(artifact, pub, ref, "", scan_index(pub, page), details, basis, status, issues)
        if not offset:
            row["object"] = {key: item[key] for key in ("dimensions", "envelope_dimensions",
                                                       "material", "preservation") if item[key]}
        yield row


def extra_pages(artifact, item, pub, ref, index_entries):
    def locator(index, details, basis, issues=()):
        return archive_locator(artifact, pub, ref, "", index, details, basis, "asserted", issues)

    if pub == AMHERST:
        if ref in AMHERST_PHOTOS:
            index, plate, figure, components = AMHERST_PHOTOS[ref]
            labels = [{"label": f"Fig. {figure}", "component": part, "faces": [PHOTO_FACES[c] for c in value]}
                      for part, value in components.items()]
            yield locator(index, {"section": "photo", "printed_plate": plate, "illustration": "photo",
                                  "captions": labels}, "Manually checked caption, figure and photographed faces")
        if ref in AMHERST_NOTES:
            yield locator(35, {"section": "corrections", "heading": "Some Notes and Corrections",
                               "historical_note": AMHERST_NOTES[ref]},
                          "Item, line or page cited in Pinches’s corrections")
        return
    number = int(ref)
    if number == 28:
        yield locator(9, {"section": "frontispiece", "illustration": "seal_impression",
                          "captions": [{"label": "1", "heading": "Dada"}, {"label": "2", "heading": "A-zida"}]},
                      "Frontispiece explicitly identifies the bulla as no. 28")
    for title, numbers in BERENS_PREFACE.items():
        if number in numbers:
            yield locator(13, {"section": "preface", "printed_page": "vi", "historical_note": title},
                          "Pinches cites the individual item number in the preface")
    if number in {26, 28, 29, 31, 38, 44, 46, 48, 50, 52, 54, 60, 62, 65, 70}:
        yield locator(19, {"section": "seal_index", "heading": "Reproductions of Cylinder-Seals"},
                      "Item cited in Pinches’s seal register")
    if ref in BERENS_NOTES:
        page, note = BERENS_NOTES[ref]
        yield locator(scan_index(pub, page), {"section": "corrections", "printed_page": page,
                                              "historical_note": note},
                      "Entry, line or page cited in Pinches’s Additional Notes")
    # Page 152 contains two suspect page numbers. Keep both the printed
    # pointers and the passages that fit, without silently emending Pinches.
    if number in (22, 28, 42, 43):
        if number in (22, 28):
            note = ("The note on spices cites the last line of p. 30 (no. 28). "
                    "The discussion fits the end of p. 20 and start of p. 21 (no. 22).")
        else:
            note = ("The note on Šu-eli cites the last line of p. 48 (no. 43). "
                    "The name occurs at the end of p. 47 and p. 90 identifies no. 42, l. 7. "
                    "The separate Agara note explicitly refers to no. 78.")
        details = dict(section="corrections", printed_page=152, historical_note=note)
        yield archive_locator(artifact, pub, ref, "", scan_index(pub, 152), details,
                              "Comparison of the Additional Notes and the passages cited",
                              "asserted" if number == 42 else "candidate",
                              [dict(kind="printed_page_difference", detail=note)])
    if number == 42:
        yield locator(scan_index(pub, 90), dict(section="annotation", printed_page=90,
                      historical_note="Discussion of Šu-eli, no. 42, l. 7, under no. 77."),
                      "Pinches explicitly cites no. 42 and its line number")
    if ref in BERENS_DATES:
        issues = []
        if number in CORRECTED:
            issues.append({"kind": "historical_date_revision", "detail": (
                "The corrected colophon list on p. 166 differs from the original entry heading.")})
        details = {"section": "colophon_index", "printed_page": 166, "scope": "historical",
                   "historical_heading_date": item["heading_date"], "historical_index_date": BERENS_DATES[ref]}
        if 166 in index_entries:
            details["historical_index_entries"] = index_entries[166]
        yield locator(scan_index(pub, 166), details,
                      "Item in Pinches’s corrected date table, identified as a revision on p. 154", issues)


def pinches_rows(artifact, entries, index):
    for citation in artifact["publications"]:
        key = citation["publication_id"], citation.get("exact_reference")
        if key in entries:
            yield from edition_rows(artifact, entries[key], *key)
            yield from extra_pages(artifact, entries[key], *key, index.get(key, {}))
            yield from indexed_pages(artifact, *key, index)
    if (pair := secondary_reference(artifact)) and pair[0] == AMHERST:
        # A pointer to the book’s text and copy only. Do not copy dimensions
        # or condition between records which happen to cite the same edition.
        pub, ref, via = pair
        item = entries[pub, ref]
        for offset, codes in enumerate(item["pages"].split()):
            page = int(item["printed_page"]) + offset
            details = {**page_details(pub, ref, page, codes, offset == 0), **via}
            yield archive_locator(artifact, pub, ref, "", scan_index(pub, page), details,
                                  "BDTNS gives Amherst 96 with Orient 16, p. 99 no. 152 for WML 51.63.159",
                                  "candidate", [secondary_issue(via)])
