# Personal names and the source editions

[Kulikov, Anderson and Veldhuis (2021)](https://doi.org/10.21428/f1f23564.6da394df) credit John Carnahan’s edited authority for Drehem. Over 6,000 forms represent over 3,300 normalized names, with spelling and morphology contributing variants. These counts describe the Drehem study. [Sumerian Networks I](https://niekveldhuis.github.io/sumnet/PartI-ExtractLemmatizationfromJSON.html) joins by P-number and preserves words, line labels and breaks. [Part V](https://niekveldhuis.github.io/sumnet/PartV-IdentifyingAttributesoftheProperNames%28PN%29-ProfessionsandRoles.html) indexes roles and professions by lemma and word ID. In Girsu, preserve the original mention, part, entry link, relation direction, scope, qualification and alternatives. A shared spelling or lemma carries no implication of shared identity.

The [Part I lemma example](https://niekveldhuis.github.io/sumnet/PartI-ExtractLemmatizationfromJSON.html) describes proper nouns with just a class tag. The pinned ePSD2 data also supply citation forms and guide words for most names. Preserve a lone tag where that is all the edition gives. [Part II](https://niekveldhuis.github.io/sumnet/PartII-N-gramNeighborsoftheProperNames%28PN%29.html) studies words near a name. Here the exact passage is available for comparison. An adjacent noun alone never supplies a person's occupation or an accounting role.

[Robson and Tinney, QPN](https://oracc.museum.upenn.edu/doc/help/languages/propernouns/index.html) distinguish citation form, guide word, normalized word form, part of speech and effective part of speech. Index the published entry, retaining even numerical guide words verbatim. Keep PN and RN distinct. Dotted headwords can retain sign spellings, and X marks missing material. Field and personal names can alternate in effective class. Avoid promoting such mismatches on the strength of the headword alone.

**One check across editions.** [CDLI P205120](https://cdli.earth/P205120), [BDTNS 054306](https://bdtns.cesga.es/054306) (Sigrist and Ozaki, PPAC 5 0400, revised by M. Molina), reverse 1–2 and [ePSD2 Ur III](https://oracc.museum.upenn.edu/epsd2/admin/ur3/P205120#P205120.10.2) agree in their transliterations despite differing wording in CDLI catalogue comments. P205120.10.2 and .11.1 both have LuNinŋirsukak[0]PN. Only the former has the ablative suffix. The source m1 and recipient m2 stay separate, with m2 alone linked to parent m3 by rel1. Use six-digit BDTNS cross-references from the ePSD2 catalogue and retain leading zeros. [CDLI terms](https://cdli.earth/terms-of-use) request attribution for substantial textual reuse and separately restrict images. [BDTNS terms](https://bdtns.cesga.es/extras/doc/2011_12_20_Copyright_BDTNS.pdf) permit attributed non-profit teaching, learning and research for Molina’s material, with separate rights for other contributors. Link the record for comparison without importing editions or images.

**Why avoid automatic name generation.** [Niek Veldhuis’s Ur III Name Authority](https://github.com/niekveldhuis/UrIII-names/tree/6c297e34a6de8c123c873ae6072f272d35603b6b) lists CC BY-SA 4.0 for the name list and notebook. Its automated, tab-delimited output has 32,318 rows, including 7,405 dotted outputs counted as unnormalized by the notebook. It strips uncertainty and guesses classes from capitals and determinatives. For both P205120 spellings the [edited Drehem file](https://github.com/niekveldhuis/UrIII-names/blob/6c297e34a6de8c123c873ae6072f272d35603b6b/edited/Ur%2003%20PD%20PNs.atf#L3134-L3138) agrees with ePSD2, while [the automated result](https://github.com/niekveldhuis/UrIII-names/blob/6c297e34a6de8c123c873ae6072f272d35603b6b/output/UrIII-Names.csv#L15279-L15290) gives LuNinŋirsuk. P108876.12.1 has LuʾEridugak[0]PN despite the automatic SN from the final place determinative. [Edited line 4544](https://github.com/niekveldhuis/UrIII-names/blob/6c297e34a6de8c123c873ae6072f272d35603b6b/edited/Ur%2003%20PD%20PNs.atf#L4544) flags Urduna as uncertain. The Ur III corpus itself assigns ur-dun to both Ur.DUN[00]PN (P100147.17.6) and Urduna[0]PN (P111403.14.3). Compare these resources without transferring Drehem editorial choices to Girsu.

In a [corpus comparison](../names/validation/README.md#supplementary-authority-comparison)
the automatic list supplied a single parseable label for 53,158 direct
personal mentions. Only 10,991 agreed exactly with ePSD2 on citation form
and class. The edited Drehem list supplied one label for 41,092 mentions,
of which 24,423 agreed. The overlap differs between lists. The comparison
counts repeated occurrences, ignores guide words and uses strict character
equality for citation forms. Both lists stay in a separate comparison file.

## Looking past a dotted form

Of 81,339 supported personal mentions, 79,314 have a direct whole-word
match and 20 a different division of the same writing. Another 1,814
explicit local prefixes match the base of their own inflected word and
109 have another uninflected attestation of that base. The last 82
require a corroborated [sign reading](NAME_EDITIONS.md). All have a
contextual authority entry. In 20,681 the published citation form still
contains a period.

Use the [search function](NAMES.md) to distinguish these comparisons.

```sh
girsu_names search --source P101830 --compare Namzitara
girsu_names search --source P129868 --comparison boundary
girsu_names search --source P100206 --parallel-label Aḫua
girsu_names search --source P100206 --parallel-label Aḫu’a
girsu_names search --source P107040 --edition-scope web --alternate Simu --status all
```

* `--compare` selects a literal writing in a named glossary entry.
  Inspect the result for other entries and their word analyses on
  other tablets. In P101830.65.2 the edition divides `nam-zi-tar-ra`
  into a base `nam-zi-tar` and an ending. In P205742.12.2 the entire
  word is the base of Namzitara. Preserve both analyses.
* `--comparison boundary` finds a shorter Girsu search form within a
  complete personal word. See the alternative in `inspect`. In P129868
  m5 the whole word still reads Ur.mes.a. The other `--comparison`
  choices use the vocabulary index's existing evidence for that field.
* `--alternate` is a cited label on this occurrence. `--parallel-label`
  searches names with the same writing and published word analysis on
  another tablet carrying such a label. For example, P100206 m6 keeps
  A.hu and shows two renderings on other tablets. These comparisons
  reach 3,346 dotted mentions. Follow each citation to the tablet that
  actually has it. See [translation checks](../names/validation/TRANSLATIONS.md).
* The optional [publication concordance](../names/validation/CONCORDANCE.md)
  makes 13,430 dotted mentions searchable by list spellings or labels,
  including 2,050 with an undotted PN or RN in an edited file. This can
  overlap the preceding comparisons. A shared writing alone leaves the
  interpretation open.

See also the [Ur III white paper](https://cdli.earth/articles/cdlj/2026-2),
§§1.5.3 and 2.1.1–2.1.2, on recording written alternatives and the
separate problem of identifying people.

## Regression cases

P100148 m5 and P111373 m12 have Gudea[0]PN and Gudea[1]RN. P100866 m16
and P101742 m16 have `a-tu` as noun and PN respectively. P127999 m2
has intact-looking `ur-us2` and fragmentary Ur.X as citation form.
Distinguish the separate X from
[ATF subscript x](https://oracc.museum.upenn.edu/doc/help/editinginatf/primer/inlinetutorial/).
In P316507 m13, `ad-da-na-birx(GIR3)` has the published headword
Ad.da.na.birₓ[00]PN. Retain the subscript and the source qualification.
P105740 m1 and m8 have `ur-{d}ba-ba6` with different alignment support.
The former has competing UrBauk (master) and UrBaba (Ur III). Only the
latter has direct support for UrBaba.

The archive assigns Si.mu[00]PN with effective SN to P107040.7.10.
The [online edition](https://oracc.museum.upenn.edu/epsd2/admin/ur3/P107040#P107040.7.10)
consulted in December 2026 gives Simu[0]PN with effective PN. The conflict
in the archive remains visible. An[sky-god]PN in P108518 m7 is also
flagged because its guide word and class disagree.

## Version check

The Ur III JSON glossary dated 2022-12-07 and the dedicated web glossaries
dated 2024-08-14 differ. The comparison below uses exact headwords including
guide word and class. The last column also requires the same local XML ID.

| [Ur III glossary](https://oracc.museum.upenn.edu/epsd2/admin/ur3/hub.html) | JSON | HTML | Shared headwords | Also same ID |
|---|---:|---:|---:|---:|
| People | 23,113 | 23,122 | 23,071 | 8 |
| Places | 4,988 | 4,980 | 4,973 | 0 |
| Watercourses | 249 | 251 | 248 | 0 |
| Temples | 98 | 97 | 97 | 0 |
| Divine names | 691 | 690 | 683 | 0 |

For example, the JSON entry `qpn:x000153000` names LuNinŋirsukak.
A current web page made from the same ID can refer to an entirely
different headword. Search results therefore point to the source text
and give the archive-scoped entry, sense and form identifiers separately.
To repeat, save each “One Big File” from the hub under its subglossary name
(`qpn-x-people.html`, `qpn-x-places.html`, `qpn-x-waters.html`,
`qpn-x-temple.html`, `qpn-x-divine.html`) and run
`python3 -m names.validation.glossaries --lexical ../girsu-name-sources.sqlite3 qpn-x-*.html`.
