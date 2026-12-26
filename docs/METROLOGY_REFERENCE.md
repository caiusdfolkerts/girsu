# Ur III reference and limits

Version `ur-iii/1` is a table of exact ratios for the [query layer](METROLOGY.md).
[units.py](../metrology/units.py) lists the accepted pairs of dimension and exact unit ID,
including marked spellings, base, factor, reference and condition. Each factor multiplies
an **already decoded** Girsu coefficient. The layer never decodes the number signs a second time.
A new spelling remains available for review without changing the table.

## Ordinary scales

| Adopted dimension | Output | Relations |
| --- | --- | --- |
| Capacity | sila₃ | 1 guru₇ = 3,600 gur. 1 gur = 5 barig = 30 ban₂ = 300 sila₃. 1 sila₃ = 60 capacity gin₂. |
| Mass | gin₂ | 1 gu₂ = 60 ma-na = 3,600 gin₂. 1 gin₂ = 180 še. |
| Area | iku | 1 iku = 100 sar = 6,000 area gin₂. Eše₃, bur₃, burʾu, šar₂, šarʾu and šargal are 6, 18, 180, 1,080, 10,800 and 64,800 iku. |
| Length | kuš₃ | 1 ninda = 12 kuš₃. 1 kuš₃ = 30 šu-si. |
| Volume | volume sar | 1 sar = 60 volume gin₂ = 10,800 volume še. A volume sar has one surface sar as base and one cubit of height. |
| Time | own period | Days, months, years and worker-days remain distinct. |
| Relative work | worker-day or local work sar | 60 gin₂ per worker-day only beside a day component. Irrigation work has a separate local scale. |
| Count and ratio | count or ratio | Exact coefficients. No sign multipliers, inferred package sizes or commodity equivalents. |

