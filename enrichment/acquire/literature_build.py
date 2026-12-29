"""Reconcile reviewed catalogue records, publisher listings and verified DOIs."""
import argparse
import collections
import csv
import gzip
import json
from pathlib import Path

from literature import publications
from literature_articles import JRAS, JRAS_CREDIT, MOLINA, MOLINA_URL
from literature_match import candidates, isbn, normalize
from literature_review import (ADDITIONAL_SCANS, ARCHIVE_TERMS, ARTICLE_LINKS, BNF, CINII, CT, DOI,
                               ETANA_TERMS, JOURNALS, NINO, NISABA, PRINCETON_BOOKS, RLA_URL,
                               SCANS, SCAN_CREATORS, ct_url, scan_credit)


def add_link(record, link):
    if link["url"] != record["url"] and link not in record.setdefault("links", []):
        record["links"].append(link)


def national(number, cache):
    identifier, basis = BNF[number]
    source_id = {123683: 110425, 57991: 62024}.get(number, number)
    hits = [m for source, m in candidates(cache, source_id)
            if source == "bnf" and m["url"].endswith("/" + identifier)]
    if len(hits) != 1:
        raise ValueError(f"Expected unique BnF record {identifier} for {number}")
    record = {"source": "bnf", "status": "confirmed", "basis": basis, **hits[0]}
    if number in (1741846, 1660995):
        identifier = "20268" if number == 1741846 else "20240"
        add_link(record, {"kind": "publication_scan",
                          "url": f"https://etana.org/sites/default/files/coretexts/{identifier}.pdf",
                          "credit": "ETANA Core Texts", "rights_url": ETANA_TERMS})
    if number == 16269:
        record["details"] = {"series": "Recherche sur les civilisations. Mémoire",
                             "series_number": "61", "extent": "255 p.",
                             "series_issn": "0291-1655"}
        record["issues"] = [{"kind": "invalid_isbn", "detail": (
            "BnF UNIMARC 010$z lists 2-86538-144-0. ISBN-10 checksum fails.")}]
        add_link(record, {"kind": "library_catalogue", "url": "https://www.si.edu/object/siris_sil_848860"})
    if number in (110425, 123683):
        record["details"] = {"set_isbn": "8400084268"}
        if number == 110425:
            record["isbn"] = ["8400084276"]
        else:
            record.pop("isbn", None)
            record["issues"] = [{"kind": "invalid_isbn", "detail": (
                "BnF UNIMARC 010$z for part 2 lists 88-00-08428-4. ISBN-10 checksum fails.")}]
    if number in (1663057, 1671979):
        record["details"] = {"set_isbn": record.pop("isbn")[0], "catalogue_scope": "both parts"}
    if number == 1775481:
        record["isbn"] = ["9781575067339", "1575067331"]
    if number in (10388, 11361):
        record["isbn"] = ["0943872251" if number == 10388 else "0943872324"]
        record["year"] = "1984" if number == 10388 else "1988"
    if number in (100317, 101321):
        record["details"] = {"set_isbn": "9788400088613"}
        record["isbn"] = (["9788400088620", "840008862X"] if number == 100317
                          else ["9788400088637", "8400088638"])
    if number in (137939, 54456):
        record.pop("isbn", None)
        record["issues"] = [{"kind": "isbn_conflict", "detail": (
            "BnF reports ISBN 888268010X for Nisaba 7 and 18. Omitted from both pending verification.")}]
    if number == 220475:
        add_link(record, {"kind": "publication_scan", "url": "https://crievoa.unime.it/sites/cnt12/files/2024-01/Nisaba%2034.pdf",
                          "credit": "University of Messina"})
    if number == 220595:
        record["details"] = {"editor": record.pop("authors"), "volume": "1"}
        record["authors"] = "B. Perlov; Yu. Saveliev"
    return record


