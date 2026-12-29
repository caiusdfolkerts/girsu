# Reading BDTNS remarks

The observations here refer to the public *Remarks* at each linked [BDTNS](https://bdtns.cesga.es/) catalogue record. Cite Manuel Molina Martos, CSIC, the individual record and retrieval date, and the named contributors. Follow the [BDTNS credit and reuse conditions](bdtns.md). This layer includes facts, attributions and locators, with no copied comments, transliteration passages or images.

The catalogue’s *References* and its *Remarks* can disagree. A reported error, rejected link, old shelfmark, alternative provenance or prior collection stays with its own source. The extraction does not transfer a correction into the underlying catalogues or merge records.

Where a note points to another item for comparison, `comparative_reference` keeps the citation outside the default list of tablets discussed under that item. See P133112 on ITT 5, 6866, P414550 on SAT 1, 177 and P315748 on PPAC 5, 215. Likewise a cross-reference to the remarks on TCTI 2, 3912 does not equate P499938 (L 3912*) with P133108 (L 3912). References to the collection as a whole carry scope `collection`. Use `--include-context` for these references.

An asterisk can distinguish two printed items. Limet's comparison at
[028409](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=028409)
separates RA 62, p. 14 no. 22* (P108829) from no. 22
([028664](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=028664), P109083).
In contrast, for RA 58, p. 105 no. 85, Molina corrects the inventory at
[039274](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=039274)
to BM 16029. The unstarred reference in the correction and the starred
edition on that record both lead to P317335. The locator keeps each
source's punctuation. No such correction establishes the attribution of
no. 86.

## Source and scope

Each row retains the source URL, evidence status and matching basis from the corresponding BDTNS record. `details.bdtns` preserves the six-digit identifier. The source response digest and retrieval date match the main evidence. `details.remarks` contains one entry per signed block, in display order. A block without a named contributor can also be recorded.

- `index` counts from 1. Assertions in `publications`, `relations` and `issues` use `remark` to point to this index.
- `attribution` records the mark on the block, sometimes a bibliographic citation. A person credited with identifying an object can differ from the contributor who recorded that identification.
- `facts` contains typed claims such as previous custody, collection dispersal, loan, loss, accession history, object condition, reading difference, collation, edition concordance or reported acquisition. A collection-wide statement stays scoped to that collection. A named deposit does not establish ownership. A lot maximum is never used as a tablet measurement.
- `links` and `malformed_links` preserve references in the comment. The latter can include a closing bracket absorbed into a source hyperlink. These links were not individually tested.
- `bdtns_mentions` and `p_mentions` record numbers in the block. Merely mentioning a record gives no relationship. The BDTNS field omits the enclosing record itself.
- `relations` distinguishes, among other things, text parallels, proposed envelopes, comparisons, casts and explicit rejections. An uncertain assertion has `status` of `candidate`. A rejection is expressed by its own predicate, for example `rejected_envelope`. The external number, edition or inventory is the target as stated. A paired P number can also appear as `target_p_id`. Neither the existence of a duplicate nor similar text is enough to identify a physical copy.
- `publications` records further precise citations. References used for comparison, collection history or rejection carry distinct types. Another tablet’s citation can instead appear as a relation's target designation. `key_year` can give the bibliography date when the remark itself gives none. `key_status` applies only to the work identification.
- `issues` records alternatives and mismatches, including published numbers the source rejects. Those strings do not generate accepted inventory identifiers.

For example, [023293](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=023293) explicitly rejects pairing MVN 10 198 with the envelope MVN 10 199. The seller's description and dimensions are scoped to the disputed envelope. For [016956](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=016956), duplicate designations and the proposal that multiple witnesses are casts are recorded separately. For [000091](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=000091) the proposed tablet and envelope remain a candidate pair.

The remark on [051655](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=051655) reports a join after 1961. The inventory supplies the two components, BM 013655 and BM 013660. In contrast, [157939](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=157939) and [197185](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=197185) describe fragments of different tablets glued together. Both have a P248978 association. `glued_to` preserves this physical relationship separately from a join.

The [197199](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=197199) remark attributes EAH 98 to [022461](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=022461) and questions the assignment to BC 002733. The label in the remark reads EAH 089. The inventory field reads EAH 098*. The primary catalogue associations and the historical report of a missing tablet and envelope remain separate.

## Reproduction and review

The [work checks](bdtns_matches.tsv) identify 96 previously uncertain
works in the 266 remark citation occurrences across all assignments.
Of these, 46 refer to ITT II or II/1 in a record that directly cites
the volume and ten repeat the same numbered TCTI I entry. Another 40
match specific short headings in seven independently checked works.
These are asserted identifications at work level. A page inside a
remark remains a reported location. Competing TCTI numbers for P110631
and P110724 retain their qualifications.

Run after [the main BDTNS extraction](bdtns.md), using its same private cache. Neither this command nor the tests issue network requests.

```sh
python3 -m enrichment.acquire.bdtns_remarks --cache "$CACHE" \
    --pending "$CACHE/remarks-pending.tsv"
python3 -m unittest enrichment.tests.test_bdtns_remarks
```

The optional private report lists unreviewed BDTNS numbers, note indices and digests. The [review table](bdtns_remarks.jsonl) is keyed by BDTNS number and a SHA-256 digest of normalized displayed note text, a newline and the normalized attribution without its display brackets. The text is parsed from the retained HTML, with line breaks treated as spaces and whitespace collapsed. A review can cover the same wording on multiple listed records. The match requires both the listed BDTNS number and the full digest.

The December 2026 cache yields 903 remark records with 967 blocks. The review table covers 935, and the explicit pair rule covers 32. The pending report is empty. A review can consist of a source pointer or a claim scoped to a collection, auction lot or comparison object.

Explicit BDTNS number pairs attributed to Erman Utku Avşar in July 2026 with the [line comparison project](https://ermanreads.com/ur3/) link use a restricted pattern. It accepts a list only when every pair explicitly includes the current BDTNS number. This records the source's text-parallel observation. It does not infer a third parallel by transitivity.

A new or changed block that lacks a reviewed match receives `review` of `unresolved` and no borrowed claims. To extend coverage, review the original source at the recorded location, add only typed observations to the table against its new digest and rerun. The review does not purport to transcribe every detail, authenticate quotations against unpublished correspondence or independently verify every historical statement.
