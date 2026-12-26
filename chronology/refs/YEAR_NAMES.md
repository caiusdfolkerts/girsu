# Ur III year names, version 1

[The concordance](year-names-v1.tsv) and [matcher](../years.py) assign candidates
to a single written formula. A tablet may contain several such formulas. A candidate
makes no claim that its date applies to the whole tablet or any particular posting.

For example, `mu ur-bi2-lum{ki} ba-hul` can denote Šulgi 45 or Amar-Suen 2.
Adding `us2-sa` immediately after `mu` gives Šulgi 46 or Amar-Suen 3.
The fuller `mu {d}amar-{d}suen lugal-e ur-bi2-lum{ki} mu-hul` names the ruler,
leaving Amar-Suen 2. See [Molina 2016, pp. 7–8](https://journals.openedition.org/comptabilites/pdf/1980#page=8)
and Molina 2023, AMB-09a/b. Catalogue assignments, frequency and ordering of
entries play no part in choosing between these candidates.

## Reading the table

* `rule` identifies an event or abbreviation. A suffix such as `+2` in a
  result indicates two following-year markers.
* `years` lists the direct assignments first. Commas separate alternatives,
  and `>` introduces the next **attested** following-year designation. For
  instance `SH46>SH47a>SH48*` covers the Ki-maš event and its two successors.
  An empty result means that the matcher found no listed assignment. A year
  can have several names, including a temporary name and a later one.
* Two letters and two digits give a ruler and one-based regnal year.
  Suffixes such as `a`, `L` or `*` locate a CDLI variant within that year.
  For an unplaced Ur-Namma name, a letter **in place of both digits**
  identifies the name in the specified list. For example, [P128418](https://cdli.earth/artifacts/128418)
  has the road formula, Molina UNa and CDLI T6K1 b. The result has
  `ruler="UN"`, `year=None`, status `unplaced`, and both locators. A competing
  unplaced reading also prevents a unique numerical result. Letters from
  different lists cannot be compared as ordinals.
  A leading `?` flags a tentative assignment or very short cue. The prefixes
  `M`, `F`, `C` and `L` identify Molina, Firth, Carroué and Sollberger.
* `source` gives the first of Molina's ambiguity codes where applicable.
  Each additional stage in those sets advances one letter. The bare following
  of the Inanna name is a separate union of named followings. Other values
  in this column give cross-references for a row. These 24 sets retain potentially
  relevant years, including rare or disputed candidates such as SH32 for bare
  Simurrum and SH28 for the year following Ḫarši. Molina discusses their low
  likelihood on pp. 285–86. The returned source names the specific entry.
* `formulas` separates representative spellings and shorter cues with `|`.
  These are search forms assembled from Girsu spellings and the cited lists.
  The source locates the historical association. It need not use the exact
  graphemic rendering or abbreviation in this table.

`FORMULAS[hit.rule]` gives a normalized family label. Following labels use
a uniform prefixed `us2-sa` and any additional `mu us2-sa-bi` suffixes, even
when the witness uses a postposed marker. Always retain the original reading.
`STANDARD[(ruler, year)]` is a convenience index into the first unstarred
CDLI entry for each represented year. A reverse lookup can be ambiguous, so
use the matched rule to identify which event occurred in a particular formula.

## Evidence and limits

The matcher uses whole-form equality after folding ATF/Unicode spellings,
selected determinatives, sign variants, line and word boundaries, number
notations and endpoint case endings. It retains a named ruler as a constraint.
For a first year following a change of king, the event can name the preceding
king. A repetition introduced by `a-ra2` counts an event. In P100163 the
writing `1(u) la2 1(disz)` gives the ninth defeat, a cue for SH44. It does
not supply a regnal ordinal.

The matcher marks alternatives, editorial restorations, uncertain signs and
tentative assignments as `possible`. A sole terminal `mu us2-sa-bi` also
receives this flag except in the two listed single-marker parallels, SH27*
and SH47b. In P132827 its literal single following points to SS05, while the
catalogues assign SS06. The catalogue disagreement should remain visible.
An `established` match indicates a unique unmarked association under these
rules. The upstream edition, scope and interpretation still need evaluation.

No gaps are filled with guessed signs. An isolated royal name can be the
start of any of several formulas. A lone `us2-sa` also lacks an event.
The specific double formula `mu us2-sa mu us2-sa-a-bi` has the published
candidate set SH41, SH48, SS06 (AMB-11a).

## Checks against published forms

I compared the five CDLI tables below, including all 169 rows. I expanded
slash-separated variants at their word boundaries, retaining the two-word
alternatives in SH48a, AS04* and AS08a. For SH45a this gives eight combinations
of three spelling choices. This checks transcription coverage, without
claiming eight independent attestations. Of the 195 resulting forms, 194
return the listed position or the corresponding unplaced Ur-Namma name.
The sole exception is IS24. Ellipses in SH23 and IS09 are literal parts
of those particular fragment keys. Both return only possible readings.

The Enunna wording of [T6K2 36Ur](https://cdli-gh.github.io/year-names/HTML/T6K2.htm)
has a separate rule. The shorter Kar-zida expression retains its other
assignments. Molina, p. 271 nn. 4–5, cites a count of two for Anšan under
SH34 and its following under SH35, both tentatively. In [P100619](https://cdli.earth/artifacts/100619)
the count follows the verb. [Patterson 2018, p. 69 n. 226](https://fileserver-az.core.ac.uk/download/pdf/219381553.pdf#page=100)
discusses this tablet, Aleppo 287, alongside YOS 4, 286. Patterson reads the
numeral as the number of defeats. The single following marker gives
possible SH35. BDTNS has SH35? and CDLI has SH36. The
distinct count of three in P101738 remains unresolved.

## Comparisons with individual editions

The [edition table](year_editions.tsv) covers 18 otherwise unmatched objects and one
conflict between identifiable readings. Only
the exact source, record version, date ID and adopted spelling qualify.
These comparisons always have `year_basis="edition"` and status `possible`.
The original reading is unchanged. The table stores the alternate text,
which passes through the same concordance as every other formula.

* Seventeen ePSD2 word spans use the [OR22 archive](../SOURCES.md).
  For `OR22.P108785.214.1-5`, read the `f.form` values of tokens
  `P108785.214.1` through `P108785.214.5` in
  `epsd2/admin/ur3/corpusjson/P108785.json`. This comparison stops before
  `ba-ak`. An earlier line on this tablet counts a different campaign.
  In P108489 the comparison begins at token 2 after a gap, and in P206289
  the adopted field contains the line label. P116127 has a different
  spelling of the second following marker. All spans were checked against
  their own passages. The intact formula on P315553 line 14 gives no
  licence to complete the broken one on line 25.
* Three of these spans use the earlier P-numbers for [Nisaba 33](../SOURCES.md#indirect-references).
  P518150 joins the place determinative to Ḫurti in P362009, also visible
  across a line break in [BDTNS 204863](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=204863).
  P517645 and P517666 supply the spelling of Simurrum in P362256 and
  P362279. Compare [204359](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=204359)
  and [204380](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=204380),
  both reverse 2. All four AMB-02a candidates remain available for each.
* In [BDTNS 044638](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=044638),
  reverse 4, Lafont and Yıldız's edition as revised by de Maaijer, Jagersma
  and Molina supplies `hun` between `ba` and `ta`. Girsu P133462 explicitly
  marks `ba-ta` as written. The comparison yields both SH28 and AS08
  (AMB-04a). The catalogue's AS08 cannot settle the ambiguity.
* In [BDTNS 001078](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=001078),
  reverse 3, de Maaijer and Jagersma, revised by Molina and Arrojería,
  read damaged Eridu. The entry also cites Maeda’s collation, ASJ 2,
  p. 215. The Girsu reading in P110080, physical line 14, and
  OR22.P110080.12 give Ga’eš. The adopted spelling offers AS09. The other
  edition offers SH28 or AS08. All three are possible. `BD26` dates the
  two BDTNS edition checks to 26 December 2026.

In P361941 the adopted text itself gives `mu dumu lugal-ke4 us2-sa`.
[BDTNS 204798](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=204798),
reverse 2, and OR22.P518085.6.1-4 confirm the ending and the postposed
following marker. The rule for this wording retains SH31 and IS06
(Molina 2023, AMB-05b). The lost deity in [P361954](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=204812)
has no comparable textual support. Its AS04 and AS05 remain external.

The distinction between two editions and two different texts matters in
P119659. [Firth, CDLB 2016/2 §3.2.5](https://cdli.earth/articles/cdlb/2016-2)
suggests a fair copy relationship with [P202528](https://cdli.earth/artifacts/202528).
The latter names Ḫarši and Ki-maš. The former reads `bi-nu`. Keep SH48 as
a catalogue proposal for P119659. The parallel does not restore its formula.
Likewise the bare following of a boat construction in [P117005](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=027650)
leaves the particular vessel unidentified. There is no unique textual year.

## Review of Girsu variants

The second review grouped 812 unmatched occurrences by spelling and inspected
the frequent and shortest accepted cues in each family. It recovered 247
occurrences without changing any earlier candidate set. The tests exercise
every listed spelling at each listed stage, check for duplicate normalized
spellings within a row and check that each candidate appears only once.

* In [P110861](https://cdli.earth/artifacts/110861), `ma` belongs to `ma-da`
  after `lugal uri5{ki}`. Consuming it as part of the title hides the SS07
  event. Other systematic variations include `mu-ri2-iq` for `mu-ri-iq`
  in the wall name and `an-sza-na` for `an-sza-an` in the marriage name.
* Molina 2023, p. 264, lists [RTC 280](https://cdli.earth/artifacts/128434)
  under SH06. The short `lugal-e uri5{ki}-ta` retains both SH06 and the
  competing T6K2 year SH07. An isolated royal title lacks that evidence.
* In [P506871](https://cdli.earth/artifacts/506871), the editor's
  `za-ab-sza-<<li>>-li` contributes one final `li` to the comparison key.
  The original spelling remains intact. This SS07 match and the restored
  four-city name in [P101742](https://cdli.earth/artifacts/101742) are possible.
* Three narrow rules retain a named parallel with a warning. The priest in
  [P204796](https://cdli.earth/artifacts/204796) suggests AS05, but the
  deity is Nanna where T6K3 has Inanna. [P116009](https://cdli.earth/artifacts/116009)
  has the same divergence with damaged signs. [P100916](https://cdli.earth/artifacts/100916)
  has an extra `me` against AS04a. [P100310](https://cdli.earth/artifacts/100310)
  has a queried final `du` where SS02 has `du8`. All three rules return
  `possible` even if an upstream transcription omits the editorial marks.
  None licenses a general substitution between deities, names or final signs.

A further pass examined the remaining short forms, including every repeated
unmatched spelling. The Ur-Namma additions identified nine previously
unmatched occurrences without assigning a year number. Another 87 formulas
matched after reviewing abbreviated names, sign variants and account headings.
Three boundaries matter in particular.

* The word `us2` can represent the foundation of a temple. The two formulas
  on lines 24–25 of [RTC 276](https://cdli.earth/artifacts/128430) give SH04
  and SH05. Only the second has a following-year suffix. Molina 2023 p. 263
  also explicitly lists MVN 7 513 and 92 with those years. The unusual initial
  `us2-sa` in the latter pair stays qualified. Likewise, the journey fragment
  in [RTC 272](https://cdli.earth/artifacts/128426) retains Sollberger's SH02
  beside Molina's SH06 (p. 264). The road formula of [BM 28770](https://cdli.earth/artifacts/202579)
  is cited under SH06 in T6K2 and as UNa by Molina on p. 261.
* [P108468](https://cdli.earth/artifacts/108468) lines 10, 38, 105 and 137
  prefix a year with `sze` or `nig2-ka9`. [P123112](https://cdli.earth/artifacts/123112)
  lines 14 and 27 preserve the same event with and without terminal
  `mu-gal2`. These boundary expressions are removed only in the comparison
  key. An arbitrary internal sequence, unidentified object or royal name
  alone does not supply an event.
* For [P109379](https://cdli.earth/artifacts/109379), the bare following
  of an Inanna name admits AS06, IS03 and IS05 under the listed followings
  in Molina, pp. 274 and 276. AMB-10c requires an installation verb.
  [P500267](https://cdli.earth/artifacts/500267) combines En-am-gal-an-na
  with a choice formula. The two possibilities here rest on the disputed
  parallel in [*History of the Tummal*, lines 28–29](https://etcsl.orinst.ox.ac.uk/edition2/etcslgloss.php?charenc=gcirc&lookup=c213.29).
  P. Michalowski, “The Strange History of Tumal”, in *Approaches to Sumerian
  Literature* (2006), p. 148, argues for IS04 and reports the case for IS02.
  Both remain possible. Neither changes the ordinary installation rule.

A direct concordance can still be disputed locally. In [P202862](https://cdli.earth/artifacts/202862)
the royal-agent Šašrum formula corresponds to T6K2 42. The CDLI catalogue
(`CAT22.55844`) records Ozaki's specific objection to this use at Girsu.
The rule is marked possible. The catalogue's AS02 remains a separate
attribution. Similarly the Ningirsu wording in [AO 29700](https://cdli.earth/artifacts/200585)
has its own possible SH22 and SH12 parallels, discussed by Molina on p. 268.
The broader unplaced T6K1 p alternative is confined to the Lugal-Bagara
wording.

## Sources

* [Sigrist and Damerow, CDLI year names](https://cdli-gh.github.io/year-names/).
  The five tables are [Ur-Namma, T6K1](https://cdli-gh.github.io/year-names/HTML/T6K1.htm),
  [Šulgi, T6K2](https://cdli-gh.github.io/year-names/HTML/T6K2.htm),
  [Amar-Suen, T6K3](https://cdli-gh.github.io/year-names/HTML/T6K3.htm),
  [Šū-Suen, T6K4](https://cdli-gh.github.io/year-names/HTML/T6K4.htm) and
  [Ibbi-Suen, T6K5](https://cdli-gh.github.io/year-names/HTML/T6K5.htm).
  The lettered Ur-Namma names have no secure numerical positions here.
  The fragment at IS24 lacks an identifying cue. Neither receives a new
  number. Several early names have competing assignments to Šulgi. The
  corresponding rules return the unplaced alternative separately.
* Manuel Molina, [“I nomi di anno”](https://www.academia.edu/115342260/_I_nomi_di_anno_in_F_Pomponio_ed_Il_regno_della_Terza_Dinastia_di_Ur_Studi_Semitici_NS_25_Roma_2023_pp_259_298),
  in F. Pomponio (ed.), *Il regno della Terza Dinastia di Ur* (2023),
  pp. 259–298. The early Šulgi sequence on pp. 262–69 differs from T6K2.
  Ninlil's boat, for example, falls in SH07 or SH08 depending on the list.
  The entry for Lugal-Bagara on pp. 268–69 also reports Carroué's SH12
  proposal. Pages 270–76 document short, regional and following forms,
  including the specific SH43 choice formula in n. 8. Pages 277–81 discuss
  uncertainty after IS08. All IS09–23 assignments are marked possible.
  Pages 281–89 give the AMB families and discuss archive and personal-name
  evidence that may resolve an individual case.
* Richard Firth, [“Notes on Year Names of the Early Ur III Period: Šulgi 20–30”](https://cdli.earth/articles/cdlj/2013-1),
  *CDLJ* 2013/1, §§3.2 and 4.4–6. See especially §3.2.9 on Eridu,
  n. 17 on the disputed T6K2 45b, and the alternative dating of the hoe
  accounts. The table keeps 45b as possible alongside SH44 for the short
  nine-count writing. Firth distinguishes the administrative use of a
  temporary name from the date of the named event.
* A. R. George, [*CUSAS* 17 (2011), no. 101, MS 1915](https://soas-repository.worktribe.com/OutputFile/451868#page=9),
  pp. 207–8, provides a contemporary sequence of short forms from AS01
  through IS03. [Sumerian Networks III](https://niekveldhuis.github.io/sumnet/PartIII-HarmonizingYearNameFormulaeandProcessingDates.html)
  supplies the one-based regnal sequence and the separate catalogue formats.
