# Editions and catalogue links

A Girsu `source` identifies the local witness. A project and `text_id` identify an edition. A word reference belongs to that edition. Keep all three when citing a reading, together with the local span and the edition's archive digest or page date. Two projects may draw on the same transcription or glossary. Agreement alone gives no independent attestation.

## Two vocabulary databases

The [ordinary vocabulary](../lexical/README.md) selects editions by matching P numbers. The [names source builder](../names/sources.py) copies that database and imports reviewed *Nisaba* 33 editions under their local keys. It retains the archived IDs in the ORACC records. The names index maps them through `source_text`. Use the derivative with the names index built from it. Its `name_sources` metadata records the parent header, builder and table hashes and the imported pairs.

[The concordance](../names/nisaba.tsv) covers 331 publication pairs. Compare Földi and Molina, [CDLB 2023:3, §4, pp. 16–36](https://cdli.earth/articles/cdlb/2023-3.pdf). The 328 imports require a unique title and museum match, Ur III Girsu provenance, agreement on tablet and envelope and clean exact words on at least two lines. No. 463 has one such line. No. 585 has conflicting provenance and catalogue evidence. No. 862 has an object discrepancy involving the envelope. These three remain comparisons.

CDLI retirement is a separate observation. The December 2026 review found 329 matching links. For no. 779, [P361799](https://cdli.earth/artifacts/361799) matches ePSD2 P517954 by publication, museum number and text. CDLI lists P517955 as retired, which the archive assigns to no. 780. The index uses P517954 for the edition and leaves the retirement link blank.

## Reading the evidence

- The Ur III glossary and the master dictionary share 460 complete
  headwords with a common spelling. Of 138,894 distinct Ur III name
  references tested, 19,737 also occur at **that word** in the master
  glossary. All 19,737 agree on the complete headword. A shared form
  and a shared word are distinguished in the result. For example,
  P100145.9.3 has Nanna while another entry for the writing gives
  Inanak. The projects share data, so the two annotations cannot be
  counted as two independent witnesses.
- The [GDL overlay](../names/authorities.py) checks nested signs in the three administrative exports for queries, remarks and collations omitted from the lemma fragment. It retains the project, reference, node, form, sign and flag. Inspect the marks alongside the original reading.
- [Two-spelling support](../names/agreement.py) requires more than an OGSL sign equation. Both complete forms must agree in entry and sense, with a supported spelling on another source. The names index records `attested_variant` while the lexical conflict remains available.
- [Web comparisons](../names/revised.tsv) retain the archived and later ePSD2 analyses with page hashes. At [P107040.7.10](https://oracc.museum.upenn.edu/epsd2/admin/ur3/P107040#P107040.7.10) the export gives Si.mu with effective class SN and the page gives Simu with PN. The 37 selected comparisons are a targeted sample.
- [Section comparisons](../names/sections.tsv) retain complete matching numbered sections when ordinary alignment leaves the word ambiguous. The 21 candidates comprise seven matches on the same medium, six medium disagreements and eight seals whose edition lacks an explicit surface label.
- [Seal links](../names/seal_links.tsv) require the same unqualified S number in both CDLI snapshots. The 29 pairs undergo a further check of the full legend, labels, columns and clean word alignments on the impression. A supported impression reading supplies a candidate on the composite. See [Firth on grouping impressions](https://cdli.earth/articles/cdln/2014-26).
- [Royal comparisons](../names/royal.py) keep [ETCSRI](https://oracc.museum.upenn.edu/etcsri/index.html) and [ePSD2 royal](https://oracc.museum.upenn.edu/epsd2/royal/) separate. Composite links use explicit P–Q concordances. Exemplars require agreement between the projects, the RIME publication and a unique matching two-line sequence. Each project supplies its own word and glossary evidence. Exemplar and temple parallel comparisons remain candidates. Inspect the local evidence separately for a supported composite reading.

## BDTNS references

Preserve all six digits. The ePSD2 catalogue supplies the initial links. [Additional references](../names/bdtns.tsv) retain the source row and raw value from CDLI or Sumerian Networks. In all, 16,692 sources have a link, including 362 added by the two catalogues. The [review](../names/bdtns-review.tsv) records 42 observations on 21 disputed sources. For P108803, 028383 matches DAS 004 and AO 24072. Molina gives 000682 as a possible parallel. The index retains both and omits a preferred URL. A blank page records the observation at review time.

The [spelling comparisons](../names/bdtns-spellings.tsv) check 125 selected final words against the printed face, column and line on the individual BDTNS pages. The locator distinguishes case differences. For [031716](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=031716), obverse i 9, compare A-geštin-na with the final word of the local field expression. A catalogue match alone supplies no word evidence. The comparisons preserve the occurrence's own status.

Credit the [Database of Neo-Sumerian Texts](https://bdtns.cesga.es/), © Manuel Molina Martos, CSIC, and the contributors named on each record. The [copyright notice](https://bdtns.cesga.es/extras/doc/2011_12_20_Copyright_BDTNS.pdf) permits nonprofit teaching, learning and research use of Molina's material with acknowledgement and citation. Other owners' terms apply separately. Keep downloaded pages and texts outside the distribution.

- [031716](https://bdtns.cesga.es/031716), [031800](https://bdtns.cesga.es/031800) and [031863](https://bdtns.cesga.es/031863) credit B. Lafont and F. Yıldız, TCTI 1 (1989), nos. 723, 877 and 988, with revisions by R. de Maaijer and B. Jagersma (CDLI), M. Molina (BDTNS) and, for 723, J. Arrojería. [017057](https://bdtns.cesga.es/017057) credits de Maaijer and Jagersma, revised by Molina.
- [039504](https://bdtns.cesga.es/039504) credits N. Borrelli, *Managing the Land*, diss. no. 10 (2013), revised by J. Arrojería (2015) and M. Molina (2018). The comparison uses the revised BDTNS edition.

Of 125 comparisons, 81 agree and five differ in case. Another 24
have `na-kab-tum-ta` against local `na-gab₂-tum-ta`. In P317633 the
remaining 15 have `tukur₂` against local `gu₇`. See `differences` on
m63. The matching preceding field marker remains separate from the
disputed word.

## Build and query

Run from the repository root with the eight pinned ZIPs in `../resources`. See [lexical sources](../lexical/SOURCES.md) for attribution and [lexical pins](../lexical/build.py) for the six vocabulary archives. The [royal pins](../names/royal.py) cover the two additional CC0 JSON releases. Credit ORACC, the ePSD2 editors, the ETCSRI project at Eötvös Loránd University and the underlying editions. Check the individual export notices for reuse.

```sh
base=../girsu-lexical.sqlite3
lex=../girsu-name-sources.sqlite3
db=../girsu-names.sqlite3
res=../resources
python3 -m lexical --db "$base" verify
python3 -m names.sources --lexical "$base" --output "$lex" --resources "$res"
python3 -m names --lexical "$lex" --db "$db" build --resources "$res"
```

Search defaults to supported occurrences. Use `--status all` to see open cases. With an edition scope, the project, text, word and alternate label must match the same comparison. A BDTNS number selects the document.

```sh
lookup() { python3 -m names --lexical "$lex" --db "$db" search --status all "$@"; }
lookup --source P361799 --text-id P517954
lookup --edition-scope web --word P107040.7.10 --alternate Simu
lookup --edition-scope exemplar --source P226246 --text-id Q000966
lookup --source P110592 --bdtns 031716
```

## Verification

The build uses the compact tables. Recheck the archive evidence locally with the variables above. The Nisaba command reports 331 publication pairs and three withheld cases. The GDL comparison succeeds silently when the tables match.

```sh
python3 -m names.validation.nisaba --lexical "$lex" --archive "$res/epsd2-admin-ur3.zip"
python3 -m names.validation.sections --lexical "$lex" --archive "$res/epsd2-admin-ur3.zip"
python3 -m names.validation.agreements --db "$db" --lexical "$lex" --resources "$res"
python3 -m names.validation.gdl --resources "$res" > ../gdl-check.tsv
gzip -dc names/gdl.tsv.gz | cmp - ../gdl-check.tsv
```

For the external checks use private snapshots. Credit [CDLI](https://cdli.earth/) for the identifiers and metadata. The [2022 catalogue](https://github.com/cdli-gh/data/tree/f90ba9d295c1266bde300c0ea8ea4442a8158d3d) and [Sumerian Networks export](https://github.com/niekveldhuis/sumnet/blob/5a574dfed8d58d8c339af6cd62c3175968d40d44/QUERY_catalogue.txt) are pinned by uncompressed SHA-256 in the validators. The [Ur III Girsu selection](https://cdli.earth/search?limit=1000&f%5Bprovenience%5D%5B%5D=Girsu+%28mod.+Tello%29&f%5Bperiod%5D%5B%5D=Ur+III+%28ca.+2100-2000+BC%29) from 26 December 2026 has 30,227 records. Follow CSV pagination in order, preserving bytes and keeping the header once. A later selection may differ.

```sh
python3 -m names.validation.seals cdli_cat.csv.gz cdli-2026-12-26.csv "$lex"
python3 -m names.validation.catalogue --lexical "$lex" --cdli cdli-2026-12-26.csv --sumnet QUERY_catalogue.txt.gz
python3 -m names.validation.revisions names/revised.tsv web-pages
python3 -m names.validation.bdtns_spellings --db "$db" --lexical "$lex" bdtns-pages/*.html
```

Use `Pxxxxxx.html` filenames for ORACC pages. For the publication and retirement checks add `--pdf`, `--html`, `--catalogue` and `--cdli` to the Nisaba command with the article PDF, article HTML, dated CSV and directory of CDLI artifact pages respectively. Check the reported omissions. The disputed BDTNS references require manual review of publication, museum, remarks and text against the local witness.
