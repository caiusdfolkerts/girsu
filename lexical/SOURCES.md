# Editions, credits and method

This release binds the current interpretations in [Girsu f22104f](https://github.com/caiusdfolkerts/girsu/tree/f22104f3deb148b2a05964afe0cff5b50e683e0d) to dated scholarly exports. Keep [Girsu's provenance](../docs/PROVENANCE.md), [field definitions](../docs/DATA_DICTIONARY.md) and [evidence conventions](../docs/SEMANTICS.md) with any extract. The audit's sections 05 and 07 give two useful baselines. There are 141,196 written item designations and the Ur III catalogue covers 17,774 of 18,409 current sources. The former counts fields including reused evidence. The latter measures catalogue overlap.

## Why these sources

Anya Kulikov, Adam Anderson and Niek Veldhuis, [Sumerian Networks](https://ideah.pubpub.org/pub/q22859lx/release/3) (2021), the [Jupyter Book and contributor list](https://niekveldhuis.github.io/sumnet/welcome.html) and its [seven notebooks](https://github.com/niekveldhuis/sumnet/tree/907bd6f2594c549343b6d9845fce026a9f1d4612/book) provide the computational precedent. Part I traverses ORACC's nested CDL and keeps written occurrences in order. Part II examines neighbours of names. Part V uses that context to study professions. Part VII finds commodities after numerical blocks. Here the original neighbours remain inspectable, and explicit Girsu fields, relationships and evidence determine the accounting association. The date, archive and geography work in III, IV and VI would answer other questions. The index leaves those classifications with their sources.

[ORACC](https://oracc.museum.upenn.edu/doc/opendata/json/index.html) supplies identifiers, written forms, contextual senses and morphology together. The [electronic Pennsylvania Sumerian Dictionary](https://oracc.museum.upenn.edu/epsd2/) provides the broader form inventory. The [Ur III project](https://oracc.museum.upenn.edu/epsd2/admin/ur3/) supplies the principal period-specific texts and glossaries. [Kulikov, Anderson and Veldhuis](https://ideah.pubpub.org/pub/q22859lx/release/3) credit Niek Veldhuis and Steve Tinney with editing and lemmatizing the CDLI-derived Ur III texts. Across the 17,784 selected text records from three projects, 17,769 have words. The source selection follows exact text IDs, with Ur III first. Nine further tablets occur under Lagash II and one under Old Akkadian. These are export paths, with no redating of the accounts. The master corpus proxy map and the project catalogues were checked together. The alternative Old Babylonian edition of P517013 offered no further supported occurrence.

[CDLI](https://cdli.earth/) provides the ATF witnesses already bound by Girsu and [guidance on linguistic annotations](https://cdli.earth/docs/linguistic-annotations). Each canonical version selects its own witness by SHA-256. A different registered version might have different line breaks or readings. The [Database of Neo-Sumerian Texts](https://bdtns.cesga.es/index.php?p=about) (BDTNS, Manuel Molina and collaborators) is a further bibliographic route. Preserve the 16,330 BDTNS cross-references in the selected ORACC catalogue records as strings, including leading zeroes. No BDTNS text is imported directly. These resources share upstream scholarship. Agreement need not be independent.

## Pinned inputs

The table gives internal export dates. Exact SHA-256 pins in [build.py](build.py) and the database metadata identify the bytes, independently of server modification dates. The ZIP files are read in place.

| Archive | Date or revision | Contribution |
| --- | --- | --- |
| [epsd2-admin-ur3.zip](https://oracc.museum.upenn.edu/json/epsd2-admin-ur3.zip) | 7 Dec 2022 | CDL, catalogue, Sumerian and proper-name glossaries |
| [epsd2-admin-lagash2.zip](https://oracc.museum.upenn.edu/json/epsd2-admin-lagash2.zip) | 7 Dec 2022 | Nine additional sources, separate project glossaries |
| [epsd2-admin-oakk.zip](https://oracc.museum.upenn.edu/json/epsd2-admin-oakk.zip) | 7 Dec 2022 | P200447 and its project glossaries |
| [epsd2.zip](https://oracc.museum.upenn.edu/json/epsd2.zip) | 19 Jan 2023 | Master `gloss-sux.json` for form and phrase lookup |
| [ogsl.zip](https://oracc.museum.upenn.edu/json/ogsl.zip) | 14 Feb 2024 | [ORACC Global Sign List](https://oracc.museum.upenn.edu/ogsl/) values for candidate comparisons |
| [MTAAC Gold Corpus](https://github.com/cdli-gh/mtaac_gold_corpus/tree/66e0643efd230401210e27db353ebb6d7228b1bb) | `66e0643efd230401210e27db353ebb6d7228b1bb` | 64 manual and 74 externally projected source files in `morph` |

The [MTAAC project](https://cdli-gh.github.io/mtaac/) supplies additional, sparse morphology. Of 138 overlapping annotated files, 18 projected sources fall outside the selected ORACC catalogues. `to_annotate` provides no usable segmentation or POS columns for the overlapping material. Keep the 3,281 rows from `to_dict` and `external` including irregular column counts. Retain the source header, original word ID, unmodified row, SEGM and XPOSTAG and apply the same occurrence and completeness requirements. Empty segmentation placeholders including `?` and `_[_]` produce no hit. A projected reading can never supply an ePSD2 sense.

## Downloading the archives

Normally `python3 -m lexical fetch --resources ../resources` downloads and verifies these archives. If your Python installation cannot validate the TLS chain but your system curl can, run the following from the repository root in a POSIX shell. Use a fresh directory or a directory containing only these pinned files. The final command verifies the downloads.

```sh
(
  set -e
  mkdir -p ../resources
  for name in epsd2-admin-ur3 epsd2-admin-lagash2 epsd2-admin-oakk epsd2 ogsl mtaac-gold; do
    url="https://oracc.museum.upenn.edu/json/$name.zip"
    if test "$name" = mtaac-gold; then
      url="https://api.github.com/repos/cdli-gh/mtaac_gold_corpus/zipball/66e0643efd230401210e27db353ebb6d7228b1bb"
    fi
    file="../resources/$name.zip"
    if ! test -e "$file"; then
      curl --fail --location --proto '=https' --retry 2 "$url" -o "$file.part"
      mv "$file.part" "$file"
    fi
  done
  python3 -m lexical fetch --resources ../resources
)
```

## From passage to occurrence

1. **Find the evidence.** Read the verified canonical and default streams and their exact original witnesses. Keep the source ID, canonical version, default hash, original hash, field pointer, nearest owner and anchors. Decode `atf:` exactly once with an exact round trip. Dedicated designations reproduce the cited token slices. Mentions retain line breaks between spans. For a shared citation require a unique verbatim selection in source order. A continuous run can pass from the end of one physical line to the start of the next. A lone `@reverse` directive marks a face turn and contributes no word. Across gaps, require explicit line breaks between complete consecutive cited spans, following the [Girsu evidence convention, §3](../docs/schema/CORE_REFERENCE_CONVENTIONS_V1.md). Retain the actual positions. A code, English description or ambiguous position supplies no direct reading.
2. **Pair lines.** Follow the sequence of numbered witness lines and actual CDL line starts. Compare transliterations using NFC, ATF consonants and sign subscripts while retaining case and sign boundaries. Confident parallel order requires agreement over at least half the lines and two supporting lines, or an identical single line with multiple readable tokens. Otherwise find ordered exact runs with distinctive anchors. Fill equal gaps between anchors and use matching labels at supported edges. Between two unique readable anchors, skip empty CDL lines when the remaining counts agree. For different line breaks, require the entire intervening sign sequence to agree and keep each word group within a single line of each edition. Reversed faces require swapped lengths and line numbers, two globally unique anchors and majority agreement per face, no contrary anchor and unchanged edges. Preserve the original line ordinals in all cases. Reject incompatible seals and explicit envelope mismatches. Printed labels, P-numbers and a matching word alone cannot settle a join.
3. **Pair complete groups.** Within paired lines compare runs of signs, allowing a hyphen to coincide with a word boundary. Require boundaries on both sides, excluding repeated runs with unresolved placement. Exact or segmented groups can support context. Track restoration and damage across words. Unreadable signs, deletions and inline notes never supply direct context. Explicit blank notation and the three corresponding ORACC placeholders support line layout only. A partial selection cannot inherit a whole word. Separate dictionaries may still describe a marked written slice.
4. **Join the annotation.** Preserve ORACC word `ref`, lemma node `id`, forms, fragment, signature, language, citation form, guide word, contextual sense, POS, effective POS, normalization, base, continuation and morphology where supplied. Use the project's exact [L2 title and signature](https://oracc.museum.upenn.edu/doc/help/lemmatising/syntax/index.html) and verify that the spelling belongs to that sense. A [Phrasal Semantic Unit](https://oracc.museum.upenn.edu/doc/help/glossaries/psus/index.html) retains the source linkset, ordered members and its own analysis. A [Compound Orthographic Form](https://oracc.museum.upenn.edu/doc/help/glossaries/cofs/index.html) keeps several readings at one written ref, without inventing a further sense. Require every member. A proper subset of a covered group remains a constituent.
5. **Account for gaps.** Query actual spellings in the Ur III and master glossaries, respecting form-to-sense links. Collapse repeated OID and sense evidence from both sources, preferring the period reference. Keep competitors. A multiword dictionary phrase requires adjacent selected words on one line. Linguistically annotated PSUs can span lines. Do not remove suffixes, split words into guessed roots or transfer the majority interpretation of another account.
6. **Expose disagreements.** For a bounded one-to-one difference require the same delimiters and unique OGSL sign for each changed value, comparing the written form first and then the citation form. The directed CDLI `saga` to ORACC `sag₁₀` comparison follows [Robert K. Englund, CDLN 2011/4](https://cdli.earth/articles/cdln/2011-4) and checks SIG₅ and sag₁₀ against OGSL. A separate [ATF determinative](https://oracc.museum.upenn.edu/doc/help/editinginatf/primer/inlinetutorial/index.html) test accepts only the same printed sequence with an outer sign attached in braces. Both are candidate routes. Even a common sign can carry different senses.

The [supplementary comparisons](CONVENTIONS.md) use the same archives. They retain the source distinction between ORACC's [administrative number convention](https://oracc.museum.upenn.edu/doc/help/lemmatising/primer/) and a word with a citation form. The additional evidence is drawn from source `aform`, the semantic prefix in `f.gdl`, the project and master sense inventories and the published CDLI and OGSL comparisons above. Original conflicting readings remain in place.

## Credit and reuse

Credit ORACC, ePSD2, OGSL, their editors and each underlying edition. The downloaded JSON headers identify their respective projects, sources, dates and [CC0](https://creativecommons.org/publicdomain/zero/1.0/) notices. See the [ORACC data guide](https://oracc.museum.upenn.edu/compass/downloads/2_3_Data_Acquisition_ORACC.html) and [website reuse guidance](https://oracc.museum.upenn.edu/doc/help/visitingoracc/reusingoracc/index.html). Retain CDLI and the underlying edition credits when using substantial text. See [CDLI terms](https://cdli.earth/terms-of-use), [CDLI edition credits](https://cdli.earth/postings/150) and [BDTNS conditions](https://bdtns.cesga.es/extras/doc/2011_12_20_Copyright_BDTNS.pdf). No image rights or blanket licence for the combined Girsu collection are asserted.

The [MTAAC Gold Corpus](https://github.com/cdli-gh/mtaac_gold_corpus/blob/66e0643efd230401210e27db353ebb6d7228b1bb/README.md) is released under CC0. Credit Émilie Pagé-Perron, Ilya Khait, Lucas Reckling, Jinyan Wang, Bill Mcgrath, Heather D. Baker, Niko Schenk, Christian Chiarcos and Robert K. Englund. Cite [Chiarcos et al. (2018), *Information* 9(11), 290](https://doi.org/10.3390/info9110290). For `morph/external` also cite Gábor Zólyomi, Bálint Tanos and Szilvia Sövegjártó, [The Electronic Text Corpus of Sumerian Royal Inscriptions](https://oracc.museum.upenn.edu/etcsri/), 2008–, developed at Eötvös Loránd University with ORACC and assistance from Steve Tinney.
