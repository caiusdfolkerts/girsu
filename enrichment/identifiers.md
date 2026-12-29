# Concordance identifiers and reverse lookup

The `identifiers` list in a standardised entry groups the same scheme and
literal value only when status, scope, URL and resolver information also
agree. Each group carries its source evidence IDs in ascending order.
The same BDTNS number can appear in both a historical catalogue and the
current register. A component, alternate edition, candidate or disputed
assignment retains its own scope and status.

The URL is either supplied by the source or derived from a known catalogue
route, marked `url_basis=scheme_route`. A historical UCLA ARK can have
`resolver_status=unverified`. A link alone does not establish that the object
is present at the destination. Use the complete observations in
`Catalogue.identifiers(P)` for native keys, qualifiers and source positions.

## Looking up a mark

`Catalogue.find(value)` returns all matching P records and the evidence
for each match. Pass `field` to restrict the search to one scheme or label
type. Pass `include_candidates=False` for confirmed and asserted matches
only. Scope still matters when interpreting those results.

A complete museum mark can be qualified, as in `Louvre AO 27506` or
`British Museum BM 14821`. A bare institution name and number are
insufficient. A URL may point to a shared publication or a workbook
that attests an identifier. A `source_url` match documents that
reference. It cannot select an entry on its own. The same applies
to a publication alias that only identifies an inventory range.

The printed Parrot series supplies `TP 668` for P511465. `T 668` also
occurs on P128508. A bare T number never justifies a new TP alias.
Uncertain registrations such as `TP 331` retain their candidate status.

Delaporte and Parrot sometimes identify a seal by citing an impression.
For example, AO 4627 names the envelope P480968. The same mark on the
seal record P456388 leads to Delaporte T. 145. A search returns both
references, with `scope=seal_carrier` on the seal record. Only the
carrier's own mark can select it. A printed range likewise cannot
select an individual object. The blank number after AOT c. at T. 175
remains unresolved.