def publisher(number, pub, record):
    if number == 41360:
        return {"source": "jena", "status": "confirmed",
                "basis": "University of Jena series register, title, author, year and volumes",
                "url": ("https://www.gw.uni-jena.de/38544/texte-und-materialien-der-frau-professor-"
                        "hilprecht-collection-of-babylonian-antiquities-im-eigentum-der-universitaet-"
                        "jena-neue-folge-tmh-nf"),
                "authors": "Alfred Pohl", "title": "Rechts- und Verwaltungsurkunden der III. Dynastie von Ur",
                "year": "1937", "publisher": "J. C. Hinrichs",
                "details": {"series": "TMH NF", "volume": "1–2", "place": "Leipzig"}}
    if number in CINII:
        code, authors, volume = CINII[number]
        url = f"https://ci.nii.ac.jp/ncid/{code}"
        basis = "title and " + volume
        if record:
            add_link(record, {"kind": "library_catalogue", "url": url, "authors": authors})
        else:
            record = {"source": "cinii", "status": "confirmed", "basis": basis,
                      "url": url, "authors": authors, "year": pub["year"]}
        if number in (22257, 21834, 24089, 60124):
            record["details"] = {"catalogue_scope": "both parts", "volume": volume}
    if number == 110505:
        record = {"source": "rla", "status": "confirmed", "url": RLA_URL,
                  "basis": "AUTBM, PPAC 5, year and both parts",
                  "title": "Administrative Ur III texts in the British Museum",
                  "authors": "M. Sigrist; T. Ozaki", "year": "2013",
                  "details": {"series": "JAC Supplement 3 = PPAC 5", "parts": [
                      {"part": "1", "range": "1–1010"}, {"part": "2", "range": "1011–1785"}]}}
    if number == 1658786:
        record = {"source": "rla", "status": "confirmed", "url": RLA_URL,
                  "basis": "TUT edition, series, volume 1/1 and 1985",
                  "details": {"catalogue_scope": "SVS 1/1–3", "volume": "1/1"}}
    if number in (57991, 17906, 18242, 62024, 18567, 17304, 42566, 36935):
        if record:
            add_link(record, {"kind": "bibliography", "url": RLA_URL})
    if number in NINO:
        volume, isbn13, isbn10, series, year = NINO[number]
        url = "https://www.nino-leiden.nl/publication/tablettes-cuneiformes-de-tello-au-musee-distanbul-tome-" + volume
        return {"source": "nino", "status": "confirmed", "basis": "series, volume, year and both authors",
                "url": url, "title": f"Tablettes cunéiformes de Tello au Musée d’Istanbul (Tome {volume.upper()})",
                "year": year, "authors": "B. Lafont; F. Yildiz", "isbn": [isbn13, isbn10],
                "details": {"series": "PIHANS", "series_number": series, "series_issn": "1571-5728"},
                "links": [{"kind": "library_catalogue", "url": "https://catalogue.bnf.fr/ark:/12148/cb35102752w",
                           "scope": "volumes I–II", "isbn": isbn10}]}
    if number in NISABA:
        volume, authors, year = NISABA[number]
        if pub["year"] != year:
            raise ValueError(f"Nisaba year mismatch for {number}")
        url = "https://dicam.unime.it/en/node/310"
        if record:
            add_link(record, {"kind": "publisher_catalogue", "url": url, "volume": volume,
                              "authors": authors})
            return record
        record = {"source": "unime", "status": "confirmed", "basis": "Nisaba series, volume, title and year",
                  "url": url, "authors": authors, "year": year,
                  "details": {"series": "Nisaba", "volume": volume}}
        if number == 234847:
            record["details"]["collaborators"] = "David I. Owen; Palmiro Notizia"
            record["details"]["copyist"] = "Herbert Sauren"
        return record
    return record


