# Reading the availability report

[The matrix](reports/availability.csv) covers every Girsu P number once.
A value describes the available evidence for that record in this release.
A record may stand for several components, or describe one part of another
record. The individual observations remain in the database.

| Column | Interpretation |
|---|---|
| `registered_text` | `numbered` means the Girsu ATF contains numbered lines. `unreadable_lines` singles out numbered records consisting entirely of placeholders. Both contribute to the structural count of numbered originals. `no_atf` means there is no registered ATF. For the other records the report preserves Girsu's absence category, including explicit uncertainty, or identifies a literal no-linguistic-content annotation. |
| `cdli_record` | A current response, a documented redirect or only a historical record. The original P number remains the lookup key. |
| `cdli_photo`, `cdli_hand_copy` | A direct link, other pointer such as a reader, a disputed pointer or `indexed_unlocated` when the CDLI search lists an asset but no corresponding pointer was recovered. |
| `bdtns_detail` | `matched` requires an accepted detail association. Other states separate blank catalogues, an incorrect header, a response still under review, a parsing error, a response without an assignment, an uncached request, and an identifier without a corresponding observation. |
| `bdtns_uncached_lead` | `yes` when any BDTNS ID attached to that record is still outstanding, even if a different BDTNS number matched. See [the retrieval inventory](evidence/bdtns_details.json) for affected numbers. |
| `ebl_detail` | Individual fragment responses, including mixed success for components. `bulk_record` means an accepted search record and no individual response. `listed_not_retrieved` means a public inventory key with neither a successful match in the bulk data nor a detail response. `source.ebl_search` records bulk matches independently. HTTP 200 measures retrieval. Use `identifier.ebl` for correspondence status. |
| `oracc_record` | A catalogue entry, an edition project, an edition with no lines (`empty_edition`), only unreadable signs (`unreadable_edition`) or a problem with alignment (`check_alignment`). The state describes evidence in ORACC. The status of the correspondence appears on each edition. |
| `bdtns_reading.*` | Separate checks for text and seal. `*_rows` requires recorded alphanumeric display rows. `*_credit` means the witness for that section is a named transliteration contribution. Early receipts retained the credits without row counts. Neither establishes that the entire text can be read. |
| `excerpt.*`, `seal_legend.any` | An explicit excerpt type or scope, or a resource limited to the legend of a seal. Consult the entry for other restrictions on a passage or component. |
| Remaining columns | Strongest effective evidence among confirmed, asserted, candidate, unresolved, historical and contextual observations. The latter four are excluded from the accepted totals. |

The `work_index` columns match the publication lookup. They include
historical references and distinguish references to works from explicitly
unpublished items. The `entry_bibliography` columns keep historical and
contextual observations separate. A publication notice can carry a
specific reference without supplying a secure work identification.

`not_observed` means the consulted material supplied no qualifying evidence.
`no_lead` means no corresponding identifier was indexed. A 404 concerns
the specific URL at the time checked. A catalogue that describes a tablet
as missing or illegible is reporting a fact about that source and date.
None of these states can establish the absence of another edition or image
elsewhere. Links to files and services indicate the kind of target. Explicit
HTTP checks are recorded separately.

Use the [long breakdown](reports/breakdown.csv) for overlaps, including
records with more than one object or response state. Use
`python3 -m enrichment get P109033` to see the full supporting observations.
