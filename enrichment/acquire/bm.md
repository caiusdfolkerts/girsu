# British Museum

[Source: British Museum](http://collection.britishmuseum.org). Retrieved 26 December 2026.
The evidence identifies historical catalogue records. Neither the museum nor the
archive providers have reviewed the matches.

## Sources and rights

1. [British Museum linked data, 2014](https://huggingface.co/datasets/dejp3/british-museum-rdf-2014/tree/b9f92fad316a64562b7952a6ee5b917c3a906b01), mirrored by dejp3.
   The script checks the SHA-256 of `bm_eval.tar.gz`, reads `eval_full.nq` as a
   stream and retains selected predicates on department W objects. Every RDF match
   links to its historical object URI, including the original prefix, even if
   the old service no longer resolves. The mirror cites the
   [British Museum Open Data Licence v1.0](https://web.archive.org/web/20130407221503/http://collection.britishmuseum.org/Licensing).
   [An alternative distribution](https://academictorrents.com/details/00422309df7aea69c7475141fa5ec0dcf5862bc3)
   cites [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).
   Keep the source credit, object identifiers and licence notices. Observe the
   more restrictive conditions for any material requiring permission pending clarification.
2. [Collection Online CSV exports, hayeah v1.0](https://github.com/hayeah/british-museum-dataset/releases/tag/v1.0), released 4 March 2026.
   The script checks the SHA-256 of `bm-search.tgz` and uses exact pairs of
   *BM/Big number* and *Reg number* in Middle East. The files cover selected
   searches with overlap. Many undated objects are absent. Rows usually have
   46 fields under 47 headings, so the final Joined objects field is unused.
   `csv_rows` contains filename and one-based CSV record number including header.
   Image URLs refer to previews, with rights reserved by the Trustees of the
   British Museum or other rights holders. Consult [museum permissions](https://www.britishmuseum.org/terms-use/copyright-and-permissions)
   before reuse. No images, curatorial passages or transcriptions are included.
3. [Internet Archive CDX](https://web.archive.org/cdx/search/cdx) URL index.
   A timestamp and HTTP 200 response corroborate the existence of a URL only.
   The three queries cover W_189, W_190 and W_191 prefixes through 26 December
   2026 at 17:15:59 UTC. The public index may change retrospectively.

## Registrations and printed volumes

The second pass over reassigned WCT records requires exact matches to
both marks on the same RDF object. It attaches historical descriptions
to 415 confirmed identifications. Of these, 407 concern a component.
The 365 preservation observations distinguish 352 firing dates from
13 condition grades. These rows also supply 288 acquisition statements
and 41 sets of dimensions. Counts are by observation.

Where CDLI prints a comma for CBT III, the comma supplies no page.
Of 45 such entries, 43 have independent museum links to bibliography
8330 for 49 objects registered in 1898–99. Their `museum_locator`
retains the inventory and registration. The remaining two have explicit
entries in II at [p. 188](https://etana.org/sites/default/files/coretexts/20240.pdf#page=204)
for P202316 and [p. 214](https://etana.org/sites/default/files/coretexts/20240.pdf#page=230)
for P204675. [MacGinnis, JRAS 16.3 (2006), pp. 305–306](https://doi.org/10.1017/S135618630621647X)
describes the 17 collections in III. This DOI identifies the review.

The distinction matters for joins. P102010 has entries in both
[I p. 16](https://etana.org/sites/default/files/coretexts/20268.pdf#page=28)
and [II p. 193](https://etana.org/sites/default/files/coretexts/20240.pdf#page=209).
For P102150, [II p. 158](https://etana.org/sites/default/files/coretexts/20240.pdf#page=174)
explicitly joins BM 20055 to BM 28407, registered in 1898 and assigned
to III in the museum data. By contrast P108626 is BM 12246 in
[I p. 2](https://etana.org/sites/default/files/coretexts/20268.pdf#page=14).
The BM 21246 cited in CDLI is a separate entry in
[II p. 196](https://etana.org/sites/default/files/coretexts/20240.pdf#page=212),
corresponding to P499905.

## Regeneration

From the repository root with Python 3.10+, requests, Poppler pdftotext and GitHub CLI access
to public releases, supply the CDLI API JSONL and a cache directory.

```sh
python3 enrichment/acquire/bm.py --cdli /path/to/cdli.jsonl.gz \
  --cache /path/to/bm-cache --output enrichment/evidence/bm.jsonl.gz
python3 -m unittest enrichment.tests.test_bm
```

Cold runs transfer about 2.8 GB. The 48 GB uncompressed archive is never
unpacked on disk. Completed filtered caches are reused. The two compressed
archive digests are pinned in the scripts. Preserve `cdx*.gz` for an exact
replay of the URL observations. Archive lookups do not affect the matches.

## Initial inventory pass

CDLI collection 868, resource 92 and explicit BM inventories select 16,417
P identifiers, including mixed inventories. Of these, 15,961 have a confirmed
match, 417 have candidates only and 39 remain unresolved. There are 16,062
distinct confirmed RDF objects and five additional printed-catalogue
records. The tag `details.scope=component` identifies members of compound
inventories or registrations specific to a tablet and envelope.

* Whole-object identity requires an exact museum number in W after comparing
  decimal padding, suffix punctuation and case. A matching CDLI registration
  disambiguates a repeated inventory. In three cases a unique matching
  controlled object type disambiguates the number. A question mark in the
  CDLI inventory keeps a candidate. Prefixes and suffixes are never dropped.
* 894 CDLI links retain a registration conflict with the inventory in
  2014. This includes 60 E-prefixed Amarna records, 109 explicitly related
  cases and further suffix differences. A case can be associated with a
  tablet without being the same object. For example, P100306 BM 014861
  matches WCT173683. The CDLI registration points to WCT66096, case 14861,a.
  For P207450 the matching inventory is 29815 on WCT183993. The disputed
  registration gives E29815 on WCT66548, also in before_1000bc.csv row 31121.
  Each conflict preserves both readings. In 278 cases an independently
  recorded accession and explicit case evidence support the component link.
  A registration-only candidate retains its conflicting inventory. No link is corrected in CDLI.
* P207074 illustrates a different kind of mismatch. The bare number
  BM 26168 gives WCO24545, a Late Uruk stamp seal. The CDLI museum link
  points to WCT70132, an Ur III tablet with ten columns, BM 26168,a.
  The number of columns and the references to oxen, barley and sowing
  agree with the CDLI genre note. BDTNS 054365 supplies the lettered
  link and cites CBT III at BM 026168a. The tablet is confirmed. The
  seal and its photograph remain candidates. The evidence says nothing
  about the presence of a corresponding case.
* A derived locator uses the explicit 2014 registration in the modern URL
  format and stays a candidate. Current object pages were inaccessible.
  CDX does not establish current availability or identity.

## Components and historical pointers

Run `python3 -m enrichment.acquire.bm_components --cache /path/to/bm-cache`
after the inventory pass. The program reads explicit case, join and mould
statements in the 2014 descriptions. It searches both from the linked
tablet and from the separately catalogued case. Of 383 supplementary
observations, 295 confirm a component by inventory and registration.
The relationship evidence includes 325 case-of statements, three proposed
inverse links, 15 join statements, seven references to casts made from
the same tablet, a cast comparison, an explicit rejection of an envelope
pairing and one reciprocal report of a shared seal. These counts
describe observations. A join can be recorded
twice and different parts can share a P number. The description stays in
the museum archive. The supplied data retain numbers, typed relationships,
source locators and confidence. The [coverage report](../COVERAGE.md)
counts distinct P numbers after all comparisons.

The paired registration check requires the BDTNS combined inventory
and a separate registration reported for that P. A numbered museum
description of a case takes precedence. WCT174582 explicitly names
tablet 14864 on P116453. For P204428, the lettered object WCT180042
is a tablet fragment. Its registration identifies a component and
its role remains open. For P377980 the case WCT107829 remains a
candidate because CDLI and BDTNS both describe a tablet alone.
For P116456, P116474 and P318350 the museum describes the tablet
in a case. Only the scope of the second BDTNS link is established.
These three observations carry no separate RDF subject.

On P340550, P340552, P375583, P375789 and P375811 the eBL
registration follows the lettered case, while the eBL museum
number and external BM key name the unsuffixed item. The accession
is indexed with component scope. On the last three records a route
derived from the registration is explicitly unverified.

The `PX_physical_description` on WCT183632 (P205838) explicitly rejects
BM 28712,a as the case of BM 28712 (P205783). WCT180424 (P204433)
compares a cast with BM 24487 (P204432) using an equals sign. The same
comparison occurs in the historical CDLI `subgenre_remarks`. Neither
identifies an original for either cast. WCT175393 and WCT73734 report
the join of BM 13660 and BM 13655 from both sides on P206165.

For P104940, BDTNS 022804 lists BM 12561 alongside BM 12545 and three
unnumbered fragments. Its registration and museum link agree with BM
WCT72311 and the inventory entry in CBT I, p. 43. The component retains
its own dimensions and acquisition. BM WCT72311 and WCT173381 each
report a seal also present on the other. The latter remains an external
comparison (BM 12563), with no join or specific seal number assigned.

The historical bibliography contains 290 CDLI P-number links. The five
that name another P number all repeat a registration while disagreeing
on the inventory. Three targets are also in Girsu. Two are outside it.
See the [comparison procedure](inventory_review.md) and
[external CDLI evidence](../evidence/cdli_targets.json). These are
catalogue pointers and remain separate from published works.

## Reading the evidence

`PX_display_wrap` supplies dimensions with their original units, object types,
materials, techniques, bibliographic labels, acquisition, findspot, production
and authority associations. Text following `::` preserves a source qualifier.
Production place and findspot are separate. Authority associations are not
origin dates. Bibliography URIs are attached to a label only in one-to-one
cases. Historical museum classifications and issue flags are review evidence.
Among confirmed records, 23 have the object type cast and 22 the object type
forgery. Two more descriptions say forgery and two question it. Categories
can overlap.

Description terms are literal vocabulary matches from the named predicates.
They can occur in negated, qualified or comparative statements. They do not
establish genres, contents or condition. Physical facts come from constrained
patterns in `PX_physical_description`. Line counts retain source order without
assigning faces or computing totals. A seal label indicates an explicit
catalogue label only. Firing dates in `PX_condition` are conservation evidence.
Named duplicate, case, join and same-model cast relations require a numbered
reference in the BM description plus a unique unqualified CDLI target
inventory. Other numbered references remain local. No objects are merged.

## Printed catalogue cross-check

ETANA hosts [Figulla, CBT I (1961)](https://etana.org/sites/default/files/coretexts/20268.pdf)
and [Sigrist, Figulla and Walker, CBT II (1996)](https://etana.org/sites/default/files/coretexts/20240.pdf).
The script verifies the two PDF hashes, then uses Poppler `pdftotext -layout`
(tested with 26.04.0) to read the text layers. Retain the filtered inputs in
a private local cache. Only factual fields and page URLs are distributed.
The 8,059 page locators include 8,037 on confirmed objects and 22 on
candidates. A PDF page uses the viewer's one-based sequence. The printed pagination
offsets are 12 in volume I and 16 in volume II. Text-recognition errors may
omit entries. The script does not interpolate identifiers across gaps.

* In I, require the exact inventory in a unique numbered heading on PDF
  pages 13–284. In II, require both the entry number and registration,
  including its batch heading, on PDF pages 17–287. Exclude both volumes'
  indices. No base-number lookup for suffixed numbers.
* Five records lacking an RDF match have an independently printed
  inventory and registration agreeing exactly with CDLI. These carry the
  page as their primary URL and no RDF identifier.
* The BM bibliographic labels for the first two volumes are expanded when
  their entry is located. [The publisher's volume III record](https://www.scriptbooks.co.uk/product/56863/catalogue-of-the-babylonian-tablets-in-the-british-museum)
  supplies edition facts for the distinct Sigrist 2006a label with BM
  bibliography identifier 8330. We did not verify individual pages of III.
* Where just one inventory bears the suffix `A` or `a`,
  `component_registration_confirmed` requires all of the following. CDLI
  identifies a tablet and envelope together. The complete CDLI accession,
  including any letter and sequence, exactly matches a unique BM
  registration linked by CDLI. The numeric stem agrees. The museum type
  or description mentions a case or envelope or identifies the object as
  unopened. Confirmation concerns that component only. The inventory
  discrepancy remains explicit and no case is equated with its tablet.
* Twenty CDLI keys of the form `W_-NNNNN-a` have no registration in the
  RDF. Volume I describes unopened tablets in cases under the unsuffixed
  inventories and their registrations. The separate suffixed RDF entries
  give no registration. Both the CDLI pointers and the suffixed RDF keys
  can be searched as possible components. No physical link is inferred
  and neither key can identify a tablet on its own.