def scans(number, pub, cache, record):
    archive_number = 18242 if number == 17906 else number
    entries = {m["url"].rsplit("/", 1)[-1]: m for source, m in candidates(cache, archive_number)
               if source == "archive"}
    for identifier, volume in SCANS[number]:
        entry = entries[identifier]
        link = {"kind": "publication_scan", "url": entry["url"], "credit": entry["contributor"],
                "rights_url": ARCHIVE_TERMS}
        if volume:
            link["part"] = volume
        if number in (17304, 17696, 18242):
            link["scope"] = {17304: "Yale edition", 17696: "part II", 18242: "plates only"}[number]
        if number == 1649743:
            link["credit"] = "Harvard University, digitized by Google"
            link["scope"] = "both parts, with missing and repeated pages"
            record.setdefault("issues", []).append({"kind": "incomplete_scan", "detail": (
                "The Harvard copy skips the opening entries I–VI and repeats several gatherings. "
                "PDF p. 154 gives an erratum on the alignment of the translations.")})
        if not record:
            record = {"source": "archive", "status": "confirmed",
                      "basis": "title, creator and publication date",
                      "url": link["url"], "title": entry["title"], "authors": entry["authors"]}
            if number == 18242:
                record["basis"] = "series title and volume III, part 2 only"
                record["authors"] = "Henri de Genouillac"
            elif number == 17304:
                record["basis"] = "title and editor, Yale reissue of the series"
                record["authors"] = "George A. Barton"
            else:
                record["year"] = entry["year"]
        if number in SCAN_CREATORS:
            link.update(scan_credit(number, volume))
        record.setdefault("links", []).append(link)
    return record


def journal(pub):
    number = pub.get("journal_id")
    if number not in JOURNALS:
        return None
    title, issn, url = JOURNALS[number]
    if number == 25 and (pub.get("year") or "")[:4].isdigit() and int(pub["year"][:4]) >= 2001:
        # Mir@bel distinguishes the two successive print titles.
        issn = "1378-5087"
    info = {"title": title, "url": url}
    if issn:
        info["issn"] = issn
    return info


def additional_sources(number, pub, record):
    if number in ADDITIONAL_SCANS:
        identifier, credit, year, title, authors, publisher, part = ADDITIONAL_SCANS[number]
        if pub["year"] != year:
            raise ValueError(f"Unexpected edition year for {number}")
        url = f"https://archive.org/details/{identifier}"
        if not record:
            record = {"source": "archive", "status": "confirmed",
                      "basis": "Internet Archive title, creator and edition year", "url": url}
        record.update(title=title, authors=authors, year=year, publisher=publisher)
        link = {"kind": "publication_scan", "url": url, "credit": credit, "rights_url": ARCHIVE_TERMS}
        if part:
            record.setdefault("details", {})["volume"] = part
            link["part"] = part
        if number == 1776220:
            record["details"]["editor"] = "Lady Helena Carnegie"
        if number == 99:
            record["details"]["collaborator"] = "François Thureau-Dangin"
        record.setdefault("links", []).append(link)
    if number in PRINCETON_BOOKS:
        name, identifier = PRINCETON_BOOKS[number]
        add_link(record, {"kind": "library_catalogue", "credit": "Princeton Theological Seminary",
                          "url": f"https://commons.ptsem.edu/id/{name}", "dpla_id": identifier})
    return record


def variant_table():
    with Path(__file__).with_name("literature_variants.tsv").open(encoding="utf-8") as file:
        return {int(row["publication_id"]): row for row in csv.DictReader(file, delimiter="\t")}


VARIANTS = variant_table()


def verify_variant(number, pub, match):
    """Keep title and date exceptions limited to the precise pair of reviewed records."""
    variant = VARIANTS[number]
    expected = {"title": variant["crossref_title"], **{key: variant[key] for key in
                                                      ("year", "volume", "pages", "authors")}}
    if (pub.get("title") != variant["cdli_title"] or pub.get("year") != variant["cdli_year"]
            or any((match.get(k) or "") != v for k, v in expected.items())):
        raise ValueError(f"Changed source record in reviewed DOI variant {number}")


