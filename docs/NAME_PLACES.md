# Geographical names

In [P100173](https://oracc.org/epsd2/admin/ur3/P100173), word
`P100173.5.2` has the written form `gir₂-su{ki}` and the Ur III headword
`Ŋirsu[1]SN`. The latter links to `Girsu[1]SN` in ORACC Geonames,
[Pleiades 912855](https://pleiades.stoa.org/places/912855) and CIGS entry
`GIR`. The label `Girsu` is an additional search term. The place mentioned
in a text, the place of an accounting operation and the tablet's findspot
are separate questions.

For a round trip through two different headwords, run
`python3 -m names search --source P109985 --gazetteer cigs:SUS`.
The same query accepts `geonames:Susa[1]SN` (quote it in the shell) or
`https://pleiades.stoa.org/places/912936`. Entry 3 records the origin
as `szuszin{ki}-ta` (Šušin) and entry 7 the destination as
`szuszin-sze3` (Susa). Use `python3 -m names report` for current
supported and linked counts by tag and origin.

The [Ur III glossaries](https://oracc.museum.upenn.edu/epsd2/admin/ur3/hub.html)
supply the [QPN](https://oracc.museum.upenn.edu/doc/help/languages/propernouns/)
tags SN (settlement), GN (land or other geographical name), FN (field),
AN (agricultural locus), QN (urban quarter) and WN (watercourse).
Multiword names such as `ašag Lagaš[1]FN` in P204777 have their own
classification. A settlement named within a field name cannot locate
that field. The same second word `e₂-gibil₄-le` appears in the agricultural
locus `idub E₂.gibil₄.le[1]AN` (P100951) and the field
`ašag E₂.gibil₄.le[1]FN` (P102106).

Nested mentions retain their own bounds. In P119742 m7 the word
`idigna` is separately recorded and directly classified WN, with a
reference to the Tigris. This gives no location to the enclosing m6.
With no separate Girsu mention, an additional settlement word inside a
longer place name remains a candidate. The same applies to a constituent
whose class differs from the enclosing geographical PSU.

On the reverse of [P206561](https://cdli.earth/P206561), line 1 reads
`sze a-sza3 es3-sa2 <<es3-sa2>>`. The phrase `ašag Es₃.sa₂[1]FN`
covers `P206561.9.2` and `.3`. Its second word has a PN annotation.
It remains searchable as a constituent. The deleted repetition contributes
no second occurrence.

Word boundaries can also differ within a complete external phrase.
At `P102047.6.4–5`, ORACC's settlement name has two members and
the Girsu witness has one token, `e2-duru5-{d}nin-mar{ki}-ta`.
The token is indexed once, with both members in order. Conversely,
`P102230.39.1–2` covers three local tokens. The full expression
is a field name. The watercourse classification on its second member
stays visible through `--pos FN --component-pos WN`.

The same scope limits apply across token boundaries. In P101930 an
externally annotated village name occurs within the longer institutional
expression m3. The village has its own bounds and does not inherit
the role of m3. In P209804 the complete phrase covers m13, whose
classification is withheld. The external SN reading remains a candidate.

In the current lexical index the QN readings of `eridu{ki}`
in P128461 and P205057 come from the wider dictionary. There are no
direct QN annotations in the indexed Girsu texts. A geographical tag
can also lack a citation form. For example, P110944.14.3 gives
`eridu{ki}` as GN with no headword. Search
`--source P110944 --status unresolved --pos GN` to see the tag.
It supplies neither an identification nor a gazetteer link.

## What was checked

[The reviewed table](../names/geography.py) keys on the full Ur III
headword, including the guide word. Each row cites a Pleiades place and,
where present, the exact ORACC Geonames headword and CIGS site code.
The 36 Ur III entries (29 SN, 4 GN, 3 WN) reference 31 Pleiades places.
All 25 distinct ORACC Geonames references and 24 CIGS citations agree
on the corresponding Pleiades identifier. These checks verify references.
The sources can share data and their agreement gives no independent
estimate of historical accuracy. The build reuses the table offline.
New occurrences can match existing entries. New identifications require
review.

The vocabulary build's 2022-12-07 QPN JSON and the dedicated 2024-08-14
place and watercourse glossaries share 5,221 exact geographical headwords,
including all 36 reviewed entries. The JSON has 16 further headwords and the
HTML has 10. Local IDs differ. An HTML glossary ID cannot stand in for
the corpus annotation's own reference.

- [Sumerian Networks VI](https://niekveldhuis.github.io/sumnet/PartVI-GeographicNames.html)
  explores fuzzy matching of Drehem place names. Tests check its examples
  Umma, Isin, Anšan, Zabalam and Eridug against the five cited texts in
  the Ur III archive. Similarity scores never license a link. Even
  `Eridug[3]SN` and `Eridug[1]SN` differ.
- [Pleiades 912909](https://pleiades.stoa.org/places/912909)
  gives the connection between Niŋin and Tell Zurghul.
  [ETCSRI Q004347, i 4](https://oracc.org/etcsri/Q004347) supports the
  regional labels Sumer and Akkad in P121768. River links follow ePSD2
  [Idigna](https://oracc.museum.upenn.edu/epsd2/cbd/sux/o0045101.html)
  and [Buranun](https://oracc.museum.upenn.edu/epsd2/cbd/sux/o0043677.html).
  No boundaries, river courses or coordinates are transferred.
- [Alivernini, Greco and Widell](https://doi.org/10.1080/14614103.2026.2680740)
  discuss canals named for Girsu (DAS 20, P108817) and Ninŋirsuk
  (ITT 5 06989, P111699). ORACC tags the names inside these expressions
  SN and DN respectively. The canal itself gets no settlement link.
- [Edzard and Farber, RGTC 2 (1974)](https://reichert-verlag.de/media/catalogues/TAVO-Verzeichnis.pdf#page=16)
  lists attestations and spellings separately from proposals for
  locating places. See [Röllig on the design of the repertory,
  pp. 534–535](https://archiv.ub.uni-heidelberg.de/propylaeumdok/1057/1/Roellig_Der_Tuebinger_Atlas_1974.pdf#page=4).
  Its entries were consulted indirectly through [Al Mutawali and Salman on Urbilum,
  pp. 115–117, n. 30](https://arch.uokufa.edu.iq/wp-content/uploads/2020/12/10_MutawalliSalman_4_11_2020.pdf#page=7)
  and [Englund on Hurti and Kimaš, n. 11](https://cdli.earth/files-up/publications/englund2004b.pdf#page=3).
  Urbilum has a reference to Arbela. The competing proposals for Hurti
  and Kimaš remain open. No full-text RGTC concordance was available.
- A well-attested spelling can still have an uncertain location.
  `Guʾabak[1]SN` has 446 supported Girsu mentions in the default view,
  including `P100304.11.1`. [Iacobucci et al.](https://iris.uniroma1.it/retrieve/027304a2-9ca8-41e8-9cd3-e4a1b29b966e/Iacobucci_Geomorphology_2022.pdf#page=8)
  treat the proposed Guabba site as hypothetical. For `Simurrum[1]SN`
  (`P104882.12.2`), [Patterson (2018), nn. 431–433](https://fileserver-az.core.ac.uk/download/pdf/219381553.pdf#page=162)
  reviews competing proposals. Both headwords remain searchable without
  gazetteer links.
- ORACC's `pl_id` can be a placeholder (Garšana, `000002`). ORACC
  and CIGS both associate Larak with [Tell Wilaya](https://pleiades.stoa.org/places/762762282),
  whose Pleiades record leaves its ancient name open. The table excludes
  these cases and the tentative [Tummal association](https://pleiades.stoa.org/places/531025067).
  [Dilmun](https://pleiades.stoa.org/places/912837) has a regional GN link
  only, despite the SN tag in ORACC Geonames.

## Sources and repeatable checks

The reference files are optional for testing. To repeat the identifier
checks, put the following files in one directory and set
`GIRSU_GAZETTEERS` to it. The table contains citations only. Consult the
original datasets for licence terms, accuracy flags and geographic data.

- ePSD2 Ur III [Places](https://oracc.museum.upenn.edu/epsd2/admin/ur3/cbd/qpn-x-places/onebigfile.html)
  and [Watercourses](https://oracc.museum.upenn.edu/epsd2/admin/ur3/cbd/qpn-x-waters/onebigfile.html).
  Save the two XHTML exports as `qpn-x-places.html` and `qpn-x-waters.html`.
- ORACC, [Geographical Names in Oracc](https://oracc.museum.upenn.edu/json/geonames.zip),
  `geonames.zip`, CC0. Checked `geonames/gloss-qpn.json` dated 2026-08-17.
- The Pleiades Contributors, [Pleiades GIS export](https://atlantides.org/downloads/pleiades/gis/),
  `pleiades_gis_data.zip`, [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/).
  Checked the place and name records dated 2026-12-21.
- Rune Rattenborg, Carolin Johansson, Nils Melin-Kronsell, Seraina Nett,
  Gustav Ryberg Smidt and Jakob Andersson, [CIGS 1.7](https://doi.org/10.5281/zenodo.14568765),
  `cigs_v1_7_20241215.csv`, [CC BY-NC-SA 4.0](https://github.com/glow-gh/cigs#formal).
  Each cited site has accuracy 3, a rating of its position.

Set `GIRSU_ORACC_ZIP` to the lexical build's Ur III ZIP to test specific
word references. Set `GIRSU_NAMES_DB` and `GIRSU_LEXICAL_DB` to the two
SQLite files for the accounting, field, quarter and canal cases.
Run `python3 -m unittest discover -s tests -p test_geography.py -v`.
A changed upstream entry warrants checking its current scholarly description
before editing the table and rebuilding the names index.
