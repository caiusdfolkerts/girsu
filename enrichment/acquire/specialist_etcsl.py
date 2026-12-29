"""Cross-reference the ETCSL edition explicitly named by ePSD2."""
import argparse
import gzip
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--oracc", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    base = "https://etcsl.orinst.ox.ac.uk/cgi-bin/etcsl.cgi?text="
    credit = "J. A. Black, G. Cunningham, J. Ebeling, E. Flückiger-Hawker, E. Robson, J. Taylor and G. Zólyomi"
    ref = {"scope": "composite", "target": "Q000333", "credit": credit,
           "rights": "Copyright ETCSL authors. Links only."}
    with gzip.open(args.oracc) as stream:
        matches = [row for row in map(json.loads, stream)
                   if any(x.get("target") == "Q000333" and "ETCSL 1.1.2" in x.get("publication_history", "")
                          for x in row.get("relations", []))]
    if len(matches) != 1 or matches[0]["source_id"] != "P492733":
        raise ValueError("Check the explicit ePSD2 witness link and ETCSL designation")
    url = base + "c.1.1.2&display=Crit&charenc=gcirc"
    row = {"source_id": "P492733", "source": "specialist_etcsl", "status": "asserted",
           "basis": "ePSD2 Q000333 names this witness and ETCSL 1.1.2", "url": url,
           "details": {"witness_source": "https://oracc.museum.upenn.edu/epsd2/literary/Q000333",
                       "credits": "https://etcsl.orinst.ox.ac.uk/edition2/credits.php"},
           "publications": [{"key": "etcsl:1.1.2", "designation": "ETCSL 1.1.2",
                             "title": "Enki and Ninmaḫ", "type": "composite edition",
                             "authors": credit, "year": "1998–2006", "url": url}],
           "resources": [dict(ref, kind="transliteration", url=url),
                         dict(ref, kind="translation", language="en", url=base + "t.1.1.2")]}
    with args.output.open("wb") as stream, gzip.GzipFile(filename="", fileobj=stream, mode="wb", mtime=0) as out:
        out.write(json.dumps(row, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode() + b"\n")


if __name__ == "__main__":
    main()
