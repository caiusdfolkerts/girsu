# BDTNS record evidence

Cite Manuel Molina Martos, [Database of Neo-Sumerian Texts (BDTNS)](https://bdtns.cesga.es/), CSIC, the individual record URL and retrieval date, and its named contributors. See the [copyright and credits](https://bdtns.cesga.es/extras/doc/2011_12_20_Copyright_BDTNS.pdf). Molina's material is available for valid not-for-profit teaching, learning and research with acknowledgement and proper citation. Other rightsholders retain their rights. For other reuse check permission with the rights holders. This evidence file carries **no general open licence from this project**. It contains catalogue facts, citation metadata, credit labels and pointers. It omits texts, prose remarks and media. Credits attached to thumbnails identify the credited work and parties, without granting reproduction rights. Resource URLs can be search queries or historically supplied HTTP links and have not each been tested.

## Rebuild

Use Python 3.11 or newer, requests and lxml from the repository root. Start from the 30,256-record CDLI JSONL and, for the supplementary ePSD2 cross-check, the ORACC evidence. Keep the local cache outside the repository. Check current BDTNS terms and robots policy first. The public search interface offers paged results. The historical Export button is disabled. Neither sign-in nor private access is used.

```sh
python3 enrichment/acquire/bdtns_index.py --cache "$CACHE"
python3 enrichment/acquire/bdtns_index.py --cache "$CACHE" --all-for "$CDLI"
python3 enrichment/acquire/bdtns.py --cache "$CACHE" --cdli "$CDLI" \
    --oracc enrichment/evidence/oracc.jsonl.gz --evidence enrichment/evidence --fetch \
    --output enrichment/evidence/bdtns.jsonl.gz
# Once work_links is available, repeat offline for the full locator check.
python3 enrichment/acquire/bdtns.py --cache "$CACHE" --cdli "$CDLI" \
    --oracc enrichment/evidence/oracc.jsonl.gz --evidence enrichment/evidence \
    --work-links enrichment/evidence/work_links.jsonl.gz \
    --output enrichment/evidence/bdtns.jsonl.gz
python3 -m enrichment.acquire.bdtns_remarks --cache "$CACHE"
python3 -m enrichment.acquire.edition_sales --cdli "$CDLI"
python3 -m unittest enrichment.tests.test_bdtns enrichment.tests.test_bdtns_remarks enrichment.tests.test_edition_sales
```

The `--evidence` folder contributes further lookup numbers from the other catalogues. Only a direct CDLI redirect with the exact original URL and an in-corpus destination can resolve a retired out-of-corpus label. Both the printed label and its destination stay in the detail record. This check establishes the identifier change only. A matching inventory or reciprocal link supplies additional support.

The record link can point to separate text and seal transliterations. `bdtns_display_rows` indicates visible rows in the source HTML. Its counts distinguish numbered rows, rows containing letters or digits and rows made up of dashes. These are counts of the web presentation, so a blank, line break or seal heading may differ from the CDLI numbering. `bdtns_contributor_role` records an explicit transliterator credit when the older cached metadata lacks the display. A partial credit is marked. A revision alone gives no positive evidence of a transliteration. The export contains neither tablet readings nor image files.

Rerun an interrupted command with the same cache. The second browse covers all proveniences and caches only potential hits for this corpus. The network session applies the [shared robots checks](robots.py) to full URLs with query strings and stops at a cross-origin redirect. For offline assembly run just `bdtns.py` without `--fetch`. This opens the page cache read-only. An incomplete cache yields incomplete output. Use a fresh cache when updating the source snapshot. Allow about a day for a cold rebuild at the default rate. The individual record URL, fetch date in UTC and SHA-256 of the response body before extraction are recorded. The upstream catalogue is live. New downloads may differ.

## Reading the evidence

- The search starts with [Provenience Ĝirsu](https://bdtns.cesga.es/index.php?p=formulario_urIII), including uncertain labels. The index suggests targets via CDLI or ePSD2 resource references and, in their absence, distinctive museum numbers. Direct CDLI links and ePSD2 identifiers are also checked, regardless of provenience. The CDLI strings retain their original spacing and any duplicate marker in `details.cdli_external_key`. Decimal identifiers are padded to six digits for lookup.
- Each line concerns one P identifier and one BDTNS record. Reciprocal links or a link plus a matching museum number unique in this corpus are confirmed. A one-way link can be asserted. Conflicting references, duplicate flags, ambiguous co-citations and unsupported inventory matches remain candidates. Compare `basis`, `issues` and `details.linked_p_ids`. These concern catalogue cross-references, which may represent fragments or alternate records. Multiple links never imply that two objects have been joined. Inventory matching folds case, normalizes whitespace and removes leading zeros at number boundaries.
- A response that repeats the requested BDTNS identifier but leaves all catalogue cells blank is flagged as `empty_catalogue_record`. Such links remain candidates. For example, P128363 has an incoming CDLI link to 000076 but the response supplies no object metadata or references.
- `inventory_number_conflict` records disagreements between simple marks consisting of the same letter prefix and different positive numbers. P128479, for instance, has AO 03163 in CDLI and AO 03463 in BDTNS. Reciprocal links still confirm the catalogue association. The comparison does not adjudicate between the readings or cover complex inventory strings.
- `reference_inventory_conflict` records a different simple inventory embedded in a publication label within the same record. `zero_locator` preserves an all-zero page, plate or item. [024493](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=024493) has BM 014536 as its mark but cites BM 013536 on p. 00 of an unpublished manuscript.
- [Typed remarks](bdtns_remarks.md) record reported corrections, collation, edition history, custody, condition and explicit relationships, including rejected associations. The main record retains simple mention flags to distinguish these from the references printed in the bibliography.
- `publication_locator_conflict` records individual item, page and plate differences. The optional `--work-links` input supplies confirmed and asserted CDLI to BDTNS work equivalences, including ones for which page ranges, dates or author names differ. The comparison skips chapters paired to volumes, multiple targets, multiple citations to the work in either catalogue, ranges, and ambiguous or zero locators. A bare integer is accepted only in selected numbered editions. A page difference can reflect distinct locations of a hand copy and a transliteration within one article. The flag leaves both references intact. Inspect `cdli_link_id`, `work_relation`, `work_status` and the BDTNS citation's `key_status` separately. With no input file only `reviewed_works.tsv` and [Gomi's Orient 16 article](https://doi.org/10.5356/orient1960.16.1) are used.
- The BDTNS date, language, genre, referenced dates, seal code and contributor years are source strings. Preserve uncertainties such as `AS08+` and open-ended credits such as `2001→`. BDTNS and P numbers in remarks record the presence of a reference only. The relation between the records may require checking the original. Each linked photo, hand copy, translation or transliteration reflects a credit or a typed reference in the source. Several links can lead to the same image.
- Direct object and project links can supply asserted identifiers. Search pages and cast references remain resources. A discrepancy between comparable resource labels and URL targets is recorded in `details.resource_label_conflicts`. For example, [005060](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=005060) lists Yale BC 016231 but links to YPM-BC-016230. Both strings survive, without assigning a Yale identifier from that link. A discrepancy involving the P number itself also lowers the catalogue association to candidate.
- `resource_url_problem` preserves problematic source URLs as candidates. [078786](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=078786) includes a space and a question mark in the British Museum URL. [196985](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=196985) lists P501854 and P501855 together in a single CDLI path. Both labels survive. CDLI records the latter as a retired duplicate.
- `bdtns_assignment_conflict` records a reviewed rejection when both BDTNS numbers appear on the same P record. The source number, remark index, digest and rejected relation identify the observation. A link supported by a disputed inventory becomes a candidate. A reciprocal catalogue link retains its status. For P134254, [014459](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=014459) records Hallo's TLB 3 113 and explicitly assigns LB 0142 to [187725](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=187725). The latter cites a CDLI photograph under P134254. The dates differ.

## Image links and credits

For an image displayed in the BDTNS record, `url` points to the file in the page markup and `record_url` points to the catalogue entry. `url_basis` identifies the observed `img.src` or `AbrirImagen` path or both. The parser resolves relative paths against the BDTNS origin and checks the directory, filename and record number. It never constructs missing filenames, runs scripts or downloads images. An unsupported path produces an issue. If there is no usable file path, the resource retains the catalogue link. Different valid paths are kept separately in `url` and `open_image_url`. For [000098](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=000098), both filenames contain U073074. These links remain candidates. A filename suffix and a label such as `img2` need not match and neither identifies a tablet face.

The full source attribution is in `credit`, including all named rightsholders. When the credit contains ©, `rights` repeats the text from that symbol onward. A missing notice does not imply free reuse. `credit_url` names the credit destination when present and usable. `work` records a B number supplied by the BDTNS image bibliography link. An unlisted key is marked with `work_status` of `candidate` and cannot itself identify a publication row. Malformed or missing keys receive an issue. Image file links are source assertions whose availability and identity require a separate check. A path or credit-number conflict lowers the affected resource to candidate independently of the catalogue assignment.

The six-digit number in a short BDTNS photograph URL is checked against
its own caption. In [035272](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=035272)
the caption gives 035272 and the URL ends in 029076. This makes the
pointer a candidate. The same URL has a matching caption on P102275.
The catalogue-level correspondence and separately cited files are
checked independently.

On joined objects a caption can single out a component named in both
BDTNS and CDLI. A role such as `(env.)` requires the corresponding label
on the BDTNS inventory. In [015139](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=015139)
the two *Sumerisch* captions provide no such distinction. Keep both at
record scope. The ITT 2 photo names the envelope and the TCS 1 copy
names the tablet. The CDLI photo names the tablet but gives the Istanbul
owner credit. [*Sumerisch* II, T.34](https://epub.ub.uni-muenchen.de/105075/1/Colonna_d%27Istria_Sumerisch_Band_2.pdf#page=82)
places the tablet in Geneva and the envelope in Istanbul.

The `image_owner_conflict` notices on P108388, P110115, P134231 and
P145700 provide the independent source used to check the part. Each
preserves the full credit and flags only the disputed image and its
attribution. These checks do not determine rights in the photograph.

## Identifying publications

The 28,600 distinct detail pages supplied 42,635 direct references.
Counting each page once gives 32,231 confirmed work assignments, 8,764
asserted assignments, 345 candidates and 1,295 without a work key.
Some detail pages concern more than one P number. Repeating their
references across all 28,621 assignments gives 42,691 occurrences.
These counts concern the work key in the source evidence, before
qualifying the association with a particular tablet or a disputed page.

The [additional checks](bdtns_matches.tsv) compare each reviewed
bibliography string and the exact discrepancy with a named external
record. Where CDLI corroborates the locator, the rule also requires the
same P number, a reciprocal BDTNS number or checked redirect and the
specified relationship between the two works. For example, 56 entries
identify [Capitani's contribution](https://cdli.earth/publications/53470)
to Nisaba 3, while B000903 describes the combined volume. These references
retain the original B number and attribution under `container`.
The 147 additional asserted work assignments include 123 matching
CDLI locators. The remaining 24 identify the work from its reviewed
page span or section references. They do not authenticate the passage.

One additional confirmed assignment is P375914. The
[Molina index](relations_molina.tsv) gives BM 95539, BDTNS 067371 and
the same accession on pp. 312–313. Appendix Text 2 belongs to a
different sequence from the numbered paragraphs. BDTNS cites 2025
on the tablet and 2026 in the bibliography. Both dates are retained.

`designation` preserves the abbreviated citation with its full locator. Where the syntax permits, `abbreviation` and `reference` separate the work or series from the item, page, plate, article number or other locator. For example, `TCTI 1 00628, p. 34` gives `TCTI 1` and `00628, p. 34`. Item numbers keep their leading zeros. Types and formats follow BDTNS. `details.bibliography_url` points to the tablet's bibliography. A publication's `url` points to the work if identified, otherwise to the source reference or record bibliography. A different original link is retained in `source_url`.

The [bibliography](https://bdtns.cesga.es/resultado_bibliografia.php?orden2=asc) and [abbreviations](https://bdtns.cesga.es/resultado_bibliografia.php?orden=asc) support work identification. The tablet citation remains independent of the proposed B number. Use `key_status` together with the parent record status and `key_basis`.

| Work link | Evidence |
| --- | --- |
| `asserted` | A credit identifies the work for that designation, or the tablet bibliography contains the matched entry. |
| `confirmed` | A unique bibliographic match on author, date and title or volume, consistent with comparable page and plate locators, or an exact Zenodo record number in the author's cited DOI. |
| `candidate` | The match uses weaker evidence such as a short title, a variant author string or a reviewed abbreviation, or has a date or locator discrepancy. |
| No key | The citation remains readable. Where available, `abbreviation_expansion` records the volume or series independently of any chapter attribution. |

Author and year alone never determine a work. The resolver allows abbreviated initials, typographical apostrophes and omitted conjunctions, checks electronic journal article numbers, and uses explicit page and plate ranges to distinguish articles. It recognizes disjoint page runs and shortened endpoints such as 255–80. A reference can span volumes or cite a page outside the bibliography's listed span. `key_issues` flags such differences, including those in directly credited works. `year` always comes from the tablet row. `key_year` records a differing date parsed from the full citation.

The [reviewed concordance](bdtns_reviewed.tsv) supplements this procedure for independently checked bibliographic variants. Each entry specifies the tablet’s author, year, abbreviation, proposed B number, source of the check and SHA-256 of the corresponding bibliography string. An adjudication applies only to the same citation and the exact discrepancy reviewed. A changed string or additional discrepancy requires another review. The evidence retains resolved variants in `key_evidence.source_differences` with the supporting record and its scope. An independent identification of a volume does not verify each tablet’s placement within it.

- [K10plus 1079041524](https://opac.k10plus.de/DB=2.299/PPNSET?PPN=1079041524) identifies MVN 7 (1978), Istanbul part II, La. 7601–8200. The abbreviated BDTNS credit lists Waetzoldt alongside Pettinato and Picchioni. The full BDTNS entry names him as collaborator.
- [BnF cb31593069x](https://catalogue.bnf.fr/ark:/12148/cb31593069x) gives Poitiers 1903 for Virolleaud’s *Comptabilité chaldéenne*. BDTNS prints `l903` in the bibliography. The catalogue’s subtitle variant is recorded too.
- [K10plus 569816076](https://opac.k10plus.de/DB=2.299/PPNSET?PPN=569816076) and [CDLI 117703](https://cdli.earth/publications/117703) date *Princeton* 2 to 2005, matching B000978. The BDTNS abbreviation index gives 2008. A separate reference to the corrigenda points to B006383.
- [Sollberger, Genava 26, p. 63](https://www.e-periodica.ch/download/gen-001:1948:26::202/pdf#page=19) identifies MAH 16104. This check is restricted to that one record and page. The short BDTNS bibliography entry lists only p. 48.
- [Civil, AuOr 39/1, p. 66 n. 10](https://www.ub.edu/ipoa/wp-content/uploads/2021/12/20211AuOrCivilOct19F.pdf#page=4) cites ASJ 17 p. 229, also given by BDTNS 038104. B007553 in the bibliography gives only p. 63. The publisher’s PDF runs to p. 71, and the [issue contents](https://www.ub.edu/ipoa/aula-orientalis/au-or-2021-391/) list p. 72 as the endpoint.

Some designations have a narrower scope. CDLI gives each of Maekawa’s Kyoto 2000 numbers a separate publication ID. These matches require the exact author, year, item and linked tablet. `key_scope` is `individual entry` and the underlying CDLI link ID appears in `key_evidence`. Kyoto 2000 no. 5 lacks that support. Civil’s *Farmer’s Instructions* numbers retain their full punctuation, including 4.03 and 8.5.1. A BDTNS photo citation pointing back to its own record retains this scope without a fabricated article. Jagersma’s bare `Unpub. Ms.` entries carry `locator_status` of `not supplied`.

The local CDLI publication and tablet evidence also verifies Wilcke’s [NABU 2006/21](https://cdli.earth/publications/1693029) on P283838 and P283847. For [NABU 2013/62](https://cdli.earth/publications/1718448), BDTNS credits C. Dolan and CDLI names Christopher Conlan. The suggested work link stays a candidate. Unpublished inventory references for P332496 and P332529 retain their own BDTNS dates alongside CDLI's undated entries. Other unpublished British Museum and Harvard Semitic Museum references have only the collection and inventory as their designation. `reference_scope` records that limit.

For P377065, the [CDLI publication](https://cdli.earth/publications/153809) gives Nisaba 31/2, item 141. The BDTNS bibliography covers the entire volume under B006832. The tablet citation identifies the second contribution. The CDLI API gives Angela Greco where the RDF gives Piero Greco. For Nisaba 13, items 121–135, the BDTNS tablet rows credit Pomponio and Verderame. The volume under B000956 credits Notizia. The link to the volume remains a candidate.

The [Földi and Molina article](https://cdli.earth/articles/cdlb/2023-3) identifies CDLB 2023/3, pp. 1–42, while the tablet rows give the year 2022. The check requires the article number, authors, journal and page range. The [Waseda bulletin citation](https://cdli.earth/articles/cdlj/2021-2#f57) supports Maeda's BGDLWU 37. [The journal index](https://ihac.nenu.edu.cn/ENGLISH/JAC/Content_Lists.htm) places Liu's review in JAC 28, while the tablet rows give 26. [The OLZ contents](https://www.aecid.es/documents/20120/7a367a5c-d5d1-be21-4c3a-1263f3fa88ee#page=1) credit J. Bauer for the review beginning on p. 384, while the BDTNS bibliography gives T. Bauer. The work checks retain the differing source strings.

For Oppenheim's AOS 32, lettered groups such as `Bab 13` and `X 5` stay together in the locator. Two abbreviated volume designations have additional checks against independent library records. The [BnF catalogue](https://catalogue.bnf.fr/ark:/12148/cb32008279d) identifies Delaporte's 1912 ITT volume as Tome IV. [K10plus](https://opac.k10plus.de/DB=2.299/PPNSET?PPN=253214556) identifies *Testi* as SVS I/1. For those matches `key_evidence` points to the specific record. A volume identification alone does not verify each item inside it.

When two works use one designation, a credit applies only to a citation with corroborating author and date. For P113953 both photographs are described as `Musei Vaticani exhibit 01`. The image credit for B006677 supports Vita 2017. Molina 2024 retains its own row without that work key. All original image credits remain separately recorded under `resources`.

When a designation names items from more than one volume, `components` preserves their individual references. A key with `key_scope` of `image credit` applies only to that credit. For P111155, the combined `ITT 3 05262+ITT 5 06729` has an image credit for B000143. The component citations identify ITT 3 (1912) as B000071 and ITT 5 (1921) as B000143. Dates on these components come from the corresponding full bibliographies. The source date and exact combined wording remain on the parent row.

For P108785, BDTNS 012174 combines `RA 57, p. 89+095 no. 2` under Lambert. CDLI cites [Lambert’s article](https://cdli.earth/publications/1650941) on p. 89 and [Fish and Lambert’s article](https://cdli.earth/publications/1644530) on p. 95. Each page falls inside a different article’s bibliography range. The individual references therefore carry separate keys in `components`, with the CDLI link IDs and its more specific locators. The combined reference is preserved without assigning a single article to both pages.

The same principle applies to [024153](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=024153) and [024200](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=024200). In the first, MCS 6 pp. 79 and 106 fall in different articles by Fish. In the second, JSS 1 p. 214 dates to 1956 while MCS 8 p. 60 dates to 1958. The image credit for the latter combined label identifies the JSS article. The CDLI links report compound locators in both cases.

For some Molina, Langa Morales, Such-Gutiérrez and Flores manuscript references the tablet row supplies a collection and work type instead of a title. These links remain candidates even where the author, year, institution and type all agree. The 2017 Molina references to BM IV, pp. 33–37 retain an explicit discrepancy with B000991’s 1996–2015 range. These matches do not establish that the manuscript was consulted independently.

The [tablet checks](bdtns_tablet_checks.tsv) require a reciprocal tablet link, the reviewed BDTNS inventory and citation, a matching bibliography digest and a specific CDLI publication link. They identify works while preserving the original dates, locators and author strings. On P111747, for example, the [textile study](https://www.academia.edu/7244256/Visualising_Ancient_Textiles_how_to_make_a_Textile_visible_on_the_Basis_of_an_Interpretation_of_an_Ur_III_Text) identifies Waetzoldt's text 32 at p. 113 n. 1 and p. 114 fig. 7.1. CDLI and BDTNS both link this tablet to UNT 32. The source date 1921 remains alongside the study's date 2013. The other checks concern Lambert on P114606, Gomi on P116762 and Mander on P320487. Run these checks with the CDLI works and tablet evidence available.

For P110818 and P111314 the original BDTNS references to HANEL beginning with `20f.` remain candidates. The [chapter by Lafont and Westbrook](https://doi.org/10.1163/9789047402091_005) cites NG 22 on pp. 201 n. 72, 202 n. 73 and 204, and NG 15 on pp. 201, 202 and 204. The [volume index](https://www.academia.edu/22450946/A_HISTORY_OF_ANCIENT_NEAR_EASTERN_LAW_BY_H_ALTENM%C3%9CLLER_ET_AL_whole_volume_) on p. 1190 also points from NG 22 to pp. 207 and 220 and from NG 21 to p. 220. The passage on p. 207 names NG 28 (P111342). Page 220 §8.4.1 cites lines 21–22 of NG 203. The [reviewed observations](reviewed.py) retain these discrepancies separately and require the matching [NSGU II edition](edition_nsgu.tsv) and CDLI link.

For P206359, [BDTNS 041841](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=041841) gives E. Santagati, Nisaba 17, p. 123. The volume’s bibliographic record B001095 names Santagati’s appendix. The [CDLI chapter record](https://cdli.earth/publications/54460) linked to P206359 gives pp. 129–132. The volume is identified, the chapter is a candidate and the conflicting page remains unresolved. The printed appendix could not be checked.

The [historical sale catalogue checks](edition_sales.md) add direct links to four detailed auction records and a separate, lot-level check for Sotheby’s sale N07914. Each match requires the source BDTNS number, the exact sale and lot designation, the year and the auction reference type. Earlier links to third-party catalogues remain in `source_url`.

For P128448, the tablet row dates Molina's `Keilschriftrecht, p. 272 no. 9` to 2025. The title and page correspond to [B007499](https://bdtns.cesga.es/resultado_bibliografia_img.php?id_bdts=B007499), dated 2026, pp. 265–339. The [published chapter](https://doi.org/10.13173/9783447124522.265) gives RTC 295 / NSGU 126 at p. 272 ¶9. The work identification requires an independently checked P number, starting page and paragraph in the [chapter index](relations_molina.tsv) for every location in the row. The chapter date and the tablet source date both remain visible, with the disagreement in `key_evidence.source_differences`. Without that index, with a partial match or with an uncertain record assignment the link stays a candidate.

For P111240 the 2016 citation in `Comptabilités 8` matches [B006641](https://bdtns.cesga.es/resultado_bibliografia_img.php?id_bdts=B006641). The trailing 1980 in that entry's URL is excluded from publication years.

The index lists Peled's edited volume OIS 12 as B007649. A separate [KeiBi 76:220 record](https://ocb.uni-tuebingen.de/Record/KEI00130343/Details) and [chapter 6 of the volume](https://oi.uchicago.edu/sites/default/files/uploads/shared/docs/Publications/OIS/ois12.pdf#page=124) identify Laura Culbertson's “Women and Household Dependents in Ur III Court Records”, pp. 115–129. The resolver uses `ocb:KEI00130343` only for matching Culbertson 2017 OIS 12 citations with explicit pages inside that chapter.

Likewise [CDLI publication 1656406](https://cdli.earth/publications/1656406) supplies Hillard’s 1994 contribution to ASJ 16, pp. 308–319.

For *The Context of Scripture* III, [Brill's public list of texts](https://scholarlyeditions.brill.com/cso/list-of-texts/) identifies sections 3.135A, 3.135B, 3.136F and 3.142 by number, title and direct reader link. These use the publisher's CTS identifiers in `key`. The online section and its printed volume B006174 are related through [cos_works.tsv](cos_works.tsv). The contributors and page numbers are supplied by BDTNS. The reader texts were inaccessible and the printed pages were not independently checked. When a contribution is unidentified, `container` can still carry the candidate volume separately from the contribution.

The [De Gruyter entry for Garfinkle’s contribution](https://www.degruyterbrill.com/document/doi/10.1515/9781501520358-011/html) gives the title, chapter DOI and page range 217–226. These identify the work for the Garfinkle 2026 citation at SANER 36 p. 222. The tablet citation comes from BDTNS. Only its bibliographical identification was checked against the publisher.

Three 1999 Civil references in BDTNS 000234, 001117 and 005710 cite CRRAI 48. The BDTNS abbreviations list dates that volume to 2005. [Civil’s collected writings](https://hdl.handle.net/2445/129686), I.14, p. 159, identify the proceedings as those of the 41st Rencontre, BBVO 18 (1999), pp. 259–264. The same three tablets occur in the appendix on pp. 162–164 of the reprint. The work link to B000870 remains a candidate because of the conflicting volume and unverified original pagination. `key_evidence` gives the reprint locator. See [the separate citation evidence](civil.md) for individual references.

The public index pages retrieved on 26 December 2026 supplied 2,408 distinct B numbers and 3,819 abbreviation rows. Four bibliography rows lacked a B number. The table gives SHA-256 values for the uncompressed HTML responses.

| Cache entry | SHA-256 |
| --- | --- |
| `allbib` | `56ca38e4be892a77349ad0d948e81ed9cfcf33c264a9822c19f6e202eb09fdeb` |
| `abbrevbib` | `e3fc7bd587f100d739d2b96726648a939c20c15c11493b68432f9d459f3913b8` |
| `bib/028614.html.gz` | `8fe704cfa08f7ee1774071f41ed620612696968e3e3ebe8cc4f07ea571450d53` |

For OIP 104, the optional local `edition_oip104.jsonl.gz` supplies the text volume imprint, catalogue page, sale document number and CDLI edition or inventory anchor. A confirmed tablet assignment, exact citation and unchanged bibliography digest are required. The source year and discrepant work year remain separate. Rebuild the [OIP 104 observations](edition_oip104.md) first to reproduce these verification records.
