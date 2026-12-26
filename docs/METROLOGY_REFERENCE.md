# Ur III reference and limits

Version `ur-iii/1` is a table of exact ratios for the [query layer](METROLOGY.md).
[units.py](../metrology/units.py) lists the accepted pairs of dimension and exact unit ID,
including marked spellings, base, factor, reference and condition. Adopted native counts
retain their exact spelling locally, with the restoration described below. Each factor multiplies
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
  pp. 264–265](https://scholarlypublications.universiteitleiden.nl/handle/1887/16107?m=9940739822802711&rep=02)
  explains the mina fractions and the ša gloss. In a silver mass expression a leading ⅔ with this gloss
  immediately followed by added shekels is treated as ⅔ mina, conditionally. P110961 lacks the second
  component. P204523 already adopts its written reciprocals as 1/5 and 1/15.
* [Friberg §2.6.2, fig. 1b](https://cdli.earth/articles/cdlj/2009-3) reads šu as fingers in the
  ninda–cubit–šu dimensions on P142063. Retain the Girsu coefficient when the readings differ,
  as in measure13. In [Brunke's P432384 plan](https://cdli.earth/artifacts/432384) the editor's
  linear *n* is in rods, as in the explicitly annotated 60 × (90 + 180) / 2 = 8,100 sar.
  These abbreviations are restricted to their respective sources. P206139's length gin₂
  permits comparison within the source with no conversion to cubits.
* [Englund, *Administrative Timekeeping in Ancient Mesopotamia*, pp. 124–127, 172–173](https://www.jstor.org/stable/3632096)
  documents the subdivision of the accounting day into 60 gin₂. Abbreviated gurusz or geme₂
  requires the one-day clause at that occurrence to count as a worker-day. A rate with a
  supported native work basis can retain its own coefficient (P317042 q107, P111573 q2).
  Worker-days encoded as time remain separate from those encoded as relative work.
  The sowing work in P135588 q35 is measured locally in gaba-tab. Compare
  [Englund, 2010, p. 106](https://cdli.earth/files-up/publications/englund2010a.pdf#page=12).
* [Rost, *Insights into the Administration of Ancient Irrigation Systems*, pp. 185–186](https://doi.org/10.1007/978-3-030-48389-0_5)
  documents 60 gin₂ per sar in volumetric canal work. In P102516 and P102542 use only this
  subdivision within the adopted relative-work dimension. A standalone gin₂ requires an explicit
  rate per ninda and a work sar in the same entry. P102542 measure5 yields ¼ sar per ninda.
  At 430 ninda the result is 107½ sar, as in measure6 and the record's conditional diagnostic.
  No quantity is converted to land, volume or days. The two schedules remain source-local.
* Counted units such as dug, sa, gurdub and id-gur₂ keep separate source-local identities.
  In P205142 a 64-gurdub recap sums thirteen counts while package weights vary. P204092 q1
  and q10 support the restored opening gurdub in the 82-bundle recap. Only conventional mode
  aligns the two bracketed spellings listed in the table with gurdub.
  A null dimension remains null, including the many instances of id-gur₂ or gin₂.

## Standards and exceptions

The source [runtime refinements](schema/SOURCE_RECORD_RUNTIME_REFINEMENTS_V1.md) and
[account conventions](schema/ACCOUNT_VALUE_CONVENTIONS_V1.md) govern the default.
A scoped relationship may establish a royal standard only when its label has a metrological role,
its term supports that identification and it targets the measurement or a single applicable
quantity in a linked entry. An explicit scope limits the relationship. A shared anchor
can support several identified measurements. In P100896 the barley and emmer in the same entry
remain separate. No positive designation comes from scanning the document for *lugal*.

Even a direct designation can leave a finer gin₂ or higher guru₇ outside the interpreted
royal scale (P110297 q17, P108484 q25). Strict conversion covers only the four units from
gur through sila₃. An unresolved scope can flag the evidence cited by its qualification,
without extending a neighboring standard (P379072 q2). A separate price or rate clause
can share an amount line (P204996). In P114786 q2 the unknown denominator blocks the rate.
The five later amounts cite the royal designation independently. P107209 q16 instead limits
a competing clause to the envelope. The qualifier in P116288 q1 remains unresolved despite
the opening royal label.

Powell §IV B.1e, p. 505 gives 60 sila₃ for Ur III [ba-ri₂-ga](https://oracc.museum.upenn.edu/epsd2/cbd/sux/o0025059.html).
In P378776 q15 the 59 ba-ri₂-ga are thus 3,540 sila₃ only by convention. The separately
designated *gur ba-ri₂-ga* and its unresolved scope receive no such calibration.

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

## Measured rates

The denominator of a rate states its basis. In P127271 the adopted 60 + 40 sila₃ per
gur is explicitly marked as interest. P206629 writes one barig and four ban₂ per gur.
Under the ordinary convention each gives ⅓. P203954 states one gin₂ per five gin₂ of silver.
[Garfinkle, *Shepherds, Merchants, and Credit*, p. 10](https://www.academia.edu/4713768/Shepherds_Merchants_and_Credit_Some_Observations_on_Lending_Practices_in_Ur_III_Mesopotamia)
documents both formulas. No period, accrued amount or repayment follows. A bare per-gur
clause in P114608 does not establish an interest rate.

Other supported bases include an explicit deduction (P101918), a work allowance per gur
(P128559) and a count per talent (P463986). The records supply the numerator, denominator and
their connection. A silver wage with a personnel and period basis (P114551) is distinct
from a commodity valuation (P203032). The latter remains native.

## Elective messenger oil convention

[Powell §IV B.1a, p. 503](https://publikationen.badw.de/de/025849082) proposes 4 gin₂ for
Ĝirsu oil rations and notes variation. For messenger menus
[Veldhuis, *A Multiple Month Account from the Gu’abba Rest House*, §3.2, p. 98 nn. 23–24](https://www.academia.edu/509393/A_Multiple_Month_Account_from_the_Guabba_Rest_House)
gives 2 gin₂, hence 1/30 sila₃. The latter fits the specific comparison in P141935 obv. ii 7–8,
where 87 ladles correspond to 2⅚ sila₃ and 4 gin₂, or 174 gin₂. See
[Li, *Support for Messengers*, §3.4, pp. 48–49](https://edoc.ub.uni-muenchen.de/28429/1/Li_Zhi.pdf#page=50)
for the provisioning context.

Only the explicit option licenses this assumption. Require a detail, adopted capacity, a recognized
oil expression, a supported ladle spelling and a messenger context. Context means a messenger heading,
a messenger or journey / city cue in the entry, or beer with bread or flour and a participant.
An explicit gin₂-ta or sila₃-ta specification or copper vessel in the entry excludes it.
P119650 and P135749 illustrate why a universal ladle ratio would be unsafe. P141935 measure30
retains a count of 87 even under this option. This filter defines a reproducible conditional cohort.
It cannot establish the exact historical capacity of each vessel.