A dash followed by a letter is an incomplete accession. The literal
`— a` is available for P111790, but a search for `a` will not select
it. Missing-number notices, including `AO (number lost)` on P127960,
remain unresolved. A separate numbered reference remains searchable.
For P114481, BDTNS 021047 identifies Harding-Smith as a former collection.
Földi and Molina give APM 6434 for [Nisaba 33, 1138](https://cdli.earth/articles/cdlb/2023-3).
Only the latter supplies a number.

The readings `Erm XXXX` on P211408 and `TG xxY` on P109375 remain
candidates. CDLI gives `Erm 04123` on P211408. The literal alphabetic
mark `Erm AAA` on P212338 agrees across CDLI and BDTNS. A numbered
eBL key such as `LB.142.unk` remains distinct from a missing accession.

An exact digital leaf address can also return `citation_page` matches.
These include the citation ID, work key and occurrence status. They index
the supplied page URL only, including its PDF fragment or Internet Archive
leaf number. A digital leaf alone cannot select a tablet.

An unqualified search checks both literal labels and the publication
index. This includes an explicit item (`DAS, no. 311`), a key and locator
(`B000633 311`), a recognised numbered series (`NG 2, 200`) or an
author–year reference (`Witzig 2023 II, p. 79`). A literal hit on one
tablet cannot hide a fuller citation on another. Thus `CBT II, p. 188`
includes `p. 188, BM 20992,a`. A range never expands into separate pages.
Each extra match requires one accepted work and an explicit locator.
The result preserves the full reference and excludes wider contexts.
Use `work --at` with a specific key to disambiguate competing works.

Work lookup accepts Roman or Arabic volumes for CBT, CT, CTPSM, HLC,
ITT, MVN, NG, NSGU, SAT, SVS and TCTI within the limits in [identifiers.py](identifiers.py).
This substitution applies to an item search only when a locator follows.
For example, `ITT II/1, 03312` and `ITT 2/1, 3312` have the same search
forms. A bare inventory number stays literal.

An unambiguous work label also finds tablets cited under other names for
that work. Some abbreviations overlap with inventory numbers or volume
titles. Compare `Berens 14` with `Berens no. 14`, and `HLC 3` with
`HLC no. 3`. The string `cdli:110334` can denote both a publication and
an object. Use `work cdli:110334` to select the publication or `entry
P110334` for the catalogue record. The word `CDLI` followed by a space
and a number is also an object search.

```python
from enrichment import Catalogue

with Catalogue("girsu-enrichment.sqlite3") as catalogue:
    for label in ("A.O. 027506", "DAS 311", "BDTNS 028614", "AOT c 311"):
        print(label, [row["source_id"] for row in catalogue.find(label)])
    print(catalogue.find("https://collections.louvre.fr/ark:/53355/cl010151815"))
    print(catalogue.find("P517953", field="oracc_edition_key"))
```

The first four labels and the Louvre ARK lead to P109033. The short form
`DAS 311` also returns a disputed FactGrid alias on P128464. The last query
finds an edition catalogued under a different P suffix. An ORACC project path
by itself is a membership statement and has no item lookup.

The ordinary recall key tolerates spacing, case, punctuation and decimal
padding. Selected initial forms such as `A.O.` and `AO`, and the two
British Museum registration forms `1895,0330.81` and `1895-03-30, 0081`,
are also searchable. The variant is a second query against the same index.
The stored reading remains visible. Volume numerals are exchanged only for
specified series. The search keeps the part number in `ITT II/1` and
distinguishes `BM 13000`, `BM 13000A` and `BM 13000+A`.

The short form `L 3912` also searches `Ist L 3912`. This is a one-way
search expansion. An unqualified L mark can come from another collection.
An asterisk distinguishes `L 3912*` (P499938) from `L 3912` (P133108).
The alternative reading `Ist L 3912bis` is recorded on P499938.

Opaque identifiers require their own spelling. The two UCLA ARKs
`21198/zz001z08q1` and `21198/zz001z8q01` would otherwise share a recall
key. They locate P134605 and P375142 respectively. The identifier and
its `ark:/` form are both searchable. Known catalogue URLs are parsed by
service and key. Historical eBL Fragmentarium URLs retain their own evidence
separately from Library records.

## Shared references

A `resource_url` match reports the kind of resource and its role, including
an exact glossary page, reader leaf or alternate exposure. Follow the
source address with the complete query string and fragment. For example,
the [annotated glossary on PDF page 1653](https://mcdci.pages.uni-marburg.de/dnms-data/ast/glossar4-2.pdf#page=1653)
points to four catalogue records. Its [page 915](https://mcdci.pages.uni-marburg.de/dnms-data/ast/glossar4-2.pdf#page=915)
points to P128384 alone. The address identifies the leaf in both cases.
It cannot resolve an entry. Use `find` with `field="resource_url"` in Python
to separate resource links from `citation_page` observations.

A Q number can identify a composite. Its listed exemplars and references
are returned as `composite_witness` and `composite_association`. Only a
direct identifier can select the composite itself. Its text, photographs
and museum numbers do not pass to the witnesses.

Printed numbers can also be inventory numbers. For `Amherst 05`,
the matching mark in Girsu has a competing use outside the corpus.
A bare lookup still returns the attested reading. The single-entry resolver
requires a more precise identification. For an Istanbul group such as
`L 07218 + 07260` on P114669 both named components are searchable.
The original spelling and the evidence for grouping them remain intact.

## Alternative readings

Searches include explicitly equated inventories and the component names
in the reviewed inventory groups. A component hit identifies a record that
mentions that component. It does not establish a physical join. Uncertain
plus signs retain their qualification. A dash in place of a number, as in
`L ---`, is an unresolved label and does not match the bare letter.

Printed inventories, caption readings, secondary citations and combined
designation and locator searches appear under `printed_inventory`,
`caption_inventory`, `cited_as` and `publication_locator`. A combined
locator uses fields supplied together by one source. It can name a page or
entry that covers several objects. Use the cited work, scope and source
record to establish the relation to the object.