def scholarly(number, pub, cache, record):
    variant = VARIANTS.get(number)
    if number in DOI or variant:
        doi = variant["doi"] if variant else DOI[number]
        matches = [m for source, m in candidates(cache, number)
                   if source == "crossref" and m["doi"].casefold() == doi.casefold()]
        if len(matches) != 1:
            raise ValueError(f"Expected unique Crossref DOI for {number}")
        match = matches[0]
        title_matches = normalize(match["title"]) == normalize(pub["title"])
        if number == 53709:
            title_matches = (normalize(match["title"]).startswith(normalize(pub["title"]))
                             and match["volume"] == pub["volume"] and match["pages"] == pub["pages"])
        if variant:
            verify_variant(number, pub, match)
        elif not title_matches or match["year"] != pub["year"]:
            raise ValueError(f"Crossref title or year mismatch for {number}")
        if record:
            record["doi"] = match["doi"]
            link = {"kind": "doi", "url": match["url"], "source": "crossref"}
            if match.get("isbn"):
                link["isbn"] = match["isbn"]
            add_link(record, link)
        else:
            record = {"source": "crossref", "status": "confirmed",
                      "basis": "title, year, author and publication context", **match}
            if match["type"] == "book-chapter":
                record["details"] = {"book_title": record.pop("journal"),
                                     "book_isbn": record.pop("isbn", [])}
            if match["type"] == "book" and "journal" in record:
                record["details"] = {"series": record.pop("journal"), "series_issn": record.pop("issn", [])}
            if match["type"] == "journal-article":
                record["journal"] = {"title": record["journal"], "issn": record.pop("issn", []),
                                     "url": record["url"]}
        if variant:
            record["basis"] = "Reviewed DOI match with the edition or section identified in the note"
            record.setdefault("details", {})["match_note"] = variant["note"]
            if variant["kind"] in {"pagination_conflict", "date_variant", "title_variant"}:
                record.setdefault("issues", []).append({"kind": variant["kind"], "detail": variant["note"]})
            if variant["kind"] in {"section_scope", "pagination_conflict"}:
                record["status"] = "asserted"
            if variant["kind"] == "review":
                record["type"] = "book-review"
                if number == MOLINA:
                    record["authors"] = "Manuel Molina"
                    record["pages"] = "143–144"
                    record["details"]["reviewed_publication_id"] = 39298
                    add_link(record, {"kind": "publication_scan",
                                      "url": MOLINA_URL + "#page=2",
                                      "credit": "Journal of the American Oriental Society, CSIC author copy",
                                      "rights_url": "https://www.jstor.org/stable/606761"})
            if number == 19728:
                add_link(record, {"kind": "issue_contents", "url": "https://doi.org/10.1017/S0035869X00033694",
                                  "credit": "Cambridge University Press"})
            if number in JRAS:
                name, year = JRAS[number]
                add_link(record, {"kind": "publication_scan", "url": f"https://archive.org/details/{name}",
                                  "credit": JRAS_CREDIT, "year": year, "scope": "bound journal volume",
                                  "rights_url": ARCHIVE_TERMS})
    if number == 19330:
        record["issues"] = [{"kind": "doi_conflict", "detail": (
            "CDLI links 10.2307/1359648, a different article, The Coronation of Ur-Nammu. "
            "Crossref gives 10.2307/3515937 for Leemans, JCS 20, pp. 34–47."),
            "url": "https://www.jstor.org/stable/1359648"}]
    if number == 53217:
        record["authors"] = "Dietz Otto Edzard"
        record["issues"] = [{"kind": "author_conflict", "detail": (
            "Crossref lists Sibylle Edzard. ISAC gives Dietz O. Edzard for the print volume.")}]
        add_link(record, {"kind": "library_catalogue", "url": "https://isac-idb.uchicago.edu/id/86ace5ae-6a5d-4e29-aab0-281704e38ed2",
                          "isbn": "0802041876"})
    if number in ARTICLE_LINKS:
        url, doi, source, basis = ARTICLE_LINKS[number]
        if record:
            if doi and record.get("doi") != doi:
                raise ValueError(f"Conflicting DOIs for {number}")
            add_link(record, {"kind": "article", "url": url, "source": source})
        else:
            record = {"source": source, "status": "confirmed", "basis": basis, "url": url}
            if doi:
                record["doi"] = doi
        if number == 1654421:
            record.update(authors="R. J. Lau", title="Two Old-Babylonian Tablets: Edited, with a Note",
                          volume="18", pages="363–365", year="1897")
            add_link(record, {"kind": "bibliography", "source": "archive",
                              "url": "https://archive.org/metadata/jstor-592306"})
    return record


