# Accounting context for names

Follow a mention by **source, version, view and local ID**. The [identity conventions](schema/IDENTITY_CONVENTIONS_V1.md) keep each written occurrence distinct. A relation stays attached to its own endpoints and scope.

```python
from girsu import Graph
from names.context import context

g = Graph()
seal = context(g, "P133163", "m4")
print(seal["relations"]["rel3"]["value"])  # scribe, dub-sar
assert seal["parts"]["part3"]["kind"] == "seal"
assert seal["links"] == []
recipient = context(g, "P133163", "m3")
assert recipient["links"][0]["role"] == "recipient"
```

These mentions share a local coreference relation. The recipient retains the entry role and the seal owner retains the title. In P205975, `context(g, "P205975", ["m4", "m5"])` shows the nominal association in *e₂ ur-dun*. Only m4 has the entry link.

The result includes the selected mentions, directly related mentions, full relations, titles cited as scopes, parts, entries, dates, purposes, qualifications, reasoning and cited witness lines. Each local object keeps its own ID. Use `links` to see which mention is linked, and `qualifications[*].targets` to see what is qualified. The default keeps withheld values null. Explicit `layer="canonical"` retrieves the evidence record with its alternative bundles.

## Paths

The names database's `accounting` table materializes the same paths as `names.context.links(record)`. Filter `layer IN ('both','default')` for current values or `layer IN ('both','canonical')` for evidence. Join on source and mention owner within the same view. The `reference` pointer resolves to the local mention ID. The `pointer` column identifies the assertion or group member.

| Kind | Meaning of the path | Role column |
| --- | --- | --- |
| `participant`, `place` | Explicit entry link | Applicability role, possibly null |
| `group_member` | Direct member of a group entry | Null |
| `rate_population` | Reference in an adopted rate | Null |
| `purpose_entity` | A purpose naming this mention applies to the entry | Purpose link role |
| `relation_scope`, `relation_endpoint` | The entry limits the relation or is an endpoint | Relation type, possibly null |

Count entries by distinct source and entry ID within one view. Multiple paths can reach one entry. Group membership and a purpose reference confer no participant role. A `child_of` subject is the child. `seal_owner` identifies the owner named in a legend. Occupational vocabulary remains in the lexical layer.

`field_context` separately reports non-mention pointers covering an entire aligned token span. Scope `field` requires complete selected tokens. Scope `citation` records a code-only field's supporting passage. Neither assigns the field's role to a name within it. In P205975 the divine name at physical line 15, tokens [2, 3), occurs in the year formula. The date links cite the passage.

## Competing fields

The [Ur III edition of P135702](https://oracc.museum.upenn.edu/epsd2/admin/ur3/P135702#P135702.5.10)
tags `SZIM` as ŠIM[00]PN. Girsu uses exactly this word as an item
designation. P102090.15.3 has PN for a word used as a title. In
P108432 the settlement tag on `ba-szim` coincides with a status
attribute for sheep. These words have no separate Girsu name mention.

The `other_field` method keeps a supplementary word open when the
same contextual analysis covers a whole item, attribute, action, unit,
native component or standard, month name, title or person status.
Each result lists the corresponding field pointers in `other_fields`.
This check excludes partial matches and spelling suggestions. It leaves
intact separately designated mentions, such as the person in P100874 m1,
and whole ORACC phrase annotations.

The check yields 254 personal, 47 geographical and six divine candidates.
One more word, P100908.14.2, retains a conflict between the PN tag and
the manual MTAAC month tag. This is a precaution about the scope of
name retrieval. It assigns no new meaning to the word.

## Validation

Across 18,409 current sources, 17,197 have at least one path in each view. The index contains 241,374 paths shared between views, 38 default-only and 346 canonical-only. The 241,412 default paths comprise 168,448 participant, 30,308 place, 4,435 group, 63 rate, 11,564 purpose, 25,655 relation scope and 939 relation endpoint paths. These counts cover all mention kinds, including those with no supported normalization. Both views were checked against per-record reference counts and every original pointer. This checks connectivity independently of the scholarly accuracy of the names.
