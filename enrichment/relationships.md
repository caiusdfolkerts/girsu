# Reading documentary relationships

`relationships(record)` reads a dossier from `Catalogue.get`. Each item
gives the other endpoint (`target` and `target_scheme`), a broad `category`,
a specific `kind`, the direction, scope, status and supporting evidence.
For a P target, `in_corpus` distinguishes a local record from an external
reference. An edition, inventory or database number can remain a literal
endpoint. Its presence does not establish a match to a local P number.

## Direction and evidence

Read `out` from the present entry to the target, and `in` from the target
to the present entry. For example, P112980 has an outgoing `impression_of`
link to P454586. In P454586 the same link comes in from P112980. The
catalogue's inverse `impressed_on` observation supports that link. The
two observations describe one catalogue event. Neither establishes the
number of physical seals. Unidentified CDLI links have a separate list
from `unidentified_seal_links(record)`. Their placeholder never identifies
a neighbour.

Outer spaces in seal symbols are removed for lookup and grouping.
`raw_symbol` records the source form where it differs. Both views of a
CDLI impression retain the carrier's `seal_information` in
`carrier_seal_information` when supplied. On P202931 the link to
S004994 is reciprocal, but the note “or S005840” makes that identification
a candidate in both directions. The note alone creates no link. Questions
about the origin of a seal, the layout of its legend or a bibliographic
listing do not by themselves qualify the identification.

CDLI P546835 is
a dummy composite labelled “needed”. Its four pointers appear as
`unidentified_composite` with status `unresolved`. The P number and link
IDs locate the source statements. No common composition can be inferred
from them.

`both` denotes observations from both ends of a symmetric relationship.
For P128378 and P132262, reciprocal BDTNS remarks propose a possible
tablet and envelope pair without assigning roles. The result is one
candidate `envelope` relationship with `orientation` unspecified. A
source that identifies the envelope gives a directional `envelope_of`.

`within` denotes a relationship or key inside the present P record. For
P134380, eBL describes HS.1068.B as the envelope of HS.1068.A. The entry
gives the envelope as `origin` and the tablet as `target`. This distinction
uses each member's envelope flag in the eBL join group. For P116456
the registered components BM.13052 and BM.13052.A now have individual
checks. The resource label that names one and points to the other
remains disputed. For an unordered pair within a record the keys are in
lexical order.

For a BDTNS remark that identifies an envelope and a tablet by edition
number, `within` requires the same two labels in one confirmed CDLI heading.
On P131429 the proposed envelope is SAT 1 321 and the tablet is SAT 1 322.
The judgment remains a candidate. On P361861 the remark identifies
Nisaba 33 830 as the fragmentary case of Nisaba 33 829. The edition
labels remain local to the entry. `heading_evidence_id` locates the
joint heading and the remark retains its own evidence number.

[British Museum descriptions](acquire/bm.md) also identify cases,
fragments and casts. P116713 has two museum statements of one join.
Both observations survive under one relationship. A case of a tablet,
a cast from the same tablet and a second catalogue reference are
different relationships. None licenses copying the other object's data.

On P248978 the BDTNS remarks for Bod. A 022a and Bod. A 022b describe
the same `glued_to` pair. This grouping requires matching reciprocal
BDTNS numbers and full inventory labels on the same record, matching
scope and positive status, and at least one independently resolved
endpoint. It leaves the global target index unchanged.

eBL join credits stay with the member described in the observation.
`ebl_number`, `role` and `source_checked` travel with the source
observation even when viewed from its partner. For example, LB.270
(P134298) is the envelope of LB.414 (P543834). Both eBL descriptions
give that direction. They retain their separate component and record scopes.
`source_joined_by` and `source_join_date` refer to `ebl_number`.
`joined_by` and `date` refer to `target_ebl_number`. On P202556 the two
observations share a credit for BM.100485 in one join group. The source
does not assign separate credits to BM.64411 and BM.100985. The reciprocal
eBL groups and independent CDLI inventories support the external endpoints
P584302 and P600950. Neither endpoint enters the canonical population.

Observations are grouped only for matching predicates, endpoints, scopes,
statuses, symbols and, for CDLI impressions and witnesses, link IDs.
Historical readings remain separate. `evidence` lists the supporting
database IDs, including any target authority. For each observation,
`evidence_id` and zero-based `relation_index` locate the original statement
in `evidence.data.relations`. `direction` and any role or target qualifiers
inside the observation follow that original statement. `cited_target`
preserves an external label when the entry gives the associated P number.
`Catalogue.related` returns the individual observations in both directions
for a P number. It also looks up literal targets and S and Q symbols.
To start from an eBL join member, use `Catalogue.find('ebl:BM.13052')`
and inspect the relationships in the resulting P record. The original
statement can target that record directly and name its members in fields
of the observation.

