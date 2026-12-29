# Falkenstein’s court records

The Bavarian Academy published Adam Falkenstein’s *Die neusumerischen Gerichtsurkunden* in Munich in three parts. The publisher’s scans were checked on 27 December 2026 and carry [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/legalcode.de). The evidence records page links and catalogue facts, with English topic summaries and historical readings. The source images remain with the publisher.

* [I, Einleitung und systematische Darstellung](https://publikationen.badw.de/de/009605840), 1956, new series 39, BDTNS B007653. Add 12 to the printed page for the PDF.
* [II, Umschrift, Übersetzung und Kommentar](https://publikationen.badw.de/de/009605841), 1956, new series 40, BDTNS B000332. Add 6 for numbered text pages.
* [III, Nachträge und Berichtigungen, Indizes und Kopien](https://publikationen.badw.de/de/009605842), 1957, new series 44, badw:009605842. Subtract 1 from printed index or addenda pages. Plates 1–21 occupy PDF pages 179–199.

## Rebuild

From the repository root run `python3 -m enrichment.acquire.edition_nsgu`. Add `--scans ../cache/editions/tmp/pdfs` to verify all three PDF digests. The offline exporter reads the normalized CDLI evidence and the four adjacent TSV tables. The command `python3 -m unittest enrichment.tests.test_edition_nsgu` compares the result with the released file.

I used searchable text to locate entries and checked the printed concordances, corrections and plate assignments against the scans. These tables cover 192 in-scope numbered editions and 228 additional references on 154 other tablets. Further comparative references can occur outside the indexed passages.

* `edition_nsgu.tsv` stores the printed numbers, anchors, historical date headings, topic summaries, volume III indexes and copies. In the volume I references from index C, suffixes f and ff continue to following pages. The token 67n3 means note 3 on page 67, and 67a6 includes the page and note 6. Plate pointers remain distinct from the 163 actual hand-copy locations on 160 tablets. Most of the copies illustrate selected lines.
* `edition_nsgu_mentions.tsv` distinguishes citations from passages with transliteration and translation. Repeated mentions retain their specific contexts.
* `edition_nsgu_citations.tsv` indexes 198 earlier references in 86 headings of volume II. These references are attributed to Falkenstein. The work table `edition_nsgu_works.tsv` gives the basis for each work association. Keys beginning with `nsgu:`, `za:` and `pratt1918:` identify local bibliographic locators. Nine references have no secure key and one has a candidate key.

## Disagreements

NSGU II no. 46 belongs with ITT III 6416 (P111307). No. 200 explicitly identifies HLC 381 on plate 143 (P110250). The two displaced CDLI links on P111305 and P110019 remain visible. For no. 109 the printed equation of Bab III plate VII no. 19 and L 9009 raises a possible correspondence between P133621 and P502343. The three competing records carry no transferred editions or resources. All physical observations, including the three originals reported missing in the 1956 preface, retain their historical scope.

The addenda identify L 11061 as a textual duplicate of no. 209 with variants. The two records remain separate. The 11 joins describe printed component designations. Date headings and suggested reconstructions represent the author’s readings.
