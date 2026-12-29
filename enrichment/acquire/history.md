# Historical CDLI catalogue and ATF release

Cite the [Cuneiform Digital Library Initiative](https://cdli.earth), the named contributors on the individual entries, and the [August 2022 release](https://github.com/cdli-gh/data/tree/d66b12b065af39a57d640576b4c7e098db5dac7f), retrieved 26 December 2026. Under [CDLI’s terms of use](https://cdli.earth/terms-of-use), use catalogue text according to fair academic practice and credit CDLI with its web address. Image owners retain their rights. Publication or commercial reuse of images needs prior permission. This extract carries no separate licence to the source material. It includes catalogue metadata, contributor labels and file locators. It excludes photographs, drawings and ATF readings.

| Pinned Git LFS object | Bytes | SHA-256 of original bytes |
|---|---:|---|
| [cdli_cat.csv](https://github.com/cdli-gh/data/blob/d66b12b065af39a57d640576b4c7e098db5dac7f/cdli_cat.csv) | 154,768,722 | `2e3232f75325b61c4d1e788d4d8c074c6230a947aed422110f9f35a6e353d09c` |
| [cdliatf_unblocked.atf](https://github.com/cdli-gh/data/blob/d66b12b065af39a57d640576b4c7e098db5dac7f/cdliatf_unblocked.atf) | 86,897,831 | `2896ec253767fa07fcaa5424af6fc25d6a047dc30b99c95f99d57ce75384d836` |

## Rebuild

Run from the repository root with Python 3.11 or later. Set `CACHE` to an external directory. HTTPS uses Python’s trusted roots, with the optional `certifi` package if that store is empty.

```sh
python3 -m enrichment.acquire.history --cache "$CACHE" --fetch
python3 -m unittest enrichment.tests.test_history
```

The first command streams each missing public Git LFS object once. It checks size and SHA-256 before accepting it. Omit `--fetch` to use the verified cache offline. Alternatively, pass `--input FILE` and `--atf FILE` for pre-existing CSV and ATF files. Raw, gzip and bzip2 are supported. A Git LFS pointer alone fails the checksum. The comparison base defaults to `enrichment/inputs/cdli.jsonl.gz` from 7 October 2026. Use `--cdli` for a different base and `--output` to write a separate gzip JSONL file.

## Coverage and source keys

The 353,283-row CSV contains 30,177 of the 30,256 corpus P numbers. The ATF adds P114364, with an explicit header and no corresponding CSV row. Together these sources cover 30,178 IDs, including 10,982 of the 11,048 records without ATF in the comparison base. An absent entry has no implication for a text’s present existence or availability.

Every row has `details.scope = historical`. The top-level URL normally opens the CDLI record for orientation. The historical source is the pinned file. `details.csv_record` counts logical CSV records from 1, including the header. The P number comes from `id_text`. For example, P109033 is DAS 311 and has the separate database row ID 17851. The identifier match establishes the source of the historical statements. Later labels, transfer of ownership and present availability require separate evidence.

- `details.comparison` carries changed or newly supplied labels from the comparison base. `object` and `designation` retain the historical readings. A collection rename can produce a difference. Accession, date, damaged dimension and uncertainty strings retain their original forms. A zero or dash in a date can mark an unknown component.
- `ucla_ark` preserves the old UCLA Library number. Its [N2T resolver](https://arks.org/about/ark-naans-and-systems/) link is explicitly unverified. Historical BDTNS numbers keep leading zeros. Conflicting keys, duplicate annotations and shared keys receive candidate status. `historical_inventory` records former labels explicitly named in acquisition notes. Unlocated or anonymous labels, incomplete numbers and source placeholders remain available under `details.markers`.
- `details.credits` preserves the source and collation labels exactly. Historical photo and line-art upload flags retain their resolution and date code in `details.image_uploads`. These flags provide no evidence of a current download, an individual photographer or an image licence. Sales references retain the listing number without session links. A separate contributor note replaces embedded transliterations in author remarks.
- `publications[].designation` gives the entire source citation, including qualifications. The source field identifies its role. `year` can be a range, an open series date or a compound string. For recognized patterns, `series` and `reference` isolate the item. On compound fields, `locators` gives any recognized segments and their zero-based, end-exclusive character spans within `designation`. A history field may describe several works or a single seal. Unpublished assignments, withdrawn references, explicit mistakes and non-citations stay in the notes or issues. An editorial instruction to remove a reference is never applied to the underlying catalogue.
- `join_information` is retained verbatim. Self-designated lead rows produce no self-edge. Other explicit references remain directional. For incoming references, `source_record` and `csv_record` locate the row that made the statement, including rows outside this corpus. A P number mentioned in a comment establishes a reference only. Seal and composite symbols resolve only to unique owners in the full historical CSV. Unknown symbols, alternatives, uncertain readings and collisions remain distinguishable. No object identities are merged.

## Historical text audit

The release has 18,623 in-scope headings, including 280 without numbered entries. Structural comparison with the October snapshot gives 17,952 identical ordered sets of numbered lines and 390 differing sets at the same P number. The remaining heading is unresolved. Of 574 members with nonempty line translation markers, 573 have at least one passage beyond placeholders. P132823 has only gaps. The profile keeps the raw counts and separate placeholder counts. The resource lists the remaining marked passages by language. Even one such passage counts, so the presence of a link says little about completeness. An ATF credit alone supplies no text. In particular, 54 catalogue-only rows have an old ATF credit but lack a matching released member.

`details.atf` locates each matching header and the bytes through the end of its block, including separators before the next header. Lines are one-based and inclusive. The zero-based byte offset and byte length refer to the uncompressed file. The SHA-256 covers those exact bytes. `numbered_sha256` follows the shared ATF profile with line order and numbers preserved and whitespace normalized. The direct links point to the whole release, so use the attached range to find the member.

The heading at line 2,666,635 gives P406443 with the label Nisaba 22, 155. The CSV for P406443 gives SM 1909.05.315 and marks ATF absent. The October base gives Nisaba 22, 155 to P406463, SM 1909.05.340. All 24 normalized numbered lines match the latter record. Both entries flag this conflict, and the extract assigns no text to P406443. A shared text signature alone cannot establish identity.