The SQL `relationship` view and `Catalogue.related` distinguish `source_scope`
on the enclosing evidence from `scope` on a historical observation. The RDF
alternative for event 112615 on P203235 and P458429 is historical on both
ends even though the source row has record scope. The former impression
666040 on P501785 and P457471 remains a historical assertion in the CDLI
base and a historical candidate in RDF. Its old reciprocal link does not
establish a current impression. P501785's redirect to P111228 transfers no
event. A comparison in `seal_sections` retains the historical qualification.

## What a seal reading covers

The `reviewed` evidence lists the affected editions in `details.seal_only`.
For registered ATF, all numbered lines must lie within marked seal sections
with readable material. For archived ePSD2, marked seal surfaces must
account for every line start and every word. A composite seal object can
have its own full edition. An envelope, tablet or bulla can have only its
impressions transcribed. Apply these tests separately to each source.
P205896 has a seal-only ePSD2 edition and a longer registered text.

The current CDLI inscription qualifies when its numbered lines agree
with the registered legend. Four variants were checked directly under
`@seal` and are tied to the complete ATF fingerprints in `reviewed.py`.
P128382 has three lines under `@obverse`. The numbered text matches the
registered legend of P455254, and both records attest event 74005.
The published reading is also identified as a seal in the RT 19 evidence.

`acquire/seal_readings.tsv` records the review of unmarked ePSD2 members.
Each judgment requires the reviewed archive member and BDTNS record with
the recorded fingerprints. BDTNS display counts describe sections, not
the readings of individual lines. The ePSD2 reading on P381162 gives
Ibbi-Suen's titulary, Abba-gula the scribe and the servant formula.
BDTNS 078504 credits the seal reading and has seven seal rows.
The unmarked fragment on P298510 has insufficient evidence for that
classification. An unmarked reading adds no explicit section or seal link.
On P480961 and P480967 the names disagree with the linked CDLI legends.
Both readings remain attributed and the ePSD2 assignment needs review.

`acquire/edition_coverage.tsv` compares the units of two specific versions.
An ATF numbered line and an ePSD2 line start can cover different amounts of
text. P128020 has ten tablet lines, twelve envelope lines and three seal
lines in registered ATF. The ePSD2 file has twelve line starts under the
tablet heading and three under the seal heading. The missing envelope
heading alone cannot tell us which physical surface supplied the reading.
These observations appear under `details.edition_coverage.note`.

Recompute `seal_sections` with the registered repository, then `reviewed`
and `concordance`. The last step checks BDTNS links against the affected
ePSD2 editions independently of BDTNS's own text and seal resources.

## How to interpret an association

- A duplicate, a proposed cast, a shared seal owner and a common inventory
  mark are distinct claims. P127604 preserves Firth's historical list of
  copies and Hilgert's alternatives alongside a later cast identification.
  A plus sign in a compound inventory does not by itself establish a join.
- The two proposed joins for P133571 each identify the competing partner.
  The two records cited as alternatives acquire no join to one another.
- A rejection retains the predicate being denied. On P115965,
  `rejected_envelope` records the rejection of a pairing. Its asserted
  status applies to that rejection.
- A comparison can concern a name, formula, title, passage or date.
  `listed_exemplar`, `witness_of` and `atf_alignment` distinguish an
  edition list, a catalogue link and ATF alignment markers. An ORACC
  concordance gives the exact project and key. The P number at the end
  of that key stays scoped to the ORACC entry. No relationship merges
  records, and text similarity supplies no identity.

## Target resolution and replay

The SQL index checks BDTNS and eBL numbers against their own authorities
and Q and S symbols against the current CDLI record. In addition,
`resolve_remark_targets` handles literal BDTNS remark targets. The entire
inventory or edition designation must match a confirmed BDTNS catalogue
record naming that P alone. An exact CDLI designation can also serve
when every occurrence supplies the same matching museum number.
A different current catalogue hit on the broader lookup form, a
component alone, a self-reference, a conflicting supplied number or use
of the literal outside BDTNS remarks prevents this assignment.
`verify_remark_targets` checks the resulting mappings against the
authorities and raw labels. Resolving a label leaves the status of the
documentary claim intact.

[The offline projection](acquire/documentary.py) indexes explicit links
in the [alternate ORACC concordances](acquire/american_oracc.md), BDTNS
resource lists and named comparison fields of studies. For a
`documentary` evidence row, `details.dataset` and the one-based
`details.input_line` locate the original record in the packaged evidence.
The relation's `source_pointer` is relative to that record. Co-listings
and competing BDTNS links remain candidates. A formula group preserves
the membership given by the study. The projection never extends lists
through other records. Consult [the relationship sources](acquire/relations.md)
and [BDTNS remarks](acquire/bdtns_remarks.md) for the underlying authorities.

Recreate the projection after refreshing its inputs, before rebuilding
the catalogue. Run the tests from the checkout root.

```sh
python3 -m enrichment.acquire.documentary
python3 -m unittest enrichment.tests.test_relationships
```
