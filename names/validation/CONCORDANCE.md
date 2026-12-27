# Ur III publication concordance

The optional `girsu-publications.tsv.gz` lists published entries for spellings
that also occur in Girsu. A row records a shared writing. It cannot identify a
person, adjudicate a reading, or establish that a Drehem label applies at
Girsu. The file stays separate from the names database and canonical records.

## Attribution and reuse

The concordance adapts Niek Veldhuis's [Ur III Name Authority][repository]
under [CC BY-SA 4.0][license]. The [repository's usage statement][usage]
covers the name list and notebook. The edited files carry no separate
license notice. Preserve this attribution and license with the TSV.
Changes consist of selecting shared spellings, recording encoding and case
changes, splitting label fields and adding counts and source links.
The [automatic output][automatic] derives from Manuel Molina's [BDTNS][bdtns]
and was published for further correction. The [Sumerian Networks study][study]
credits John Carnahan for the hand-edited [Drehem authority][drehem].
The [A list][a] is a separate edited file with its own notes.

## Lookup

For example, compare the two entries for `ur-DUN` with the local evidence.

```sh
girsu_lists() {
  python3 -m names --db ../girsu-names.sqlite3 --lexical ../girsu-name-sources.sqlite3 \
    --lists ../girsu-publications.tsv.gz search "$@"
}
girsu_lists --raw ur-DUN --status all --limit 3
girsu_lists --listed Namzitara --list-source drehem --source P101830
girsu_lists --listed LuNinŋirsukak --list-source drehem --source P205120
```

The [automated row][urdun_auto] prints a dotted label. The [Drehem row][urdun_pd]
expressly questions its reading. Neither row is matched to lower-case
`ur-dun`. The `--listed` filter accepts a writing, raw label or parsed
citation. A source filter selects a spelling through that list. Each
result shows **all** entries for that spelling under `list_comparisons`.
The technical key is `lexical.align.technical(raw)` on unmarked, readable
name rows. The ordinary spelling search folds case.

The first column is a case-sensitive ATF key. Each line retains the source
writing, raw label, printed number, physical line and pinned URL. Read the
UTF-8 TSV with standard CSV quoting and a tab delimiter. The optional
`citation` and `pos` columns split a printed label of the form `Name[]PN`.
Unparsed labels, negative judgments and the temporarily ignored A-list
records retain the original label with blank parsed fields. Check `notes`
for alternatives and doubts. `key_rows` counts all lines sharing that key,
and `key_labels` counts different raw labels. Equal labels can have different
notes.

The generator takes intact spellings from both views, all categories and
statuses, including additional textual spans. `changes` records each permitted
operation. The [Veldhuis notebook][notebook] documents the six edited-list
BDTNS ASCII substitutions (`bdtns`) and capitals at word onset (`initial`)
or immediately following `{d}` (`after_d`). The generator also tests the
original capitalization and preserves consecutive uppercase letters.
`technical` denotes the shared encoding conversion. `literal` means the
publication spelling already equals the key. Retain suffixes, other capitals,
sign numbers and determinatives throughout.

## Regeneration

Save the three linked source files at the pinned revision without changing
line endings. The generator verifies their SHA-256 digests and the binding
between the two Girsu databases. Run from the repository root.

```sh
python3 -m names.concordance \
  --db ../girsu-names.sqlite3 --lexical ../girsu-name-sources.sqlite3 \
  --automatic ../resources/UrIII-Names.csv \
  --drehem '../resources/Ur 03 PD PNs.atf' \
  --initial-a '../resources/Ur 03 PNs beginning A.atf' \
  --output ../girsu-publications.tsv.gz
```

The release contains 9,010 rows for 6,908 spellings. Among 20,681 supported
default-view personal mentions with a dotted label, 13,430 have a shared
writing and 1,063 have multiple published labels. Of the 12,696 with at least
one undotted PN or RN label, only 2,050 have one in an edited file. These
overlaps measure availability. They do not measure correctness.

[repository]: https://github.com/niekveldhuis/UrIII-names/tree/6c297e34a6de8c123c873ae6072f272d35603b6b
[usage]: https://github.com/niekveldhuis/UrIII-names/blob/6c297e34a6de8c123c873ae6072f272d35603b6b/README.md#usage
[license]: https://creativecommons.org/licenses/by-sa/4.0/
[bdtns]: https://bdtns.cesga.es/
[study]: https://ideah.pubpub.org/pub/q22859lx
[notebook]: https://github.com/niekveldhuis/UrIII-names/blob/6c297e34a6de8c123c873ae6072f272d35603b6b/UrIII_name-authority.ipynb
[automatic]: https://raw.githubusercontent.com/niekveldhuis/UrIII-names/6c297e34a6de8c123c873ae6072f272d35603b6b/output/UrIII-Names.csv
[drehem]: https://raw.githubusercontent.com/niekveldhuis/UrIII-names/6c297e34a6de8c123c873ae6072f272d35603b6b/edited/Ur%2003%20PD%20PNs.atf
[a]: https://raw.githubusercontent.com/niekveldhuis/UrIII-names/6c297e34a6de8c123c873ae6072f272d35603b6b/edited/Ur%2003%20PNs%20beginning%20A.atf
[urdun_auto]: https://github.com/niekveldhuis/UrIII-names/blob/6c297e34a6de8c123c873ae6072f272d35603b6b/output/UrIII-Names.csv#L23305
[urdun_pd]: https://github.com/niekveldhuis/UrIII-names/blob/6c297e34a6de8c123c873ae6072f272d35603b6b/edited/Ur%2003%20PD%20PNs.atf#L4544
