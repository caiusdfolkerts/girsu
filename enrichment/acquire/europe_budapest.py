"""Two separate circular Girsu tablets in Everling's comparison of the Amherst collection."""
import argparse
from pathlib import Path

from ..common import ROOT, p_number, read, sha, write

SOURCE = "europe_budapest"
URL = "https://real-j.mtak.hu/29878/1/speciminia_19-20.pdf"
BIB = "https://bibliografia.szepmuveszeti.hu/honlap_gyujtemenyi_osztalyok/Egyiptomi_Gyujtemeny.pdf"
BIB_SHA256 = "2e5ba97d7c499c62094a0a1147cf8453bd39b12499489eec1d3ed776ca2bed65"
TITLE = "The modern history of a Sumerian tablet"
CREDIT = "János Everling"
RIGHTS = "Copyright retained by author and publisher. Link only."
TARGETS = {
    100858: (27, "MHBA 51.2392", 8213, "020"),
    114423: (969, "Anonymous 114423", 21545, "203"),
}


def check(row):
    collection, inventory, book, number = TARGETS[row["id"]]
    keys = {(p["publication_id"], p.get("exact_reference"), p["publication_type"])
            for p in row["publications"]
            if p["entity_id"] == row["id"] and p["publication_id"] == p["publication"]["id"]}
    if ({c["collection_id"] for c in row["collections"]} != {collection}
            or row["museum_no"] != inventory or (book, number, "primary") not in keys
            or (row["id"] == 100858 and (51810, "7ff. 02", "history") not in keys)):
        raise ValueError(f"Check Amherst link for {p_number(row['id'])}")


def record(pid):
    article = dict(key="everling:specimina-nova:19:25", title=TITLE, year="2005", authors=CREDIT,
                   designation="Specimina Nova XIX, pp. 25–30", url=f"{URL}#page=31")
    details = dict(retrieved="2026-12-27", source_credit=CREDIT, rights=RIGHTS,
                   historical_collection="Lord Amherst of Hackney", form="circular",
                   column_count=4, comparative_object=p_number(114423 if pid == 100858 else 100858))
    row = dict(source=SOURCE, source_id=p_number(pid), details=details, status="confirmed",
               object=dict(provenience="Girsu"))
    if pid == 100858:
        row.update(url=article["url"], basis="Explicit concordance on pp. 25 and 28, confirmed by the museum bibliography")
        row["object"].update(collection="Museum of Fine Arts, Budapest", department="Egyptian Department",
                             museum_no="51.2392", preservation="Damaged upper and lower portions. Early copy preserves lost readings.")
        row["identifiers"] = [dict(scheme="amherst", value="20", url=f"{URL}#page=34")]
        details.update(registered_year=1951, registered_year_source="p. 27",
                       bibliography_url=f"{BIB}#page=54", bibliography_sha256=BIB_SHA256,
                       earlier_publication="BMHBA 90–91 (1999), no. 2",
                       condition_comparison="1908 copy and observations in 2005, p. 29",
                       inventory_card_reference="Oroszlán and Dobrovits 1947, p. 14, no. 32",
                       catalogue_mark="50 on upper broken obverse",
                       candidate_acquisition=dict(status="candidate", year=1940,
                                                  auction_lot="1069", source="p. 28, nn. 23–24"))
        row["publications"] = [dict(article, type="discussion", reference="pp. 25–29, appendix 1")]
        row["issues"] = [dict(kind="acquisition_review", detail=(
            "The 1940 lot identification rests on a possible reading of the mark as a reserve price. "
            "Everling leaves the route from the Amherst collection open. The 1951 date is for registration."))]
        row["resources"] = [dict(kind="hand_copy", face=face, url=f"{URL}#page=34",
                                 credit="T. G. Pinches, reproduced by János Everling", rights=RIGHTS,
                                 section="p. 28, appendix 1") for face in ("obverse", "reverse")]
    else:
        row.update(url=f"{URL}#page=35", basis="Explicit MVN 5, no. 203 and agreement with CDLI's date and collection")
        details.update(edition_year_label="Šū-Suen 8", source_location="pp. 29–30, appendix 2")
        row["publications"] = [dict(article, type="edition", reference="pp. 29–30, appendix 2",
                                    url=row["url"])]
        row["resources"] = [dict(kind=kind, url=row["url"], credit=CREDIT, rights=RIGHTS,
                                 section="pp. 29–30", **extra)
                            for kind, extra in (("transliteration", {}), ("translation", {"language": "en"}))]
        row["issues"] = [dict(kind="reading_review", detail=(
            "The indexed text of the first two livestock counts in column i differs from CDLI. "
            "The printed readings and original copy require comparison before changing any quantities."))]
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "evidence")
    parser.add_argument("--verify-cache", type=Path)
    args = parser.parse_args()
    if args.verify_cache and sha(args.verify_cache / "budapest-biblio.pdf") != BIB_SHA256:
        raise ValueError("Check museum bibliography")
    found = set()
    for row in read(args.cdli):
        if row["id"] in TARGETS:
            check(row)
            if row["id"] in found:
                raise ValueError("Repeated Amherst tablet")
            found.add(row["id"])
    if found != TARGETS.keys():
        raise ValueError("Missing Amherst tablet")
    print(write(args.output_dir / f"{SOURCE}.jsonl.gz", (record(pid) for pid in sorted(found))), SOURCE)


if __name__ == "__main__":
    main()
