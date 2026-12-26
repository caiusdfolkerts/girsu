# Reading a named month

In [P113988](https://cdli.earth/artifacts/113988) the tablet has `gu4-ra2-bi2-mu2` and the envelope has `gu4-ra2-bi2-mu2-mu2`. Both give month II in the Girsu calendar. In [P388627](https://cdli.earth/artifacts/388627) the scribe lists the harvest month, the harvest month followed by `min`, then `sze-il2-la`. Merging the first two would lose a distinction the scribe made. The lookup therefore distinguishes a spelling variant from a repetition.

[Month names](../chronology/refs/months.tsv) gives the forms, their local numbers and the sources behind each rule. [Source contexts](../chronology/refs/month_context.tsv) records calendar evidence and conflicts for particular records. The [matcher](../chronology/months.py) reads both tables offline.

## The local convention

By default the matcher uses Girsu when the name fits that calendar. This is a working convention for this collection. A findspot alone cannot establish which calendar a scribe used. [P203222](https://cdli.earth/artifacts/203222), for example, was found at Girsu. CDLI identifies the writing context as Drehem. Reverse 4–7 preserves parts of two month names, a period of two months and an abbreviated Urbilum year. The two month names admit Drehem IV and V under either Šulgi 45 or Amar-Suen 2. Both readings remain qualified because the ends of the names are restored.

| Girsu | Usual lookup label | Girsu | Usual lookup label |
|---|---|---|---|
| I | `GAN2-masz` | VII | `UR` or `ezem-{d}szul-gi` |
| II | `gu4-ra2-bi2-mu2-mu2` | VIII | `ezem-{d}ba-ba6` |
| III | `ezem-{d}li9-si4` | IX | `mu-szu-du7` |
| IV | `szu-numun` | X | `amar-a-a-si` |
| V | `munu4-gu7` | XI | `sze-sag11-ku5` |
| VI | `ezem-{d}dumu-zi` | XII | `sze-il2-la` |

The detailed CDLI table separates Girsu before and after Šulgi 12. It leaves the boundary year open. The matcher retains an out-of-period local identification as a possibility and marks `period-conflict`. In seven records with `UR`, the catalogue gives X, which is the numbering in the earlier Umma column. Girsu VII and Umma X are both shown as possible. The conflicting evidence is insufficient to date the change or assign a different findspot.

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

Use `match_source_month(source_id, raw, year, version_hash=version_hash)` for a stored date object. The context must match the source ID, immutable version and reviewed spelling. A stale or absent hash, or an unexpected form on one of the listed sources, yields only possible lexical readings marked `unverified-context`. A caller can withhold the local preference by passing `calendar=None`. The table covers 92 reviewed contexts.

| Context | Records | Treatment |
|---|---:|---|
| Reichskalender and Nippur | 53 + 2 | CDLI explicitly identifies the calendar. No year or individual month number is copied onto the date. |
| Shared ordinal | 21 | A single distinct month name in the record disagrees with the catalogue number under the Girsu convention. Another calendar can explain that number. Keep the alternatives open. |
| UR conflict | 7 | Retain both documented positions despite the conflicting chronology. |
| Possible Umma | 2 | Bare `{d}dumu-zi` may be Umma XII or short Girsu VI. Compare the sequence in [P114725](https://cdli.earth/artifacts/114725) and the two governors in [P134200](https://cdli.earth/artifacts/134200). |
| Ordinal conflict | 2 | In [P114847](https://cdli.earth/artifacts/114847) and [P118413](https://cdli.earth/artifacts/118413), CDLI's Reichskalender number differs by one from the post-reform reading. The date remains open. |
| Repetition | 3 | The catalogue queries `06m`, `11m` and `04m` for [P205196](https://cdli.earth/artifacts/205196), [P205297](https://cdli.earth/artifacts/205297) and [P205469](https://cdli.earth/artifacts/205469). In the first and last, the record stores the ordinal separately. All three remain uncertain. |
| Queried or combined | 1 + 1 | [P133347](https://cdli.earth/artifacts/133347) has a queried calendar. [P111265](https://cdli.earth/artifacts/111265) combines two labels in one field, left unmatched. |

## Source key

- **C26** uses CDLI's [Ur III Month Names](https://cdli.earth/postings/26) for the main comparisons. **CG** refers to its [expanded table](https://cdli-gh.github.io/ur3months/month.html). **Gpre** and **Gpost** identify the [early](https://cdli-gh.github.io/ur3months/girsu_pre_sh12.html) and [later](https://cdli-gh.github.io/ur3months/girsu_post_sh12.html) Girsu columns, including qualified repeats.
- **F16** is Richard Firth, [Synchronization of the Drehem, Nippur, and Umma Calendars During the Latter Part of Ur III](https://cdli.earth/articles/cdlj/2016-1), §§1.2, 2.3–2.7, 4.2 and 5.2–5.6. For ambiguity in early year formulas see [CDLJ 2013/1](https://cdli.earth/articles/cdlj/2013-1), §3.2. A calendar choice does not settle a year formula.
- **S21** is Walther Sallaberger, [The Emergence of Calendars in the Third Millennium BCE](https://www.assyriologie.uni-muenchen.de/personen/professoren/sallaberger/publ_sallaberger/wasa_2021_stchabur9_calendars.pdf#page=45), §7, table 8, pp. 28–29. **MET** is [Cuneiform Texts in The Metropolitan Museum of Art I](https://resources.metmuseum.org/resources/metpublications/pdf/Cuneiform_Texts_in_The_Metropolitan_Museum_of_Art_Volume_I_Tablets_Cones_and_Bricks_of_the_Third_.pdf#page=52), p. LI.
- **CAT22** refers to the [pinned CDLI catalogue](https://github.com/cdli-gh/data/blob/f90ba9d295c1266bde300c0ea8ea4442a8158d3d/cdli_cat.csv) and its [local extract](../chronology/refs/cdli.csv.gz). A P-number points to the bound source in the corpus. On CDLI the six digits follow `https://cdli.earth/artifacts/`, for example [P203719](https://cdli.earth/artifacts/203719) for month IX written `mu-szu-du8`.
