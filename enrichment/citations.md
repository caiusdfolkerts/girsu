# Tablet citations

`citations(record, works)` reads a tablet dossier from `Catalogue.get` and uses the
shared `WorkCatalogue` to resolve bibliographic keys. Each entry describes one
reported association. Its `citation_ids` identify the original rows in the
`publication` view. The sorted `evidence` IDs identify the source records.

## Reading the fields

- `scope` preserves an item's relationship to the reference, including an
  individual historical or component citation. A source may label a
  citation more narrowly than the parent record. `context_only: true`
  identifies background such as an inventory range, a whole collection
  or a lot. For example, a numbered ITT entry and the inventory history
  in the same volume have different scopes. Use `work --include-context`
  for the broader references. A range given by the Geneva, Pushkin,
  Rylands or Hoffman catalogue is treated the same way. An explicit
  reference to an individual member is indexed separately.
- `work_key` is the representative of an accepted family of work records.
  Consult the work catalogue for the authors, title, edition and publication
  details. A reference can lack a work key. In that case the supplied credit
  and date may help identify the cited manuscript or collation.
- `status` qualifies the tablet association. Where present, `key_status`
  separately qualifies the identification of the work. Use both when selecting
  references. For example, a confirmed BDTNS association may have an asserted
  work assignment based on the image credit. A rejected identification remains
  explicitly typed and carries candidate status for the association.
- For reviewed BDTNS assignments, `key_evidence` records the checks and
  their scope. A variant author or year can appear in `authors_as_cited`,
  `year_as_cited` and `key_year`. For separately identified contributions,
  `container` retains the source’s attribution to the larger work and its
  own status. For example, P201513 cites M. Capitani, Nisaba 3/2 no. 53.
  The other part in the same volume covers Umma.
- `designation` and `reference` preserve the indexed strings, including
  punctuation, leading zeros and qualifiers. When CDLI's reference
  contains only a comma, an unpublished notice or a repeated NFT
  abbreviation, `source_reference` retains it and `reference` is empty.
  The original remains in `evidence.data`. The optional `locator` extracts
  complete page, plate or item expressions and simple numbers with a
  supported reading. A work's page span belongs to its bibliography.
- A scan can supply `part`, `section`, `printed_page` or `printed_plate`
  independently of the text number and digital leaf. A labelled page
  search can also retrieve a record with a longer reference such as
  `p. 232 (PDF p. 233), P100144`. Search for `pp. 232–233` to find
  that exact printed span. Ranges stay intact. For indexed registers
  the reader also checks explicitly labelled pages in repeated lists.
  It leaves pages inside quotations or parenthetical examples alone.
  Keep the volume on a Sallaberger table query, as in
  `work B001093 --at 'II, table 28'`.
- The eBL series number, when supplied, stays with the series.
  A bare number in its reference field can be an item or a discussion
  page. An exact literal search with `--at 19` includes those readings.
  An explicit `--at 'no. 19'` requires evidence for an item number.
  For a reviewed page reading the citation keeps the literal `reference`,
  gives the searchable `locator.page` and explains the inference in
  `locator_basis`. The rendered `locator_label` distinguishes the page
  from a number of uncertain type. For example, on P226923 eBL gives
  “14” for the MVN 10 edition and “no. 20” for the copy. The first
  remains untyped.
- `type` records the contribution as indexed or the explicit relationship in
  the source. The earlier American collection tables use the function of each
  table, such as a register entry or a concordance. `formats` gives the
  recorded content, such as a hand copy, translation, transliteration or
  excerpt. Where the source locates a particular passage, the entry can also
  give its language, scope, coverage, face and page. A shared file or work
  identifier within one evidence record supplies this link only when a single
  citation matches. The record's `resources` retain the separate credits.
  A catalogue pointer or a group locator cannot transfer a platform's media
  credit to a study. On P143198, for example, the BDTNS record credits
  J. Arrojería for the transliteration. The citation of Maekawa's Kyoto
  no. 9 identifies a hand copy. When BDTNS names a contributor to a CDLI
  record, the credit stays with that citation. On P235778, Oshima's 2004
  hand copy and transliteration are separate from the 2012 photograph.
- `scope` keeps a historical citation, group reference, component or collection
  record in its original context. `citation_class` distinguishes a reference,
  an explicitly unpublished item or manuscript, and a catalogue label such as
  `unpublished unassigned ?` or `CDLI Seals 004314`. An unpublished designation
  represents the source's statement at the time. A later edition can coexist.

## Pages reported in CDLI comments

