# Linguistic citations across the Girsu corpus

[Abraham Hendrik Jagersma, *A Descriptive Grammar of Sumerian*](https://hdl.handle.net/1887/16107)
is a doctoral dissertation defended at Leiden University on 4 November 2010.
Its bibliographic key is BDTNS B006242. The university supplies the
[open PDF](https://scholarlypublications.universiteitleiden.nl/download/1887/16107/2?col=81522199220002711&col=81522199240002711).
These links were checked on 2026-12-26. The source remains under the
university's thesis deposit agreement. Only factual reference locators,
original topic labels and brief editorial notes are distributed here.

## Using the index

The 407 records have 656 citation links to 652 distinct matched parts of
references, including four with a competing assignment. Each brings together the printed
page, section, example number when applicable, cited edition or inventory,
tablet line locator when printed, and a direct link to the page in the PDF.
The references point to linguistic evidence, sometimes only one spelling.
They do not supply a full text, a new excavation site or a new date.
There are 466 links with a numbered example. The example begins a page
earlier for 31 of these. Follow `example_start_url` in those cases.

Search by the printed page bearing the citation and its section, example
or both. For instance, `Jagersma 2010 p. 314 §12.3 ex. 13b` finds P111433,
while `Jagersma 2010 p. 314 ex. 13c` finds P145720. The suffix matters.
Page numbers in the parenthesized edition belong to that edition.

The grammar cites NG 46 lines 4 and 5 on pp. 16, 33, 375 and 555.
The [NSGU II heading](https://publikationen.badw.de/de/009605841/009605841.pdf#page=83)
and [III concordance](https://publikationen.badw.de/de/009605842/009605842.pdf#page=18)
identify ITT III² 6416 (P111307). The CDLI assignment to ITT III² 6410
(P111305) remains a candidate for each passage. Compare
[p. 375, ex. 75](https://scholarlypublications.universiteitleiden.nl/download/1887/16107/2?col=81522199220002711&col=81522199240002711#page=402)
and [p. 555, ex. 22](https://scholarlypublications.universiteitleiden.nl/download/1887/16107/2?col=81522199220002711&col=81522199240002711#page=582)
for two analyses of the same clause.

## Coverage and limitations

Jagersma explains his sigla in §1.3.2 and pp. xviii–xxv. The index covers
all 656 parenthetical references ending in `L; 21` in the reviewed PDF.
Here L means Lagash, 21 the approximate century BCE associated with Ur III.
Two further references on p. 405 name Lagash in prose. Fifteen additional
locators have other place or century codes and match a specific edition
number in the corpus. These retain the printed codes, even the anomalous
4 and 11. The supplementary search was selective. It does not claim to
resolve every implicit reference in the dissertation.

Six citations compare sets of texts. The index splits these into 18
independently matched parts, preserving the original grouping. An equals
sign here cannot establish object identity. Of 685 parts in total, 33
remain unassigned, including references to Gudea's cylinder, items absent
from this corpus and possible matches for which page information is
insufficient. Compare the parenthesized citations with the short locators
in `jagersma.tsv`. The table regularizes whitespace and removes surrounding
prose. It preserves punctuation in the reference, including primes.

The evidence includes 630 asserted links, 24 candidates and two confirmed
component registrations. The latter are BM 20876a and 21867a. In the
2014 British Museum data, the suffix is corroborated by the CDLI accession,
museum registration and case description. The confirmed match refers only
to that component. ORACC supplies three explicit alternative designations
on four links, including a candidate concerning casts. Four links use the
printed NSGU concordance discussed above. All other references
are matched by CDLI edition and locator or an explicitly named inventory.
The ten differing place tags, five differing century tags, cast reference,
two page-only references and two conflicting page locators are candidates.
AO 8091 agrees on museum number, but Jagersma gives MCS 6 where CDLI
and BDTNS give MCS 8. This discrepancy is retained. The highest supported
match on a record sets its status. Each individual link carries its own.

## Rebuilding

Run from the repository root. The pipeline uses the current CDLI snapshot,
the `bm`, `oracc` and `edition_nsgu` evidence files,
and the reviewed `jagersma.tsv`. It requires only the standard library.
The optional paths are `--cdli`, `--evidence-dir` and `--output`.

```sh
python3 -m enrichment.acquire.current --output /tmp/girsu-current.jsonl.gz
python3 -m enrichment.acquire.jagersma --cdli /tmp/girsu-current.jsonl.gz --show-unmatched
python3 -m unittest enrichment.tests.test_jagersma
```

To audit the locator table against a local copy of the university PDF,
use Poppler's `pdftotext -layout` through the command below. The checker
verifies the PDF digest, the running heads and the list of examples that
span two pages. It reads pages 28–754 in the PDF, corresponding to printed
pages 1–727. The optional `--output` writes a fresh locator table for
comparison. Changes in text extraction or PDF pagination require review.

```sh
python3 -m enrichment.acquire.jagersma_source /path/to/Leiden-full-text.pdf
```

SHA-256 of the consulted PDF is
`2e14f1fa214d1360fba205bd7cb0eb85bb9b4b594a16635c5188edf03fa0cc36`.
