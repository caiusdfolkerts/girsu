# Girsu lexical data · v1

This release indexes written fields across 18,409 current sources and links them to ORACC words where the evidence supports a match. It preserves Girsu’s accounting interpretation alongside the external analysis. The files are ready to read with Python’s standard library. The [full index](../README.md) adds passage searches, cited context, the alternate canonical view and complete dictionary entries.

## Read a record

Run from the repository root. In the example below, Girsu classifies an item written `udu` as a sheepskin. The word alone cannot identify what was transacted.

```python
import gzip
import json

with gzip.open("lexical/release/occurrences/item.jsonl.gz") as stream:
    for field in map(json.loads, stream):
        if (field["source"], field["pointer"]) == ("P114836", "/entries/2/items/0/native_term_id"):
            print(field["expression"], field["code"])  # udu sheep_skin
            for reading in field["readings"]:
                if reading["route"] == "context" and not reading["marked"]:
                    print(reading["ref"], reading.get("cf"), reading.get("sense"))
            break
```

## Files

Each line is one JSON object. The occurrence files partition the current view by field kind. They include every non-null expression, even if its readings list is empty.

| Occurrences | Written fields | Linked readings |
| --- | ---: | ---: |
| [Items](occurrences/item.jsonl.gz) | 141,196 | 240,594 |
| [Mentions](occurrences/mention.jsonl.gz) | 149,429 | 198,245 |
| [Relation labels and values](occurrences/relation.jsonl.gz) | 227,240 | 657,751 |
| [Attributes, actions, participants, purposes and other fields](occurrences/other.jsonl.gz) | 123,943 | 265,225 |

[Item vocabulary](item-vocabulary.jsonl) groups the 141,196 designations by 13,762 exact expressions. [All vocabulary](vocabulary.jsonl.gz) contains 150,795 pairs of kind and spelling. Use [coverage.json](coverage.json) for denominators and evidence classes.

## Reading the evidence

Use `source` and `pointer` together as the field identifier within this release. `value` retains the stored value, including percent escapes. `expression` is the decoded spelling. `pieces` lists ordered slices of the original witness as `[line, token, character_start, character_end]`. Physical lines start at one. Tokens and character offsets start at zero and the end is exclusive. A field without a secure location can have an empty selection. A selection can be cited by several fields.

The `readings` array includes **uncertain alternatives**. For the default lexical interpretation filter to `route == "context"` and `marked == 0` on the reading. For one reading covering the entire field also require `scope == "whole"`. A field marked as a whole can contain an unmarked component. Never count the length of this array as the number of objects or transactions.

Within a reading, `first` and `stop` bound the relevant pieces, with an exclusive end. A phrasal unit can have intervening words. Use `inspect` for exact membership, variant proofs and source attribution. `node` and `ref` identify the external annotation and written word where available. MTAAC rows retain their own identifiers and morphology. Absent and empty reading attributes are omitted. See the [query guide](../README.md), [administrative conventions](../CONVENTIONS.md) and [sampling limits](../validation/README.md).

## Verification and citation

Run `python3 girsu.py verify` to check this checkout. The repository manifest covers these files. The [provenance](provenance.json), [table counts](verified-tables.json) and [logical checksums](fingerprints.json) identify the source archives and derived index. To regenerate the four occurrence files in a new directory after building the index, run `python3 -m lexical.export ../girsu-lexical.sqlite3 ../occurrences`. Compare decompressed JSON Lines across gzip implementations.

Cite the Git commit, source, field pointer, original witness slices and relevant project and annotation IDs. Preserve the [edition credits and terms of reuse](../SOURCES.md). The comparisons are computational and have not received specialist adjudication.