These choices follow [Powell, *Maße und Gewichte*, RlA 7, §§I–V](https://publikationen.badw.de/de/025849082),
especially §IV.5, pp. 497–498 and the cautions in §IV B, and the classic Ur III and Old Babylonian
sections of [DCCMT](https://oracc.museum.upenn.edu/dccmt/metrology/) and the
[ORACC tables](https://build-oracc.museum.upenn.edu/doc/Help/EditinginATF/Metrology/Metrologicaltables/index.html).
[CDLJ 2012/1 §2.3.2](https://cdli.earth/articles/cdlj/2012-1) gives the compact capacity and weight ladders
also used by the independent audit trial. Area, volume, capacity and mass have separate scales even when a
subdivision has the same spelling. Geometry is never inferred from an axis label.

## Reading the numbers

[Proust, *Numerical and Metrological Graphemes*](https://cdli.earth/articles/cdlj/2009-1)
distinguishes sign, numerical value and metrological function. Her school texts clarify the notation.
The administrative reading here comes from the actual source record. The
[CDLI ATF guide](https://oracc.museum.upenn.edu/doc/help/editinginatf/cdliatf/numbers/)
explains sign-qualified numbers and large surface signs. As in
[Veldhuis, *Sumerian Networks* VII §1.2](https://niekveldhuis.github.io/sumnet/PartVII-CommoditiesCounting.html),
keep count constructions distinct from measured commodities. Girsu already supplies the ordered
terms, operations, native units and subjects.

* [Brunke, *Essen in Sumer*, ch. 1, §§1.1.2.1–2 and 1.2.2](https://www.academia.edu/126509297/Essen_in_Sumer_Metrologie_Herstellung_und_Terminologie_nach_Zeugnis_der_Ur_III_zeitlichen_Wirtschaftsurkunden_M%C3%BCnchen_2011_)
  explains the additive fractions and the position of gur after the commodity. For example,
  3⅓ sila₃ plus 9 gin₂ gives 209/60 sila₃. A final unit designation adds no coefficient.
* [ORACC numerical reference, p. 14](https://build-oracc.museum.upenn.edu/doc/downloads/numref.pdf#page=14)
  gives `2/3(|NINDA2x(SZE.2(ASZ))|)` as ⅔ gin₂. The adopted fraction already has its magnitude.
  In P499296 measure2 it is subtracted. [Jagersma, *A Descriptive Grammar of Sumerian*,
  pp. 264–265](https://theswissbay.ch/pdf/Books/Linguistics/A%20descriptive%20grammar%20of%20Summerian%20-%20Abraham%20Hendrisk%20Jagersma.pdf#page=290)
  explains the mina fractions and the ša gloss. In a silver mass expression a leading ⅔ with this gloss
  immediately followed by added shekels is treated as ⅔ mina, conditionally. P110961 lacks the second
  component. P204523 already adopts its written reciprocals as 1/5 and 1/15.
* [Friberg §2.6.2, fig. 1b](https://cdli.earth/articles/cdlj/2009-3) reads šu as fingers in the
  ninda–cubit–šu dimensions on P142063. Retain the Girsu coefficient when the readings differ,
  as in measure13. In [Brunke's P432384 plan](https://cdli.earth/artifacts/432384) the editor's
  linear *n* is in rods, as in the explicitly annotated 60 × (90 + 180) / 2 = 8,100 sar.
  These abbreviations are restricted to their respective sources. P206139's length gin₂
  permits comparison within the source with no conversion to cubits.
* [Englund, *Administrative Timekeeping in Ancient Mesopotamia*, pp. 124–127](https://www.jstor.org/stable/3632096)
  supplies the administrative labor convention. For abbreviated gurusz or geme₂ units require the
  one-day clause at that occurrence. P203111's 55/2 erin₂ is a local workforce equivalent.
  It can multiply an allowance per erin₂ without a duration or biological headcount.
  Worker-days encoded as time remain separate from those encoded as relative work.
* [Rost, *Insights into the Administration of Ancient Irrigation Systems*, pp. 185–186](https://doi.org/10.1007/978-3-030-48389-0_5)
  documents a subdivision of 60 gin₂ per sar in the measurement of canal work. In P102516 and P102542
  retain the adopted relative-work dimension. The second table in `units.py` applies to work sar and
  its fractional parts. A standalone gin₂ needs an accompanying work sar in that same entry, as
  an adjustment in P102516 or a rate per ninda in P102542. The latter's measure5 yields ¼ sar per ninda.
  At 430 ninda the result is 107½ sar, as in measure6 and the record's conditional diagnostic.
  No quantity is converted to land, volume or days. The two schedules remain source-local.
* The counted units dug, sa, gurdub, id-gur₂ and nigin₂ retain their own source-local identities.
  In P205142 a 64-gurdub recap sums thirteen counts while package weights vary.
  A null dimension remains null, including the many instances of id-gur₂ or gin₂.

## Standards and exceptions

The source [runtime refinements](schema/SOURCE_RECORD_RUNTIME_REFINEMENTS_V1.md) and
[account conventions](schema/ACCOUNT_VALUE_CONVENTIONS_V1.md) govern the default.
A scoped relationship may establish a royal standard only when its label has a metrological role,
its term supports that identification and it targets the measurement or a single applicable
quantity in a linked entry. An explicit scope limits the relationship. A shared anchor
can support several identified measurements. In P100896 the barley and emmer in the same entry
remain separate. No positive designation comes from scanning the document for *lugal*.

The coded `gur_lugal` requires the phrase in the owning evidence for strict conversion.
In conventional mode, contextual royal wording alone receives the ordinary table with a caution.
A queried designation, unresolved scope, explicit competing instrument or governing uncertainty can
veto the conversion. A narrowly qualified default selection keeps its annotation.
In P115133 and P133759 the qualifications explain the absence of a standard. The ordinary convention
can apply when the absence is well supported, the reason is omitted or `not_written`, and the
qualification imposes no use restriction. P101980 and P123177 show cases that remain open.
P142875 and P142876 retain their royal grain wording. The conditional barley calculation makes
no claim that *še lugal* names a metrological standard.

Powell §IV.5 distinguishes royal *lugal* from agency-relative *si-sa₂* and *maḫ*.
P205735 contrasts a royal ban with a five-sila ban. Keep the latter open, including its higher
units. The exception checks also cover bronze measures, *sag gal₂*, Šulgi designations and
certain explicit numerical qualifiers. No fixed capacity is given to jars or large sila.
In P102537, 34,620 × 2/60 = 1,154 sila₃ reproduces a separate increment. The 62 and 63
sila clauses remain native, consistent with the distinction illustrated by TRU 374 in
[Englund, p. 151 n. 27](https://www.jstor.org/stable/3632096). Agreement never supplies a standard.

## Elective messenger oil convention

[Veldhuis, *A Multiple Month Account from the Gu’abba Rest House*, §3.2, p. 98 nn. 23–24](https://www.academia.edu/509393/A_Multiple_Month_Account_from_the_Guabba_Rest_House)
gives an oil ladle of 2 gin₂, hence 1/30 sila₃. Compare [Li, *Support for Messengers*,
§3.4, pp. 48–49](https://edoc.ub.uni-muenchen.de/28429/1/Li_Zhi.pdf#page=50) for Ĝirsu provisions
and [Powell §IV B.1a, p. 503](https://publikationen.badw.de/de/025849082) on variation.

Only the explicit option licenses this assumption. Require a detail, adopted capacity, a recognized
oil expression, a supported ladle spelling and a messenger context. Context means a messenger heading,
a messenger or journey / city cue in the entry, or beer with bread or flour and a participant.
An explicit gin₂-ta or sila₃-ta specification or copper vessel in the entry excludes it.
P119650 and P135749 illustrate why a universal ladle ratio would be unsafe. P141935 measure30
retains a count of 87 even under this option. This filter defines a reproducible conditional cohort.
It cannot establish the exact historical capacity of each vessel.