Five [reviewed references](comment_references.py) give locations absent
from the tablet's other citations. Each has type `reported_reference`,
status `asserted`, the CDLI record URL and the original phrase in
`locator_source`. The two repeated phrases each supply one citation.
Copies in the historical catalogue add no further occurrence.

- On [P110611](https://cdli.earth/artifacts/110611), Englund specifically
  identifies the obverse lines cited by Maekawa in ASJ 14, p. 221.
  His further pointer to ASJ 19 and his comparison with the same ASJ 14
  page on P102233 leave open whether the studies discuss those tablets.
  On [P102266](https://cdli.earth/artifacts/102266), the pointer to
  Maekawa in ASJ 11, p. 115, is distinct from the edition on p. 134, no. 62.
- On P205236, [CBT II, p. 339](https://etana.org/sites/default/files/coretexts/20240.pdf#page=355)
  indexes BM 15892 under both Šu-Sin and Ba-ba-ti. The inventory entry
  is on p. 20. The index establishes the printed reference while the
  interpretation of the seal remains a separate question.
- For CBT III, [P207853](https://cdli.earth/artifacts/207853) reports p. 238
  without distinguishing fragments, and [P381162](https://cdli.earth/artifacts/381162)
  reports p. 245. The page numbers in these and the ASJ comments are
  CDLI's reports. Only the CBT II index was checked in print.

## Reading an unmarked number

`TSDU 3` and `TSDU no. 3` retrieve P135176. `TSDU p. 3` also finds
P135178, whose edition is no. 7. eBL separates its discussions on
3–6 from its explicitly numbered editions. Four correction references
give 130, the last numbered page in the
[library description](https://rebiun.baratz.es/OpacDiscovery/public/catalog/detail/pdf?detailId=b2FpOmNlbGVicmF0aW9uOmVzLmJhcmF0ei5yZW4vMTk0NDczMzQ).
These page readings are inferences. A separate museum citation of
plate 3 for P135179 is searchable as `TSDU pl. 3`. For Berens the
discussion numbers correspond to Pinches's *Additional Notes* on
pp. 152–153. The disputed assignments to individual texts on p. 152
remain candidates.

In Buchanan, [p. 210](https://babylonian-collection.yale.edu/sites/default/files/files/Buchanan1981.pdf#page=230)
distinguishes no. 541 (NCBT 2251) from 541x (NBC 23).
[Page 233](https://babylonian-collection.yale.edu/sites/default/files/files/Buchanan1981.pdf#page=253)
likewise distinguishes 617, 617x and 617xx. A citation that omits the
required suffix remains a candidate. The same catalogue number can
legitimately retrieve two records. `ENES 672` identifies the impressions
on NCBT 2263 (P304299) and the separate composite seal (P455436).

The same publication can use both text and page numbers. Search for
`MVN 12 no. 94` to find P116356. Search for `MVN 12 p. 94` to find
five collations, including P107541. On that record the earlier catalogue
has just “94” for a collation. CDLI explicitly supplies the page. A
literal search with `work 'MVN 12' --at 94` retains both readings.

In Mercer's JSOR 13 and 14 articles and the second installment of
[Lambert's RA 55 study](https://cdli.earth/publications/1649494), some
compact references have a page followed by a text number. The reader
recognizes the combinations checked against explicit BDTNS references.
For P100872, `142 59` means `p. 142 no. 59`. Keep the initial zeros in
P115038's `139 008`. P133517's `136 3` instead refers to
[note 3](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=015372).
On P114611 [CDLI](https://cdli.earth/artifacts/114611) gives `139 11`,
while [BDTNS 020322](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=020322)
cites no. 10. Only the page is extracted from the compact reading.
The literal readings are searchable under the respective work keys.

An unmarked page in an abbreviated journal citation can be identified
by the method used to locate the article. The citation keeps the literal
number and gives the method in `locator_basis`. Thus P135793 cites
OrAnt 13 p. 209. The `209` in the historical bibliography does not supply
a text number. Check for numbered entries within the page span too.
In [the Leipzig catalogue](acquire/europe_leipzig.py), SIL 67 is no. 13
on p. 18 of Neumann's contribution. In [OMRO 56](acquire/europe_leiden.py),
no. 7 occupies pp. 8–9. For nos. 7–10, ORACC gives the text numbers
as pages. Those readings are candidates. With candidates excluded,
`OMRO 56 p. 8` finds P124369, whereas `OMRO 56 no. 8` finds P124370.
Römer's [entry for A 1899/3.6](https://www.rmo.nl/wp-content/uploads/2026/04/NR_56_1975_1-19_-_Roemer_-_Keilschrifttexte_im_Leidener_Staatlichen_Altertumsmuseum.reduced.pdf#page=10)
starts on p. 9. Both `OMRO 56 p. 9-12 8` and `OMRO 56 pp. 9–12 no. 8`
locate that entry. A complete span alone cannot supply an individual
page hit such as `p. 10`.

An explicit list such as `pp. 265, 268` supplies two individual pages.
Both find P200585 under `Molina 2023, ch. IX`. Page 266 does not.
The full chapter label distinguishes this work from another Molina
publication in 2023. Similarly, `Garcia Ventura 2012, PhD p. 146`
locates the thesis page. The field `locator.pages` keeps each
number in order, including in Notizia's chapter 6 tables, where
`§6 pp. 114, 143` cites P100205. This reading requires a complete
plural page list. A singular page marker followed by another number
can introduce an item. Notes, inventories and mixed ranges retain
their own wording.

For Greco's [pasture plots](https://cdli.earth/articles/cdlj/2021-2),
use both the section and the text number, e.g.
`CDLJ 2021:2 §5.1.11, text 11` or `B006946 §5.1.11 Text 11`.
The article links TCTI 1, 743 (P110612) there. Section 5.1.1 gives
MVN 2, 78 (P113377). BDTNS 031727 gives §5.1.1 for text 11, and
044519 gives §5.1.8 for text 18 in §5.1.18. Those two references
retain their reported wording and formats with candidate status.

In Notizia's *Nisaba* 22 §6, p. 132, the label “Liv 63” identifies the
item on p. 32 of Fish's article. The shortened “63” on p. 129 remains
uncertain. “FM 56” on p. 149 likewise retains its inventory prefix.

In Jean's article in RA 19, unmarked numbers
run beyond the article's 44 pages. The matching historical numbers retain
their literal form without a page or item assignment.

The three parts of HLC give text and plate together, often with different
padding. Both `HLC II pl. 51` and `B005779 pl. 051` find P109880, no. 1.
The [register](https://archive.org/details/haverfordlibrary02bartuoft/page/n32/mode/1up)
gives part II, p. 29. Each numbered register entry carries a separate
`work_locator` for the printed part, with the original line in `locator_source`.
It is a second way to find the same evidence. The spelling
`HLC 001 (pl. 051)` gives the item first, whereas `HLC 1 pl. 51`
asks for a plate in part I. On P109902 the BDTNS form “024 (pl. 16+154)”
combines plates in [part I](https://archive.org/details/haverfordlibrary01bartuoft/page/n28/mode/1up)
and [part III](https://archive.org/details/haverfordlibrary03bartuoft/page/n59/mode/1up).
The two register entries locate the plates separately.

The printed fascicle also matters in ITT. Use
`work cdli:17906 --at 'II/1, p. 24 no. 762'` for P110632.
The corresponding II/2 query for p. 18 no. 3160 finds P132415.
In TCTI 1, P110694 has no. 824 joined to L 27774. CDLI explicitly
supplies the L prefix. The compound remains searchable as written.
On P110891 both nos. 1021 and 1022 occur within the volume's sequence.
The [title of TCTI 2](https://cdli.earth/publications/39298) gives three
ranges, 2544–2819, 3158–4342 and 4708–4713. On P114662 the literal
`4284 + 7211` remains searchable. [BDTNS 020372](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=020372)
also cites ITT 4 no. 7211. The inventory includes both L numbers.
Only 4284 is in the TCTI 2 sequence. Similarly, [BDTNS 044315](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=044315)
cites TCTI 2 no. 3944 for P133140, with L 4759 in the inventory.
These lookup limits follow the stated ranges and the other catalogues.
They leave the wording of both joins in CDLI intact.

## Compound and indirect references

A search can reproduce a complete published table row. In
[Firth 2012, p. 58, Table 1](https://tidsskrift.dk/atr/article/download/167190/208187#page=2),
`Firth, ATR 54 p. 58, Table 1, DAS 311` finds P109033. The following
row gives `MCS 5, 31 AOTc 229` for P112793. Although the second tablet
was also published as DAS 229, that designation does not replace
Firth’s citation. The additional lookup requires the whole reference as
stored on one occurrence. It can start with a work label different from
the source's preferred form. Supply the punctuation within a complex
reference, or use `work` with `--at` for a separate work and locator.

A printed number can recur in the same list. In [Notizia 2009, *Nisaba* 22,
pp. 192–198](https://www.academia.edu/432544/I_testi_dei_messaggeri_da_%C4%9Cirsu_Laga%C5%A1_della_Terza_Dinastia_di_Ur),
the catalogue gives 76 to both BM 23446 (P320380) and HSM 1345 (P405816).
The concordance and edition identify HSM 1345. Compare the three searches
below. No record inherits another tablet's edition by sharing a number.

| Search | Catalogue records |
|---|---|
| `Nisaba 22 §8.1 no. 76` | P320380 and P405816 on p. 193 |
| `Nisaba 22 §8.2 no. 76` | P405816 on p. 196 |
| `Nisaba 22 §8.3 no. 76` | P405816 on pp. 235–236 |

A compound designation keeps its entire literal form. Each indexed component
points to the parent via `parent_citation_id` and carries the parent's role.
For legacy strings `start` and `end` are zero-based character offsets with an
exclusive end. A format or credit assigned to the compound stays there. The
image credit on P109950 points to HLC 2 while the separate HLC 1 and HLC 2
locators remain individually addressable.

For a numbered edition, an equation between two numbers can support
lookup under either. NATN 677 and 682 both retrieve P121375. A publication
history can abbreviate an equation between volumes. On P113842 compare
CDLI's “282 = 787” under MVN 13 with the full statement in ORACC and
the earlier catalogue. No. 282 belongs to MVN 3 and no. 787 to MVN 13.

`reported_by` and `reported_at` identify the work and passage reporting a
reference. `reference` is the location in the cited item. The same distinction
applies to `cited_by` and `cited_at`. An AST heading and its bibliography can
therefore preserve two different references to a single work. The BDTNS
remarks index supplies the subjects of the remark under `remark_subjects`.
These describe the remark as a whole. A bibliographic reference in it may
serve as a comparison or be explicitly disputed.

Scan entries distinguish printed pages and plates from PDF pages and scan
indices. The section, part, index loci, captions and any documented errata
identify the particular witness. A repeated item number can occur in an
index, a hand copy, a translation and an erratum.

The [AfO Register examples](acquire/afo.md) illustrate these distinctions.
The [reviewed references](acquire/reported_works.tsv) attach work keys
to specific reported forms in AST and the legal studies. The key of a
reported work remains separate from the key and pages of the reporting
publication. A doubtful locator stays doubtful even when the work is known.

A bare CDLI P number, including a historical UCLA pointer in a museum
bibliography, is a catalogue label. The source's role, including a
collation or a study in BDTNS, and its original pointer remain searchable.
These entries do not count as independently identified publications.

## Qualifying a reference

The [comparisons](acquire/publication_reviews.jsonl) cover specific
differences in attribution or numbering. Each requires one match to the
cited form and one to its stated witness. A changed or duplicated witness
reopens the case. `reviewed_locator` restricts the disputed reading,
including repeated labels under the same P. The record and other
publications keep their own status. For the Durham tablets ORACC reports
CDLN where [the article](https://cdli.earth/articles/cdlj/2015-3)
gives CDLJ. On P361737–P361740 (§§2.22–2.25) and P114408 (§2.36),
the sections agree with both CDLI 1777543 and BDTNS B006578. The disputed
ORACC readings appear under the Durham article with `include_candidates=True`.
[CDLN 2015:3](https://cdli.earth/articles/cdln/2015-3) is a separate note
by Klaus Wagensonner.

For [Comptabilité IX](https://archive.org/download/comptabilitchal00virogoog/comptabilitchal00virogoog.pdf#page=22),
royal grain, Nin-ana, Lu-kalla and the Hunuri year agree with P133651
(TÉL 139). The competing references on P133516 and P133608 remain
candidates. Their TÉL numbers 10 and 100 still identify those records.
The review checks the printed heading and the stored checksums of the
numbered inscription lines. The Roman heading is searchable in its own right.

For HLC nos. 125, 183 and 276 the register and the plate captions agree
against the CDLI plate numbers. See especially [part I, p. 25](https://archive.org/details/haverfordlibrary01bartuoft/page/n34/mode/1up)
and [plate 36](https://archive.org/details/haverfordlibrary01bartuoft/page/n108/mode/1up)
for P110150. The wool account and accession year support that register
entry. The part III attribution and plate 306 remain visible as candidates.
This judgement concerns the printed reference alone.

For ITT II/1 nos. 761, 885, 899, 981 and 1005, the entries differ in
content from the corresponding modern readings. For instance, [no. 761](https://archive.org/details/p1inventairedestab02consuoft/page/n33/mode/1up)
concerns offerings, while P110631 records barley for brickmakers.
The historical attribution on P110631 is a candidate. The modern L number
and TCTI 1 no. 761 remain. The [review in ZA 82](https://epub.ub.uni-muenchen.de/6413/1/6413.pdf#page=7)
compares the old text with TCTI 1 no. 791. The physical identity remains open.

The archived CDLI catalogue of 2022 already has YRBC numbers for the
Rosen tablets. In 13 cases the same number is still recorded under the
work key for *Nisaba* 34, while BDTNS or eBL reports a different number.
The [publisher](https://crievoa.unime.it/en/node/49) dates the book to 2023.
The [preview](https://crievoa.unime.it/sites/cnt12/files/2024-01/Nisaba%2034.pdf#page=4)
lists the concordance on pp. 83–108 without reproducing those pages.
The earlier reading remains searchable as YRBC and has scope
`prepublication`. Only the explicit later citations enter the ordinary
item index in those cases. Their status concerns the catalogue evidence.
There is no general offset, and the printed numbers still require checking.
Compare `YRBC 1123`, `Nisaba 34, 1120` and `Nisaba 34, 1123`.

For two disputed Berens references see the [printed notes](https://archive.org/details/babyloniantablet00pinc/page/n171/mode/1up)
and the [comparison of passages](acquire/literature.md). A disputed
pointer to p. 152 leaves the edition and hand copy on the same tablet intact.

For P114494 compare Pinches's [edition and translation](https://archive.org/download/proceedings10englgoog/proceedings10englgoog.pdf#page=208),
[hand copy](https://archive.org/download/proceedings10englgoog/proceedings10englgoog.pdf#page=211)
and [correction to line 1](https://archive.org/download/proceedings10englgoog/proceedings10englgoog.pdf#page=213).
The CDLI reference to the preceding article remains a candidate.

Earlier catalogues can give the entire reference in one field. The
[resolver](references.py) retains that label, using a reviewed series
or the division between work and locator independently given on the same
tablet. Conflicting divisions do not supply a new locator. A second key
for the same work can corroborate an identification. A volume and one
of its contributions remain distinct.

### Consecutive notes

In [Jones, AS 20, p. 58](https://isac-assets.s3.amazonaws.com/isac-publications/as20.pdf?VersionId=.qwVIfdMPXj9kNvYV3BoDcxluFq3jP86#page=72)
all seven tablets named in note 73 recur in note 74. Try
`Jones, AS 20 p. 58 n. 73` or `Jones, AS 20 p. 58, nn. 73–74`.
The reader recognizes both numbers when a single page is qualified by
two consecutive notes. A longer range stays intact. The [passage
index](acquire/afo_passages.tsv) records the citation to CT VII pl. 31a
in n. 74 as a candidate. The body of the article gives 31b.

## Reading editorial evidence

The `type` describes the individual occurrence. `additional_roles` covers an
explicit further role such as a study reporting a collation. `study_notes`
carries the passage, reported reading or observation with the citation.
A chapter's subject (`study_subject`) is distinct from a tablet's contents.
P111218 has an explicit “not collated” note. P128389 records Sollberger's
check of a plaster cast. P202733 credits Mark Geller for a collation cited
in Jagersma's article. In UDT, the errata keep their separate page,
section and, where given, `lines_discussed`. For P136173, compare the
[corrections to lines 10, 32 and 64](https://archive.org/details/urdynastytablets00niesuoft/page/n205/mode/1up)
with the correction to the translation.

In Andrew Pottorf's research deposits, `csv_row` locates a row in the
version-specific file. The projection preserves `source_row`, including
the supplied reading, comment and row version when present. The row
version differs from the DOI of a deposit. `version_role` marks the
selected deposit or an earlier one. The Markdown entry prints readings
from the selected version with credit and licence. Earlier rows and
candidate matches remain available separately.

Some references identify very small units. `Kyoto 2000` is the abbreviation
in the evidence. Its local key groups the numbered contributions without
inventing a title. The MCS volume, the article in it and a passing comparison
to another article are distinct. A disputed citation of MCS p. 58 under
P116021 remains a candidate. BDTNS 024199 and the independent
CDLI reference on P116084 associate HSM 6331 with that record.

## Limits of the work index

In the December 2026 snapshot 18 entries have a current reference but
no accepted current work key. Fourteen are sale or auction references,
two point to Library of Congress handles, and two are photo labels.
They are searchable as designations. An auction date, a photograph and
a bibliographic work have different meanings. There is also a large
group of unpublished inventories with no title to resolve. These have
their own status in the [availability table](reports/availability.csv).

## Repeated claims

The list follows the order of the first matching citation ID. Grouping requires
the same work, exact reference, type, scope, statuses and other citation
details. The primary references of CDLI and ORACC sometimes give the same
work and reference in two forms. In that case `alternate_designations` keeps
the additional literal labels. Unkeyed references, component scopes, compound
parents and references without a locator retain separate entries. The dossier
preserves each original source and its citation in full.
