# Yale collections, museum models and American archives

Checked 2026-12-26 and 2026-12-27. These nine files contribute 1,590 observations on 1,443 of the 30,256 corpus records. Some have only a candidate, a source assertion or a container reference. All counts below preserve separate P numbers. The package includes factual metadata and locators. Images, 3D files, publication texts and transcriptions remain at their sources.

## Yale Peabody Museum

`yale.jsonl.gz` has 356 associations to 352 distinct IIIF manifests on 355 P numbers. Of these associations, 350 are confirmed, one is asserted and five remain candidates. The 409 photograph references include 405 distinct image URLs. The museum’s [data policy](https://peabody.yale.edu/explore/information-science) and the rights statement of every included manifest specify [CC0](https://creativecommons.org/publicdomain/zero/1.0/). Retain the museum number and photographer with each image, following the [museum’s attribution guidance](https://peabody.yale.edu/about/terms-of-use).

The [Yale Cultural Heritage LUX manifest index](https://huggingface.co/datasets/yale-cultural-heritage/lux-manifests) (updated 26 June 2026, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)) supplied manifest IDs, LUX object identifiers, URLs and image counts. `yale_inventory.py` extracts and rearranges those fields, adding observed museum numbers, first canvas IDs and historical inventory readings. Blank titles in the index preclude a simple museum-number lookup. Leads came from CDLI, ePSD2 and BDTNS, including index entries lacking a P number. Nearby inventory sequences and an observed offset of 1,816,564 between BC and manifest numbers suggested further leads. No association rests on the offset.

For 350 manifests the first photograph pairs the historical mark with the YPM BC number. The readings use optical recognition of the caption region with comparisons against both numbers, manual checks of incomplete and conflicting readings and visual review of selected whole photographs. Two staff records use the exact BC identifier in CDLI and BDTNS. The replay verifies the institution, BC number, catalogue homepage field, first canvas, image count, credit, rights and image annotation. Every photograph locator comes from an IIIF image body. The homepage and LUX links are recorded metadata, without a claim that those sites were independently accessible. A missing manifest cannot establish a missing object.

### Disputed associations

* P295828 and P295838. The [MLC 1050](https://manifests.collections.yale.edu/ypm/nat/1817619) and [MLC 1061](https://manifests.collections.yale.edu/ypm/nat/1817630) photographs support McNeil 532 and 534 respectively by scale and numeral layout. CDLI’s marks agree. Its BDTNS links are crossed relative to the BDTNS index. The [published collation, p. 52](https://sepoa.fr/wp/wp-content/uploads/2023/04/NABU-2011-3.pdf#page=4) and ePSD2 reverse the marks.
* P295935 and P295936. Notizia [pp. 51, 53](https://sepoa.fr/wp/wp-content/uploads/2023/04/NABU-2011-3.pdf#page=3) reports switched lids. The ink and line layout of [MLC 1163](https://manifests.collections.yale.edu/ypm/nat/1817732) and [MLC 1162](https://manifests.collections.yale.edu/ypm/nat/1817731) support McNeil 542 and 543 respectively. The original CDLI marks and keys remain visible as disputed.
* P142081. [BC 016230](https://manifests.collections.yale.edu/ypm/nat/1832794) shows ink 1490 and the tablet of YOS 4 pl. V no. 17 under a 1489 caption. [BC 016231](https://manifests.collections.yale.edu/ypm/nat/1832795) shows ink 1489 and the layout of pl. VI no. 21 under a 1490 caption. Only the former image is linked as a photograph of P142081. The physical Peabody registration remains open.
* Keep P115793 and P115794 separate around EAH 166. P512826 has conflicting references to EAH 89 and 98. P127598 includes a cast group, while the New Haven specimen has its own entry P289489. Two Rosen records, RBC 3256 and 3258, each have overlapping P associations. The [Nisaba 34 preview](https://crievoa.unime.it/sites/cnt12/files/2024-01/Nisaba%2034.pdf#page=7) explains the numbering but stops before these entries.

## Publications

`yale_publications` has 28 manually checked observations, matched to CDLI references or to Morgan numbers in ePSD2 with RT publication checks. The source keys keep editions distinct.

* [Notizia, N.A.B.U. 2011/50](https://sepoa.fr/wp/wp-content/uploads/2023/04/NABU-2011-3.pdf#page=3) gives 17 McNeil collations. No. 531 is absent and 544 has no stated line counts. Measurements and reading locators remain associated with the text numbers.
* [Keiser, YOS 4 (1919)](https://upload.wikimedia.org/wikipedia/commons/a/a3/Selected_temple_documents_of_the_Ur_dynasty_%28IA_selectedtempledo00keis%29.pdf#page=51), catalogue pp. 45 and 48, plates V and XXV, nos. 17 and 116. The hand copies were checked separately from the table.
* [Johns, Morgan catalogue](https://upload.wikimedia.org/wikipedia/commons/3/30/Cuneiform_inscriptions_-_Chaldean%2C_Babylonian_and_Assyrian_collections_contained_in_the_library_of_J._Pierpont_Morgan_%28IA_cuneiforminscrip00morg%29.pdf#page=54), pp. 25, 27 and 44–45. The Yale title page reads 1920. BDTNS cites a New York 1908 edition. Johns places P128383 and P128384 at Jocha in April 1894, a historical report at variance with CDLI’s Girsu.
* [Scheil, RT 22 (1900)](https://archive.org/download/recueildetravaux22masp/recueildetravaux22masp_bw.pdf#page=177), pp. 151–154, section LI nos. 1–4. No. 2 starts on p. 152 with the drawing on p. 153. No. 3 uses cuneiform type. No Morgan number is assigned to no. 4.

`yale_seals` contains 45 observations from [Briggs Buchanan, ENES (1981)](https://babylonian-collection.yale.edu/sites/default/files/files/Buchanan1981.pdf), © Yale University. Entries, plates and inscription sections have separate scan locators. The 23 Yale impression carriers, three physical seals, two additional ITT carriers and 17 composite seals remain distinct. Impression heights do not measure tablets. Suffixes matter, including 617x and 617xx. P457505 is only a candidate for 673 A. No photograph of YBC 13463 is attributed to the two ITT carriers of 673 B.

## Delaporte’s Tello catalogue

`yale_delaporte` covers 107 printed entries in [Delaporte, CCL 1 (1920)](https://archive.org/download/cataloguedescyli01muse/cataloguedescyli01muse.pdf#page=15), with 243 observations on 237 P numbers. These distinguish nine physical seals, 111 impression carriers, 87 observations about seal records, 34 comparisons with tablets or envelopes in Istanbul and two out-of-range references. Tello’s 256 entries form a separate series, as shown by [Pottier’s table](https://archive.org/download/cataloguedescyli01muse/cataloguedescyli01muse.pdf#page=13) and the [last entry](https://archive.org/download/cataloguedescyli01muse/cataloguedescyli01muse.pdf#page=65). T. 301 on P511424 and T. 309 on P128445 remain unresolved as publication references. Excavation numbers have a different scope.

The inventory crosswalk checks CDLI, the Louvre and ePSD2. Dates stay in the catalogue’s historical notation, with five discrepancies flagged against ePSD2. The group date and measurement apply to the entry. A measurement of an impression does not describe the carrier. Plate labels were checked separately from the entries. Group images with unclear assignments are withheld from individual carriers. T. 175 leaves the AOT c. number blank. T. 113 groups two numbers, one tentatively corresponding to P109083. Only the envelope component of AO 3547a+b is assigned T. 215. For P500139, [T. 112 and AO 4623](https://archive.org/download/cataloguedescyli01muse/cataloguedescyli01muse.pdf#page=41) agree with ePSD2. Firth suggested this attribution tentatively and [Toscanne’s upper drawing](https://archive.org/download/recueildetravaux31masp/recueildetravaux31masp.pdf#page=158) lacks a museum number.

Delaporte distinguishes the cylinders at T. 153 and T. 174, both assigned to Mansouna. The grouped CDLI reference on AO 4624 is flagged and the direct T. 153 citation kept separately. P480689 AO 4224 is with AO 4226 in [T. 201](https://archive.org/download/cataloguedescyli01muse/cataloguedescyli01muse.pdf#page=57), while the Louvre cites T. 210. Attribution of two impressions to one seal may differ between the printed discussion and CDLI. A comparison identifies the cited carrier and preserves Delaporte’s interpretation, including his qualifications.

For [AOT c. 1](https://collections.louvre.fr/ark:/53355/cl010148928) and [AOT c. 10](https://collections.louvre.fr/ark:/53355/cl010148934), the Louvre catalogue numbers T. 187 and T. 192 differ from its own bibliographies. CDLI, the bibliographies and the printed inventories support T. 191 and T. 221 respectively. The [AOT c. 11 entry](https://collections.louvre.fr/ark:/53355/cl010148935) also lists T. 220. T. 222 describes its four impressions by reference to T. 220 and T. 221. See the [French inventory comparisons](paris.md) for additional BDTNS evidence on T. 113.

## André Parrot, Tello (1948)

`yale_parrot` contains 249 observations from [p. 116](https://archive.org/download/tellovingtcampag00parr/tellovingtcampag00parr.pdf#page=126), [pp. 254–262](https://archive.org/download/tellovingtcampag00parr/tellovingtcampag00parr.pdf#page=284) and [plates XXIX–XXX](https://archive.org/download/tellovingtcampag00parr/tellovingtcampag00parr.pdf#page=303). The printed grouping and the label on each plate were checked separately. For excavated seals, the field number, object type, findspot, collection and CDLI citation of Parrot’s 1954 *Glyptique* are required. The discussion names 186 distinct field numbers. Of these, 153 match the corpus. TP 1042 adds one plate-only match.

Eight direct CDLI citations all lead to plate XXIX. CDLI gives p. 272, while the motif discussion starts on p. 254. All 15 labels on plate XXX match. The text directs the reader to XXIX for TP 1569, which appears on XXX. The remaining photograph on XXIX bears 66. The text mentions TP 666, so this photograph alone is a candidate for P511464. P511430 remains a candidate for TP 331 because the Louvre gives T. 299. The lower register of P511448 supports TP 504. P511422 has a different lower register and no assignment in this file. The same numbers TP 927 and TP 329 also occur under figurines on pp. 252 and 286. Those passages are flagged separately.

The other 95 observations cover 29 of 43 Delaporte numbers and 40 of 46 ITT numbers. The first group uses the checked CCL concordance and distinguishes 24 seal records, two physical seals and 29 carriers. The second group uses the Istanbul inventory and edition reference. P111664 remains a candidate because Parrot cites ITT III 6954 and CDLI gives volume 5. The descriptions follow Parrot’s interpretations and do not assign a physical seal to a carrier.

`yale_parrot_history` records 212 passage references on 184 P numbers from [pp. 220–232](https://archive.org/download/tellovingtcampag00parr/tellovingtcampag00parr.pdf#page=250), [p. 299](https://archive.org/download/tellovingtcampag00parr/tellovingtcampag00parr.pdf#page=333) and [p. 326](https://archive.org/download/tellovingtcampag00parr/tellovingtcampag00parr.pdf#page=360). The crosswalk checks printed RTC, TT, HLC and ITT numbers or explicit AO, British Museum and Istanbul inventories. The printed topics retain the historical readings and reign groupings. RTC 310 appears twice under different kings. The ITT volume or inventory differs for P111660, P110892 and P115087. P502001 and P142597 have inventory matches and other editions in CDLI. Two citations on P128442 lead to the same CDLI record.

The [p. 223 discussion](https://archive.org/download/tellovingtcampag00parr/tellovingtcampag00parr.pdf#page=253), [plate XXII](https://archive.org/download/tellovingtcampag00parr/tellovingtcampag00parr.pdf#page=200) and [p. 358 addendum](https://archive.org/download/tellovingtcampag00parr/tellovingtcampag00parr.pdf#page=392) document P226962, AO 16650, TP 1459. Jean Nougayrol’s translation gives a dedication to Inanna, whereas the Louvre description names Ningirsu. P226963 is TP 1218. [Fig. 43](https://archive.org/download/tellovingtcampag00parr/tellovingtcampag00parr.pdf#page=231) gives the seal impression of P127283 at e. For P128571, the text cites h but the figure stops at g. The drawing at b remains a candidate.

Three additional observations use exact museum bibliographies. AO 36 concerns the Louvre fragment of P226530 only. AO 58 has a drawing and measurements on pp. 173–175. [AO 153, p. 196 n. 231](https://archive.org/download/tellovingtcampag00parr/tellovingtcampag00parr.pdf#page=224) gives bluish marble and 6 × 17 cm. The later study of the dish identifies limestone. See [the French materials comparison](paris.md) for the other measurements.

## Comparative seal studies

`yale_seal_studies` adds 27 observations. [Elisabeth von der Osten-Sacken, ZOrA 16 (2023)](https://doi.org/10.34780/wagt-71b3), pp. 16–18, gives seven drawings by Claudia Fischer and four further references in notes 51, 53 and 57. The [figure credits](https://publications.dainst.org/journals/zora/article/download/4468/8613#page=42) identify ten British Museum carriers. The drawings document impressions, sometimes from several carriers at once. The credits for BM 12967,a and 18772,a remain candidates because the museum evidence lacks those suffixes. The DAI digital edition is © 2025 Deutsches Archäologisches Institut. Its first page states the terms for personal use.

[BIBEL+ORIENT, Fribourg, BODO 294](https://bodo.unifr.ch/bodo/id/294) supplies six comparisons with VR 1981.64. No Fribourg inventory or photograph is assigned to the Girsu objects. The discussion of ENES 538 reports a question about authenticity and cites Fischer 1996, p. 216 n. 3. That note has not been inspected directly. The [KIŠIB bibliography](https://project.kishib.org/curation/west-asian-seals-bibliography) assisted discovery of the Fischer studies. The public project pages yielded no object list for this extraction.

## Models and other institutions

`yale_models` records 427 distinct viewers across 424 P numbers. Checked all 815 records in the [Harvard collection](https://sketchfab.com/hmane/collections/cuneiform-tablet-collection-at-the-hmane-86f7504a9f2147368bd154ea7cd32ae7), accepting only museum-issued models. Additional owner-verified records came from public searches. The resulting 428 associations include 422 Harvard, five Chester Beatty and one SMU Lane. Letter suffixes and contradictory P links account for five assertions and seven candidates. In particular Harvard’s 1899.2.121 and 1899.2.26 both point to P110308. The 64A and 64B model links remain separate with a possible envelope relationship. Resource credits and licences are per viewer. A missing licence confers no reuse permission.

`yale_us` records 11 exact NYPL image IDs and matching Eames marks from the [CC0 public release](https://github.com/NYPL-publicdomain/data-and-utilities) of 2015-12-30. Its 435 Babylonian records are in `items/pd_items_2.csv`. The item and first-image URLs preserve that snapshot and may be obsolete. P122804 and P122924 carry different warnings about missing tablets. The [Walters accession 48.1806](https://art.thewalters.org/object/48.1806/) directly identifies P118420. The [DePaul Souvay guide](https://libguides.depaul.edu/vincentianstudies/archives) pp. 3, 5–6 supplies container ranges for 15 marks. These records have inventory-range scope. Accession 2014.035 applies to the whole collection.

## Rebuild

Run from the repository root with the distributed CDLI, ePSD2, Louvre, BM and BDTNS index evidence. Python 3.11+ suffices offline. Set `CACHE` to a private cache directory. Add `--fetch` to each of the first two commands to fill a missing cache with public JSON using requests. Live changes can require a new review. The scripts never fetch images, model files or books.

```sh
python3 -m enrichment.acquire.yale --cache "$CACHE/yale"
python3 -m enrichment.acquire.yale_models --cache "$CACHE/yale"
python3 -m enrichment.acquire.yale_publications
python3 -m enrichment.acquire.yale_seals
python3 -m enrichment.acquire.yale_delaporte
python3 -m enrichment.acquire.yale_parrot
python3 -m enrichment.acquire.yale_parrot_history
python3 -m enrichment.acquire.yale_seal_studies
python3 -m enrichment.acquire.yale_us
python3 -m unittest discover -s enrichment/tests -p 'test_yale*.py'
```

For independent checks, pass `--nypl pd_items_2.csv` to `yale_us` or `--lux index.csv` to `yale`. The latter accepts a CSV with a header and columns `manifest_id, lux_id, manifest_url, total_images` projected from the LUX Parquet file.

| Input | SHA-256 |
|---|---|
| LUX data/part-0.parquet | `4ad05a95eaee56e2276adf45f6c508f77a465f50559bad4ccc4745f327d69f4b` |
| NYPL pd_items_2.csv | `fc222e027322c66c50b83058a1930257b56821bc290ac4e3f8e0c469db08c9da` |
| N.A.B.U. 2011/3 | `5bd70c069d6744184660c74243cb7eabfd827423e9ca46f597a1de3f87332cac` |
| YOS 4 | `6a5efd91e427ef994c475512bfd659fe2095f6f2e26c7506a477e27c79e9c239` |
| Johns 1920 | `d1de287c31062fbd32dea2b3c47c7c1b02a7afa05922e60d8bd1cc68a8e1c743` |
| RT 22 black and white | `1e3f1cb25d311f2c9a150d11bdf7d63ed628b640b29a19f1037c822112238beb` |
| Buchanan 1981 | `7df04dea6981405bbeaf8c91ea74601509813e4eb04bee2bbc8ad0c929ad27fb` |
| Delaporte 1920 | `de07ed39baef190d2f3164be0004eed189a0764caced0491ad6a76895a02dfa3` |
| Parrot 1948 | `accca80b1d1cf56b12bcae05cc2a3fefe9636d363b05b1b1819b9594b0c77d93` |
