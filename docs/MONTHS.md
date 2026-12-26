# Reading a named month

In [P113988](https://cdli.earth/artifacts/113988) the tablet has `gu4-ra2-bi2-mu2` and the envelope has `gu4-ra2-bi2-mu2-mu2`. Both give month II in the Girsu calendar. In [P388627](https://cdli.earth/artifacts/388627) the scribe lists the harvest month, the harvest month followed by `min`, then `sze-il2-la`. Merging the first two would lose a distinction the scribe made. The lookup therefore distinguishes a spelling variant from a repetition.

[Month names](../chronology/refs/months.tsv) gives the forms, their local numbers and the sources behind each rule. [Source contexts](../chronology/refs/month_context.tsv) records calendar evidence and conflicts for particular records. A third table binds [individual comparisons with published editions](../chronology/refs/month_segments.tsv) to exact versions of the texts. The [matcher](../chronology/months.py) reads these tables offline.

## The local convention

By default the matcher uses Girsu when the name fits that calendar. This is a working convention for this collection. A competing findspot or an explicit uncertainty about provenience in a directly matched catalogue withholds that preference. For [P134572](https://cdli.earth/artifacts/134572) the 2022 and 2026 CDLI extracts give Girsu and an uncertain Nippur respectively. The Baba festival remains a possible Girsu VIII.

A findspot alone cannot establish which calendar a scribe used. [P203222](https://cdli.earth/artifacts/203222), for example, was found at Girsu. CDLI identifies the writing context as Drehem. Reverse 4–7 preserves parts of two month names, a period of two months and an abbreviated Urbilum year. The two month names admit Drehem IV and V under either Šulgi 45 or Amar-Suen 2. Both readings remain qualified because the ends of the names are restored.

| Girsu | Usual lookup label | Girsu | Usual lookup label |
|---|---|---|---|
| I | `GAN2-masz` | VII | `UR` or `ezem-{d}szul-gi` |
| II | `gu4-ra2-bi2-mu2-mu2` | VIII | `ezem-{d}ba-ba6` |
| III | `ezem-{d}li9-si4` | IX | `mu-szu-du7` |
| IV | `szu-numun` | X | `amar-a-a-si` |
| V | `munu4-gu7` | XI | `sze-sag11-ku5` |
| VI | `ezem-{d}dumu-zi` | XII | `sze-il2-la` |

The detailed CDLI table separates Girsu before and after Šulgi 12. It leaves the boundary year open. The matcher retains an out-of-period local identification as a possibility and marks `period-conflict`. In seven records with `UR`, the catalogue gives X, which is the numbering in the earlier Umma column. Girsu VII and Umma X are both shown as possible. The Girsu alternative in P135850 conflicts with the early column under both SH15 and SH16. The conflicting evidence is insufficient to date the change or assign a different findspot.

The heading for the later Girsu column does not date the introduction of the Šulgi festival. **Pitts15** refers to [Pitts 2015, p. 118, nn. 501–2](https://dash.harvard.edu/server/api/core/bitstreams/2167ffbd-0627-458b-b99c-f98f580b18d8/content#page=126), who cites MVN 13 866 at SH25. That text, P117638, has an ambiguous Simurrum formula. **M23** refers to [Molina 2023, p. 267](https://www.academia.edu/115342260/_I_nomi_di_anno_in_F_Pomponio_ed_Il_regno_della_Terza_Dinastia_di_Ur_Studi_Semitici_NS_25_Roma_2023_pp_259_298), who tentatively lists BM 25978 (P202591) under SH20. Its date is damaged. The lookup admits Girsu VII only as possible in SH13–24 and withholds Ur and Irisagrig festival parallels before SH25. These are conservative search limits. They cannot establish a first occurrence or select one year of an ambiguous formula.

For Ur, the Šu-Suen festival name for IX is available from SS03. The older `szu-esz-sza` remains usable. Pitts also cites MVN 13 596 with that name at IS06. The table follows the ordinary Ur IX position. Anomalous festival observations in XII discussed in n. 502 do not license a general substitution.

The lookup also covers the ordinary sequences of Nippur, Ur, Umma and Drehem, plus overlapping names from Irisagrig. Coverage of variants, exceptional months and other calendars is selective. A shared spelling can have different numbers. With `calendar=None`, all compatible rows in the table are available for inspection.

```python
from chronology.months import match_month

name = "sze-sag11-ku5"
assert match_month(name)[0].number == 11
choices = match_month(name, ("AS", 5), calendar=None)
assert {m.number for m in choices} == {1, 11, 12}
assert match_month("diri " + name)[0].intercalary is True
```

Drehem assigned harvest to XII through Šu-Suen 2. Šu-Suen 3 ended with an insertion after XI, and harvest opened Šu-Suen 4 as I. This follows Firth §2.4 where the headings in the short CDLI table overlap. In a year without a compatible row for the requested calendar, results labelled `other-calendar` are possible alternatives only. No entry converts one city's month into an equivalent date elsewhere.

## Interpretation of the columns

- `slot` records the base month number. A suffix `d` marks an insertion, as in Girsu `11d` after XI. Early `12d` is attested with `diri sze-il2-la` in [P111458](https://cdli.earth/artifacts/111458). Bare `diri` establishes an extra month with no named base, encoded `?d` and returned as `number=None, intercalary=True`. The short list's generic 13 does not settle placement. The suffix `m` here marks uncertain repetition and returns `intercalary=None`.
- `window` is an inclusive range of regnal labels. Either endpoint can be open. An asterisk means the rule imposes no year restriction. It gives no evidence that the spelling was in use in every regnal year. A missing year retains competing readings across windows. Repeated identical results are merged.
- `name` is a comparison label. The original form stays in the source field. The matcher uses whole names and the alternatives in `forms`, separated by vertical bars. It folds case, Unicode subscripts, š/sz, ḫ/h, initial `ezen`/`ezem`, an optional initial `iti` and spaces between signs. Only a final `-ta` or `-sze3` can be removed after ordinary lookup fails. It keeps determinatives, sign indices and repetition markers. It does not fill gaps, split multiple names, or treat a count of months as a date.
- `basis` identifies a listed form, a parallel tablet and envelope, a documented variant, a short spelling, a tentative candidate or a repeat. `established` describes a unique, unmarked lexical reading under the selected convention. Editorial marks in the input, doubtful aliases, repetitions and unresolved calendars yield `possible`. The reading alone cannot certify an event date, role, regnal year or occurrence of a leap year. Check evidence spans and qualifications separately.
- `source` joins source keys with `+`. The row locator in `CAT22.56201`, for example, resolves to the CDLI snapshot record for P203222. Catalogue evidence entered these choices. Comparing them to that catalogue measures consistency only.

The only leap-year check applies to proposed named insertions at Drehem under Amar-Suen and Šu-Suen. Firth §§2.5–2.7 places the usual extra month after XI in AS3, after IX in AS4, and after XII in AS9 and SS1. The corresponding positions are XI in SS3 and XII in SS5 and SS6. An atypical matched position is marked `exceptional-insertion` and kept possible. No such schedule is projected onto Girsu. The Umma harvest insertion also has disputed year attachment, so its base number stays open. No year or month is inferred from a recurring cycle, or from the length of an account.

## Record-specific evidence

Use `match_source_month(source_id, raw, year, version_hash=version_hash)` for a stored date object. The context must match the source ID, immutable version and reviewed spelling. A stale or absent hash, or an unexpected form on one of the listed sources, yields only possible lexical readings marked `unverified-context`. A caller can withhold the local preference by passing `calendar=None`. The table covers 91 reviewed contexts. The [witness check](../chronology/SOURCES.md#identity-warnings) excludes P320170's older catalogue numeral from calendar selection.

| Context | Records | Treatment |
|---|---:|---|
| Reichskalender and Nippur | 53 + 2 | CDLI explicitly identifies the calendar. No year or individual month number is copied onto the date. |
| Shared ordinal | 20 | A single distinct month name in the record disagrees with the catalogue number under the Girsu convention. Another calendar can explain that number. Keep the alternatives open. |
| UR conflict | 7 | Retain both documented positions despite the conflicting chronology. |
| Possible Umma | 2 | Bare `{d}dumu-zi` may be Umma XII or short Girsu VI. Compare the sequence in [P114725](https://cdli.earth/artifacts/114725) and the two governors in [P134200](https://cdli.earth/artifacts/134200). |
| Ordinal conflict | 2 | In [P114847](https://cdli.earth/artifacts/114847) and [P118413](https://cdli.earth/artifacts/118413), CDLI's Reichskalender number differs by one from the post-reform reading. The date remains open. |
| Repetition | 3 | The catalogue queries `06m`, `11m` and `04m` for [P205196](https://cdli.earth/artifacts/205196), [P205297](https://cdli.earth/artifacts/205297) and [P205469](https://cdli.earth/artifacts/205469). In the first and last, the record stores the ordinal separately. All three remain uncertain. |
| Queried or combined | 1 + 1 | [P133347](https://cdli.earth/artifacts/133347) has a queried calendar. [P111265](https://cdli.earth/artifacts/111265) combines two labels in one field, left unmatched. |

## Comparing lexical readings

The ePSD2 glossary groups spellings under headwords. For example, [P116357](https://oracc.museum.upenn.edu/epsd2/admin/ur3/P116357) pairs `amar-a-a-si-ig` on the tablet with `amar-a-a-si` on the envelope. ePSD2 assigns both to `Amaraʾasig` (glossary ID `x000028500`), along with `amar-a-a-zi`. The specific ordinal X comes from the Girsu sequence. For two forms, more than one calendar remains in play.

- [P132992](https://oracc.museum.upenn.edu/epsd2/admin/ur3/P132992) has `sig4-ba-gar-ra`. Its headword `Sigušubaŋar` (`x000192840`) includes spellings associated with both Umma II and Nippur III in Sallaberger's table 8. The catalogues' II is consistent with the first. Both are possible.
- [P111152](https://oracc.museum.upenn.edu/epsd2/admin/ur3/P111152) has `masz-gu7-gu7`. The same headword `Ezemmaškugguk` (`x000069310`) includes `masz-da3-gu7`. Ur has II and Drehem has I or II according to period. CDLI gives Ibbi-Suen 3, I with alternative years. That pairing disagrees with the post-reform position. The matcher cannot resolve the conflict by choosing an earlier year.

The 30 [source-specific lexical comparisons](../chronology/refs/month_segments.tsv) are always possible. The lookup requires the exact source ID, version hash and stored field. The first 23 comparisons rely on ePSD2. Its `month_form` points to a complete comparison form. `edition` marks five cases where the edition differs, including all three `munu3-gu7` occurrences, read as `munu4-gu7` (V) with or without a case ending. In [P330681](https://oracc.museum.upenn.edu/epsd2/admin/ur3/P330681), that is the start of an interval which ends in VII. `marks` covers eight editorial or sign-grouping conventions. `segment` covers ten cases with separate adjacent words, signs or gaps. In two of these, [P132449](https://oracc.museum.upenn.edu/epsd2/admin/ur3/P132449) and [P315659](https://oracc.museum.upenn.edu/epsd2/admin/ur3/P315659), ePSD2 analyses `szu-numun` as a noun. The lexical identification rests on the local list and the explicit `iti` followed by the name, then a conjunction before another dated line or a day expression. The token reference establishes the boundary. The other 21 readings in this first group have a month-name tag. No day is extracted by this lookup.

Some intelligible forms have no secure position. In [P207090](https://oracc.museum.upenn.edu/epsd2/admin/ur3/P207090), P317052, P378064 and P379609, ePSD2 parses the sequence written here as `iti izi-la2-a` as `iti-de₃` and the verb `la₂-a`. Neither the broken P316631 nor the separate words in P317054 supply a month name. [P114745](https://oracc.museum.upenn.edu/epsd2/admin/ur3/P114745) has `e-la2-a`, a singleton `Il₂` (`x000061560`) with no ordinal in the reference lists. [P209826](https://oracc.museum.upenn.edu/epsd2/admin/ur3/P209826) has a queried `ezem-{d}szu-en3?`. The glossary separates it (`x000069480`) from the usual Šu-Suen entry (`x000069490`), and the BDTNS and ePSD2 labels give VII. It remains unassigned. A damaged form, an opaque expression or two names in one field never earns an ordinal from catalogue agreement alone.

## Additional edition checks

Seven further forms have **qualified** matches. The key `BD26` identifies an individual [BDTNS](https://bdtns.cesga.es/) edition checked on 26 December 2026. A six-digit number after the dot is the BDTNS ID. These comparisons use the readings of particular lines. They do not update the [2021 catalogue extract](../chronology/SOURCES.md). Each row in the linked table also records the ePSD2 token and the comparison form used for lookup. That form can differ from both editions.

| Text and BDTNS line | Reading and grounds |
| --- | --- |
| [P106978](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=032290), rev. 4 | III. BDTNS, Sigrist revised by Molina, supplies a divine determinative before Li₉. The unusual position before `ezem` in BM Messenger 099 is discussed by [辻坂, p. 71](https://doshisha.repo.nii.ac.jp/record/28384/files/003081020004.pdf#page=11) and [table 1](https://doshisha.repo.nii.ac.jp/record/28384/files/003081020004.pdf#page=16). ePSD2 tags the expression as a personal name. |
| [P112881](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=013646), rev. 3 | VI. The BDTNS edition by Arrojería, revised by Molina and Arrojería, reads the Dumuzi festival. Girsu has `bad3` in place of `ezem`. |
| [P116688](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=024798), rev. 3 | II. De Maaijer and Jagersma, revised by Molina, read `gu4-ra2-izi-izi`. The start parallels the Girsu variants of II. The end differs. |
| [P127286](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=002118), obv. 6 | II. Thureau-Dangin, revised by de Maaijer, Jagersma, Molina and Arrojería, marks the repeated `mu` as written. Compare the `ra` spelling in P100891. This and P116688 are the two `catalogue-parallel` cases. Both require the explicit BDTNS attribution and a lexical parallel. Neither changes how a sign is read elsewhere. |
| [P127824](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=012661), iii 21 and v 18 | IV. The first name occurs alone, then before the separate token MAŠ. Compare Girsu lines 77 and 122 with de Maaijer and Jagersma, revised by Molina and Arrojería. Englund's note of 9 April 2012 in the [CDLI CSV](https://cdli.earth/artifacts/127824/csv) cites Tyszkiewicz for a half-month interpretation. This does not establish an explicit day 15 on the month IV object. |
| [P132759](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=043937), obv. 20 | II. The headings read XII, I, the variant and III. Lafont and Yıldız, revised by de Maaijer, Jagersma and Molina, give the fuller `izi` spelling of II. The Girsu ending remains `mu2-mu`. |
| [P406415](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=174541), rev. 7 | XII. The complete festival name precedes marked `-kam!`. BDTNS, Notizia revised by Molina, Notizia and Arrojería, preserves the correction. Compare S21 table 8 and [Jagersma, *A Descriptive Grammar of Sumerian*](https://hdl.handle.net/1887/16107), §§7.2.1–3. ePSD2 calls it a festival (N). |

The exceptional readings cannot transfer to another record. In particular P116575 has a different spelling of the festival in [BDTNS 024687](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=024687) and still lacks a defensible ordinal.

## Source key

- **C26** uses CDLI's [Ur III Month Names](https://cdli.earth/postings/26) for the main comparisons. **CG** refers to its [expanded table](https://cdli-gh.github.io/ur3months/month.html). **Gpre** and **Gpost** identify the [early](https://cdli-gh.github.io/ur3months/girsu_pre_sh12.html) and [later](https://cdli-gh.github.io/ur3months/girsu_post_sh12.html) Girsu columns, including qualified repeats.
- **F16** is Richard Firth, [Synchronization of the Drehem, Nippur, and Umma Calendars During the Latter Part of Ur III](https://cdli.earth/articles/cdlj/2016-1), §§1.2, 2.3–2.7, 4.2 and 5.2–5.6. For ambiguity in early year formulas see [CDLJ 2013/1](https://cdli.earth/articles/cdlj/2013-1), §3.2. A calendar choice does not settle a year formula.
- **S21** is Walther Sallaberger, [The Emergence of Calendars in the Third Millennium BCE](https://www.assyriologie.uni-muenchen.de/personen/professoren/sallaberger/publ_sallaberger/wasa_2021_stchabur9_calendars.pdf#page=45), §7, table 8, pp. 28–29. **MET** is [Cuneiform Texts in The Metropolitan Museum of Art I](https://resources.metmuseum.org/resources/metpublications/pdf/Cuneiform_Texts_in_The_Metropolitan_Museum_of_Art_Volume_I_Tablets_Cones_and_Bricks_of_the_Third_.pdf#page=52), p. LI.
- **CAT22** refers to the [pinned CDLI catalogue](https://github.com/cdli-gh/data/blob/f90ba9d295c1266bde300c0ea8ea4442a8158d3d/cdli_cat.csv) and its [local extract](../chronology/refs/cdli.csv.gz). A P-number points to the bound source in the corpus. On CDLI the six digits follow `https://cdli.earth/artifacts/`, for example [P203719](https://cdli.earth/artifacts/203719) for month IX written `mu-szu-du8`.
- **OR22** refers to [ePSD2, Ur III administrative texts](https://oracc.museum.upenn.edu/epsd2/admin/ur3/), [Oracc JSON archive](https://oracc.museum.upenn.edu/json/epsd2-admin-ur3.zip), 7 December 2022, [CC0](https://creativecommons.org/publicdomain/zero/1.0/). Use the digest in [catalogues.py](../chronology/catalogues.py). For `OR22.P330681.10.2`, search `epsd2/admin/ur3/corpusjson/P330681.json` for `ref` equal to `P330681.10.2`. Inspect the token’s `f.form`, `f.cf` and `f.pos` (month name `MN`). Headword IDs refer to `epsd2/admin/ur3/gloss-qpn.json`. These are lexical annotations, distinct from the [catalogue extracts](../chronology/SOURCES.md).