def build(pubs, cache, hollis):
    for number, count, pub in sorted(pubs):
        record = national(number, cache) if number in BNF else {}
        record = publisher(number, pub, record)
        if number in SCANS:
            record = scans(number, pub, cache, record)
        if number in (17304, 18242):
            add_link(record, {"kind": "bibliography", "url": RLA_URL})
        if number in CT:
            volume = CT[number][1]
            record = {"source": "etana", "status": "confirmed",
                      "basis": "British Museum series and printed part number on scan",
                      "authors": "L. W. King", "publisher": "Trustees of the British Museum",
                      "url": ct_url(number), "year": pub["year"],
                      "title": f"Cuneiform Texts from Babylonian Tablets, &c., in the British Museum. Part {volume}",
                      "links": [{"kind": "publication_scan", "url": ct_url(number),
                                 "credit": "ETANA Core Texts", "part": volume, "rights_url": ETANA_TERMS},
                                {"kind": "bibliography", "url": "https://etana.org/sites/default/files/coretexts/20250.pdf#page=15",
                                 "scope": "attribution of copies to King"}]}
        record = scholarly(number, pub, cache, record)
        record = additional_sources(number, pub, record)
        if number in (1645589, 1785906, 110387, 117703):
            record["isbn"] = [{1645589: "0300018525", 1785906: "2705336095", 110387: "9789062581375",
                               117703: "9780977914500"}[number]]
        if number == 1790688:
            record["authors"] = "Gábor Zólyomi"
            add_link(record, {"kind": "article", "url": "https://harjournal.com/wp-content/uploads/harassets/hara202001-00001.pdf",
                              "rights": "CC BY-NC 4.0", "credit": "Hungarian Assyriological Review"})
        if number == 30694:
            add_link(record, {"kind": "publication_scan", "url": "https://urkesh.org/EL2/Buccellati_1966_The_Amorites_Part_1.pdf",
                              "credit": "Urkesh", "part": "1"})
        if number == 53931:
            record["details"] = {"degree_awarded": "2014-04-30", "institution": "Università degli Studi di Napoli L’Orientale"}
        if number == 1645589:
            record["authors"] = "Briggs Buchanan"
            add_link(record, {"kind": "publication_scan", "url": "https://babylonian-collection.yale.edu/sites/default/files/files/Buchanan1981.pdf",
                              "credit": "Yale Babylonian Collection"})
        if number == 28140:
            record["isbn"] = ["8875973849"]
            record["details"] = {"isbn_source": "https://www.academia.edu/10125249/Testi_amministrativi_Neosumerici_del_British_Museum_BM_13601_14300_Materiali_per_il_Vocabolario_Neosumerico_22_Bonsignori_Editore_Roma_2003_248_pp_XXXIV_pl_ISBN_88_7597_384_9"}
        if number == 1643628:
            record["details"] = {"microfilm_order": "76-27,824", "type": "dissertation"}
        if str(number) in hollis:
            for link in hollis[str(number)]:
                if not record:
                    record = {"source": "hollis", "status": "confirmed",
                              "basis": "Harvard Library catalogue match by title and edition or series",
                              "url": link["url"], "title": link["title"]}
                add_link(record, link)
        serial = journal(pub)
        if serial:
            if not record:
                record = {"source": "serial_registry", "status": "asserted",
                          "basis": "journal abbreviation only, serial-level match",
                          "url": serial["url"], "scope": "journal"}
            record["journal"] = serial
        if not record:
            continue
        if record.get("pages", "").isdigit():
            record["details"] = {**record.get("details", {}), "first_page": record.pop("pages")}
        if any(isbn(v) != v for v in record.get("isbn", [])):
            raise ValueError(f"Invalid ISBN in {number}")
        yield {"publication_id": number, **record}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--hollis", type=Path)
    args = parser.parse_args()
    pubs = publications(args.cdli)
    hollis = json.loads(args.hollis.read_text()) if args.hollis else {}
    records = list(build(pubs, args.cache, hollis))
    args.output.parent.mkdir(exist_ok=True, parents=True)
    with args.output.open("wb") as fh, gzip.GzipFile(fileobj=fh, mode="wb", mtime=0, filename="") as out:
        for record in records:
            out.write(json.dumps(record, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode() + b"\n")
    counts = {number: count for number, count, _ in pubs}
    for scope in ("publication", "journal"):
        matched = [r for r in records if r.get("scope", "publication") == scope]
        print(scope, len(matched), sum(counts[r["publication_id"]] for r in matched))
    print("Sources", collections.Counter(r["source"] for r in records))


if __name__ == "__main__":
    main()
