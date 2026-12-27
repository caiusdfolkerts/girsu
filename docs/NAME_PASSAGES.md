# Published readings and passage references

The [reference code](../names/references.py) connects local occurrences to editions, catalogue summaries and scholarly discussions. Read the citation at its stated scope. A printed line, an entry for a whole tablet and a comparison of headwords provide different kinds of evidence. A reader label can be a short search term or a printed name. The local spelling, editorial marks and [ePSD2 Ur III](https://oracc.museum.upenn.edu/epsd2/admin/ur3/) analyses remain available for comparison.

The tables below are in `../names/`. Local line numbers start at one. Token intervals start at zero and exclude the endpoint. Printed face, column and line labels belong to the cited edition. A passage link requires a unique match on source, category, local bounds and spelling, with further checks on word references and marks where supplied. The [review table](../names/publication-review.tsv) records specific disagreements. A review can also reach a wider expression sharing the same analysis. A disputed field need not affect a personal name within it.

## Reading the evidence

Use the [search function](NAMES.md). The `scope` of a result in
`references` is `passage`, `formula`, `headword`, `document`, `table`
or `dossier`. The last three can refer to the entire text or a group
of passages. A citation alone never supplies the normalized value.

```sh
girsu_names search --reference notizia --source P204404 --status all
girsu_names search --reference cbt2 --source P204404 --status all
girsu_names search --source P379399 --word P379399.38.2 --status all
girsu_names search --reference schrakamp --alternate 'e-dam-DUN{ki}' --status all
```

Run this query from the checkout root with the names database and its lexical source file in the parent directory. Substitute the corresponding lexical filename if necessary. The first query shows the local status alongside each citation. The second retrieves the underlying word analyses.

```sh
sqlite3 -readonly ../girsu-names.sqlite3 <<'SQL'
.headers on
.mode line
SELECT o.source, o.line, o.start, o.end, o.raw, o.status,
       b.code, b.reader_label, b.citation, b.url
FROM occurrence AS o JOIN bibliography AS b ON b.occurrence = o.id
WHERE o.source IN ('P204404','P110327','P319075')
  AND (b.code LIKE 'notizia:%' OR b.code LIKE 'cbt2:%'
       OR b.code LIKE 'george-passage:%' OR b.code LIKE 'alivernini:%')
ORDER BY o.source, o.line, o.start, b.code;
SQL
sqlite3 -readonly ../girsu-name-sources.sqlite3 <<'SQL'
SELECT w.ref, w.form, a.cf, a.gw, a.pos, a.epos
FROM word AS w JOIN analysis AS a ON a.word = w.id
WHERE w.ref IN ('P204404.5.1','P204404.5.2','P110327.9.2',
                'P319075.4.1','P319075.4.2','P319075.29.3')
ORDER BY w.ref;
SQL
```

Several citations can refer to one occurrence. To count distinct occurrences or witnesses, use `count(DISTINCT b.occurrence)` or `count(DISTINCT o.source)` on the first join. The [institutional](NAME_INSTITUTIONS.md), [geographical](NAME_PLACES.md) and [personal](NAME_PEOPLE.md) guides explain the corresponding searches.

## Households, temples and catalogues

- Palmiro Notizia, [JCS 71 (2019), pp. 11–34](https://doi.org/10.1086/703851), supplies the search label *House of Ur-DUN*. The appendix on pp. 26–34 gives 20 editions. `notizia.tsv` checks the museum and publication numbers, local writing and ordered word references. No. 1 has two house expressions. No. 8 names Ur-DUN without the house noun. In P204404 obv. 3, no. 3 on p. 27, the final suffix in `e2 ur-dun-ta` remains visible.
- M. Sigrist, H. H. Figulla and C. B. F. Walker, [*Catalogue of the Babylonian Tablets in the British Museum*, II](https://etana.org/sites/default/files/coretexts/20240.pdf) (1996), © Trustees of the British Museum. The summaries and seal notes have **document scope**. `bm-catalogue.tsv` and `bm-multipart.tsv` check the museum number, edition, local owner, recorded role, witness lines and word references. The second table also checks each separate piece. For P204404, p. 1, BM 15234, no. 429 gives *house of Ur-dun*. The participant names and titles differ. The catalogue index depends on the descriptions and can itself differ from an entry, as for BM 21404 on p. 282. The tables retain short labels and comparison notes.
- Andrew R. George, [*House Most High — The Temples of Ancient Mesopotamia*](https://www.eisenbrauns.org/books/titles/978-0-931464-80-5.html) (1993). A `george` citation compares the complete supported headword with a catalogue entry. A `george-passage` citation in `george.tsv` specifies a tablet. Compare the [BTTo glossary](https://oracc.museum.upenn.edu/btto/cbd/qpn/onebigfile.html) for the distinction between the several Ebabbars. A common name leaves the building open.
- Noemi Borrelli, [*The Household of the ereš-diĝir of Bau*](https://hdl.handle.net/11574/211081) (2021), §2.1 n. 13. `borrelli.tsv` locates the shrine comparisons in HLC 2 2, ITT 3 5280 and HSS 4 54. At HSS 4 54 obv. 7, George no. 430 and Borrelli discuss `e2-gu-la` alongside the ePSD2 reading `egula[prison]N` at P110327.9.2. The institutional reading remains in conflict.
- Zhi Li, [*Support for Messengers*](https://edoc.ub.uni-muenchen.de/28429/1/Li_Zhi.pdf#page=48) (2021), Kinunir beer accounts and n. 130. `li.tsv` distinguishes the fat-house in MVN 6 255 from a possible short personal name in TCTI 1 627. The longer name in WMAH 277 supplies a comparison only.
- Uri Gabbay, [*We Are Going to the House in Prayer*](https://doi.org/10.83354/hkqd-7q96), in D. Ragavan, ed., *Heaven on Earth*, OIS 9 (2013), ch. 10, pp. 236–238, © University of Chicago. `gabbay.tsv` follows the table on p. 236 and nn. 36, 44, 46 and 49. The gate in ITT 5 6823, n. 36, has a settlement analysis in ePSD2. Table order alone cannot establish an itinerary.

## Fields, gardens and watercourses

- Ingo Schrakamp, [CDLN 2014:14](https://cdli.earth/articles/cdln/2014-14), opening discussion. `schrakamp.tsv` records two TCTI passages for comparison with the published writing and the reference to RGTC 2, pp. 3–5. See [geographical names](NAME_PLACES.md).
- Angela Greco, [*An Archive of Pasture Plots from Ur-III Ĝirsu*](https://cdli.earth/articles/cdlj/2021-2), CDLJ 2021:2. `greco.tsv` follows §5 for field and village passages, with §4 cross-references and two tentative comparisons. In P110672 rev. II 2 Greco reads Bazi where ePSD2 has a verb. `greco-labels.tsv` retains 264 personal readings from the English column. Of these, 203 agree with the encoded local token and 61 differ in the edition. Check the [PDF](https://cdli.earth/articles/cdlj/2021-2.pdf) for supplied divine markers and n. 127 for the disputed Inu’u. The passage references follow §5 where the §6 indexes differ.
- Angela Greco, [*Garden Administration in the Ĝirsu Province During the Neo-Sumerian Period*](https://www.academia.edu/37076759/Garden_Administration_in_the_Girsu_Province_during_the_Neo_Sumerian_Period), BPOA 12 (2015), §§3.2–3.3, pp. 183–189. `greco-gardens.tsv` includes the gardens of Kisura and Garšum and narrower spans. P109980.39.2 has a personal tag. Greco, p. 186, distinguishes the area from the garden.
- Sergio Alivernini, [*Nine Unpublished Texts in the Collection of the British Museum*](https://cdli.earth/articles/cdlb/2017-1), CDLB 2017:1, §§3.2–3.6. `alivernini.tsv` records labels from the translation column. At P319075 obv. I 1 the Nabasa canal corresponds to two PN analyses. At rev. II 3′ the field Pirigtur-gin-DU corresponds to a WN analysis at P319075.29.3. Both readings remain available in each case.
- Palmiro Notizia and Alessandro di Ludovico, [*A New Ur III Letter-Order from the Semitic Museum at Harvard University*](https://cdli.earth/articles/cdlb/2012-3), CDLB 2012:3, §§2–2.1 and n. 13. `notizia12.tsv` cites the edition of P405912 and the lists concerning Tiraš. The proposed field at obv. 3 remains a candidate alongside `Tiraš[1]WN`. Obv. 4 retains both Uludi and the occupational reading.
- Edoardo Zanetti, [*Idraulica sumerica*](https://doi.org/10.13133/9788893772914) (2023), [Sapienza Università Editrice](https://www.editricesapienza.it/en/book/8954), [CC BY-NC-ND 3.0 IT](https://creativecommons.org/licenses/by-nc-nd/3.0/it/). `zanetti.tsv` and `zanetti-components.tsv` cite chapter IV dossiers. `zanetti-lines.tsv` uses printed lines or short ranges, with column numbering continuing onto the reverse. `zanetti-gaps.tsv` adds candidate contexts where a local name field is absent and the exact words match. A note may concern a longer expression than the linked component. The index supplies bibliographic addresses and local text only.
- Henri de Genouillac, [*Inventaire des tablettes de Tello*, II/1](https://etana.org/sites/default/files/TOME2-final.pdf#page=20) (1910), p. 16, no. 723. The inventory names the field A-geštin-na at tablet level. `itt2.tsv` identifies 56 local comparisons in P110592, including five with final `-ta`. The inventory supplies no line numbers. Compare the ePSD2 reading `aŋeštinak[vinegar]N` at P110592.12.4.
- The [Cuneiform Digital Library Initiative](https://cdli.earth) and its contributors supply the English basket labels in `basket.tsv` under [CDLI terms](https://cdli.earth/terms-of-use). [P111237](https://cdli.earth/artifacts/111237) credits Guillermo Chóliz for the English translation. All 36 comparisons were checked against CDLI text and translation pairs. The single local token `pisan-dub-ba` covers two ePSD2 words. The catalogue descriptions for P203863 and P206493 give `dub-da`. References to [R. C. Nelson (1976)](https://cdli.earth/publications/1643628) are catalogue concordances.

## Loans, storage and stations

- Palmiro Notizia, [*Institutional Lending Practices in the Ur III Period*](https://doi.org/10.1515/za-2022-0001), ZA 112 (2022), pp. 154–183, [open edition](https://d-nb.info/1273769201/34). `notizia22.tsv` links 278 comparisons across 80 witnesses to tables 10–11, pp. 174–183. The column heading identifies the printed cell. A relative may appear in the recipient column. The tables give no tablet line numbers. The local passage retains its own role and qualifications. P320170 is excluded from these comparisons. `witness.tsv` records the discrepancy between BM 022950, no. 4, and the witness reproducing no. 5, P202272. See [Notizia, SEL 34–36, p. 279, nos. 4–5](https://www.academia.edu/44490683/).
- H. Brunke, [*The nakabtum*](https://www.torrossa.com/fr/resources/an/2412566), KASKAL 5 (2008), pp. 111–126. `brunke.tsv` compares the final word and suffixes in four passages on p. 119. The printed `na-kab-tum` differs from local `na-gab2-tum`. Two publication references to P136150 yield one comparison.
- D. W. Patterson, [*Elements of the Neo-Sumerian Military*](https://repository.upenn.edu/handle/20.500.14332/30166) (2018). `patterson.tsv` cites TCS 1 153, p. 120 n. 404. The translation treats NIM as a group and `in-na-a-dug₄-ga` as part of the instruction. `stations.tsv` gives the local passages for the references on p. 409 n. 1222. These comparisons leave the locations open.

The selected labels from Greco (2021), Alivernini (2017), Notizia and di Ludovico (2012) and Notizia (2022) are credited above under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), subject to the publications’ exceptions. The tables regularize typography where needed, join printed word breaks and add local locators and comparison notes. Images remain subject to separate terms.

The personal comparisons in `published-readings.tsv` include Marcos Such-Gutiérrez, [*The Texts from the 3rd Millennium BC at the Oriental Museum, University of Durham (England)*](https://cdli.earth/articles/cdlj/2015-3), CDLJ 2015:3, §§2.22–23 ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) with stated exceptions), and Robert K. Englund, [*Versilberte Arbeit*](https://cdli.earth/files-up/publications/englund2012b.pdf), CDOG 4 (2012), nos. 7 and 12. The comparison at P132748 obv. 1 preserves Englund’s Dingir-šaga alongside CDLI’s Dingir-saga. A parallel label on another tablet points back to its cited occurrence.

## Dates and parallel editions

- `years.tsv` and `year-formulas.tsv` compare the local wording and position within a complete date with the CDLI year names for [Šulgi](https://cdli-gh.github.io/year-names/HTML/T6K2.htm), [Amar-Suen](https://cdli-gh.github.io/year-names/HTML/T6K3.htm), [Šu-Suen](https://cdli-gh.github.io/year-names/HTML/T6K4.htm) and [Ibbi-Suen](https://cdli-gh.github.io/year-names/HTML/T6K5.htm). For IS 5 compare [UET 3 1545 obv. 12](https://cdli.earth/artifacts/137871). For ŠS 9 see [Al-Mutawalli and Sallaberger (2025), §3](https://www.assyriologie.uni-muenchen.de/personen/professoren/sallaberger/publ_sallaberger/almutawalli_wasa_2025_athar.pdf#page=19). For Š 39 and 40 see [Pitts (2015), p. 42 n. 160](https://nrs.harvard.edu/urn-3:HUL.InstRepos:17467243). The short house expressions concern the wording of the date. A date supplies no accounting role.
- [*Reallexikon der Assyriologie und Vorderasiatischen Archäologie*](https://publikationen.badw.de/de/rla/) comparisons in [geography.py](../names/geography.py) cite individual authors, articles and pages by complete headword. The article can discuss homonyms or competing identifications. The citation alone gives no coordinates.
- The `edition` table keeps [ePSD2 Ur III](https://oracc.museum.upenn.edu/epsd2/admin/ur3/) web observations in `revised.tsv` alongside the pinned export. At P107040.7.10 the web page gives Simu where the export has Si.mu with effective class SN. The table records the access date and page digest. `sections.tsv` compares corresponding sections where direct alignment is absent. `seal_links.tsv` compares [CDLI](https://cdli.earth) composite legends with individual impressions. [ETCSRI](https://oracc.museum.upenn.edu/etcsri/) and [ePSD2 Royal](https://oracc.museum.upenn.edu/epsd2/royal/) supply separate readings of royal composites. The comparison leaves the exemplar and the identity of any seal owner open.
